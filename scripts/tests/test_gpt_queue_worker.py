"""Automatic queue regression tests against real PostgreSQL; synthetic sources, a stub CLI."""
import json
import os
import re
import sys
import time
from pathlib import Path
from uuid import UUID, uuid4

ROOT = Path(__file__).resolve().parents[2]
for path in (ROOT, ROOT / 'myblog_backend', ROOT / 'myblog_shared_db' / 'src', Path(__file__).parent):
    sys.path.insert(0, str(path))

import claude_stub as stub
import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session
from app.services.lyrics_service import LyricsService
from myblog_shared_db.lyrics_demand import LyricsDemandStore, StaleDiscovery
from myblog_shared_db.llm.subscription_guard import coordinated_call, ensure_subscription_available
from scripts import automation_heartbeat
from scripts.claude_client import ClaudeClient, ClaudeError
from scripts.gpt_queue_worker import FINAL, QueueWorker, bind_album, heartbeat_fields, idle_heartbeat
from scripts.local_state import LocalState
from scripts.gpt_translation_store import VERSIONS, _source

TEST_DB_URL = os.environ.get('TEST_DB_URL')
pytestmark = [pytest.mark.skipif(not TEST_DB_URL, reason='TEST_DB_URL not set')]
MODEL = 'eligible-selected-model'
ACTUAL = 'eligible-actual-model-version'
USAGE = {'input_tokens': 100, 'cached_input_tokens': 10, 'output_tokens': 200, 'reasoning_tokens': 30}


class FakeClient:
    def __init__(self, hook=None, error=None):
        self.calls = []
        self.hook, self.error = hook, error

    def translate(self, claim, model, claimed_at=None, held=None):
        self.calls.append((claim, model))
        if self.hook:
            self.hook(claim)
        if self.error:
            raise self.error
        return [{'i': s['i'], 'text_ko': '한국어 자리표시' if s['text'] else ''}
                for s in claim['segments']], ACTUAL, USAGE


class Clock:
    def __init__(self):
        self.now = time.time()

    def __call__(self):
        return self.now


@pytest.fixture(autouse=True)
def no_production_heartbeat(monkeypatch):
    """main() heartbeats resolve the prod URL from SSM; no test may reach it."""
    def refuse():
        raise AssertionError('test reached the production heartbeat URL')
    monkeypatch.setattr(automation_heartbeat, 'database_url', refuse)


@pytest.fixture
def beats(monkeypatch):
    writes = []
    monkeypatch.setattr(automation_heartbeat, 'database_url', lambda: 'test-url')
    monkeypatch.setattr(automation_heartbeat, 'write',
                        lambda url, key, **fields: writes.append((key, fields)) or True)
    return writes


@pytest.fixture
def queue(tmp_path):
    engine = create_engine(TEST_DB_URL)
    album, user = uuid4(), uuid4()
    tracks = [uuid4() for _ in range(4)]
    spotify = [uuid4().hex[:22] for _ in tracks]
    album_sid = 'gpt-queue-' + uuid4().hex
    with engine.begin() as c:
        c.execute(text("INSERT INTO users(id,handle,display_name) VALUES (:id,:handle,'Queue test')"),
                  {'id': user, 'handle': 'gpt-queue-' + uuid4().hex[:12]})
        c.execute(text("INSERT INTO albums(id,title,spotify_id,total_tracks) VALUES (:id,'Queue test',:sid,3)"),
                  {'id': album, 'sid': album_sid})
        for track, sid in zip(tracks, spotify):
            c.execute(text("INSERT INTO tracks(id,album_id,title,spotify_id) VALUES (:id,:album,'Queue test',:sid)"),
                      {'id': track, 'album': album, 'sid': sid})
            c.execute(text("INSERT INTO track_lyrics(track_id,match_status,lyric_plain) VALUES (:id,'matched',:body)"),
                      {'id': track, 'body': 'placeholder first\n\nplaceholder second'})
    state = LocalState(tmp_path / 'private')
    state.write('settings.json', {'enabled': True, 'model': MODEL, 'daily_cap': None})
    data = dict(engine=engine, album=album, user=user, tracks=tracks, spotify=spotify,
                album_sid=album_sid, state=state, jobs=[])
    yield data
    with engine.begin() as c:
        for job in data['jobs']:
            c.execute(text('DELETE FROM lyrics_album_jobs WHERE id=:id'), {'id': job})
        c.execute(text('DELETE FROM users WHERE id=:id'), {'id': user})
        c.execute(text('DELETE FROM albums WHERE id=:id'), {'id': album})
    engine.dispose()


def execute(q, sql, **params):
    with q['engine'].begin() as c:
        return c.execute(text(sql), params)


def row(q, sql, **params):
    with q['engine'].connect() as c:
        return c.execute(text(sql), params).mappings().one()


def request(q, index=0):
    execute(q, "INSERT INTO track_lyrics_translations(track_id,status) VALUES (:id,'requested')", id=q['tracks'][index])


def demand(q, indices=(0,)):
    with q['engine'].begin() as c:
        # The demanded fixture is a complete one-track album, not a truncated scope.
        for index, track in enumerate(q['tracks']):
            if index not in indices:
                c.execute(text('DELETE FROM tracks WHERE id=:id'), {'id': track})
        c.execute(text('UPDATE albums SET total_tracks=:count WHERE id=:id'),
                  {'id': q['album'], 'count': len(indices)})
        store = LyricsDemandStore(c)
        scope = store.reset_scope(q['user'], 'saved')
        job = store.add_demand(q['user'], scope['id'], scope['generation'], q['album_sid'], 'album:' + q['album_sid'])
        store.set_catalog(job, q['album'], [q['tracks'][i] for i in indices], complete=True)
    q['jobs'].append(job)
    return job


