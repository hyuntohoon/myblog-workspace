#!/usr/bin/env python3
"""Queue run: short DB claims, one Claude translation at a time, guarded publication.

A run repeats one-item ticks until a FINAL outcome. The DB admission lock and claim UPDATE
remain the authority on which work runs; `worker.lock` keeps starts from overlapping.
The model is Claude Sonnet through the owner's subscription (scripts/claude_client.py), behind
the shared subscription guard, which is asked before any claim. What a failed call does to
the claim and the worker is the refusal and failure table of
docs/rfcs/FEAT-lyrics-sonnet-local.md. A refusal cannot be undone, so REFUSAL_PAUSE of them
in a row pause the worker; so do CLI_ERROR_PAUSE unrecognised CLI errors in a row, and
`invalid_pause` unusable outputs with no usable one between them (a systematic format
failure would otherwise work through the whole queue).
A temporary error ends the run, so an outage costs one attempt per scheduled start.
Heartbeats (FEAT-automation-admin 2e, `automation_heartbeats`): a run writes at its end, and
also every HEARTBEAT_SECONDS while it makes progress; a start that runs nothing (stopped,
paused) writes at most every IDLE_HEARTBEAT_SECONDS.
Site pause (FEAT-automation-admin 3b, `automation_controls`): the owner's page can pause this
agent. It is checked with the local switches before every claim and every inference; a claim
it interrupts is released with its attempt refunded, never cancelled. A site-paused start still
runs to its end and writes the 'finished' heartbeat, so it is not throttled like an idle start.
The local switches are checked first: a stopped worker never reads (or confirms) the site
flag, and the page reads that together with the heartbeat's `enabled`.
"""
from __future__ import annotations

import argparse
import logging
import sys
import threading
import time
from collections import Counter
from datetime import datetime, timezone
from logging.handlers import RotatingFileHandler
from pathlib import Path
from uuid import UUID

ROOT = Path(__file__).resolve().parents[1]
for path in (ROOT, ROOT / 'myblog_backend', ROOT / 'myblog_shared_db' / 'src'):
    sys.path.insert(0, str(path))

from fastapi import HTTPException
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session
from myblog_shared_db.llm.subscription_guard import LLMSubscriptionCooldown, ensure_subscription_available
from myblog_shared_db.lyrics_demand import LyricsDemandStore, StaleDiscovery
from scripts import automation_heartbeat
from scripts.claude_client import DEFAULT_BINARY, ClaudeClient, ClaudeError
from scripts.gpt_translation_store import (GPTTranslationStore, SourceStopped, VERSIONS, _source,
                                           validate_segments)
from scripts.local_state import DEFAULT_DIR, DEFAULT_INVALID_PAUSE, LocalState

log = logging.getLogger(__name__)
REFUSAL_PAUSE = 5
CLI_ERROR_PAUSE = 3
# A run stops claiming after any of these.
FINAL = frozenset({'idle', 'scan_wrap', 'daily_budget', 'owner_paused', 'worker_paused', 'site_paused', 'disabled',
                   'claude_throttled', 'claude_cooldown', 'lease_too_short', 'temporary_error', 'model_changed',
                   'claude_cli_missing', 'claude_signed_out', 'claude_account_rejected', 'claude_unknown_model'})
