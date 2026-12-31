"""One lyrics or annotation translation through `claude -p` and the owner's subscription.

The model runs with no tools, no settings, no MCP and an empty working directory. None of
those stop the CLI itself from expanding `@path` in the piped text and sending that file to the
model, so `source_input` escapes every `@`. Calls go through the shared subscription guard,
which serializes every local Claude job and cools down on a throttle. Provider text (the
model's result, stderr) is never logged or kept in an error. See the refusal and failure
table in docs/rfcs/FEAT-lyrics-sonnet-local.md.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import time
from collections.abc import Callable
from pathlib import Path

from myblog_shared_db.llm.exceptions import LLMTransientError
from myblog_shared_db.llm.subscription_guard import LLMSubscriptionCooldown, coordinated_call, is_throttle_error

# The native installer's location. An npm `claude.cmd` would pass the multi-line prompt
# through cmd.exe, so only an executable is accepted on Windows.
DEFAULT_BINARY = Path.home() / '.local' / 'bin' / ('claude.exe' if sys.platform == 'win32' else 'claude')
TIMEOUT_SECONDS = 300
# The DB lease is 20 minutes. Waiting on the guard behind another job must not let a claim
# start a call it cannot finish inside the lease (submit would then be rejected after the spend).
LEASE_MARGIN_SECONDS = TIMEOUT_SECONDS + 120
FEATURE = 'translation-worker'
MAX_SEGMENTS = 300
# An API key or token wins over the subscription in `-p`; the others point the CLI at
# another endpoint or billing account.
DROPPED_ENV_PREFIXES = ('ANTHROPIC_', 'CLAUDE_CODE_USE_')
# Wording measured in Step 0. Without the last genius sentence 6 of 10 annotations came
# back with the Korean under "text".
OUTPUT_FORMAT = {
    'lyrics': ' Return only a JSON array of {i,text_ko} objects, adding cont only where it is true;'
              ' no Markdown fences or explanation.',
    'genius': ' Return only a JSON array of {i,text_ko} objects; no Markdown fences or explanation.'
              ' Put the Korean translation in the key "text_ko" (not "text").',
}
ACCOUNT_ERROR_STATUSES = frozenset({401, 402, 403})
SIGNED_OUT_MARKERS = ('not logged in', 'please run /login')


class ClaudeError(RuntimeError):
    """``kind`` decides what the worker does with the claim:

    ``fatal``     nothing can run until the owner acts: release, refund, pause.
    ``released``  throttle, cooldown or lease: release, refund, end the run.
    ``refused``   terminal for this source.
    ``invalid``   unusable output: the two-attempt cap.
    ``temporary`` timeout or server error: backoff.
    ``unknown``   unrecognised CLI error: backoff, and a pause when repeated.

    ``detail`` says which check an ``invalid`` output failed, for the log. It is built from
    fixed words and numbers only, never from the model's or the source's text.
    """

    def __init__(self, kind: str, reason: str, detail: str = ''):
        self.kind, self.reason, self.detail = kind, reason, detail
        super().__init__(reason)


def child_env(environ=None) -> dict[str, str]:
    environ = os.environ if environ is None else environ
    return {k: v for k, v in environ.items() if not k.upper().startswith(DROPPED_ENV_PREFIXES)}


def source_input(source) -> str:
    """The stdin JSON. Lyrics and annotations are written by strangers, and claude 2.1.357
    attaches any file an `@path` in them names, `--tools ""` notwithstanding. A JSON escape
    keeps the text identical for the model and hides it from that expansion."""
    return json.dumps(source, ensure_ascii=False).replace('@', '\\u0040')


def _envelope(stdout):
    try:
        data = json.loads(stdout)
    except (ValueError, TypeError):
        return None
    return data if isinstance(data, dict) else None


def _status(envelope):
    status = (envelope or {}).get('api_error_status')
    return status if type(status) is int else None


def _fatal_reason(envelope):
    """Why nothing can run at all, or None."""
    if envelope is None:
        return None
    status, kind = _status(envelope), envelope.get('api_error_type')
    result = str(envelope.get('result') or '').lower()
    if envelope.get('api_error') == 'no_credential' or any(m in result for m in SIGNED_OUT_MARKERS):
        return 'claude_signed_out'
    if status in ACCOUNT_ERROR_STATUSES or kind in ('authentication_error', 'permission_error', 'billing_error'):
        return 'claude_account_rejected'
    if status == 404 or kind == 'not_found_error' or 'issue with the selected model' in result:
        return 'claude_unknown_model'
    return None


def _throttle_detail(envelope) -> str:
    """Throttle evidence for the guard's markers, without carrying any provider text: the
    status code, and a fixed phrase when the envelope's own result reads as a usage limit."""
    if envelope is None:
        return ''
    detail = ''
    status = _status(envelope)
    if status is not None:
        detail += f' api_error_status={status}'
    if envelope.get('api_error_type') == 'rate_limit_error' or is_throttle_error(
            LLMTransientError(str(envelope.get('result') or ''))):
        detail += ' usage limit'
    return detail


