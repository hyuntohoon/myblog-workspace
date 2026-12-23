"""A stand-in for the `claude` CLI: a real child process, so argv, stdin encoding, the child
environment and timeouts are exercised as they are in production. No model, no network.

The behaviour is read from `stub.json` in the working directory; what the child received is
written to `seen.json`. The envelope shapes for a signed-out CLI and an unknown model were
recorded from claude 2.1.357 on Windows (2026-12-24).
"""
import json
import os
import subprocess
import sys
import time
from pathlib import Path

SIGNED_OUT = {'is_error': True, 'api_error_status': None, 'api_error': 'no_credential', 'stop_reason': 'stop_sequence',
              'result': 'Not logged in \u00b7 Please run /login'}
UNKNOWN_MODEL = {'is_error': True, 'api_error_status': 404, 'api_error_type': 'not_found_error',
                 'stop_reason': 'stop_sequence',
                 'result': "There's an issue with the selected model (x). It may not exist or you may not have access to it."}


def answer(result, **extra):
    return {'is_error': False, 'stop_reason': 'end_turn', 'result': result,
            'usage': {'input_tokens': 100, 'cache_read_input_tokens': 10, 'output_tokens': 200},
            'modelUsage': {'claude-sonnet-5-6': {'outputTokens': 200}}, **extra}


def translated(source, **mark):
    """A well-formed answer for `source`; `mark` maps an index ("i1") to its cont value."""
    out = [{'i': s['i'], 'text_ko': '한국어 자리표시' if s['text'] else ''} for s in source]
    for key, value in mark.items():
        out[int(key[1:])]['cont'] = value
    return out


def stub_run(workdir):
    """`subprocess.run` with the binary replaced by this file."""
    def run(argv, **kwargs):
        return subprocess.run([sys.executable, __file__, *argv[1:]], **{**kwargs, 'cwd': str(workdir)})
    return run


def configure(workdir, **behaviour):
    (Path(workdir) / 'stub.json').write_text(json.dumps(behaviour), encoding='utf-8')


def calls(workdir):
    path = Path(workdir) / 'seen.json'
    return json.loads(path.read_text(encoding='utf-8')) if path.exists() else []


def main():
    behaviour = json.loads(Path('stub.json').read_text(encoding='utf-8'))
    source = json.loads(sys.stdin.buffer.read().decode('utf-8'))
    seen = calls('.')
    seen.append({'argv': sys.argv[1:], 'source': source,
                 'env': sorted(k for k in os.environ if k.upper().startswith(('ANTHROPIC_', 'CLAUDE_CODE_USE_')))})
    Path('seen.json').write_text(json.dumps(seen, ensure_ascii=False), encoding='utf-8')
    time.sleep(behaviour.get('sleep', 0))
    if 'envelope' in behaviour:
        output = json.dumps(behaviour['envelope'], ensure_ascii=False)
    elif 'stdout' in behaviour:
        output = behaviour['stdout']
    else:
        output = json.dumps(answer(json.dumps(translated(source), ensure_ascii=False)), ensure_ascii=False)
    sys.stdout.buffer.write(output.encode('utf-8'))
    sys.exit(behaviour.get('exit', 0))


if __name__ == '__main__':
    main()