USAGE_FIELDS = ('input_tokens', 'cached_input_tokens', 'output_tokens', 'reasoning_tokens')
AGENT_KEY = 'gpt-translate-poller'
# The page calls this agent stale after 15 min (2 × 60 s, minimum 15 min). A run beats on
# progress, so a run that hangs stops beating and shows stale.
HEARTBEAT_SECONDS = 120
IDLE_HEARTBEAT_SECONDS = 300
# One statement checks the owner's site pause and stamps that this agent honoured it, so the
# page can tell "paused and seen" from "paused, not yet seen". READ WRITE first: a pooler
# session can carry a leaked read-only default.
# The answer is reused for this long: a pause reaches a run within SITE_PAUSE_TTL, and a
# cursor pass over stopped rows does not add a DB round trip to every one.
SITE_PAUSE_TTL = 5.0
# clock_timestamp(): a stamp taken after a wait on the row lock must not predate the
# owner's changed_at, or a real skip would read as "not yet confirmed".
SITE_PAUSE = text("UPDATE automation_controls SET honored_at=clock_timestamp() WHERE job_key=:key AND paused RETURNING job_key")
LIVE = """NOT j.cancelled AND EXISTS (SELECT 1 FROM lyrics_album_demands d
JOIN lyrics_discovery_scopes s ON s.id=d.scope_id AND s.active WHERE d.job_id=j.id)"""
# Stable composite keys + persistent cursor keep a poison row from monopolizing scans.
CANDIDATES = f"""
WITH candidates AS (
 SELECT 'lyrics:' || t.id::text AS key, t.spotify_id, 'lyrics' AS kind,
 NULL::bigint AS annotation_id, true AS manual_requested, NULL::uuid AS job_id,
 t.id AS track_id FROM tracks t JOIN track_lyrics_translations x ON x.track_id=t.id
 WHERE x.status='requested'
 UNION ALL
 SELECT 'album:' || lat.job_id::text || ':' || lat.track_id::text,
 t.spotify_id, 'lyrics', NULL::bigint, false, lat.job_id, lat.track_id
 FROM lyrics_album_tracks lat JOIN lyrics_album_jobs j ON j.id=lat.job_id
 JOIN tracks t ON t.id=lat.track_id JOIN track_lyrics l ON l.track_id=t.id
 WHERE {LIVE} AND lat.source_state IN ('source_pending','linked')
 AND (lat.next_attempt_at IS NULL OR lat.next_attempt_at<=now())
 AND l.match_status='matched' AND (length(coalesce(l.lyric_plain,''))>0 OR length(coalesce(l.lyric_synced,''))>0)
 UNION ALL
 SELECT 'genius:' || a.genius_annotation_id::text, t.spotify_id, 'genius',
 a.genius_annotation_id, true, NULL::uuid, t.id
 FROM track_genius_annotations a JOIN tracks t ON t.id=a.track_id
 JOIN track_genius_songs g ON g.track_id=a.track_id
 WHERE a.translation_status='pending' AND g.match_status='matched'
 AND btrim(coalesce(a.body_source,''))<>''
) SELECT * FROM candidates WHERE key>:cursor AND spotify_id IS NOT NULL ORDER BY key LIMIT 30
"""
# The owner's explicit track requests, oldest first. Their 'lyrics:' keys sort after every
# 'album:' and 'genius:' key, so the cursor alone reaches them only at the end of a lap.
REQUESTS = """
SELECT 'lyrics:' || t.id::text AS key, t.spotify_id, 'lyrics' AS kind,
 NULL::bigint AS annotation_id, true AS manual_requested, NULL::uuid AS job_id,
 t.id AS track_id, x.requested_at::text AS requested_at
 FROM tracks t JOIN track_lyrics_translations x ON x.track_id=t.id
 WHERE x.status='requested' AND t.spotify_id IS NOT NULL ORDER BY x.requested_at, t.id
"""


def bind_album(db, row):
    """Job -> work lock order, committed separately BEFORE inference admission."""
    store = LyricsDemandStore(db.connection())
    snapshot = store.track_snapshot(row['job_id'], row['track_id'])
    active = db.execute(text(f'SELECT ({LIVE}) FROM lyrics_album_jobs j WHERE j.id=:id'),
                        {'id': row['job_id']}).scalar_one()
    if not active:
        raise StaleDiscovery('Album demand was withdrawn')
    source, fingerprint, _ = _source(db, row['track_id'], 'lyrics', lock=True)
    existing = db.execute(text('SELECT * FROM track_lyrics_translations WHERE track_id=:id'),
                          {'id': row['track_id']}).mappings().one_or_none()
    chars = [c for s in source for c in s['text'] if c.isalpha()]
    reason = None
    if existing and existing['status'] == 'done':
        if existing['origin'] == 'manual':
            reason = 'manual_translation'
        elif existing['source_fingerprint'] == fingerprint and existing['segments']:
            reason = 'already_translated'
    if chars and sum('\uac00' <= c <= '\ud7a3' for c in chars) / len(chars) >= .5:
        reason = 'already_korean'
    expected = dict(expected_work_id=snapshot['work_id'], expected_source_revision=snapshot['source_revision'])
    if reason:
        store.set_source_state(row['job_id'], row['track_id'], 'not_required', reason, **expected)
        return False
    store.ensure_work(row['job_id'], row['track_id'], fingerprint, 'ko', VERSIONS['lyrics'], **expected)
    return True


