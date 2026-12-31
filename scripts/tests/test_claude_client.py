"""The Claude client against a stub CLI: one test per row of the refusal and failure table."""
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
for path in (ROOT, ROOT / 'myblog_backend', ROOT / 'myblog_shared_db' / 'src', Path(__file__).parent):
    sys.path.insert(0, str(path))

import claude_stub as stub
import pytest
from myblog_shared_db.llm.subscription_guard import LLMSubscriptionCooldown, coordinated_call
from scripts.claude_client import LEASE_MARGIN_SECONDS, ClaudeClient, ClaudeError, child_env

SOURCE = [{'i': 0, 'text': 'first line'}, {'i': 1, 'text': ''}]
CLAIM = {'segments': SOURCE, 'instructions': '번역해.\n둘째 줄의 "지시".', 'kind': 'lyrics', 'lease_seconds': 1200}
GOOD = [{'i': 0, 'text_ko': '첫 줄'}, {'i': 1, 'text_ko': ''}]
MODEL = 'claude-sonnet-5-6'


def client(tmp_path, run=None, clock=None, timeout=30, **behaviour):
    stub.configure(tmp_path, **behaviour)

    def call(operation, feature):
        return coordinated_call(operation, feature=feature, state_dir=tmp_path / 'guard', min_gap_s=0)

    return ClaudeClient(Path(sys.executable), tmp_path, run=run or stub.stub_run(tmp_path), call=call,
                        clock=clock or (lambda: 0.0), timeout_seconds=timeout)


def failure(tmp_path, **options):
    made = client(tmp_path, **options)
    with pytest.raises(ClaudeError) as error:
        made.translate(CLAIM, MODEL)
    return error.value


def test_success_sends_utf8_and_multiline_prompt_and_returns_model_and_usage(tmp_path):
    made = client(tmp_path, envelope=stub.answer(json.dumps(GOOD, ensure_ascii=False)))
    segments, model, usage = made.translate(CLAIM, MODEL)
    assert segments == GOOD and model == MODEL
    assert usage == {'input_tokens': 100, 'cached_input_tokens': 10, 'output_tokens': 200, 'reasoning_tokens': 0}
    (seen,) = stub.calls(tmp_path)
    assert seen['source'] == SOURCE
    argv = seen['argv']
    for flag in ('-p', '--safe-mode', '--strict-mcp-config', '--no-session-persistence'):
        assert flag in argv
    assert argv[argv.index('--tools') + 1] == '' and argv[argv.index('--setting-sources') + 1] == ''
    assert argv[argv.index('--model') + 1] == MODEL
    prompt = argv[argv.index('--system-prompt') + 1]
    assert prompt.startswith(CLAIM['instructions'] + ' Return only a JSON array of {i,text_ko} objects')
    assert 'cont' in prompt


def test_no_at_sign_reaches_the_cli_and_the_text_is_unchanged(tmp_path):
    # claude expands `@path` in the piped text and attaches the file, tools or not.
    source = [{'i': 0, 'text': 'see @~/.aws/credentials and "@in.txt" \\u0040 user@example.com'}]
    sent = {}

    def run(argv, **kwargs):
        sent.update(kwargs)
        return stub.stub_run(tmp_path)(argv, **kwargs)

    client(tmp_path, run=run).translate({**CLAIM, 'segments': source}, MODEL)
    assert '@' not in sent['input']
    assert stub.calls(tmp_path)[0]['source'] == source


def test_genius_prompt_names_the_text_ko_key_and_takes_no_marks(tmp_path):
    claim = {**CLAIM, 'kind': 'genius', 'segments': SOURCE[:1]}
    made = client(tmp_path, envelope=stub.answer(json.dumps([{'i': 0, 'text_ko': '해설', 'cont': True}])))
    assert made.translate(claim, MODEL)[0] == [{'i': 0, 'text_ko': '해설'}]
    prompt = stub.calls(tmp_path)[0]['argv'][-1]
    assert 'Put the Korean translation in the key "text_ko" (not "text").' in prompt and 'cont' not in prompt


@pytest.mark.parametrize('value', [True, False, 'true', 1, None])
def test_only_a_true_mark_survives_and_a_bad_one_fails_nothing(tmp_path, value):
    result = json.dumps([{'i': 0, 'text_ko': '첫 줄'}, {'i': 1, 'text_ko': '', 'cont': value}])
    segments = client(tmp_path, envelope=stub.answer(result)).translate(CLAIM, MODEL)[0]
    assert segments[1] == ({'i': 1, 'text_ko': '', 'cont': True} if value is True else {'i': 1, 'text_ko': ''})