def candidate(q, job, index=0):
    return dict(job_id=job, track_id=q['tracks'][index])


def worker(q, client=None, clock=time.time, **kwargs):
    guard = q['state'].directory / 'guard'
    kwargs.setdefault('preflight', lambda: ensure_subscription_available(state_dir=guard))
    return QueueWorker(q['engine'], q['state'], client or FakeClient(), clock=clock, **kwargs)


def stubbed(q, timeout=30, **behaviour):
    """The real client over a real child process that plays the CLI."""
    directory = q['state'].directory
    stub.configure(directory, **behaviour)

    def call(operation, feature):
        return coordinated_call(operation, feature=feature, state_dir=directory / 'guard', min_gap_s=0)

    return ClaudeClient(Path(sys.executable), directory, run=stub.stub_run(directory), call=call,
                        timeout_seconds=timeout)


def work(q, index=0):
    return dict(row(q, 'SELECT status,attempts,last_reason FROM lyrics_translation_work WHERE track_id=:id',
                    id=q['tracks'][index]))


def translation(q, index=0):
    return dict(row(q, 'SELECT status,error FROM track_lyrics_translations WHERE track_id=:id', id=q['tracks'][index]))


def due(q, index=0):
    execute(q, "UPDATE lyrics_translation_work SET next_attempt_at=now()-interval '1 second' WHERE track_id=:id",
            id=q['tracks'][index])


PASSES = ('scanned', 'scan_wrap', 'idle')


def lap(w, model=MODEL):
    """Tick through one full cursor lap; any outcome other than a pass fails the test."""
    for _ in range(10):
        outcome = w.tick(model)
        assert outcome in PASSES
        if outcome in ('scan_wrap', 'idle'):
            return
    raise AssertionError('no wrap within 10 ticks')


def advance(w, model=MODEL):
    """The first outcome that is not a cursor pass. Where the cursor stands after a priority
    claim is not what these tests are about."""
    for _ in range(10):
        outcome = w.tick(model)
        if outcome not in PASSES:
            return outcome
    raise AssertionError('only passes within 10 ticks')


def test_idle_tick_never_calls_model(queue):
    client = FakeClient()
    assert worker(queue, client).tick(MODEL) == 'idle'
    assert client.calls == []


def test_legacy_request_processes_automatically_into_viewer(queue):
    request(queue)
    client = FakeClient()
    assert worker(queue, client).tick(MODEL) == 'saved'
    assert len(client.calls) == 1
    assert client.calls[0][1] == MODEL
    with Session(queue['engine']) as db:
        view = LyricsService().get_normalized(db, spotify_track_id=queue['spotify'][0])
        assert view.translation.status == 'done'
        assert view.segments[0].text_ko == '한국어 자리표시'
        assert view.segments[1].text_ko is None
    saved = row(queue, 'SELECT model,translator_version FROM track_lyrics_translations WHERE track_id=:id', id=queue['tracks'][0])
    assert saved['model'] == ACTUAL
    assert saved['translator_version'] == VERSIONS['lyrics']
    assert worker(queue, client).tick(MODEL) in ('idle', 'scan_wrap')
    assert len(client.calls) == 1


def test_matched_genius_queue_processes_without_lyrics_request(queue):
    annotation = int(uuid4().hex[:14], 16)
    execute(queue, "INSERT INTO track_genius_songs(track_id,genius_song_id,match_status) VALUES (:track,:id,'matched')", track=queue['tracks'][0], id=annotation)
    execute(queue, "INSERT INTO track_genius_annotations(genius_annotation_id,track_id,fragment,referent_ordinal,body_source) VALUES (:id,:track,'placeholder',0,'Synthetic commentary')", id=annotation, track=queue['tracks'][0])
    client = FakeClient()
    assert worker(queue, client).tick(MODEL) == 'saved'
    saved = row(queue, 'SELECT body_ko,translation_status,translator_model,translator_version FROM track_genius_annotations WHERE genius_annotation_id=:id', id=annotation)
    assert saved['body_ko'] == '한국어 자리표시'
    assert saved['translation_status'] == 'done'
    assert saved['translator_model'] == ACTUAL
    assert saved['translator_version'] == VERSIONS['genius']
    assert len(client.calls) == 1


@pytest.mark.parametrize('old_claude', [False, True])
def test_album_demand_links_or_rebinds_old_claude_then_completes(queue, old_claude):
    job = demand(queue)
    old_id = None
    if old_claude:
        with Session(queue['engine']) as db:
            _, fp, _ = _source(db, queue['tracks'][0], 'lyrics')
            store = LyricsDemandStore(db.connection())
            snapshot = store.track_snapshot(job, queue['tracks'][0])
            old_id = store.ensure_work(job, queue['tracks'][0], fp, 'ko', 'claude.sonnet/v2',
                expected_work_id=snapshot['work_id'], expected_source_revision=snapshot['source_revision'])
            db.commit()
    client = FakeClient()
    assert worker(queue, client).tick(MODEL) == 'saved'
    joined = row(queue, 'SELECT lat.work_id,w.translator_version,w.status,w.manual_requested FROM lyrics_album_tracks lat JOIN lyrics_translation_work w ON w.id=lat.work_id WHERE lat.job_id=:job', job=job)
    assert joined['translator_version'] == VERSIONS['lyrics']
    assert joined['status'] == 'done'
    assert joined['manual_requested'] is False
    if old_id:
        assert joined['work_id'] != old_id
        assert row(queue, 'SELECT status FROM lyrics_translation_work WHERE id=:id', id=old_id)['status'] == 'cancelled'
    with queue['engine'].begin() as c:
        assert LyricsDemandStore(c).album_progress(queue['user'], job)['state'] == 'done'
    assert len(client.calls) == 1