def _array_text(result: str) -> str:
    text = result.strip()
    if text.startswith('```'):
        text = re.sub(r'^```[a-zA-Z]*\s*', '', text)
        text = re.sub(r'\s*```$', '', text)
    return text


def unusable(detail: str) -> ClaudeError:
    return ClaudeError('invalid', 'invalid_output', detail)


def _code(value) -> str:
    """A CLI enum such as ``stop_reason``, or ``other``: never free text in the log."""
    return value if isinstance(value, str) and re.fullmatch(r'[a-z_]{1,30}', value) else 'other'


def _segment_fault(segment) -> str:
    if not isinstance(segment, dict):
        return 'segment_not_object'
    keys = set(segment) - {'cont'}
    if keys != {'i', 'text_ko'}:
        if not {'i', 'text_ko'} - keys:
            return 'segment_key_extra'
        return 'segment_key_missing' + (' has_text_key' if 'text' in keys else '')
    if type(segment['i']) is not int or segment['i'] < 0 or not isinstance(segment['text_ko'], str):
        return 'segment_type'
    return ''


def _korean_under_source_key(segment) -> bool:
    """An annotation is one segment sent as ``{i, text}``, and the model sometimes answers
    under ``text`` despite the prompt. Korean there is the translation; an echoed English
    source has no Hangul and stays unusable."""
    return (isinstance(segment, dict) and set(segment) - {'cont'} == {'i', 'text'}
            and isinstance(segment['text'], str) and re.search('[가-힣]', segment['text']) is not None)


def shape(value, kind):
    """``[{i, text_ko}]``, plus ``cont: true`` on lyrics lines. A bad mark never fails a
    translation: any ``cont`` that is not exactly true, or sits on an annotation, is dropped."""
    if not isinstance(value, list):
        raise unusable('not_array')
    if not value or len(value) > MAX_SEGMENTS:
        raise unusable(f'array_length={len(value)}')
    out = []
    for segment in value:
        if kind == 'genius' and _korean_under_source_key(segment):
            segment = {'i': segment['i'], 'text_ko': segment['text']}
        fault = _segment_fault(segment)
        if fault:
            raise unusable(fault)
        clean = {'i': segment['i'], 'text_ko': segment['text_ko']}
        if kind == 'lyrics' and segment.get('cont') is True:
            clean['cont'] = True
        out.append(clean)
    return out