def daily_cap(settings):
    """None is "no cap"; a value that is not a number admits nothing."""
    cap = settings.get('daily_cap')
    return cap if cap is None or type(cap) is int else 0


def invalid_pause(settings):
    """A value that is not a positive number means the default: the pause cannot be lost."""
    limit = settings.get('invalid_pause')
    return limit if type(limit) is int and limit > 0 else DEFAULT_INVALID_PAUSE


def _mismatch(source, segments, check):
    """Why a parsed answer does not fit its source: the check's own message and line counts."""
    pairs = list(zip(source, segments))
    omitted = sum(1 for o, t in pairs if o['text'] and not t['text_ko'].strip())
    filled = sum(1 for o, t in pairs if not o['text'] and t['text_ko'] != '')
    return f'{check}; returned={len(segments)} omitted_lines={omitted} filled_gaps={filled}'


class QueueWorker:
    def __init__(self, engine, state, client, clock=time.time, heartbeat=None,
                 preflight=ensure_subscription_available):
        self.engine, self.state, self.client, self.clock = engine, state, client, clock
        self.heartbeat, self.preflight = heartbeat, preflight
        self.store = GPTTranslationStore(daily_cap(state.settings()))
        self._site_lock = threading.Lock()
        self._site = (None, False)  # (monotonic time of the last read, paused)
        self.site_pause_ttl = SITE_PAUSE_TTL

    def held(self, settings=None):
        """Why no new claim may start now, or None."""
        settings = settings if settings is not None else self.state.settings()
        if settings.get('pause_reason'):
            return 'owner_paused' if settings['pause_reason'] == 'owner_paused' else 'worker_paused'
        if self.site_paused():
            return 'site_paused'
        return None

    def site_paused(self):
        """The owner's pause from the automation page. A read failure means continue (fail-open):
        it is an operational switch, not an auth boundary, and a pause that did not apply stays
        visible on the page because `honored_at` does not advance."""
        with self._site_lock:
            read_at, paused = self._site
            if read_at is not None and time.monotonic() - read_at < self.site_pause_ttl:
                return paused
            try:
                with self.engine.begin() as connection:
                    connection.execute(text('SET TRANSACTION READ WRITE'))
                    connection.execute(text("SET LOCAL statement_timeout = '5s'"))
                    paused = connection.execute(SITE_PAUSE, {'key': AGENT_KEY}).first() is not None
            except Exception as error:
                # Only the type: driver messages can carry connection details.
                log.error('Translation site pause check failed (%s); continuing', type(error).__name__)
                paused = False
            self._site = (time.monotonic(), paused)
            return paused

    def run(self, model):
        outcomes = Counter()
        while True:
            # A run can last hours: re-read the switch, not only pause_reason.
            outcome = self.tick(model) if self.state.settings().get('enabled') else 'disabled'
            outcomes[outcome] += 1
            if self.heartbeat:
                self.heartbeat.maybe(lambda: heartbeat_fields(self.state, 'running', dict(outcomes), clock=self.clock))
            if outcome in FINAL:
                return dict(outcomes)

    def tick(self, model):
        held = self.held()
        if held:
            return held
        try:
            self.preflight()  # Before any claim: a known cooldown must not touch the queue.
        except LLMSubscriptionCooldown:
            return 'claude_cooldown'
        claimed = self._claim()
        if isinstance(claimed, str):
            return claimed
        return self._infer(model, *claimed)

    def _claim(self):
        """(row, claim, restore) or an outcome. ``restore`` gives a released source its turn back."""
        held = self.held()
        if held:
            return held
        # Re-read for every claim: a cap set during a long run must stop it.
        self.store.daily_cap = daily_cap(self.state.settings())
        scan = self.state.read('scan.json', {'cursor': ''})
        with Session(self.engine) as db:
            requested = list(db.execute(text(REQUESTS)).mappings())
            rows = list(db.execute(text(CANDIDATES), {'cursor': scan['cursor']}).mappings())
        # An owner's track request gets one attempt ahead of the backlog per requested_at;
        # after that it waits its turn in the cursor scan, so a poison request cannot
        # take every claim. Requests no longer pending (or re-requested) are forgotten.
        pending = {r['key']: r['requested_at'] for r in requested}
        tried = {k: v for k, v in scan.get('requests', {}).items() if pending.get(k) == v}
        for row in requested:
            if row['key'] in tried:
                continue
            tried[row['key']] = row['requested_at']
            scan['requests'] = tried
            self.state.write('scan.json', scan)

            def restore_priority(key=row['key']):
                current = self.state.read('scan.json', {'cursor': ''})
                current.get('requests', {}).pop(key, None)
                self.state.write('scan.json', current)

            admitted = self._admit(row)
            if admitted == 'daily_budget':
                # No budget is not this request's failure: it keeps its priority attempt.
                restore_priority()
            if isinstance(admitted, str):
                return admitted
            if admitted is not None:
                return (*admitted, restore_priority)
        if not rows and scan['cursor']:
            scan['cursor'] = ''
            self.state.write('scan.json', scan)
            return 'scan_wrap'
        for row in rows:
            previous = scan['cursor']
            scan['cursor'] = row['key']
            self.state.write('scan.json', scan)

            def restore_cursor(previous=previous):
                current = self.state.read('scan.json', {'cursor': ''})
                current['cursor'] = previous
                self.state.write('scan.json', current)

            admitted = self._admit(row)
            if admitted == 'daily_budget':
                # The cursor stays before this row: a budget refusal says nothing about
                # the row, and moving on would skip every row the exhausted day touches.
                restore_cursor()
            if isinstance(admitted, str):
                return admitted
            if admitted is not None:
                return (*admitted, restore_cursor)
        return 'idle' if not rows else 'scanned'

    def _admit(self, row):
        """(row, claim) when ready, 'daily_budget' on a budget refusal, None to move on."""
        try:
            if row['job_id']:
                with Session(self.engine) as db:
                    needed = bind_album(db, row)
                    db.commit()
                if not needed:
                    return None
            with Session(self.engine) as db:
                claim = self.store.prepare(db, row['spotify_id'], row['kind'], row['annotation_id'],
                                           manual_requested=row['manual_requested'])
                db.commit()
        except StaleDiscovery:
            return None
        except SourceStopped:
            self._fail_stopped_request(row)
            return None
        except HTTPException as error:
            if error.status_code == 429:
                return 'daily_budget'
            if error.status_code not in (404, 409, 422):
                raise
            return None
        if claim['status'] != 'ready':
            # Korean explicit requests need a visible terminal status; never inference.
            if row['manual_requested'] and row['kind'] == 'lyrics' and claim.get('reason') == 'already_korean':
                with self.engine.begin() as connection:
                    connection.execute(text("""UPDATE track_lyrics_translations SET status='failed',
                        error='korean_source',updated_at=now() WHERE track_id=:id AND status='requested'"""), {'id': row['track_id']})
            return None
        return row, claim

    def _fail_stopped_request(self, row):
        """A manual request whose source is stopped must not stay `requested` for ever."""
        if not (row['manual_requested'] and row['kind'] == 'lyrics'):
            return
        try:
            with Session(self.engine) as db:
                self.store.fail_stopped_request(db, row['track_id'])
                db.commit()
        except Exception as error:
            # The next scan finds the source stopped again and marks it then.
            log.warning('Stopped request not marked (%s)', type(error).__name__)

    def _release(self, claim, reason, *, refund):
        try:
            with Session(self.engine) as db:
                self.store.fail(db, UUID(claim['work_id']), UUID(claim['claim_token']), reason, refund=refund)
                db.commit()
            return True
        except Exception as error:
            log.warning('Claim cleanup unavailable (%s); lease will expire', type(error).__name__)
            return False

    def _infer(self, model, row, claim, restore=None):
        claimed_at = time.monotonic()
        # A stop from the control command takes effect before a new inference starts.
        controls = self.state.settings()
        held = self.held(controls)
        expected = controls.get('model')
        if held or (expected and expected != model):
            # A stop, a pause or a changed model says nothing about the source, and no
            # inference ran: the claim goes back with its attempt and its turn.
            self._release(claim, 'claim_released', refund=True)
            if restore:
                restore()
            return held or 'model_changed'
        # No DB connection/transaction remains open at this point.
        try:
            segments, actual_model, usage = self.client.translate(claim, model, claimed_at=claimed_at, held=self.held)
            try:
                validate_segments(claim['segments'], segments)
            except HTTPException as error:
                raise ClaudeError('invalid', 'invalid_output',
                                  _mismatch(claim['segments'], segments, error.detail)) from None
        except ClaudeError as error:
            return self._failed(row, claim, error, restore)
        self._note_answer()
        # Only a usable output ends this streak; a refusal or an error does not.
        if self.state.settings().get('invalid_streak'):
            self.state.update_settings(invalid_streak=0)
        self.record_usage(actual_model, usage)
        try:
            with Session(self.engine) as db:
                result = self.store.submit(db, UUID(claim['work_id']), UUID(claim['claim_token']),
                                           segments, row['annotation_id'], model=actual_model)
                db.commit()
            return result['status']
        except HTTPException:
            # Source/claim/edit races never publish. Stop this version, not the whole queue.
            self._release(claim, 'superseded_result', refund=False)
            return 'superseded_result'

    def _failed(self, row, claim, error, restore):
        """Apply one row of the refusal and failure table."""
        detail = ''
        if error.kind == 'invalid':
            detail = (f" kind={row.get('kind')} source_lines={len(claim.get('segments') or [])}"
                      f" [{error.detail or 'no_detail'}]")
        log.warning('Claude translation not completed (%s: %s)%s', error.kind, error.reason, detail)
        if error.kind in ('fatal', 'released'):
            if error.kind == 'fatal':
                # A pause MUST stop consumption even when DB cleanup fails.
                self.pause(error.reason)
            self._release(claim, error.reason, refund=True)
            if restore:
                restore()
            return error.reason
        outcome = error.reason if error.kind != 'unknown' else 'temporary_error'
        if error.kind == 'refused':
            self._streak('refusal_streak', REFUSAL_PAUSE, 'refusal_streak', reset=('error_streak',))
        elif error.kind == 'invalid':
            self._note_answer()
            self._streak('invalid_streak', invalid_pause(self.state.settings()), 'invalid_streak')
        elif error.kind == 'unknown':
            self._streak('error_streak', CLI_ERROR_PAUSE, 'claude_errors')
        if self._release(claim, outcome, refund=False):
            self._fail_stopped_request(row)
        return outcome

    def pause(self, reason):
        self.state.update_settings(enabled=False, pause_reason=reason)

    def _streak(self, key, limit, pause_reason, reset=()):
        count = self.state.settings().get(key, 0) + 1
        self.state.update_settings(**{key: count}, **dict.fromkeys(reset, 0))
        if count >= limit:
            log.warning('Worker paused after %d in a row (%s)', count, pause_reason)
            self.pause(pause_reason)

    def _note_answer(self):
        """The model answered without refusing: both streaks end."""
        settings = self.state.settings()
        if settings.get('refusal_streak') or settings.get('error_streak'):
            self.state.update_settings(refusal_streak=0, error_streak=0)

    def record_usage(self, model, usage):
        """Per-request log line plus a UTC-daily total in usage.json; never fails the item."""
        try:
            log.info('Claude usage model=%s input=%d cached=%d output=%d reasoning=%d',
                     model, *(usage[k] for k in USAGE_FIELDS))
            day = datetime.fromtimestamp(self.clock(), timezone.utc).date().isoformat()
            with self.state.lock('usage.lock'):
                daily = self.state.read('usage.json', {})
                totals = daily.setdefault(day, dict.fromkeys(('requests',) + USAGE_FIELDS, 0))
                totals['requests'] += 1
                for key in USAGE_FIELDS:
                    totals[key] += usage[key]
                self.state.write('usage.json', daily)
        except Exception as error:
            log.warning('Claude usage record unavailable (%s)', type(error).__name__)


