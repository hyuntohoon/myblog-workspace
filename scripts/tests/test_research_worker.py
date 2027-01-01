"""The Windows research worker: narrow model call, cap, failure pause, frozen runtime."""
import ast
import json
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'scripts'))

import pytest
from scripts import install_research_worker as installer
from scripts import research_worker as worker
from scripts.local_state import LocalState

NS = {'t': 'http://schemas.microsoft.com/windows/2004/02/mit/task'}
CLOCK = lambda: 1_800_000_000.0


def call(prompt, envelope=None, returncode=0):
    seen = {}

    def run(argv, **kwargs):
        seen.update(kwargs, argv=argv)
        body = envelope or {'result': 'note', 'usage': {'input_tokens': 3, 'output_tokens': 4},
                            'modelUsage': {'claude-opus-x': {'outputTokens': 4}}}
        return SimpleNamespace(returncode=returncode, stdout=json.dumps(body), stderr='')

    result = worker.call_claude(prompt, 'claude.exe', Path('.'), run=run,
                                call=lambda operation, feature: operation())
    return result, seen


def test_only_the_web_tools_exist_and_no_local_file_can_be_attached(monkeypatch):
    monkeypatch.setenv('ANTHROPIC_API_KEY', 'must-not-reach-the-cli')
    result, seen = call('read @C:/Users/me/.aws/credentials please')
    argv = seen['argv']
    assert argv[argv.index('--tools') + 1] == 'WebSearch,WebFetch'
    assert argv[argv.index('--allowed-tools') + 1] == 'WebSearch,WebFetch'
    assert {'--safe-mode', '--strict-mcp-config', '--no-session-persistence'} <= set(argv)
    assert argv[argv.index('--setting-sources') + 1] == ''
    assert not any('dangerously' in part or part == 'bypassPermissions' for part in argv)
    assert '@' not in seen['input']
    assert 'ANTHROPIC_API_KEY' not in seen['env']
    assert seen['encoding'] == 'utf-8'
    assert result == {'result': 'note', 'tokens_in': 3, 'tokens_out': 4, 'search_count': 0,
                      'model': 'claude-opus-x'}


def test_a_failed_cli_exit_keeps_the_envelope_for_the_throttle_check():
    with pytest.raises(worker.LLMTransientError) as error:
        call('x', envelope={'api_error_status': 429, 'result': 'usage limit'}, returncode=1)
    assert worker.is_throttle_error(error.value)


def enabled(tmp_path, **changes):
    state = LocalState(tmp_path / 'state')
    state.write('settings.json', {'enabled': True, 'daily_cap': 2, **changes})
    return state


def test_drain_stops_at_the_daily_cap(tmp_path):
    state = enabled(tmp_path)
    run = worker.controlled(state, lambda prompt: {'tokens_in': 1, 'tokens_out': 1}, clock=CLOCK)
    outcomes = worker.drain(state, lambda: run('p') and True, sleep=lambda s: None, clock=CLOCK)
    assert outcomes == {'handled': 2, 'daily_budget': 1}
    assert worker.used_today(state, CLOCK) == 2


def test_a_stopped_worker_claims_nothing(tmp_path):
    state = enabled(tmp_path, enabled=False)
    assert worker.drain(state, lambda: pytest.fail('claimed'), clock=CLOCK) == {'stopped': 1}


def test_smoke_handles_one_row_while_disabled(tmp_path):
    state = enabled(tmp_path, enabled=False)
    assert worker.drain(state, lambda: True, smoke=True, clock=CLOCK) == {'handled': 1}


def test_three_failures_in_a_row_pause_the_worker(tmp_path):
    state = enabled(tmp_path, daily_cap=None)

    def broken(prompt):
        raise worker.LLMTransientError('claude exit 1: not logged in')

    run = worker.controlled(state, broken, clock=CLOCK)
    for _ in range(worker.FAILURE_PAUSE):
        with pytest.raises(worker.LLMTransientError):
            run('p')
    settings = state.settings()
    assert settings['enabled'] is False and settings['pause_reason'] == 'claude_errors'