class ClaudeClient:
    def __init__(self, binary: Path = DEFAULT_BINARY, workdir: Path | None = None, *,
                 run=subprocess.run, call=coordinated_call, clock: Callable[[], float] = time.monotonic,
                 timeout_seconds: int = TIMEOUT_SECONDS):
        self.binary, self.workdir = Path(binary), workdir
        self.run, self.call, self.clock, self.timeout_seconds = run, call, clock, timeout_seconds

    def argv(self, model, instructions, kind):
        return [str(self.binary), '-p', '--safe-mode', '--tools', '', '--strict-mcp-config',
                '--setting-sources', '', '--no-session-persistence', '--output-format', 'json',
                '--model', model, '--system-prompt', instructions + OUTPUT_FORMAT[kind]]

    def _usable_binary(self):
        if sys.platform == 'win32' and self.binary.suffix.lower() != '.exe':
            return False
        return self.binary.is_file() and os.access(self.binary, os.X_OK)

    def translate(self, claim, model, claimed_at=None, held=None):
        """(segments, actual_model, usage), or ClaudeError. ``held`` returns why no call may
        start now; it is asked after the wait for the guard."""
        source, instructions, kind = claim.get('segments'), claim.get('instructions'), claim.get('kind')
        if (not isinstance(source, list) or not source or not isinstance(instructions, str)
                or not instructions or kind not in OUTPUT_FORMAT):
            raise ClaudeError('invalid', 'invalid_source')
        if not self._usable_binary():
            raise ClaudeError('fatal', 'claude_cli_missing')
        started = self.clock() if claimed_at is None else claimed_at
        lease = claim.get('lease_seconds', 1200)

        def dispatch():
            if self.clock() - started > lease - LEASE_MARGIN_SECONDS:
                raise ClaudeError('released', 'lease_too_short')
            why = held() if held else None
            if why:
                raise ClaudeError('released', why)
            try:
                proc = self.run(
                    self.argv(model, instructions, kind), input=source_input(source),
                    capture_output=True, text=True, encoding='utf-8', errors='replace',
                    timeout=self.timeout_seconds, env=child_env(),
                    cwd=str(self.workdir) if self.workdir else None,
                    # No console window when the scheduled task runs under pythonw.
                    creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
            except subprocess.TimeoutExpired:
                raise ClaudeError('temporary', 'temporary_error') from None
            except OSError:
                raise ClaudeError('fatal', 'claude_cli_missing') from None
            envelope = _envelope(proc.stdout)
            failed = proc.returncode != 0 or envelope is None or bool(envelope.get('is_error'))
            if failed:
                detail = _throttle_detail(envelope)
                reason = _fatal_reason(envelope)
                # LLMTransientError so the guard can recognise a throttle and cool every job down.
                if reason is None and is_throttle_error(LLMTransientError(detail)):
                    raise LLMTransientError(f'claude exit {proc.returncode}:{detail}')
                if reason is not None:
                    raise ClaudeError('fatal', reason)
                if envelope is not None and envelope.get('stop_reason') == 'refusal':
                    return envelope
                if (_status(envelope) or 0) >= 500:
                    raise ClaudeError('temporary', 'temporary_error')
                raise ClaudeError('unknown', 'temporary_error')
            return envelope

        try:
            envelope = self.call(dispatch, feature=FEATURE)
        except LLMSubscriptionCooldown:
            raise ClaudeError('released', 'claude_cooldown') from None
        except LLMTransientError:
            raise ClaudeError('released', 'claude_throttled') from None
        return self._read(envelope, model, kind)

    def _read(self, envelope, model, kind):
        if envelope.get('stop_reason') == 'refusal':
            raise ClaudeError('refused', 'refused')
        result = envelope.get('result')
        usage = envelope.get('usage') if isinstance(envelope.get('usage'), dict) else {}
        # An unusable answer is not in usage.json, so its size and ending go with the detail.
        ending = f"stop_reason={_code(envelope.get('stop_reason'))} output_tokens={int(usage.get('output_tokens') or 0)}"
        if not isinstance(result, str) or not result.strip():
            raise unusable(f'empty_result {ending}')
        if '[' not in result:
            # Prose instead of a JSON array is how Claude refuses lyrics (FEAT-lyrics-chat).
            raise ClaudeError('refused', 'refused')
        text = _array_text(result)
        try:
            segments = shape(json.loads(text), kind)
        except json.JSONDecodeError as error:
            # ``msg`` is the parser's own fixed phrase; the document is never included.
            raise unusable(f'bad_json ({error.msg}) at={error.pos}/{len(text)} opens_with_bracket='
                           f"{text.startswith('[')} closes_with_bracket={text.endswith(']')} {ending}") from None
        except ValueError:
            raise unusable(f'bad_json {ending}') from None
        except ClaudeError as error:
            raise unusable(f'{error.detail} {ending}') from None
        models = envelope.get('modelUsage') if isinstance(envelope.get('modelUsage'), dict) else {}
        matching = [name for name in models if model.lower() in name.lower()] or list(models)
        actual = max(matching, key=lambda name: (models[name] or {}).get('outputTokens', 0) or 0, default=None)
        actual = actual if isinstance(actual, str) and actual.strip() and len(actual) <= 200 else 'claude/' + model
        tokens = {'input_tokens': int(usage.get('input_tokens') or 0) + int(usage.get('cache_creation_input_tokens') or 0),
                  'cached_input_tokens': int(usage.get('cache_read_input_tokens') or 0),
                  'output_tokens': int(usage.get('output_tokens') or 0), 'reasoning_tokens': 0}
        return segments, actual, tokens