def heartbeat_fields(state, phase, outcomes=None, error=None, clock=time.time):
    """Row fields from the worker's own files: codes, counts and model only — no credentials."""
    settings = state.settings()
    day = datetime.fromtimestamp(clock(), timezone.utc).date().isoformat()
    try:
        usage = state.read('usage.json', {}).get(day, {})
    except Exception:
        usage = {}
    counts = {automation_heartbeat.code(k): int(v) for k, v in (outcomes or {}).items()}
    pause = settings.get('pause_reason')
    if error is not None:
        last = f'error {type(error).__name__}'
    elif phase == 'finished':
        last = automation_heartbeat.counts_summary(counts)
    elif phase == 'running':
        last = 'running: ' + automation_heartbeat.counts_summary(counts)
    elif pause:
        last = 'paused: ' + automation_heartbeat.code(pause)
    else:
        last = phase
    details = {
        'phase': phase,
        'model': str(settings.get('model') or '')[:64] or None,
        'daily_cap': settings.get('daily_cap'),
        'parallel': 1,
        'outcomes': counts,
        'pause_reason': automation_heartbeat.code(pause) if pause else None,
        'usage_day_utc': day,
        'usage_today': {k: int(usage.get(k, 0)) for k in ('requests',) + USAGE_FIELDS},
        'engine': 'claude',
    }
    return dict(enabled=bool(settings.get('enabled')), last_outcome=last, details=details)


