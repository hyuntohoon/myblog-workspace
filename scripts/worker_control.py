#!/usr/bin/env python3
"""Owner control of the local translation worker: status, enable, stop, cap, invalid-pause.

    python worker_control.py status
    python worker_control.py enable
    python worker_control.py stop
    python worker_control.py cap 200      (or: cap none)
    python worker_control.py invalid-pause 5

`stop` takes effect before the next model call; a call already running finishes.

The worker pauses itself after refusals, unrecognised CLI errors or unusable outputs in a
row; `status` shows why in `pause_reason` (`invalid_streak` for unusable outputs, after
`invalid-pause` of them with no usable one between). `enable` clears the pause and the
counts, so it is also how a paused worker resumes; fix the cause first.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.local_state import DEFAULT_DIR, LocalState


def cap_value(raw):
    if raw == 'none':
        return None
    if not raw.isdecimal():
        raise argparse.ArgumentTypeError('cap is a number of calls per UTC day, or "none"')
    return int(raw)


def limit_value(raw):
    if not raw.isdecimal() or int(raw) < 1:
        raise argparse.ArgumentTypeError('invalid-pause is a number of outputs, 1 or more')
    return int(raw)


def status(state):
    day = datetime.now(timezone.utc).date().isoformat()
    settings = state.settings()
    return {**{k: settings.get(k) for k in ('enabled', 'model', 'daily_cap', 'pause_reason', 'invalid_pause')},
            'usage_today': state.read('usage.json', {}).get(day, {}),
            'last_run': state.read('status.json', {}).get('outcomes'),
            'state_dir': str(state.directory)}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--state-dir', type=Path, default=DEFAULT_DIR)
    actions = parser.add_subparsers(dest='action', required=True)
    for name in ('status', 'enable', 'stop'):
        actions.add_parser(name)
    actions.add_parser('cap').add_argument('value', type=cap_value)
    actions.add_parser('invalid-pause').add_argument('value', type=limit_value)
    args = parser.parse_args(argv)
    state = LocalState(args.state_dir)
    if args.action == 'enable':
        state.update_settings(enabled=True, pause_reason=None, refusal_streak=0, error_streak=0,
                              invalid_streak=0)
    elif args.action == 'stop':
        state.update_settings(enabled=False, pause_reason='owner_paused')
    elif args.action == 'cap':
        state.update_settings(daily_cap=args.value)
    elif args.action == 'invalid-pause':
        state.update_settings(invalid_pause=args.value)
    print(json.dumps(status(state), indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
