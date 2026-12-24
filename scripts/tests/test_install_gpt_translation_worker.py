"""The frozen-runtime installer on fake source trees; venv and pip are stubbed."""
import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

import pytest
from scripts import install_gpt_translation_worker as installer
from scripts.local_state import LocalState

NS = {'t': 'http://schemas.microsoft.com/windows/2004/02/mit/task'}
LOCK = 'fastapi==1\ngreenlet==3.2.5\nmyblog-shared-db @ git+https://example.invalid/x.git@abc\n'


@pytest.fixture
def sources(tmp_path, monkeypatch):
    backend, shared = tmp_path / 'backend', tmp_path / 'shared'
    (backend / 'app' / '__pycache__').mkdir(parents=True)
    (backend / 'app' / 'main.py').write_text('x = 1\n')
    (backend / 'app' / '__pycache__' / 'main.pyc').write_bytes(b'0')
    (backend / 'requirements.lock').write_text(LOCK)
    guard = shared / 'src' / 'myblog_shared_db' / 'llm'
    guard.mkdir(parents=True)
    (guard / 'subscription_guard.py').write_text('import msvcrt\n')
    monkeypatch.setattr(installer, 'revision', lambda path: 'rev-' + Path(path).name)
    return backend, shared


def install(tmp_path, sources, state=None):
    state = state or LocalState(tmp_path / 'state dir & co')
    commands = []
    runtime = installer.install(state, *sources, run=lambda command, **kwargs: commands.append(command))
    return state, runtime, commands


def test_runtime_is_complete_and_nothing_is_scheduled_or_enabled(tmp_path, sources):
    state, runtime, commands = install(tmp_path, sources)
    assert sorted(p.name for p in (runtime / 'scripts').iterdir()) == sorted(installer.FILES)
    assert (runtime / 'myblog_backend' / 'app' / 'main.py').is_file()
    assert not list(runtime.rglob('*.pyc'))
    assert state.settings()['enabled'] is False
    manifest = json.loads((runtime / 'manifest.json').read_text(encoding='utf-8'))
    assert manifest['shared'] == 'rev-shared' and set(manifest['script_sha256']) == set(installer.FILES)
    # venv, then pip with the shared package from the same checkout. No scheduler command.
    assert [c[1:3] for c in commands] == [['-m', 'venv'], ['-m', 'pip']]
    assert commands[1][-1] == str(sources[1])
    requirements = (runtime / 'requirements.lock').read_text(encoding='utf-8')
    assert 'myblog-shared-db' not in requirements and requirements.endswith('boto3==1.43.108\n')
    assert ('greenlet==3.2.4' if sys.platform == 'win32' else 'greenlet==3.2.5') in requirements


def test_task_definition_is_disabled_windowless_and_every_five_minutes(tmp_path, sources):
    state, runtime, _ = install(tmp_path, sources)
    root = ET.fromstring((runtime / 'task.xml').read_bytes())
    find = lambda path: root.find(path, NS).text
    assert find('t:Settings/t:Enabled') == 'false'
    assert find('t:Settings/t:MultipleInstancesPolicy') == 'IgnoreNew'
    assert find('t:Triggers/t:TimeTrigger/t:Repetition/t:Interval') == 'PT5M'
    assert find('t:Principals/t:Principal/t:LogonType') == 'InteractiveToken'
    command = find('t:Actions/t:Exec/t:Command')
    assert command == str(installer.venv_python(runtime, windowless=True))
    assert command.endswith('pythonw.exe') == (sys.platform == 'win32')
    assert find('t:Actions/t:Exec/t:Arguments') == \
        f'"{runtime / "scripts" / "gpt_queue_worker.py"}" --state-dir "{state.directory}"'


def test_every_local_import_of_a_copied_script_is_copied():
    import ast
    for name in installer.FILES:
        tree = ast.parse((ROOT / 'scripts' / name).read_text(encoding='utf-8'))
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and node.module and node.module.split('.')[0] == 'scripts':
                wanted = [node.module.split('.')[1]] if '.' in node.module else [a.name for a in node.names]
                for module in wanted:
                    assert module + '.py' in installer.FILES, f'{name} imports {module}'


def test_reinstall_drops_stale_files_and_refuses_an_enabled_worker(tmp_path, sources):
    state, runtime, _ = install(tmp_path, sources)
    (runtime / 'scripts' / 'gpt_plan_auth.py').write_text('old\n')
    install(tmp_path, sources, state)
    assert not (runtime / 'scripts' / 'gpt_plan_auth.py').exists()
    state.update_settings(enabled=True)
    with pytest.raises(RuntimeError, match='Stop the worker'):
        install(tmp_path, sources, state)


def test_a_running_worker_blocks_the_install(tmp_path, sources):
    state = LocalState(tmp_path / 'state')
    with state.lock('worker.lock'), pytest.raises(BlockingIOError):
        install(tmp_path, sources, state)


def test_a_shared_checkout_without_the_windows_guard_is_refused(tmp_path, sources):
    (sources[1] / 'src' / 'myblog_shared_db' / 'llm' / 'subscription_guard.py').write_text('import fcntl\n')
    with pytest.raises(RuntimeError, match='too old'):
        install(tmp_path, sources)
