#!/usr/bin/env python3
"""Album research on the Windows PC: research_poller's rows under local owner control.

research_poller.py keeps the queue logic (claim, prompt, writeback). This runs it from Task
Scheduler with what the translation worker has: disabled until the owner enables it, a daily
cap, a pause after repeated failures and a log file. The model call is replaced with a
narrower one (`claude_argv`). Control it with

    python worker_control.py --state-dir %USERPROFILE%\\.local\\share\\myblog-research status
"""
from __future__ import annotations

import argparse
import logging
import subprocess
import sys
import time
from collections import Counter
from datetime import datetime, timezone
from logging.handlers import RotatingFileHandler
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for path in (ROOT, ROOT / 'scripts', ROOT / 'myblog_shared_db' / 'src'):
    sys.path.insert(0, str(path))

from myblog_shared_db.llm import LLMJob
from myblog_shared_db.llm.cli_engine import _exit_envelope_detail, _parse_json_envelope
from myblog_shared_db.llm.exceptions import LLMTransientError
from myblog_shared_db.llm.subscription_guard import (LLMSubscriptionCooldown, coordinated_call,
                                                     is_throttle_error)
import automation_heartbeat
import research_poller
from scripts.claude_client import DEFAULT_BINARY, child_env
from scripts.local_state import LocalState

log = logging.getLogger('research_worker')

DEFAULT_DIR = Path.home() / '.local' / 'share' / 'myblog-research'
FAILURE_PAUSE = 3      # failed runs in a row (throttles excluded) before the worker stops itself
RUN_SPACING_S = 30
TOOLS = 'WebSearch,WebFetch'


def claude_argv(binary):
    """Only the two web tools exist in this run: no shell, files, MCP, hooks, memory or
    settings, whatever the owner's own Claude Code setup allows. The prompt carries text
    written by strangers (Genius credits, album titles) and the model reads web pages."""
    return [str(binary), '-p', '--safe-mode', '--strict-mcp-config', '--setting-sources', '',
            '--no-session-persistence', '--output-format', 'json',
            '--model', research_poller.CLAUDE_MODEL, '--tools', TOOLS, '--allowed-tools', TOOLS]


def _today(clock):
    return datetime.fromtimestamp(clock(), timezone.utc).date().isoformat()


def used_today(state, clock=time.time):
    return state.read('usage.json', {}).get(_today(clock), {}).get('requests', 0)


def _add_usage(state, clock, requests=0, input_tokens=0, output_tokens=0):
    with state.lock('usage.lock'):
        daily = state.read('usage.json', {})
        totals = daily.setdefault(_today(clock), {'requests': 0, 'input_tokens': 0, 'output_tokens': 0})
        totals['requests'] += requests
        totals['input_tokens'] += input_tokens
        totals['output_tokens'] += output_tokens
        state.write('usage.json', daily)