@pytest.mark.parametrize('covered,reason', [('cached', 'already_translated'), ('manual', 'manual_translation'), ('korean', 'already_korean')])
def test_covered_album_reconciles_without_inference(queue, covered, reason):
    job = demand(queue)
    if covered == 'korean':
        execute(queue, 'UPDATE track_lyrics SET lyric_plain=:body WHERE track_id=:id', id=queue['tracks'][0], body='한국어 자리표시 하나\n한국어 자리표시 둘')
    else:
        with Session(queue['engine']) as db:
            _, fp, _ = _source(db, queue['tracks'][0], 'lyrics')
        execute(queue, "INSERT INTO track_lyrics_translations(track_id,status,origin,source_fingerprint,segments,normalizer_version) VALUES (:id,'done',:origin,:fp,CAST(:segments AS jsonb),1)", id=queue['tracks'][0], origin='manual' if covered == 'manual' else 'poller', fp='f' * 64 if covered == 'manual' else fp, segments=json.dumps([{'i': 0, 'text_ko': '기존 자리표시'}]))
    client = FakeClient()
    assert worker(queue, client).tick(MODEL) == 'scanned'
    covered_row = row(queue, 'SELECT source_state,last_reason,work_id FROM lyrics_album_tracks WHERE job_id=:job', job=job)
    assert covered_row['source_state'] == 'not_required'
    assert covered_row['last_reason'] == reason
    assert covered_row['work_id'] is None
    with queue['engine'].begin() as c:
        assert LyricsDemandStore(c).album_progress(queue['user'], job)['state'] == 'done'
    assert not client.calls


def test_canceled_album_cannot_bind_or_claim(queue):
    job = demand(queue)
    execute(queue, 'UPDATE lyrics_album_jobs SET cancelled=true WHERE id=:id', id=job)
    with Session(queue['engine']) as db, pytest.raises(StaleDiscovery):
        bind_album(db, candidate(queue, job))
    client = FakeClient()
    assert worker(queue, client).tick(MODEL) == 'idle'
    assert client.calls == []


def test_album_canceled_during_inference_cannot_complete(queue):
    job = demand(queue)
    def cancel(_):
        execute(queue, 'UPDATE lyrics_album_jobs SET cancelled=true WHERE id=:id', id=job)
    client = FakeClient(hook=cancel)
    assert worker(queue, client).tick(MODEL) == 'superseded_result'
    with queue['engine'].connect() as c:
        assert c.execute(text('SELECT count(*) FROM track_lyrics_translations WHERE track_id=:id'), {'id': queue['tracks'][0]}).scalar_one() == 0
    assert len(client.calls) == 1


def test_queue_temporary_failure_has_delayed_four_attempt_cap(queue):
    request(queue)
    client = FakeClient(error=ClaudeError('temporary', 'temporary_error'))
    w = worker(queue, client)
    assert w.tick(MODEL) == 'temporary_error'
    lap(w)  # not due yet: a whole lap does not retry it
    assert len(client.calls) == 1
    for _ in range(3):
        execute(queue, "UPDATE lyrics_translation_work SET next_attempt_at=now()-interval '1 second' WHERE track_id=:id", id=queue['tracks'][0])
        assert advance(w) == 'temporary_error'
    execute(queue, "UPDATE lyrics_translation_work SET next_attempt_at=now()-interval '1 second' WHERE track_id=:id", id=queue['tracks'][0])
    lap(w)
    lap(w)  # due, but at its cap
    assert len(client.calls) == 4
    assert row(queue, 'SELECT attempts FROM lyrics_translation_work WHERE track_id=:id', id=queue['tracks'][0])['attempts'] == 4
    # The fourth failure stopped the source, so the request is no longer pending.
    assert translation(queue) == {'status': 'failed', 'error': 'temporary_error'}


# --- The refusal and failure table (FEAT-lyrics-sonnet-local), end to end over the stub CLI ---

def settings(q):
    return LocalState(q['state'].directory).settings()


@pytest.mark.parametrize('envelope,reason', [(stub.SIGNED_OUT, 'claude_signed_out'),
                                             (stub.UNKNOWN_MODEL, 'claude_unknown_model')])
def test_fatal_releases_refunds_and_pauses_until_enabled(queue, envelope, reason):
    request(queue)
    w = worker(queue, stubbed(queue, envelope=envelope, exit=1))
    assert w.tick(MODEL) == reason and reason in FINAL
    assert work(queue) == {'status': 'retryable_error', 'attempts': 0, 'last_reason': reason}
    assert settings(queue)['enabled'] is False and settings(queue)['pause_reason'] == reason
    assert w.tick(MODEL) == 'worker_paused'
    assert len(stub.calls(queue['state'].directory)) == 1
    assert translation(queue)['status'] == 'requested'
    # Once the owner fixes it and enables, the request still has its priority turn.
    queue['state'].update_settings(enabled=True, pause_reason=None)
    stub.configure(queue['state'].directory)
    assert w.tick(MODEL) == 'saved'


def test_a_missing_cli_pauses(queue, tmp_path):
    request(queue)
    w = worker(queue, ClaudeClient(tmp_path / 'absent.exe', tmp_path))
    assert w.tick(MODEL) == 'claude_cli_missing'
    assert settings(queue)['pause_reason'] == 'claude_cli_missing' and work(queue)['attempts'] == 0


