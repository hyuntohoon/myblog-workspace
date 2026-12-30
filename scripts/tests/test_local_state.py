"""Private state files, locks across processes, and the owner's control command."""
import json
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

import pytest
from scripts import worker_control
from scripts.local_state import DEFAULT_MODEL, LocalState, StateError

HOLD = '''
import sys, time
sys.path.insert(0, sys.argv[1])
from scripts.local_state import LocalState
with LocalState(sys.argv[2]).lock('worker.lock'):
    print('held', flush=True)
    time.sleep(float(sys.argv[3]))
'''


def holder(directory, seconds):
    process = subprocess.Popen([sys.executable, '-c', HOLD, str(ROOT), str(directory), str(seconds)],
                               stdout=subprocess.PIPE, text=True)
    assert process.stdout.readline().strip() == 'held'
    return process


def test_korean_text_round_trips_as_utf8(tmp_path):
    state = LocalState(tmp_path / 'state')
    state.write('scan.json', {'cursor': '한국어 — ✓'})
    assert state.read('scan.json') == {'cursor': '한국어 — ✓'}
    assert '한국어'.encode('utf-8') in (state.directory / 'scan.json').read_bytes()
    assert state.read('absent.json', 7) == 7
    assert not list(state.directory.glob('.write-*'))


def test_defaults_are_disabled_pinned_model_and_no_cap(tmp_path):
    assert LocalState(tmp_path / 's').settings() == {
        'enabled': False, 'model': DEFAULT_MODEL, 'daily_cap': None, 'pause_reason': None,
        'invalid_pause': 5}
    assert DEFAULT_MODEL == 'claude-sonnet-5-6'


def test_a_held_lock_refuses_a_second_start(tmp_path):
    state = LocalState(tmp_path / 'state')
    process = holder(state.directory, 30)
    try:
        with pytest.raises(BlockingIOError), state.lock('worker.lock', blocking=False):
            pass
    finally:
        process.kill()
        process.wait()
    # The OS releases a dead owner's lock.
    deadline = time.monotonic() + 10
    while True:
        try:
            with state.lock('worker.lock', blocking=False):
                return
        except BlockingIOError:
            assert time.monotonic() < deadline
            time.sleep(0.1)


def test_a_blocking_lock_waits_past_ten_seconds(tmp_path):
    state = LocalState(tmp_path / 'state')
    process = holder(state.directory, 12)
    started = time.monotonic()
    try:
        with state.lock('worker.lock'):
            waited = time.monotonic() - started
    finally:
        process.wait(timeout=30)
    assert waited > 11


def test_a_linked_state_directory_is_refused(tmp_path):
    target = tmp_path / 'target'
    target.mkdir(mode=0o700)
    link = tmp_path / 'link'
    if sys.platform == 'win32':
        import _winapi
        _winapi.CreateJunction(str(target), str(link))
    else:
        os.symlink(target, link)
    with pytest.raises(StateError):
        LocalState(link)


def test_state_names_cannot_leave_the_directory(tmp_path):
    state = LocalState(tmp_path / 'state')
    for name in ('../x', 'a/b', 'a\\b'):
        with pytest.raises(ValueError):
            state.read(name)


def control(state, *arguments, capsys):
    assert worker_control.main(['--state-dir', str(state.directory), *arguments]) == 0
    return json.loads(capsys.readouterr().out)


def test_control_enable_stop_cap_and_status(tmp_path, capsys):
    state = LocalState(tmp_path / 'state')
    state.update_settings(pause_reason='refusal_streak', refusal_streak=5, error_streak=2, invalid_streak=4)
    shown = control(state, 'enable', capsys=capsys)
    assert state.settings()['invalid_streak'] == 0 and shown['invalid_pause'] == 5
    assert control(state, 'invalid-pause', '8', capsys=capsys)['invalid_pause'] == 8
    assert shown['enabled'] is True and shown['pause_reason'] is None and shown['daily_cap'] is None
    assert state.settings()['refusal_streak'] == 0 and state.settings()['error_streak'] == 0
    assert control(state, 'cap', '25', capsys=capsys)['daily_cap'] == 25
    assert control(state, 'cap', 'none', capsys=capsys)['daily_cap'] is None
    shown = control(state, 'stop', capsys=capsys)
    assert shown['enabled'] is False and shown['pause_reason'] == 'owner_paused'
    assert control(state, 'status', capsys=capsys)['model'] == DEFAULT_MODEL


@pytest.mark.parametrize('value', ['-1', 'many', '1.5'])
def test_control_refuses_a_bad_cap(tmp_path, value):
    with pytest.raises(SystemExit):
        worker_control.main(['--state-dir', str(tmp_path / 'state'), 'cap', value])


@pytest.mark.parametrize('value', ['0', '-1', 'none', '1.5'])
def test_control_refuses_a_bad_invalid_pause(tmp_path, value):
    with pytest.raises(SystemExit):
        worker_control.main(['--state-dir', str(tmp_path / 'state'), 'invalid-pause', value])
