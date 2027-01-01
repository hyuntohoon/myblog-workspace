#!/usr/bin/env python3
"""Freeze the album research runtime on the Windows PC. No inference, no scheduling.

The same pattern as install_gpt_translation_worker.py: the worker runs from this copy, and
the Task Scheduler definition it writes is DISABLED and not registered.

    py -3.12 scripts\\install_research_worker.py --backend <checkout> --shared <checkout>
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
from scripts.install_gpt_translation_worker import TASK_XML, requirements_text, revision, venv_python
from scripts.local_state import LocalState, is_link

log = logging.getLogger(__name__)
TASK_NAME = 'MyBlog\\research-poller'
DEFAULT_DIR = Path.home() / '.local' / 'share' / 'myblog-research'
DEFAULT_DAILY_CAP = 5
FILES = ('local_state.py', 'claude_client.py', 'worker_control.py', 'automation_heartbeat.py',
         'research_poller.py', 'research_worker.py', 'album_research_v2.md')


def task_xml(runtime, state_directory):
    """`-X utf8`: the poller reads and writes Korean text. pythonw: no console window."""
    arguments = (f'-X utf8 "{runtime / "scripts" / "research_worker.py"}" '
                 f'--state-dir "{state_directory}"')
    definition = TASK_XML.replace('MyBlog lyrics and annotation translation worker',
                                  'MyBlog album research worker')
    return definition.format(command=escape(str(venv_python(runtime, windowless=True))),
                             arguments=escape(arguments), runtime=escape(str(runtime)))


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
        first_install = not (runtime / 'manifest.json').exists()
        for stale in ('scripts', 'myblog_shared_db'):
            if (runtime / stale).exists():
                shutil.rmtree(runtime / stale)  # drop modules deleted upstream
        (runtime / 'scripts').mkdir()
        for name in FILES:
            shutil.copy2(ROOT / 'scripts' / name, runtime / 'scripts' / name)
        shutil.copytree(shared / 'src', runtime / 'myblog_shared_db' / 'src',
                        ignore=shutil.ignore_patterns('__pycache__', '*.pyc'))
        requirements = runtime / 'requirements.lock'
        requirements.write_text(requirements_text((backend / 'requirements.lock').read_text(encoding='utf-8')),
                                encoding='utf-8')
        python = venv_python(runtime)
        if not python.exists():
            run([sys.executable, '-m', 'venv', str(runtime / '.venv')], check=True)
        run([str(python), '-m', 'pip', 'install', '-r', str(requirements), str(shared)], check=True,
            env={**os.environ, 'PYTHONUTF8': '1'})
        manifest = {'workspace': revision(ROOT), 'backend': revision(backend), 'shared': revision(shared),
                    'script_sha256': {name: hashlib.sha256((runtime / 'scripts' / name).read_bytes()).hexdigest()
                                      for name in FILES}}
        (runtime / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n', encoding='utf-8')
        # schtasks reads UTF-16.
        (runtime / 'task.xml').write_text(task_xml(runtime, state.directory), encoding='utf-16')
        previous = state.read('settings.json', {})
        # A first install always caps: an earlier `worker_control` write stores "no cap".
        cap = {'daily_cap': DEFAULT_DAILY_CAP} if first_install or 'daily_cap' not in previous else {}
        state.write('settings.json', {**previous, **cap, 'model': 'opus', 'enabled': False})
    return runtime


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--state-dir', type=Path, default=DEFAULT_DIR)
    parser.add_argument('--backend', type=Path, default=ROOT / 'myblog_backend')
    parser.add_argument('--shared', type=Path, default=ROOT / 'myblog_shared_db')
    args = parser.parse_args(argv)
    runtime = install(LocalState(args.state_dir), args.backend.resolve(), args.shared.resolve())
    log.warning('Research runtime installed, worker disabled: %s', runtime)
    log.warning('No task was registered. To register it (disabled): schtasks /Create /TN "%s" /XML "%s"',
                TASK_NAME, runtime / 'task.xml')
    return 0


if __name__ == '__main__':
    logging.basicConfig(level=logging.INFO, format='%(message)s')
    raise SystemExit(main())