def idle_heartbeat(state, phase, clock=time.time):
    """A start that runs nothing still proves the agent is loaded; throttled across starts."""
    try:
        last = state.read('heartbeat.json', {}).get('at', 0)
        if clock() - last < IDLE_HEARTBEAT_SECONDS:
            return False
        if automation_heartbeat.write(automation_heartbeat.database_url(), AGENT_KEY,
                                      **heartbeat_fields(state, phase, clock=clock)):
            state.write('heartbeat.json', {'at': clock()})
            return True
    except Exception as error:
        log.warning('Translation idle heartbeat unavailable (%s)', type(error).__name__)
    return False


def configure_logging(directory):
    """Task Scheduler does not redirect output, so the worker writes its own log file."""
    handlers = [RotatingFileHandler(directory / 'worker.log', maxBytes=1_000_000, backupCount=3,
                                    encoding='utf-8', delay=True)]
    if sys.stderr is not None:  # None under pythonw.
        handlers.append(logging.StreamHandler())
    root = logging.getLogger()
    for handler in handlers:
        handler.setFormatter(logging.Formatter('%(asctime)s %(levelname)s %(message)s'))
        root.addHandler(handler)
    root.setLevel(logging.INFO)
    return handlers


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--state-dir', type=Path, default=DEFAULT_DIR)
    parser.add_argument('--smoke', action='store_true', help='One owner-authorized queue tick while the worker stays disabled')
    args = parser.parse_args(argv)
    state = LocalState(args.state_dir)
    handlers = configure_logging(state.directory)
    try:
        return run_once(state, args.smoke)
    finally:
        for handler in handlers:
            logging.getLogger().removeHandler(handler)
            handler.close()