def call_claude(prompt, binary, workdir, *, run=subprocess.run, call=coordinated_call, held=None):
    """One research note, in the shape research_poller.run_claude returns."""
    job = LLMJob(feature='research_poller', prompt='', model=research_poller.CLAUDE_MODEL)

    def dispatch():
        # Asked after the wait for the shared guard, so a `stop` during it still counts.
        if held and held():
            raise LLMSubscriptionCooldown(1)
        try:
            proc = run(
                claude_argv(binary),
                # The CLI attaches any local file an `@path` in its input names.
                input=prompt.replace('@', '\uff20'),
                capture_output=True, text=True, encoding='utf-8', errors='replace',
                timeout=research_poller.CLAUDE_TIMEOUT_S, env=child_env(), cwd=str(workdir),
                # No console window when the scheduled task runs under pythonw.
                creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        except subprocess.TimeoutExpired:
            raise LLMTransientError(f'engine timeout >{research_poller.CLAUDE_TIMEOUT_S}s') from None
        if proc.returncode != 0:
            raise LLMTransientError(f'claude exit {proc.returncode}: {proc.stderr.strip()[:500]}'
                                    f'{_exit_envelope_detail(proc.stdout)}')
        return _parse_json_envelope(proc.stdout, job)

    result = call(dispatch, feature='research_poller')
    # Undo the input escaping: a refine returns the whole note, links such as /@name included.
    return {'result': result.result.replace('\uff20', '@'), 'tokens_in': result.tokens_in, 'tokens_out': result.tokens_out,
            'search_count': 0, 'model': result.model or research_poller.CLAUDE_MODEL}


def controlled(state, generate, clock=time.time):
    """Wrap one model call with the daily count and the failure pause."""
    def run_claude(prompt):
        try:
            result = generate(prompt)
        except LLMSubscriptionCooldown:
            raise  # no call was made
        except Exception as error:
            if is_throttle_error(error):
                # Not a run: no count. As a cooldown the row stays claimed and is picked up
                # again, instead of being marked failed.
                raise LLMSubscriptionCooldown(900) from None
            _add_usage(state, clock, requests=1)
            streak = state.settings().get('error_streak', 0) + 1
            state.update_settings(error_streak=streak)
            if streak >= FAILURE_PAUSE:
                log.warning('Worker paused after %d failed runs in a row', streak)
                state.update_settings(enabled=False, pause_reason='claude_errors')
            raise
        try:
            _add_usage(state, clock, 1, result['tokens_in'], result['tokens_out'])
            state.update_settings(error_streak=0)
        except Exception as error:
            log.warning('Usage record unavailable (%s)', type(error).__name__)  # keep the note
        return result
    return run_claude


def drain(state, process, *, smoke=False, sleep=time.sleep, clock=time.time, beat=None):
    """Handle waiting rows one at a time until the queue, the cap or a switch stops it."""
    outcomes = Counter()
    while True:
        settings = state.settings()
        if not smoke and not settings.get('enabled'):
            outcomes['stopped'] += 1
            break
        cap = settings.get('daily_cap')
        if cap is not None and used_today(state, clock) >= cap:
            outcomes['daily_budget'] += 1
            break
        try:
            handled = process()
        except LLMSubscriptionCooldown:
            outcomes['claude_cooldown'] += 1
            break
        if not handled:
            outcomes['idle'] += 1
            break
        outcomes['handled'] += 1
        if beat:
            beat(dict(outcomes))  # a run is minutes long; the page must not look stale
        if smoke:
            break
        sleep(RUN_SPACING_S)
    return dict(outcomes)


def configure_logging(directory):
    """Task Scheduler does not redirect output, so the worker writes its own log file."""
    handlers = [RotatingFileHandler(directory / 'worker.log', maxBytes=1_000_000, backupCount=3,
                                    encoding='utf-8', delay=True)]
    if sys.stderr is not None:  # None under pythonw.
        handlers.append(logging.StreamHandler())
    root = logging.getLogger()
    root.handlers.clear()  # research_poller's basicConfig, whose stream is None under pythonw
    for handler in handlers:
        handler.setFormatter(logging.Formatter('%(asctime)s %(levelname)s %(message)s'))
        root.addHandler(handler)
    root.setLevel(logging.INFO)


def run_once(state, smoke=False):
    try:
        with state.lock('worker.lock', blocking=False):
            settings = state.settings()
            if not smoke and not settings.get('enabled'):
                return 0
            workdir = state.directory / 'claude-cwd'  # empty: no project context for the CLI
            workdir.mkdir(mode=0o700, exist_ok=True)
            binary = Path(settings.get('binary') or DEFAULT_BINARY)
            if not binary.is_file():
                log.error('Claude CLI not found')
                state.update_settings(enabled=False, pause_reason='claude_cli_missing')
                return 1
            # research_poller calls its module-level run_claude for every row.
            def stopped():
                return not smoke and not state.settings().get('enabled')

            research_poller.run_claude = controlled(
                state, lambda prompt: call_claude(prompt, binary, workdir, held=stopped))

            def beat(outcomes):
                last = automation_heartbeat.counts_summary(outcomes)
                pause = state.settings().get('pause_reason')
                automation_heartbeat.record(research_poller.database_url, research_poller.HEARTBEAT_KEY,
                                            f'paused: {pause}' if pause else last)

            base_prompt = research_poller.load_base_prompt()
            outcomes = drain(state, lambda: research_poller.process_one(base_prompt), smoke=smoke,
                             beat=beat)
            state.write('status.json', {'outcomes': outcomes})
            log.info('Research queue run: %s', outcomes)
            beat(outcomes)
    except BlockingIOError:
        return 0  # another start holds worker.lock
    except Exception as error:
        # Credential/DB library exception text can include secrets; log only the type.
        log.error('Research queue run stopped (%s)', type(error).__name__)
        return 1
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--state-dir', type=Path, default=DEFAULT_DIR)
    parser.add_argument('--smoke', action='store_true',
                        help='One owner-authorized row while the worker stays disabled')
    args = parser.parse_args(argv)
    state = LocalState(args.state_dir)
    configure_logging(state.directory)
    return run_once(state, args.smoke)


if __name__ == '__main__':
    raise SystemExit(main())