def test_a_throttle_is_neither_counted_nor_a_failed_row(tmp_path):
    state = enabled(tmp_path)

    def throttled(prompt):
        raise worker.LLMTransientError('api_error_status=429')

    with pytest.raises(worker.LLMSubscriptionCooldown):  # process_one keeps the row claimed
        worker.controlled(state, throttled, clock=CLOCK)('p')
    assert state.settings().get('error_streak', 0) == 0
    assert worker.used_today(state, CLOCK) == 0


def test_a_refine_keeps_links_with_an_at_sign():
    result, seen = call('old note: https://youtube.com/@artist',
                        envelope={'result': 'https://youtube.com/\uff20artist'})
    assert '@' not in seen['input']
    assert result['result'] == 'https://youtube.com/@artist'


def test_a_stop_during_the_guard_wait_makes_no_call():
    with pytest.raises(worker.LLMSubscriptionCooldown):
        worker.call_claude('p', 'claude.exe', Path('.'), run=lambda *a, **k: pytest.fail('called'),
                           call=lambda operation, feature: operation(), held=lambda: True)


def test_a_broken_usage_file_does_not_lose_the_note(tmp_path):
    state = enabled(tmp_path)
    (state.directory / 'usage.json').write_text('{broken')
    run = worker.controlled(state, lambda prompt: {'tokens_in': 1, 'tokens_out': 1}, clock=CLOCK)
    assert run('p') == {'tokens_in': 1, 'tokens_out': 1}


def test_installed_runtime_is_complete_disabled_and_not_scheduled(tmp_path, monkeypatch):
    backend, shared = tmp_path / 'backend', tmp_path / 'shared'
    backend.mkdir()
    (backend / 'requirements.lock').write_text('psycopg==3\n')
    guard = shared / 'src' / 'myblog_shared_db' / 'llm'
    guard.mkdir(parents=True)
    (guard / 'subscription_guard.py').write_text('import msvcrt\n')
    monkeypatch.setattr(installer, 'revision', lambda path: 'rev')
    state = LocalState(tmp_path / 'state dir & co')
    state.write('settings.json', {'daily_cap': None})  # what an early `stop` would store
    commands = []
    runtime = installer.install(state, backend, shared, run=lambda c, **k: commands.append(c))
    assert sorted(p.name for p in (runtime / 'scripts').iterdir()) == sorted(installer.FILES)
    assert state.settings()['enabled'] is False and state.settings()['daily_cap'] == 5
    assert [c[1:3] for c in commands] == [['-m', 'venv'], ['-m', 'pip']]
    state.update_settings(daily_cap=None)  # the owner's own "cap none" survives a reinstall
    installer.install(state, backend, shared, run=lambda c, **k: None)
    assert state.settings()['daily_cap'] is None
    root = ET.fromstring((runtime / 'task.xml').read_bytes())
    assert root.find('t:Settings/t:Enabled', NS).text == 'false'
    assert root.find('t:Actions/t:Exec/t:Arguments', NS).text == \
        f'-X utf8 "{runtime / "scripts" / "research_worker.py"}" --state-dir "{state.directory}"'


def test_every_local_import_of_a_copied_script_is_copied():
    local = {p.stem for p in (ROOT / 'scripts').glob('*.py')}
    for name in installer.FILES:
        if not name.endswith('.py'):
            continue
        tree = ast.parse((ROOT / 'scripts' / name).read_text(encoding='utf-8'))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                modules = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module:
                parts = node.module.split('.')
                if parts[0] != 'scripts':
                    modules = [parts[0]]
                else:
                    modules = parts[1:2] or [alias.name for alias in node.names]
            else:
                continue
            for module in modules:
                if module in local:
                    assert module + '.py' in installer.FILES, f'{name} imports {module}'


def test_the_worker_imports_and_parses_help_from_the_copied_files_only(tmp_path):
    """A start from the frozen layout must not need anything the installer leaves behind."""
    import shutil
    (tmp_path / 'scripts').mkdir()
    for name in installer.FILES:
        shutil.copy2(ROOT / 'scripts' / name, tmp_path / 'scripts' / name)
    done = subprocess.run([sys.executable, str(tmp_path / 'scripts' / 'research_worker.py'), '--help'],
                          capture_output=True, text=True)
    assert done.returncode == 0, done.stderr