def test_throttle_releases_ends_the_run_and_restores_the_turn(queue):
    request(queue)
    queue['state'].write('scan.json', {'cursor': ''})
    w = worker(queue, stubbed(queue, envelope={'is_error': True, 'api_error_status': 429, 'result': 'x'}, exit=1))
    assert w.run(MODEL) == {'claude_throttled': 1}
    assert work(queue) == {'status': 'retryable_error', 'attempts': 0, 'last_reason': 'claude_throttled'}
    assert settings(queue)['enabled'] is True and settings(queue)['pause_reason'] is None
    assert queue['state'].read('scan.json') == {'cursor': '', 'requests': {}}
    # While the guard cools down nothing is claimed at all.
    before = work(queue)
    assert w.tick(MODEL) == 'claude_cooldown' and work(queue) == before
    assert len(stub.calls(queue['state'].directory)) == 1


def test_throttle_on_a_cursor_row_puts_the_cursor_back(queue):
    request(queue)
    key, at = request_key(queue)
    queue['state'].write('scan.json', {'cursor': key[:-1], 'requests': {key: at}})
    w = worker(queue, stubbed(queue, envelope={'is_error': True, 'api_error_status': 429, 'result': 'x'}, exit=1))
    assert w.tick(MODEL) == 'claude_throttled'
    assert queue['state'].read('scan.json')['cursor'] == key[:-1]


@pytest.mark.parametrize('envelope,code', [
    (stub.answer('[half', stop_reason='refusal', is_error=True), 1),
    (stub.answer('번역할 수 없습니다.'), 0)])
def test_a_refusal_is_terminal_and_fails_the_request(queue, envelope, code):
    request(queue)
    w = worker(queue, stubbed(queue, envelope=envelope, exit=code))
    assert w.tick(MODEL) == 'refused'
    assert work(queue) == {'status': 'retryable_error', 'attempts': 1, 'last_reason': 'refused'}
    assert translation(queue) == {'status': 'failed', 'error': 'refused'}
    # The viewer's retry: failed again, without a model call.
    execute(queue, "UPDATE track_lyrics_translations SET status='requested', requested_at=now()+interval '1 second' "
            "WHERE track_id=:id", id=queue['tracks'][0])
    lap(w)
    assert translation(queue) == {'status': 'failed', 'error': 'refused'}
    assert len(stub.calls(queue['state'].directory)) == 1


def test_five_refusals_in_a_row_pause_and_an_answer_ends_the_streak(queue):
    w = worker(queue)
    client = FakeClient(error=ClaudeError('refused', 'refused'))
    w.client = client
    for _ in range(4):
        execute(queue, 'DELETE FROM lyrics_translation_work WHERE track_id=:id', id=queue['tracks'][0])
        execute(queue, 'DELETE FROM track_lyrics_translations WHERE track_id=:id', id=queue['tracks'][0])
        request(queue)
        queue['state'].write('scan.json', {'cursor': ''})
        assert advance(w) == 'refused'
    assert settings(queue)['refusal_streak'] == 4 and settings(queue)['pause_reason'] is None
    client.error = None
    request(queue, index=1)
    assert advance(w) == 'saved'
    assert settings(queue)['refusal_streak'] == 0
    client.error = ClaudeError('refused', 'refused')
    queue['state'].update_settings(refusal_streak=4)
    request(queue, index=2)
    assert advance(w) == 'refused'
    assert settings(queue)['enabled'] is False and settings(queue)['pause_reason'] == 'refusal_streak'


@pytest.mark.parametrize('result', ['[', '[{"i":0,"text_ko":"x"}]',
                                    '[{"i":0,"text":"x"},{"i":1,"text":""},{"i":2,"text":"y"}]'])
def test_unusable_output_keeps_the_two_attempt_cap(queue, result):
    request(queue)
    w = worker(queue, stubbed(queue, envelope=stub.answer(result)))
    assert w.tick(MODEL) == 'invalid_output'
    assert translation(queue)['status'] == 'requested'
    assert advance(w) == 'invalid_output'
    assert work(queue) == {'status': 'retryable_error', 'attempts': 2, 'last_reason': 'invalid_output'}
    assert translation(queue) == {'status': 'failed', 'error': 'invalid_output'}
    lap(w)
    assert len(stub.calls(queue['state'].directory)) == 2


@pytest.mark.parametrize('configured,limit', [(None, 5), (2, 2), (0, 5), ('2', 5)])
def test_unusable_outputs_in_a_row_pause_and_leave_the_rest_untouched(queue, configured, limit):
    if configured is not None:
        queue['state'].update_settings(invalid_pause=configured)
    for index in range(3):
        request(queue, index)
    client = FakeClient(error=ClaudeError('invalid', 'invalid_output'))
    w = worker(queue, client)
    outcomes = w.run(MODEL)
    assert outcomes['invalid_output'] == limit and outcomes['disabled'] == 1
    assert len(client.calls) == limit
    assert settings(queue)['enabled'] is False and settings(queue)['pause_reason'] == 'invalid_streak'
    # Only the calls that ran used an attempt: the pause itself costs no row anything.
    used = row(queue, 'SELECT coalesce(sum(attempts),0) AS used FROM lyrics_translation_work')['used']
    assert used == limit
    assert w.tick(MODEL) == 'worker_paused' and len(client.calls) == limit


def test_a_mismatched_answer_logs_the_check_and_counts_without_text(queue, caplog):
    request(queue, 0)

    class Omits(FakeClient):
        def translate(self, claim, model, claimed_at=None, held=None):
            return [{'i': s['i'], 'text_ko': ''} for s in claim['segments']], ACTUAL, USAGE

    with caplog.at_level('WARNING'):
        assert worker(queue, Omits()).tick(MODEL) == 'invalid_output'
    line = next(m for m in caplog.messages if 'not completed' in m)
    assert 'kind=lyrics source_lines=' in line and 'must not omit a source line' in line
    assert 'omitted_lines=' in line and not re.search('[가-힣]', line)


