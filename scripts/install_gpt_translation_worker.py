#!/usr/bin/env python3
"""Freeze a dedicated local runtime on the Windows PC. No inference, no scheduling.

The worker runs from this copy, so a change on main does nothing until this is rerun. It
writes a Task Scheduler definition that is DISABLED and registers nothing: registering and
enabling the task are separate owner-approved steps.

    py -3.12 scripts\\install_gpt_translation_worker.py --backend <checkout> --shared <checkout>
"""
from __future__ import annotations

import argparse
import hashlib
import json
import logging
import os
import shutil
import subprocess
import sys
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.local_state import DEFAULT_DIR, LocalState, is_link

log = logging.getLogger(__name__)
TASK_NAME = 'MyBlog\\gpt-translate-poller'
FILES = ('local_state.py', 'claude_client.py', 'gpt_translation_store.py', 'gpt_queue_worker.py',
         'worker_control.py', 'automation_heartbeat.py')
# Pins from the backend's Linux-built requirements.lock that have no Windows wheel.
WINDOWS_PINS = {'greenlet': 'greenlet==3.2.4'}
TASK_XML = """<?xml version="1.0" encoding="UTF-16"?>
<Task version="1.2" xmlns="http://schemas.microsoft.com/windows/2004/02/mit/task">
  <RegistrationInfo>
    <Description>MyBlog lyrics and annotation translation worker</Description>
  </RegistrationInfo>
  <Triggers>
    <TimeTrigger>
      <Repetition>
        <Interval>PT5M</Interval>
      </Repetition>
      <StartBoundary>2026-01-01T00:00:00</StartBoundary>
      <Enabled>true</Enabled>
    </TimeTrigger>
  </Triggers>
  <Principals>
    <Principal id="Author">
      <LogonType>InteractiveToken</LogonType>
      <RunLevel>LeastPrivilege</RunLevel>
    </Principal>
  </Principals>
  <Settings>
    <MultipleInstancesPolicy>IgnoreNew</MultipleInstancesPolicy>
    <DisallowStartIfOnBatteries>false</DisallowStartIfOnBatteries>
    <StopIfGoingOnBatteries>false</StopIfGoingOnBatteries>
    <StartWhenAvailable>true</StartWhenAvailable>
    <Enabled>false</Enabled>
    <ExecutionTimeLimit>PT0S</ExecutionTimeLimit>
  </Settings>
  <Actions Context="Author">
    <Exec>
      <Command>{command}</Command>
      <Arguments>{arguments}</Arguments>
      <WorkingDirectory>{runtime}</WorkingDirectory>
    </Exec>
  </Actions>
</Task>
"""


def venv_python(runtime, *, windowless=False):
    if sys.platform == 'win32':
        return runtime / '.venv' / 'Scripts' / ('pythonw.exe' if windowless else 'python.exe')
    return runtime / '.venv' / 'bin' / 'python'


def task_xml(runtime, state_directory):
    """pythonw: no console window. Paths are quoted for the command line, then for XML."""
    arguments = f'"{runtime / "scripts" / "gpt_queue_worker.py"}" --state-dir "{state_directory}"'
    return TASK_XML.format(command=escape(str(venv_python(runtime, windowless=True))),
                           arguments=escape(arguments), runtime=escape(str(runtime)))


def requirements_text(lock):
    """The backend lock without its private-Git package, plus boto3 for the SSM read."""
    lines = []
    for line in lock.splitlines():
        if line.startswith('myblog-shared-db @ '):
            continue
        name = line.split('==')[0]
        if sys.platform == 'win32' and name in WINDOWS_PINS:
            line = WINDOWS_PINS[name]
        lines.append(line)
    return '\n'.join(lines) + '\nboto3==1.43.108\n'


def revision(path):
    return subprocess.check_output(['git', '-C', str(path), 'rev-parse', 'HEAD'],
                                   text=True, encoding='utf-8').strip()


def install(state, backend, shared, run=subprocess.run):
    guard = shared / 'src' / 'myblog_shared_db' / 'llm' / 'subscription_guard.py'
    if 'msvcrt' not in guard.read_text(encoding='utf-8'):
        raise RuntimeError('myblog_shared_db checkout is too old: its subscription guard does not run on Windows')
    runtime = state.directory / 'runtime'
    if is_link(runtime):
        raise RuntimeError('Unsafe runtime path')
    # Prevent mutation of a currently executing or enabled runtime.
    with state.lock('worker.lock', blocking=False), state.lock('control.lock'):
        if state.settings().get('enabled'):
            raise RuntimeError('Stop the worker before reinstalling')
        runtime.mkdir(mode=0o700, exist_ok=True)
        for stale in ('scripts', 'myblog_backend', 'myblog_shared_db'):
            if (runtime / stale).exists():
                shutil.rmtree(runtime / stale)  # drop modules deleted upstream
        (runtime / 'scripts').mkdir()
        for name in FILES:
            shutil.copy2(ROOT / 'scripts' / name, runtime / 'scripts' / name)
        for source, target in ((backend / 'app', runtime / 'myblog_backend' / 'app'),
                               (shared / 'src', runtime / 'myblog_shared_db' / 'src')):
            shutil.copytree(source, target, ignore=shutil.ignore_patterns('__pycache__', '*.pyc'))
        requirements = runtime / 'requirements.lock'
        requirements.write_text(requirements_text((backend / 'requirements.lock').read_text(encoding='utf-8')),
                                encoding='utf-8')
        python = venv_python(runtime)
        if not python.exists():
            run([sys.executable, '-m', 'venv', str(runtime / '.venv')], check=True)
        # The shared package is installed from the same checkout, so no private-Git sign-in.
        run([str(python), '-m', 'pip', 'install', '-r', str(requirements), str(shared)], check=True,
            env={**os.environ, 'PYTHONUTF8': '1'})
        manifest = {'workspace': revision(ROOT), 'backend': revision(backend), 'shared': revision(shared),
                    'script_sha256': {name: hashlib.sha256((runtime / 'scripts' / name).read_bytes()).hexdigest()
                                      for name in FILES}}
        (runtime / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n', encoding='utf-8')
        # schtasks reads UTF-16.
        (runtime / 'task.xml').write_text(task_xml(runtime, state.directory), encoding='utf-16')
        state.write('settings.json', {**state.settings(), 'enabled': False})
    return runtime


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--state-dir', type=Path, default=DEFAULT_DIR)
    parser.add_argument('--backend', type=Path, default=ROOT / 'myblog_backend')
    parser.add_argument('--shared', type=Path, default=ROOT / 'myblog_shared_db')
    args = parser.parse_args(argv)
    runtime = install(LocalState(args.state_dir), args.backend.resolve(), args.shared.resolve())
    log.warning('Translation runtime installed, worker disabled: %s', runtime)
    log.warning('No task was registered. To register it (disabled): schtasks /Create /TN "%s" /XML "%s"',
                TASK_NAME, runtime / 'task.xml')
    return 0


if __name__ == '__main__':
    logging.basicConfig(level=logging.INFO, format='%(message)s')
    raise SystemExit(main())