def run_once(state, smoke):
    beat = None
    try:
        with state.lock('worker.lock', blocking=False):
            settings = state.settings()
            if not smoke and not settings.get('enabled'):
                idle_heartbeat(state, 'stopped')
                return 0
            url = automation_heartbeat.database_url()
            beat = automation_heartbeat.Heartbeat(url, AGENT_KEY, HEARTBEAT_SECONDS)
            engine = create_engine(url.replace('postgresql://', 'postgresql+psycopg://', 1),
                                   pool_pre_ping=True, connect_args={'connect_timeout': 30})
            try:
                workdir = state.directory / 'claude-cwd'  # empty: no project context for the CLI
                workdir.mkdir(mode=0o700, exist_ok=True)
                client = ClaudeClient(Path(settings.get('binary') or DEFAULT_BINARY), workdir)
                worker = QueueWorker(engine, state, client, heartbeat=beat)
                # A smoke stays one owner-authorized item.
                model = settings['model']
                outcomes = {worker.tick(model): 1} if smoke else worker.run(model)
                state.write('status.json', {'outcomes': outcomes})
                log.info('Translation queue run: %s', outcomes)
                beat.force(lambda: heartbeat_fields(state, 'finished', outcomes))
            finally:
                engine.dispose()
    except BlockingIOError:
        return 0  # Another start holds worker.lock; that run writes the heartbeat.
    except Exception as error:
        # Credential/DB library exception text can include secrets; log only the type.
        log.error('Translation queue tick stopped (%s)', type(error).__name__)
        if beat is not None:
            beat.force(lambda: heartbeat_fields(state, 'error', error=error))
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