def test_only_a_usable_output_ends_the_invalid_streak(queue):
    for index in range(3):
        request(queue, index)
    client = FakeClient(error=ClaudeError('invalid', 'invalid_output'))
    w = worker(queue, client)
    queue['state'].update_settings(invalid_streak=3)
    assert advance(w) == 'invalid_output'
    client.error = ClaudeError('refused', 'refused')
    assert advance(w) == 'refused'
    assert settings(queue)['invalid_streak'] == 4 and settings(queue)['pause_reason'] is None
    client.error = None
    assert advance(w) == 'saved'
    assert settings(queue)['invalid_streak'] == 0


def test_timeout_backs_off_and_ends_the_run(queue):
    request(queue)
    request(queue, index=1)
    w = worker(queue, stubbed(queue, timeout=1, sleep=20))
    assert w.run(MODEL) == {'temporary_error': 1}
    assert work(queue)['attempts'] == 1 and settings(queue).get('error_streak', 0) == 0
    assert row(queue, 'SELECT next_attempt_at>now() AS later FROM lyrics_translation_work WHERE track_id=:id',
               id=queue['tracks'][0])['later']


def test_three_unrecognised_errors_in_a_row_pause(queue):
    for index in range(3):
        request(queue, index)
    w = worker(queue, stubbed(queue, stdout='error: something new', exit=1))
    for count in (1, 2):
        assert advance(w) == 'temporary_error'
        assert settings(queue)['error_streak'] == count and settings(queue)['pause_reason'] is None
    assert advance(w) == 'temporary_error'
    assert settings(queue)['enabled'] is False and settings(queue)['pause_reason'] == 'claude_errors'
    assert w.tick(MODEL) == 'worker_paused'


def test_marks_are_stored_published_and_cleaned(queue):
    execute(queue, 'UPDATE track_lyrics SET lyric_plain=:body WHERE track_id=:id', id=queue['tracks'][0],
            body='one\ntwo\nthree\nfour\nfive\n\nsix\nseven')
    source = [{'i': i, 'text': t} for i, t in enumerate(['one', 'two', 'three', 'four', 'five', '', 'six', 'seven'])]
    marks = {f'i{i}': True for i in range(8)}
    request(queue)
    result = json.dumps(stub.translated(source, **marks), ensure_ascii=False)
    assert worker(queue, stubbed(queue, envelope=stub.answer(result))).tick(MODEL) == 'saved'
    stored = row(queue, 'SELECT segments FROM track_lyrics_translations WHERE track_id=:id', id=queue['tracks'][0])
    # Not the first line, not the fifth of a group, not the gap or the line after it.
    assert [s['i'] for s in stored['segments'] if s.get('cont')] == [1, 2, 3, 7]
    assert 'cont' not in stored['segments'][0]


@pytest.mark.parametrize('control,outcome', [
    ({'pause_reason': 'owner_paused'}, 'owner_paused'),
    ({'pause_reason': 'claude_errors'}, 'worker_paused'),
    ({'model': 'another-model'}, 'model_changed')])
def test_a_stop_after_the_claim_never_cancels_the_source(queue, control, outcome):
    request(queue)
    client = FakeClient()
    w = worker(queue, client)
    claimed = w._claim()
    # The controls change between the claim and the model call.
    queue['state'].update_settings(**control)
    assert w._infer(MODEL, *claimed) == outcome and outcome in FINAL
    assert client.calls == []
    assert work(queue) == {'status': 'retryable_error', 'last_reason': 'claim_released', 'attempts': 0}
    queue['state'].update_settings(enabled=True, pause_reason=None, model=MODEL)
    assert w.tick(MODEL) == 'saved'


def test_a_stop_while_waiting_for_the_guard_starts_no_call(queue):
    request(queue)
    client = stubbed(queue)
    inner = client.call

    def stopped_while_waiting(operation, feature):
        queue['state'].update_settings(enabled=False, pause_reason='owner_paused')
        return inner(operation, feature=feature)

    client.call = stopped_while_waiting
    assert worker(queue, client).tick(MODEL) == 'owner_paused'
    assert stub.calls(queue['state'].directory) == []
    assert work(queue) == {'status': 'retryable_error', 'last_reason': 'owner_paused', 'attempts': 0}


def test_a_cap_set_during_a_run_stops_it(queue):
    for index in range(3):
        request(queue, index)
    def cap(_):
        queue['state'].update_settings(daily_cap=0)
    client = FakeClient(hook=cap)
    assert worker(queue, client).run(MODEL) == {'saved': 1, 'daily_budget': 1}


def test_a_manual_request_revives_a_cancelled_work_row(queue):
    demand(queue)
    with Session(queue['engine']) as db:
        bind_album(db, candidate(queue, queue['jobs'][0]))
        db.commit()
    execute(queue, "UPDATE lyrics_translation_work SET status='cancelled' WHERE track_id=:id", id=queue['tracks'][0])
    execute(queue, 'UPDATE lyrics_album_jobs SET cancelled=true WHERE id=:id', id=queue['jobs'][0])
    request(queue)
    assert worker(queue).tick(MODEL) == 'saved'
    assert translation(queue)['status'] == 'done'