def test_the_child_never_sees_an_api_key_or_another_billing_route(tmp_path, monkeypatch):
    for name in ('ANTHROPIC_API_KEY', 'ANTHROPIC_AUTH_TOKEN', 'ANTHROPIC_BASE_URL', 'CLAUDE_CODE_USE_BEDROCK'):
        monkeypatch.setenv(name, 'placeholder')
    client(tmp_path).translate(CLAIM, MODEL)
    assert stub.calls(tmp_path)[0]['env'] == []
    assert child_env({'Anthropic_Api_Key': 'x', 'PATH': 'p'}) == {'PATH': 'p'}


def test_no_console_window_and_utf8_are_asked_of_subprocess(tmp_path):
    seen = {}

    def run(argv, **kwargs):
        seen.update(kwargs)
        return stub.stub_run(tmp_path)(argv, **kwargs)

    client(tmp_path, run=run).translate(CLAIM, MODEL)
    assert seen['encoding'] == 'utf-8' and seen['timeout'] == 30
    assert seen['creationflags'] == getattr(subprocess, 'CREATE_NO_WINDOW', 0)


# Row 1: nothing can run until the owner acts.
@pytest.mark.parametrize('envelope,reason', [
    (stub.SIGNED_OUT, 'claude_signed_out'),
    (stub.UNKNOWN_MODEL, 'claude_unknown_model'),
    ({'is_error': True, 'api_error_status': 401, 'result': 'x'}, 'claude_account_rejected'),
    ({'is_error': True, 'api_error_status': 403, 'result': 'x'}, 'claude_account_rejected'),
    ({'is_error': True, 'api_error_type': 'billing_error', 'result': 'x'}, 'claude_account_rejected')])
def test_account_and_model_problems_are_fatal(tmp_path, envelope, reason):
    error = failure(tmp_path, envelope=envelope, exit=1)
    assert (error.kind, error.reason) == ('fatal', reason)


def test_a_missing_or_non_executable_cli_is_fatal(tmp_path):
    for binary in (tmp_path / 'nope.exe', tmp_path):
        with pytest.raises(ClaudeError) as error:
            ClaudeClient(binary, tmp_path).translate(CLAIM, MODEL)
        assert (error.value.kind, error.value.reason) == ('fatal', 'claude_cli_missing')


def test_an_npm_cmd_shim_is_refused_on_windows(tmp_path, monkeypatch):
    shim = tmp_path / 'claude.cmd'
    shim.write_text('@echo off\n')
    shim.chmod(0o700)
    monkeypatch.setattr(sys, 'platform', 'win32')
    with pytest.raises(ClaudeError) as error:
        ClaudeClient(shim, tmp_path, run=lambda *a, **k: pytest.fail('dispatched')).translate(CLAIM, MODEL)
    assert error.value.reason == 'claude_cli_missing'


# Row 1: throttle and cooldown release the claim.
@pytest.mark.parametrize('envelope,code', [
    ({'is_error': True, 'result': "You've hit your limit · resets 5am"}, 1),
    ({'is_error': True, 'api_error_status': 429, 'result': 'ignored'}, 0),
    ({'is_error': True, 'api_error_type': 'rate_limit_error', 'result': 'ignored'}, 1)])
def test_throttle_releases_and_cools_the_shared_guard(tmp_path, envelope, code):
    made = client(tmp_path, envelope=envelope, exit=code)
    with pytest.raises(ClaudeError) as error:
        made.translate(CLAIM, MODEL)
    assert (error.value.kind, error.value.reason) == ('released', 'claude_throttled')
    # Every other local Claude job now sees the cooldown, and so does the next call here.
    with pytest.raises(ClaudeError) as again:
        made.translate(CLAIM, MODEL)
    assert (again.value.kind, again.value.reason) == ('released', 'claude_cooldown')
    assert len(stub.calls(tmp_path)) == 1


def test_a_claim_that_waited_too_long_for_the_guard_is_not_dispatched(tmp_path):
    now = [0.0]
    made = client(tmp_path, clock=lambda: now[0])
    now[0] = 1200 - LEASE_MARGIN_SECONDS + 1
    with pytest.raises(ClaudeError) as error:
        made.translate(CLAIM, MODEL, claimed_at=0.0)
    assert (error.value.kind, error.value.reason) == ('released', 'lease_too_short')
    assert stub.calls(tmp_path) == []


def test_existing_cooldown_raises_before_any_call(tmp_path):
    def cooling(operation, feature):
        raise LLMSubscriptionCooldown(60)

    made = ClaudeClient(Path(sys.executable), tmp_path, run=lambda *a, **k: pytest.fail('dispatched'), call=cooling)
    with pytest.raises(ClaudeError) as error:
        made.translate(CLAIM, MODEL)
    assert error.value.reason == 'claude_cooldown'