@pytest.mark.parametrize('cleanup_error', ['claim_lost', 'database_failed'])
def test_a_pause_survives_failed_claim_cleanup(queue, monkeypatch, cleanup_error):
    from fastapi import HTTPException
    request(queue)
    client = FakeClient(error=ClaudeError('fatal', 'claude_signed_out'))
    w = worker(queue, client)
    def cannot_cleanup(*args, **kwargs):
        if cleanup_error == 'claim_lost':
            raise HTTPException(409, 'Synthetic expired claim')
        raise RuntimeError('Synthetic database outage')
    monkeypatch.setattr(w.store, 'fail', cannot_cleanup)
    assert w.tick(MODEL) == 'claude_signed_out'
    assert settings(queue)['enabled'] is False and settings(queue)['pause_reason'] == 'claude_signed_out'
    assert len(client.calls) == 1


def test_main_wires_the_claude_client_without_a_cap(queue, monkeypatch, beats):
    import scripts.gpt_queue_worker as module
    queue['state'].update_settings(binary=str(Path(sys.executable)), daily_cap=None)
    seen = {}
    class Recorder:
        def __init__(self, engine, state, client, heartbeat=None):
            seen.update(client=client)
        def run(self, model):
            seen.update(model=model)
            return {'idle': 1}
    monkeypatch.setattr(module, 'QueueWorker', Recorder)
    monkeypatch.setattr(automation_heartbeat, 'database_url', lambda: TEST_DB_URL.replace('+psycopg', ''))
    monkeypatch.setattr(automation_heartbeat, 'Heartbeat',
                        lambda *a, **k: type('B', (), {'force': lambda self, f: None, 'maybe': lambda self, f: None})())
    assert module.main(['--state-dir', str(queue['state'].directory)]) == 0
    assert isinstance(seen['client'], ClaudeClient) and seen['model'] == MODEL
    assert (queue['state'].directory / 'claude-cwd').is_dir()
    assert 'Translation queue run' in (queue['state'].directory / 'worker.log').read_text(encoding='utf-8')


def test_bounded_cursor_advances_past_poison_and_oversize_rows(queue):
    # More than one page of oversized requested sources sorts before a valid source.
    poison = [UUID(int=i + 1) for i in range(31)]
    with queue['engine'].begin() as c:
        for track in poison:
            c.execute(text("INSERT INTO tracks(id,album_id,title,spotify_id) VALUES (:id,:album,'Oversize',:sid)"), {'id': track, 'album': queue['album'], 'sid': 'queue-poison-' + uuid4().hex})
            c.execute(text("INSERT INTO track_lyrics(track_id,match_status,lyric_plain) VALUES (:id,'matched',:body)"), {'id': track, 'body': 'x' * 16001})
            c.execute(text("INSERT INTO track_lyrics_translations(track_id,status) VALUES (:id,'requested')"), {'id': track})
    request(queue)
    client = FakeClient()
    w = worker(queue, client)
    # Each request's one priority attempt: the 31 oversized ones fail, the valid one saves.
    assert w.tick(MODEL) == 'saved'
    assert len(client.calls) == 1
    assert client.calls[0][0]['spotify_track_id'] == queue['spotify'][0]
    # Spent priority attempts are not repeated: the cursor scan moves past the poison page.
    prepared, prepare = [], w.store.prepare
    w.store.prepare = lambda *a, **k: prepared.append(a[1]) or prepare(*a, **k)
    assert w.tick(MODEL) == 'scanned'
    assert len(client.calls) == 1
    assert len(prepared) <= 30  # one cursor page; no second round of the 31 priority attempts
    with queue['engine'].connect() as c:
        assert c.execute(text("SELECT count(*) FROM track_lyrics_translations WHERE track_id=ANY(:ids) AND status='requested'"), {'ids': poison}).scalar_one() == 31



def request_key(q, index=0):
    at = row(q, 'SELECT requested_at::text AS at FROM track_lyrics_translations WHERE track_id=:id',
             id=q['tracks'][index])['at']
    return 'lyrics:' + str(q['tracks'][index]), at


def spend_priority(q, index=0):
    key, at = request_key(q, index)
    scan = q['state'].read('scan.json', {'cursor': ''})
    scan.setdefault('requests', {})[key] = at
    q['state'].write('scan.json', scan)


def test_budget_refusal_keeps_the_cursor_before_the_row(queue):
    request(queue)
    key, at = request_key(queue)
    # Its priority attempt is spent, so only the cursor scan can reach it.
    queue['state'].write('scan.json', {'cursor': key[:-1], 'requests': {key: at}})
    queue['state'].update_settings(daily_cap=0)
    spent = worker(queue)
    assert spent.tick(MODEL) == 'daily_budget'
    assert spent.tick(MODEL) == 'daily_budget'
    assert queue['state'].read('scan.json')['cursor'] == key[:-1]
    client = FakeClient()
    queue['state'].update_settings(daily_cap=None)
    assert worker(queue, client).tick(MODEL) == 'saved'
    assert client.calls[0][0]['spotify_track_id'] == queue['spotify'][0]


def test_request_behind_the_cursor_is_tried_first_and_keeps_its_turn_on_no_budget(queue):
    request(queue)
    key, _ = request_key(queue)
    # The cursor already passed it (the Bad Habit incident, 2026-10-19).
    queue['state'].write('scan.json', {'cursor': key})
    queue['state'].update_settings(daily_cap=0)
    spent = worker(queue)
    assert spent.tick(MODEL) == 'daily_budget'
    assert key not in queue['state'].read('scan.json').get('requests', {})
    client = FakeClient()
    queue['state'].update_settings(daily_cap=None)
    assert worker(queue, client).tick(MODEL) == 'saved'
    assert client.calls[0][0]['spotify_track_id'] == queue['spotify'][0]


def test_rerequest_gets_a_new_priority_attempt(queue):
    request(queue)
    key, at = request_key(queue)
    queue['state'].write('scan.json', {'cursor': key, 'requests': {key: at}})
    execute(queue, "UPDATE track_lyrics_translations SET requested_at=now()+interval '1 second' WHERE track_id=:id",
            id=queue['tracks'][0])
    client = FakeClient()
    assert worker(queue, client).tick(MODEL) == 'saved'
    assert len(client.calls) == 1

def test_inference_runs_with_all_db_connections_returned(queue):
    request(queue)
    def assert_closed(_):
        assert queue['engine'].pool.checkedout() == 0
    assert worker(queue, FakeClient(hook=assert_closed)).tick(MODEL) == 'saved'


def test_persistent_pause_blocks_later_queue_inference(queue):
    request(queue)
    request(queue, index=1)
    client = FakeClient(error=ClaudeError('fatal', 'claude_account_rejected'))
    w = worker(queue, client)
    assert w.tick(MODEL) == 'claude_account_rejected'
    assert w.tick(MODEL) == 'worker_paused'
    assert len(client.calls) == 1


def test_disabled_scheduled_main_only_heartbeats(queue, monkeypatch, beats):
    import scripts.gpt_queue_worker as module
    settings = queue['state'].settings()
    settings.update(enabled=False, pause_reason='owner_paused')
    queue['state'].write('settings.json', settings)
    def fail_if_db(*args, **kwargs):
        raise AssertionError('Disabled scheduler must not open the queue engine')
    monkeypatch.setattr(module, 'create_engine', fail_if_db)
    assert module.main(['--state-dir', str(queue['state'].directory)]) == 0
    assert [(k, f['enabled'], f['last_outcome'], f['details']['phase']) for k, f in beats] == \
        [('gpt-translate-poller', False, 'paused: owner_paused', 'stopped')]


def test_idle_heartbeat_is_throttled_across_starts(queue, beats, monkeypatch):
    clock = Clock()
    assert idle_heartbeat(queue['state'], 'stopped', clock=clock)
    clock.now += 299
    assert not idle_heartbeat(queue['state'], 'stopped', clock=clock)
    clock.now += 1
    assert idle_heartbeat(queue['state'], 'stopped', clock=clock)
    assert len(beats) == 2
    # A failed write is not remembered: the next start tries again.
    monkeypatch.setattr(automation_heartbeat, 'write', lambda *a, **f: False)
    clock.now += 300
    assert not idle_heartbeat(queue['state'], 'stopped', clock=clock)
    monkeypatch.setattr(automation_heartbeat, 'write', lambda *a, **f: True)
    assert idle_heartbeat(queue['state'], 'stopped', clock=clock)


def test_heartbeat_fields_carry_codes_counts_and_today_usage_only(queue):
    clock = Clock()
    state = queue['state']
    settings = state.settings()
    settings.update(pause_reason='CLI said: account abc@example.com blocked')
    state.write('settings.json', settings)
    day = time.strftime('%Y-%m-%d', time.gmtime(clock.now))
    state.write('usage.json', {day: dict(requests=2, input_tokens=5, cached_input_tokens=0,
                                         output_tokens=7, reasoning_tokens=1), '2000-01-01': {'requests': 99}})
    fields = heartbeat_fields(state, 'stopped', clock=clock)
    assert fields['last_outcome'] == 'paused: other'
    assert fields['details']['pause_reason'] == 'other'
    assert fields['details']['engine'] == 'claude' and fields['details']['daily_cap'] is None
    assert fields['details']['usage_today']['requests'] == 2
    error = heartbeat_fields(state, 'error', error=ValueError('postgresql://u:secret@host'), clock=clock)
    assert error['last_outcome'] == 'error ValueError'
    assert 'secret' not in json.dumps(error) and 'example.com' not in json.dumps(fields)


def test_terminal_refusal_does_not_retry_on_later_scan(queue):
    request(queue)
    client = FakeClient(error=ClaudeError('refused', 'refused'))
    w = worker(queue, client)
    assert w.tick(MODEL) == 'refused'
    lap(w)
    lap(w)
    assert len(client.calls) == 1
    assert row(queue, 'SELECT attempts,last_reason FROM lyrics_translation_work WHERE track_id=:id',
               id=queue['tracks'][0])['attempts'] == 1



def test_run_translates_one_at_a_time_until_the_queue_is_empty(queue):
    for index in range(4):
        request(queue, index)
    live, peak = [0], [0]
    def count(_):
        live[0] += 1
        peak[0] = max(peak[0], live[0])
        time.sleep(0.05)
        live[0] -= 1
    client = FakeClient(hook=count)
    outcomes = worker(queue, client).run(MODEL)
    assert outcomes['saved'] == 4 and peak[0] == 1
    assert sorted(c[0]['spotify_track_id'] for c in client.calls) == sorted(queue['spotify'])


def test_usage_is_summed_per_utc_day(queue):
    request(queue)
    request(queue, index=1)
    clock = Clock()
    clock.now = 1760313599.0  # 2025-10-12T23:59:59Z
    w = worker(queue, clock=clock)
    assert w.tick(MODEL) == 'saved'
    clock.now += 2
    assert w.tick(MODEL) == 'saved'
    daily = LocalState(queue['state'].directory).read('usage.json')
    assert daily == {'2025-10-12': {'requests': 1, **USAGE}, '2025-10-13': {'requests': 1, **USAGE}}


def test_disabling_mid_run_stops_new_claims(queue):
    for index in range(3):
        request(queue, index)
    def disable(_):
        settings = queue['state'].settings()
        settings['enabled'] = False
        queue['state'].write('settings.json', settings)
    client = FakeClient(hook=disable)
    outcomes = worker(queue, client).run(MODEL)
    assert outcomes == {'saved': 1, 'disabled': 1}
    assert len(client.calls) == 1