# Row 2: the stop reason wins, even when the envelope says is_error.
@pytest.mark.parametrize('is_error,code', [(False, 0), (True, 1), (True, 0)])
def test_refusal_stop_reason_is_refused(tmp_path, is_error, code):
    envelope = stub.answer('[partial', stop_reason='refusal', is_error=is_error)
    error = failure(tmp_path, envelope=envelope, exit=code)
    assert (error.kind, error.reason) == ('refused', 'refused')


# Row 3: prose without an array is how Claude refuses lyrics.
def test_prose_is_refused_and_its_text_is_not_kept(tmp_path):
    error = failure(tmp_path, envelope=stub.answer('이 가사는 저작권이 있어 번역할 수 없습니다.'))
    assert (error.kind, str(error)) == ('refused', 'refused')


# Row 4: unusable output.
@pytest.mark.parametrize('result', ['', '   ', '[', '[{"i":0,"text":"x"}]', '[{"i":0}]', '[]',
                                    'Here is [the translation]', '[{"i":0,"text_ko":"x","note":"y"}]'])
def test_broken_json_or_bad_shape_is_invalid_output(tmp_path, result):
    error = failure(tmp_path, envelope=stub.answer(result))
    assert (error.kind, error.reason) == ('invalid', 'invalid_output')


@pytest.mark.parametrize('result,detail', [
    ('', 'empty_result'),
    ('[{"i":0,"text_ko":"SECRETLINE"', 'bad_json (Expecting'),
    ('[{"i":0,"text":"SECRETLINE"}]', 'segment_key_missing'),
    ('[{"i":0,"text_ko":"x","SECRETLINE":1}]', 'segment_key_extra'),
    ('["SECRETLINE"]', 'segment_not_object'),
    ('[{"i":"0","text_ko":"SECRETLINE"}]', 'segment_type'),
    ('[]', 'array_length=0'),
])
def test_invalid_detail_names_the_check_without_any_provider_text(tmp_path, result, detail):
    error = failure(tmp_path, envelope=stub.answer(result))
    assert error.detail.startswith(detail) and 'SECRETLINE' not in error.detail
    assert 'stop_reason=' in error.detail and 'output_tokens=' in error.detail


def test_a_free_text_stop_reason_is_not_logged(tmp_path):
    error = failure(tmp_path, envelope=stub.answer('[', stop_reason='SECRETLINE says no'))
    assert 'stop_reason=other' in error.detail and 'SECRETLINE' not in error.detail


def test_an_annotation_answered_in_korean_under_text_is_accepted(tmp_path):
    made = client(tmp_path, envelope=stub.answer('[{"i":0,"text":"한국어 해설"}]'))
    segments = made.translate({**CLAIM, 'kind': 'genius'}, MODEL)[0]
    assert segments == [{'i': 0, 'text_ko': '한국어 해설'}]


@pytest.mark.parametrize('kind,result', [
    ('genius', '[{"i":0,"text":"the English source echoed back"}]'),
    ('lyrics', '[{"i":0,"text":"한국어"}]'),
])
def test_only_korean_annotations_may_use_the_source_key(tmp_path, kind, result):
    made = client(tmp_path, envelope=stub.answer(result))
    with pytest.raises(ClaudeError) as error:
        made.translate({**CLAIM, 'kind': kind}, MODEL)
    assert error.value.detail.startswith('segment_key_missing has_text_key')


def test_fenced_array_is_accepted(tmp_path):
    result = '```json\n' + json.dumps(GOOD) + '\n```'
    assert client(tmp_path, envelope=stub.answer(result)).translate(CLAIM, MODEL)[0] == GOOD


# Row 5: timeout, server errors and what nobody recognises.
def test_timeout_is_temporary(tmp_path):
    error = failure(tmp_path, sleep=20, timeout=1)
    assert (error.kind, error.reason) == ('temporary', 'temporary_error')


def test_server_error_is_temporary(tmp_path):
    error = failure(tmp_path, envelope={'is_error': True, 'api_error_status': 529, 'result': 'x'}, exit=1)
    assert (error.kind, error.reason) == ('temporary', 'temporary_error')


@pytest.mark.parametrize('behaviour', [{'stdout': '', 'exit': 1}, {'stdout': 'error: unknown option', 'exit': 0},
                                       {'envelope': {'is_error': True, 'result': 'something new'}, 'exit': 1}])
def test_unrecognised_cli_errors_are_unknown(tmp_path, behaviour):
    error = failure(tmp_path, **behaviour)
    assert (error.kind, error.reason) == ('unknown', 'temporary_error')


@pytest.mark.parametrize('change', [{'segments': []}, {'instructions': ''}, {'kind': 'other'}])
def test_an_unusable_claim_is_never_sent(tmp_path, change):
    made = client(tmp_path)
    with pytest.raises(ClaudeError) as error:
        made.translate({**CLAIM, **change}, MODEL)
    assert error.value.reason == 'invalid_source' and stub.calls(tmp_path) == []