def test_run_beats_on_progress_into_the_real_table(queue):
    key = 'test-hb-' + uuid4().hex[:12]
    url = TEST_DB_URL.replace('postgresql+psycopg://', 'postgresql://', 1)
    clock = Clock()
    beat = automation_heartbeat.Heartbeat(url, key, 120, clock=clock)
    for index in range(2):
        request(queue, index)
    def advance(_):
        clock.now += 121  # every inference outlasts the throttle window
    w = worker(queue, FakeClient(hook=advance), heartbeat=beat)
    try:
        outcomes = w.run(MODEL)
        assert outcomes['saved'] == 2
        with queue['engine'].connect() as c:
            stored = c.execute(text('SELECT enabled, last_outcome, details FROM automation_heartbeats WHERE agent_key=:k'),
                               {'k': key}).mappings().one()
        assert stored['enabled'] is True
        assert stored['last_outcome'].startswith('running: saved 2')
        assert stored['details']['outcomes']['saved'] == 2 and stored['details']['parallel'] == 1
    finally:
        execute(queue, 'DELETE FROM automation_heartbeats WHERE agent_key=:k', k=key)


def test_run_beats_per_tick_not_on_a_timer(queue):
    writes = []
    beat = automation_heartbeat.Heartbeat('url', 'k', 0, writer=lambda *a, **f: writes.append(f) or True)
    w = worker(queue, heartbeat=beat)
    assert set(w.run(MODEL)) <= FINAL
    assert len(writes) == 1  # the one finishing outcome; no timer writes without a tick


def test_an_unexpected_failure_stops_the_run_and_raises(queue):
    for index in range(4):
        request(queue, index)
    def fails(_):
        raise RuntimeError('synthetic')
    client = FakeClient(hook=fails)
    with pytest.raises(RuntimeError):
        worker(queue, client).run(MODEL)
    assert len(client.calls) == 1


@pytest.fixture
def site_pause(queue):
    """The owner's pause row from the automation page (FEAT-automation-admin 3b, V60)."""
    def set_paused(paused):
        execute(queue, """INSERT INTO automation_controls(job_key, paused) VALUES ('gpt-translate-poller', :p)
            ON CONFLICT (job_key) DO UPDATE SET paused=EXCLUDED.paused, honored_at=NULL""", p=paused)
    yield set_paused
    execute(queue, "DELETE FROM automation_controls WHERE job_key='gpt-translate-poller'")


def honored(q):
    return row(q, "SELECT honored_at FROM automation_controls WHERE job_key='gpt-translate-poller'")['honored_at']


def test_site_pause_blocks_claims_and_is_stamped_as_honoured(queue, site_pause):
    request(queue)
    site_pause(True)
    client = FakeClient()
    assert worker(queue, client).tick(MODEL) == 'site_paused'
    assert 'site_paused' in FINAL
    assert client.calls == []
    assert honored(queue) is not None
    # Nothing was claimed, so the source has no work row and no spent attempt.
    assert row(queue, 'SELECT count(*) AS n FROM lyrics_translation_work WHERE track_id=:id', id=queue['tracks'][0])['n'] == 0


def test_site_pause_after_claim_releases_with_refund_never_cancels(queue, site_pause):
    request(queue)
    client = FakeClient()
    w = worker(queue, client)
    w.site_pause_ttl = 0  # read the flag at every boundary, as after the TTL elapses
    claimed = w._claim()
    site_pause(True)
    assert w._infer(MODEL, *claimed) == 'site_paused'
    assert client.calls == []
    # 'user_cancelled' would stop this source for good; a site pause must stay resumable.
    assert row(queue, 'SELECT status,last_reason,attempts FROM lyrics_translation_work WHERE track_id=:id',
               id=queue['tracks'][0]) == {'status': 'retryable_error', 'last_reason': 'claim_released', 'attempts': 0}
    site_pause(False)
    # The released claim gave the request its turn back.
    assert advance(w) == 'saved'
    assert len(client.calls) == 1


def test_resumed_site_pause_is_not_stamped(queue, site_pause):
    site_pause(False)
    assert worker(queue).held() is None
    assert honored(queue) is None


def test_site_pause_check_failure_continues_and_logs_only_the_type(queue, caplog):
    class Broken:
        def begin(self):
            raise RuntimeError('postgresql://user:secret@host/db')
    w = QueueWorker(Broken(), queue['state'], FakeClient())
    assert w.held() is None
    assert 'RuntimeError' in caplog.text and 'secret' not in caplog.text


def test_site_pause_answer_is_shared_for_the_ttl(queue, site_pause):
    site_pause(False)
    w = worker(queue)
    assert w.held() is None
    site_pause(True)
    assert w.held() is None  # still inside the TTL: no new DB read
    w.site_pause_ttl = 0
    assert w.held() == 'site_paused'


@pytest.mark.parametrize('local', [{'pause_reason': 'owner_paused'}, {'pause_reason': 'claude_errors'}])
def test_local_hold_wins_and_never_reads_or_confirms_the_site_flag(queue, site_pause, local):
    # Order matters: a stopped or paused worker must not stamp honored_at, or the
    # page would call a pause "confirmed" by a worker that is not running at all.
    site_pause(True)
    queue['state'].update_settings(**local)
    w = worker(queue)
    w.site_pause_ttl = 0
    assert w.held() in ('owner_paused', 'worker_paused')
    assert honored(queue) is None


def test_agent_key_is_the_shared_pausable_key():
    from myblog_shared_db.automation import GPT_WORKER_KEY, PAUSABLE_JOB_KEYS
    from scripts.gpt_queue_worker import AGENT_KEY
    assert AGENT_KEY == GPT_WORKER_KEY and AGENT_KEY in PAUSABLE_JOB_KEYS
