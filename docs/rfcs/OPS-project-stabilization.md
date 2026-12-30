# OPS-project-stabilization: reconcile progress, repair lyrics reliability, validate real use

- **Status**: in-progress (Step 2A) — owner approved in-session 2026-09-30; Step 1 delivered; Step 2A's rollback part deployed, real-device gate open
- **Owner**: site owner
- **Created**: 2026-09-28 (rebuilt on `main` 2026-09-30 after the Step 5 post-delivery audit, ws #1013)
- **Plan row**: `docs/plan.md` → OPS-project-stabilization
- **Priority**: first planned priority; home-entry and next-track lyrics are the first runtime fix.
- **Authorization**: accepted by the owner in-session on 2026-09-30, which authorized Step 1.
  Promoted to `in-progress` by the owner in-session on 2026-09-30, authorizing Step 2A. Each later
  step is still a separate session/PR; recurring-spend activation (Step 2C) remains an explicit
  owner decision.

---

## Goal

Reconcile progress documentation, repair the known lyrics reliability and operational gaps, then
inspect real user journeys before selecting further product work.

Homepage playback discovery and automatic next-track lyrics must satisfy the owner's existing
requirements. A completed deployment must not stand in for a working user journey.

## Non-goals

- New playback providers, YouTube Milestone B, AI authoring, recommendations or a Buckit redesign.
- Broad architecture/security rewrites or dependency upgrades.
- Catalog-wide translation runs or blanket replay of failed work.
- Publishing reviews, modifying personal collections or reconnecting accounts merely to create test
  evidence.
- Automatically promoting existing RFC lifecycle states.

## Current state

### Evidence baseline

The analysis read these revisions on 2026-09-28:

| Repository | Revision |
|---|---|
| `myblog-workspace` | `bd044c4d75df96ddf710d8cac5d63c2ebf48ed24` |
| `myblog_front` | `757b37b506f97db54c2ef5c791128a077b1449c7` |
| `myblog_backend` | `0e2014af` |
| `myblog_music` | `2c7d791f` |
| `myblog_worker` | `e29b6693` |

`myblog_shared_db` was **not** inspected; direct access was unavailable. Nothing below is a claim
about it.

Re-checked 2026-09-29 while writing this RFC: workspace, frontend and worker `main` were still at the
revisions above; backend and music were not re-read. That re-check corrected one finding (Worker
transaction boundary, below). These are dated source findings, not proof of deployed behavior —
recheck the current source before carrying any of them into an implementation step.

**Rebuilt 2026-09-30** on workspace `9318958`. Between the first draft and this rebuild, workspace
#1008–#1013 recorded Step 5's delivery and then withdrew its "production-verified" claim in a
read-only *Post-delivery audit (2026-09-30)* in `FEAT-lyrics-listening-experience.md`. That audit is
this RFC's evidence baseline for Steps 2C and 2D; its figures are not restated here beyond what a step
needs. Service `main` at the rebuild: frontend `757b37b`, worker `e29b669`, backend `0e2014a`, music
`2c7d791`, shared_db `98875c8`. Frontend and worker are the revisions findings A–C and finding 4 were
read at, so those findings stand unchanged. Worker `4d4c181` was re-compared against `e29b669` on
2026-09-30: the three non-test files show no diff and the real-DB test is still absent (finding 4
confirmed). **That last clause was wrong** — the test was looked for at `tests/`, and it lives at
`tests/integration/`; corrected 2026-10-01 under finding 4 and Step 2B.

### Evidence classes

Every finding below is labelled with one of:

1. **Owner-reported** — symptom observed by the owner in the deployed site.
2. **Source-confirmed** — behavior read from the cited source revision.
3. **Isolated reproduction** — the cited logic blocks executed outside the app.
4. **Unverified** — authenticated production behavior nobody has observed or captured.

### Owner requirements and reports

The owner's requirements, repeated several times:

1. Arriving on the homepage with music already playing discovers the current song and makes its
   lyrics directly accessible.
2. No profile → overview → playback bar → lyrics path, and no queue visit, is required.
3. While the lyrics screen stays open, it switches to the next song's lyrics when playback moves on.
4. It does not keep refreshing the previous song, and does not require closing and reopening the
   viewer.

This is not a new requirement. `FEAT-lyrics-listening-experience` D6 already says *"Site/home entry
should discover ongoing playback and expose lyrics immediately"* and *"Do not require a dashboard
visit or opening the queue first."* It is incomplete acceptance and reliability work on an existing
requirement.

**Owner-reported (2026-09-28):**

- Homepage direct lyrics access still does not work as requested.
- Visiting the profile makes the lyrics entry available, but updates are slow.
- With lyrics open when the next song starts, the viewer refreshes the old song instead of showing
  the new one.

The failed request in the owner's browser was **not captured** (Unverified). The source findings
below explain the symptoms; they do not prove which path fired for the owner.

### A. Homepage discovery and delayed updates (Source-confirmed)

1. `src/components/member/playback/GlobalPlaybackBar.tsx` — the bar renders only when
   `currentItemId != null || external != null`. With no discovered track, the lyrics entry
   disappears together with the bar.
2. `src/lib/playback/lifecycle.ts` — reads happen on `astro:page-load`, `visibilitychange`,
   `pageshow` and `focus`. Nothing observes external Spotify changes between those events, and an
   initial failure has no bounded autonomous recovery while the user stays on the page.
3. `src/lib/playback/session.ts` — `adoptLive()` can discover external playback without
   establishing the state `scheduleBoundaryCheck()` requires (`current.isOwner`,
   `current.rung === 'remote'`, `current.playing`). Opening home during externally initiated
   playback therefore does not necessarily arm next-song confirmation. An external mid-track skip is
   a separate case: waiting for the old song's estimated end cannot detect it promptly.
4. `syncFromLive()` passes `Promise.all([prefetchUris(...), resolveCapability()])` into
   `adoptLive()`, so current-song display can wait for queue URI prefetch and capability resolution
   that it does not need.
5. `src/components/member/playback/playbackEntryActions.ts` — `openPlaybackLyrics` uses stored track
   identity rather than a fresh provider observation, so stale playback state can open stale lyrics.
6. `src/components/member/NowPlaying.tsx` — the profile entry performs another live read; its
   fallback is the worker-written snapshot, and an unsuccessful live read keeps old data. This does
   **not** mean playback always lags by an hour: a successful direct Spotify read replaces the
   fallback.

### B. Open viewer reverts from the next song to the previous one

`src/components/member/lyrics/LyricsViewer.tsx` (Source-confirmed):

1. The viewer and the shared `playbackSession` both identify song A.
2. The viewer's `refresh()` reads Spotify directly and receives song B.
3. `refresh()` sets the viewer's local `trackId` to B but does not publish that observation into
   `playbackSession`.
4. The session-adoption effect depends on local `trackId`, so it re-runs.
5. That effect trusts `playbackSession.currentSpotifyTrackId()`, still A ("session-confirmed
   identity beats a viewer-local guess").
6. It sets the viewer back to A.

**Isolated reproduction** — the refresh and adoption logic blocks were executed in isolation:

| Provider | Shared session identity | Viewer |
|---|---|---|
| B | A (stale) | A → B → **A** |
| B | null | A → B |
| B | B | A → B |

This is a deterministic source-logic reproduction. It is **not** a mounted React test, an
authenticated browser reproduction, or live Spotify verification. It does not show that natural
completion, an external-app skip and the in-viewer next button all reach this path — those remain
separate acceptance cases in Step 2A.

### C. Additional automatic-transition gaps (Source-confirmed)

1. The viewer's end detection is coupled to the timed lyric-line scheduler.
2. That scheduler exits on `!trackable || suspended || !playing || n === 0`.
3. Plain, missing or failed lyrics, or manual browsing, can therefore disable this end-detection
   path.
4. The end read uses a `duration + 1500 ms` threshold (`END_GRACE_MS`) and a one-shot guard.
5. An unavailable, idle or still-old-track response near the end does not guarantee another
   confirming read.

### D. Why the earlier Step 1 completion does not close these defects

`FEAT-lyrics-listening-experience` Step 1 recorded completion, but:

- local verification used deterministic fixtures and recovery on a *later* return;
- the live-media record primarily validated lyrics after a *site-initiated* queue play;
- a passing deployment, or clicking lyrics after local playback, does not establish the requested
  cold-home / external-playback journey.

Speculative cache-clearing or relogin advice is not a substitute for this diagnosis.

### E. Playback-polling rule attribution (Source-confirmed, corrected 2026-09-29)

The frontend's no-polling rule is cited in code comments as **D28** (`LyricsViewer.tsx`,
`NowPlaying.tsx`, `playback.api.ts`, `queue.api.ts`: "never polled (D28)"). The only D28 in the
workspace documents is `FEAT-member-dashboard` D28 (archived), which records the **privacy posture**
of the listening GETs and the removal of `progress_ms`/`duration_ms` from `now-playing`; it does
not itself state a polling ban. Step 2A must locate the actual owning record of the no-polling rule
(or record that it exists only as a code-level convention) before reconciling it — and must not
introduce an interval without that reconciliation.

**Located 2026-10-01 (home-discovery part of Step 2A).** No single record owns it. "D28 — no
polling" is a convention carried forward by every playback RFC since `FEAT-member-player`
(`FEAT-playback-bucket-player` lists it as "D28 — no polling, ever | member-player | Retained";
`ARCH-global-playback-experience` "carried from `FEAT-member-player`"). The closest it has to an
owning statement is:

- the **permitted-trigger list** in `ARCH-playback-authority-convergence` (non-goals): *SDK push,
  `MYBLOG_PLAYBACK_CHANGED`, `visibilitychange`, a natural track boundary, a bounded confirmation
  burst, an explicit refresh* — "no new polling loop anywhere";
- the **owner's own statement** in `FEAT-lyrics-sync-precision` (2026-08-01): periodic re-sync is
  wrong, only *events* invalidate an anchor; adaptive polling was dropped.

**Reconciliation for the discovery retry.** Front #448 adds one trigger that is on neither list:
after a read that **failed** for a reason asking again can fix (network, timeout, 5xx, token-route
error — not 401/403/429), while nothing is known to be playing and the page is visible, the session
reads again at +2 s, +5 s and +15 s, then stops and says so. It is a bounded burst keyed to a failed
read, as the confirmation bursts are keyed to a command or a boundary: it never starts from a
successful answer (`idle` included), it is finite (≤ 3 extra reads per lifecycle event), and the
next read is again 1:1 with a lifecycle event or a press. It is **not** an observation mechanism
for playback that was read successfully — an external skip remains undetected until the next event,
and that question stays OQ2.

**Owning record of the exception (2026-10-01, OQ2 resolved).** Since no single record owned the
no-polling rule, this paragraph owns its one exception. The rule itself is unchanged everywhere
else: no surface polls playback, and the permitted-trigger list above still governs.

*The exception.* While the lyrics viewer is open — and, since 2026-10-06, while the global bar
shows a song — `playbackSession` reads `GET /v1/me/player` every
**10 s** (`EXTERNAL_WATCH_INTERVAL_MS`). A timer exists only while all of these hold: a surface
asked for the watch (the open lyrics viewer, or the global bar while it shows a song — one
ref-counted timer however many surfaces ask); the page is visible; this tab may adopt
(the owner tab, or any tab while nobody owns playback); a track is known; the audio is not this
tab's in-page SDK device (which pushes); the provider is Spotify.

*Why it does not contradict the owner's 2026-08-01 statement.* That decision was about the sync
**anchor** — "싱크는 한번 맞으면 안 바뀌는게 맞아", drift ≈ 10 ms per track, so only events invalidate
it. It still holds: a read that agrees with the session changes nothing (no patch, no re-anchor, no
re-render). The watch exists because some events never reach a visible tab — a skip, seek or pause
made in another Spotify client — and it re-anchors only when it observes one: another track, a
play/pause flip, or a position more than 2 s from where the clock says it should be. The same RFC
recorded exactly this gap as "Residual gap, accepted … Widening this would require polling";
the owner has now widened it.

*Bounds.* A paused track is watched for 5 minutes, then left until the next event (owner confirmed
in-session: without it a phone pause is seen and the phone resume never is). 401/403/429, or three
failures in a row, stop it until some other read gets an answer. One `idle` read is not adopted; it
goes to the boundary burst. Cost: ≈ 24 reads per 4-minute song per open, visible viewer, against 1
before.

*Not covered, by decision.* A mirror tab; playback that starts from nothing while the session is
idle. Adding a watcher surface, or changing the interval, is a change to this record.

*Second surface (owner decision 2026-10-06, after the real-device gate).* The owner reported on
the device that the home bar does not follow playback in real time: the bar alone was not
watched, so a phone skip reached it only at the next lifecycle event or the old song's estimated
end. Offered: the bar on the same 10 s watch, the bar at 30 s, or no change. Owner chose **the
bar at 10 s, same conditions**. The watch stays one ref-counted timer, so a bar and a viewer
open together still read once per interval. Cost: ≈ 6 reads a minute per visible reader tab
showing a song, against the viewer's ≈ 6 before only while it was open; the device run measured
0 429s at that rate for the viewer (Step 2A record, 2026-10-06).

*Desktop signal and the mini window (owner decision 2026-12-24).* The owner asked for faster
detection of the current song. Offered: a signal from Windows in the Buckit Mini desktop app, a
faster interval, or no change. Owner chose **the signal, together with a fix for the mini window's
idle loop**. The 10 s interval is unchanged everywhere.

- *New permitted trigger.* The desktop app dispatches `buckit:media-changed` when Windows reports
  that the Spotify app on that PC changed track or play state. It has no payload: Windows knows no
  Spotify track id, so the page still reads `GET /v1/me/player` and adopts only a change. A read
  that agrees with the session is repeated at +0.6 s, +1.5 s and +3 s, then stops. A newer signal
  replaces the reads of the one before. No read is made within 2 s of a local command, whose own
  signal could otherwise bring back the state the press just left, nor in the last 12 s of a queue
  row (Spotify's longest crossfade): the boundary check reads there, so the finished row is still
  removed. A phone is not visible to Windows, and a seek raises no signal; the 10 s watch still
  covers both.
- *The mini window is a third watching surface.* It had its own loop since `FEAT-mini-player`
  that this record did not list: a read every 5 s whenever nothing was playing, with no pause limit
  and no stop on a 429. It now uses the shared watch with `whileIdle`: 10 s while playing, 5 s while
  paused or idle with no 5-minute limit, and one read a minute after a stop (401/403/429 or three
  failures) until Spotify answers. A mini window that is a mirror tab asks the owner tab
  instead, every 5 s, and the once-a-minute limit does not apply there.
- *Rejected.* A fixed 2–3 s interval (3–5 times the requests, and a single 429 stops the watch), a
  faster interval after a change (the first skip waits as long as before), and showing Windows' own
  title directly (no track id for lyrics, likes or the catalog).

### Other stabilization findings

1. **Progress documents disagree — partly resolved 2026-09-30.** Workspace #1013 corrected the
   `FEAT-lyrics-listening-experience` header, execution-state line and Open questions table (OQ2–4
   now read *resolved 2026-09-13*), and the plan row now says Steps 1–4 complete, Step 5 deployed
   but not complete. Still stale: the `docs/rfcs/README.md` lyrics row ("Steps 4–5 automatic
   producers remain unimplemented"), which this PR only qualifies, and the Step 1 completion claim,
   which the owner's 2026-09-28 report reopens (Step 2A).
2. **Security follow-up tracking.** The lockfile work was completed as `SEC-system-hardening` Step 5
   follow-up 3 (2026-08-29). Follow-ups 4 (per-service shared_db pin invariants) and 5 (frontend
   Playwright golden E2E) have no completion evidence and are absent from the plan row's
   "What is still open" summary and from the RFC index.
3. **Recurring lyrics catalog refresh.** `worker/handler.py` nudges enumeration only when
   `due_count(...) > 0`. `due_count` covers incomplete registrations; `_REOPEN_STALE` runs inside the
   enumeration job the nudge would need to start. All-complete but stale registrations can
   therefore never restart. Worker #107 and the lyrics plan row record the unresolved cycle.
   Re-read 2026-09-30: `lyrics_artist_discographies` 34/34 `complete`, `last_complete_at`
   2026-09-19 03:58–04:00Z — unchanged since the 2026-09-20 reading and the 2026-09-30 audit.
4. **Worker transaction boundary — corrected 2026-09-29.** The handoff and the lyrics plan row say
   worker `4d4c1819471767301b0221b4514f917bbc1adc99` (*close collector transactions before provider
   waits*) was not on `main`. **The service change is on `main`**: the squash merge of worker #104
   (`4ece539`, 2026-09-09) contains the same `self.session.commit()` calls in
   `LyricsIncrementalService` and `LyricsReassessmentService`, and `git diff 4d4c181 e29b669` over
   both service files is empty. What is **not** on `main` is that commit's real-DB regression test,
   `tests/test_lyrics_transaction_boundary_db.py`. Deployment of the fix to the running Lambda was
   not checked (Unverified).
   **Corrected again 2026-10-01 (Step 2B): the test is on `main` too.** It was searched for at the
   path above; the file is `tests/integration/test_lyrics_transaction_boundary_db.py`, it arrived in
   the same #104 squash, and `git diff 4d4c181 e29b669` over it is empty. Nothing from `4d4c181`
   was ever missing from `main`. Deployment is now verified — see Step 2B's execution record.
5. **Residual counts — superseded by the 2026-09-30 audit.** The first draft carried one
   `album_not_in_catalog` job and 43 `failed` translations. The audit (items 1, 4, 5) and a read-only
   re-read on 2026-09-30 show a different picture:
   - **Back-catalogue ingestion gap.** 687 jobs wait on `album_not_in_catalog`: 686 from the `follow`
     origin (28 artists, all created 09-19) and the 1 `saved` job the first draft counted. Nothing
     sends an enumerated album missing from `albums` to album sync, so a follow translates only the
     ~35% of a discography the catalog already held. This is not a residual failure; it is a Step 5
     coverage gap, and fixing it is a spend decision (one Spotify catalog read per album, plus the
     translations that follow).
   - **Translation outage 09-27 → 09-30** from an expired `claude` CLI login.
     `subscription_guard.is_throttle_error` classifies a blank `claude exit 1:` as a throttle, so
     every claim logged "subscription throttled" and cooled down for 15 minutes. It recovered after
     the owner's `/login`. No spend is needed to fix the classification.
   - **Model copyright refusals.** `track_lyrics_translations` `failed` is 54 (was 43). Work rows
     re-claimed after `engine_validation: no JSON array in output:` refusals: 14 at the audit, 5
     still `running` on 2026-09-30. The refusal rate is unmeasured.
     **Corrected 2026-10-01 (Step 2C read):** the `failed` rows are not refusals. Of 52, 51 are
     `korean_source` (the legacy path's way of recording a Korean original) and 1 is a malformed
     JSON reply. The refusals live in `lyrics_translation_work`: 23 rows in `retryable_error`,
     every one at 9 attempts with an `engine_validation: no JSON array in output:` refusal text,
     against 1,433 `done` — 1.6% of work rows, still being retried.
   - **Step 5 verification list unmet.** The post-deploy member/follow/back-catalogue smoke was never
     run.
   - **`infra/lambda.tf` kill switches declared but unapplied.** Until a human `terraform apply`, the
     console value of `LYRICS_FOLLOW_DEMAND_ENABLED` is the only producer lever.
   The refresh estimate (34 registrations, ~42 provider pages per day) dates from 2026-09-20 and is
   not an approved budget.
6. **Product evidence.** The 2026-09-03 record reports 0 published reviews and 5 drafts. Long-form
   bucket notes existed for 7 albums, averaging 436 characters. Lack of long-form writing demand
   cannot be inferred from a 60-character rating-comment field or from zero published reviews alone.

Historical delivery records stay as they are; blanket completion claims about the home-entry and
next-track journeys are qualified, not deleted.

## Target state

- `plan.md`, the RFC index, RFC headers, execution summaries and decision tables agree, and each
  earlier discrepancy has a dated resolution or an explicit unknown.
- A connected member or the owner who opens the homepage while Spotify is already playing sees the
  current song and a direct lyrics entry, with bounded recovery from an initial failure.
- An open lyrics viewer moves to the next song and stays there, whatever triggered the change and
  whether or not the new song has timed lyrics.
- Worker collector transactions are proven closed across provider waits by a regression test that
  fails on the old shape.
- Stale-but-complete discography registrations can be refreshed, at a measured and owner-approved
  cadence, or the refresh is explicitly recorded as deferred.
- Residual failures are classified, and the next product investment is chosen from a dated
  user-journey report.

## Ownership

This RFC owns sequencing, priorities and cross-cutting evidence.

- `FEAT-lyrics-listening-experience` keeps its data/removal contracts and playback-policy decisions.
- `SEC-system-hardening` keeps its security delivery work.
- `FEAT-album-review-authoring` and `FEAT-youtube-playback-provider` keep their existing product
  gates.

Do not create duplicate implementations or silently transfer decisions between RFCs. Existing
P0/security incidents take precedence over every step here.

## Steps

**Execution order:** Step 1 → Step 2A → Step 2B → Step 2C → Step 2D → Step 3.

Each implementation leg is a separate verified session/PR under the current workspace rules. A
deferred recurring-spend decision must not block unrelated documentation or frontend repair.

### Step 1 — Reconcile progress documents

**Scope:**

- Recheck current repository heads and delivery evidence.
- Reconcile `plan.md`, the RFC index, execution summaries and decision tables.
- Correct the remaining lyrics stage summaries. The RFC header, execution-state line and OQ2–4 were
  done by workspace #1013; the `docs/rfcs/README.md` lyrics row is left.
- Qualify the previous lyrics Step 1 completion claim with the reopened home/next-track defects.
- Remove or qualify completed lockfile work; keep genuine residual dependency issues (for example,
  `myblog-shared-db` built on the runner from an unpinned build backend).
- Restore the missing security follow-ups 4 and 5 with their original ownership and order.
- Correct the multi-user Phase 4 and URL-migration descriptions without changing launch gates.
- Correct the stale "worker `4d4c181` sits unmerged" note (finding 4). This PR adds a dated
  correction beside it; Step 1 folds that correction into the note.
- Preserve dated history; put the current answer before superseded descriptions.
- Do not promote any RFC lifecycle Status.

**Deliverable:** a dated stabilization-progress report and consistent plan/RFC/index summaries.

**Verification:**

```
python3 -m unittest discover -s scripts/tests -p 'test_workspace_invariants.py'
python3 scripts/check_workspace_invariants.py \
  --backend-openapi <current backend openapi.json> \
  --music-openapi <current music openapi.json>
git diff --check
```

Plus applicable workspace CI, and a manual check of statuses, links, decisions, ownership and
remaining work.

**Exit:** each discrepancy has a dated resolution or an explicit unknown.

**Rollback:** revert the documentation change; historical evidence is retained.

#### Step 1 execution record — 2026-09-30

Delivered as one workspace PR after owner acceptance. Every item below was re-read on 2026-09-30,
not carried from the 2026-09-28 analysis.

**Repository heads** (`origin/main`, all equal to the handoff baseline): workspace `9ba84f6`,
backend `0e2014a`, frontend `757b37b`, music `2c7d791`, worker `e29b669`, shared_db `98875c8`.
`myblog_shared_db` was read this time (the 2026-09-28 baseline had not inspected it); the only
finding used below is the absence of any `ApiEngine` caller outside it.

| # | Discrepancy | Resolution (2026-09-30) |
|---|---|---|
| 1 | `docs/rfcs/README.md` lyrics row still led with "Steps 4–5 automatic producers remain unimplemented", qualified only by an appended note. | Row rewritten current-answer-first: Steps 1–4 production-verified, Step 5 deployed but not complete, home-entry/next-track reopened. The superseded summary is no longer restated; `git log` holds it. |
| 2 | Lyrics RFC Step 1 *Current state* said the retained observations "neither reopens Step 1". | Qualified: the owner's 2026-09-28 report reopens the home-entry and next-track journeys; the historical delivery record is kept unchanged. |
| 3 | `plan.md` lyrics row carried "worker `4d4c181` sits unmerged … Decide whether to PR it" beside a dated correction. | Folded into one current note: the service change is on `main` via #104 (`4ece539`); only the real-DB test is missing → Step 2B. No owner decision is pending on it. |
| 4 | `SEC-system-hardening` follow-ups 4 (per-service shared_db pin invariants) and 5 (frontend Playwright golden E2E) were in the RFC but absent from the plan row's open list and the RFC index. | Restored to both, in their original order and under `SEC-system-hardening` ownership; neither has started. Item 5 still waits for item 4. |
| 5 | `CHORE-dep-reproducibility` still asked to "add lockfiles" and replace a SHA dependency with a tag. | Qualified: lockfiles shipped as SEC Step 5 follow-up 3 (2026-08-29; `requirements.lock` present on backend, music and worker `main`), and SHA pins are now the convention (shared_db tags were abandoned). Residuals kept: the unpinned build backend for `myblog-shared-db`, and wildcard `requirements.txt` inputs that still mislead CVE search. |
| 6 | Multi-user Phase 4 read as shipped. | Kept narrow in both places: owner-central `LLMEngine` scaffolding + V43 metering exist in shared_db; `git grep` over backend, music and worker `main` finds **no `ApiEngine` caller**. The BYOK half remains behind G2. No gate changed. |
| 7 | Multi-user canonical member URL decision was "necessity-gated while prod `/api/members` is empty — 0 duplicate URLs today". | **That premise is false.** Prod `GET /api/members` returns two members (the owner, 37 ratings; the smoke user, 1); `album_reviews` holds 39 rows from 2 users (2026-08-10 → 08-19). The sitemap lists both static `/members/<handle>/` pages, which canonicalize to themselves; the runtime `/members/?u=<handle>` view canonicalizes to `/members/`. `/profile` redirects to `/members/?me` (front #280). The decision stays deferred and owner-only — only the stated reason is corrected. |

**Unknowns left explicit:** whether the running worker Lambda carries `4ece539` (Step 2B —
resolved 2026-10-01: it does); the
copyright-refusal rate (Step 2D); the actual owning record of the no-polling rule (finding E, Step 2A).

**Verification:** see the PR body; statuses, links and ownership were checked by hand against the
files above.

---

### Step 2A — Home entry and automatic next-track lyrics

Highest runtime priority. Frontend first.

**Requirements:**

- Discover already-running external playback on initial home entry and on client navigation.
- Expose direct lyrics without visiting the profile or queue, or starting playback from the site.
- Provide usable loading/failure/retry states and bounded recovery from an initial failure.
- Do not fabricate current playback from recent history.
- Do not play, pause, transfer playback or take over a device merely to discover its state.
- Do not delay current-song display on unrelated queue URI resolution.
- Give passive external playback a reliable observation lifecycle.
- Converge fresh playback observations through shared session state.
- Prevent an older shared A snapshot from overwriting a fresh B observation.
- Fence stale responses by account, provider and newer playback intent.
- Separate song identity/end detection from timed lyric-line highlighting.
- Plain/missing/loading/failed lyrics, scrolling and the queue view must not disable song detection.
- Preserve truthful pause/idle states and within-track manual browsing.
- Use bounded confirmation when the natural boundary first returns the previous track or a transient
  result.
- Handle genuine idle, hidden state and rate limits without unbounded retries.

**Policy:** define a measurable external-skip detection latency and the mechanism that supports it.
The frontend's no-polling rule (cited as D28; see finding E) forbids regular playback polling;
reconcile any proposed change in the owning record before introducing an interval. *(Resolved
2026-10-01: target — the open viewer is on the new song within one 10 s interval plus the read;
mechanism and its record — finding E.)* Do not promise
immediate external detection from lifecycle events alone. Playback observation is separate from the
worker catalog refresh and its spend gate.

**Required acceptance cases:**

1. Spotify already playing → open home → current song and direct lyrics appear. Test a connected
   member and the owner, on desktop and mobile.
2. Initial read fails → provider recovers → same-page bounded recovery.
3. A ends; provider reports B while the shared session still says A. The **same mounted** viewer
   adopts B and keeps B. Assert final identity, title and rendered lyrics — not merely that B was
   requested.
4. The boundary first returns old A, unavailable, or transitional idle, then B. Verify bounded
   recovery, and termination when playback genuinely stopped.
5. External skip, the viewer's next button, and rapid A → B → C, each tested separately.
6. Delayed and reordered responses: the latest confirmed song wins.
7. Plain/missing/failed lyrics, manual scrolling and the queue view. A must not stay presented as
   current merely because B has no lyrics.
8. Pause/resume, repeat-one, background return, multiple tabs, account changes and provider changes.
   YouTube behavior and account isolation are preserved.

**Verification:**

- A regression test that fails on the current rollback behavior, using the same mounted component —
  no remount to make it pass.
- Frontend `pnpm lint`, `pnpm exec astro check`, `pnpm test`, and the required `check`.
- Real-browser clickthrough.
- After deployment: authenticated real-Spotify evidence with the deployed revision, independently
  observed track identity, transition timing and request counts.

A passing build/deployment, or a lyrics click after site-initiated playback, is not sufficient.
Missing production access remains an unverified gate, not a pass.

**Exit:** the acceptance cases pass and `FEAT-lyrics-listening-experience` records the corrected
verification evidence.

**Rollback:** revert this frontend change independently; keep the defect record. No production data
migration is planned.


#### Step 2A execution record — 2026-09-30 (rollback part)

**Scope delivered:** findings B and C — acceptance cases 3, 4, 6 and 7. Front #447, merged as
`048fc31`. **Not delivered:** home discovery (finding A, case 1–2); external-skip detection latency
(case 5 — blocked on OQ2 / finding E); case 8 (pause/repeat/background/multi-tab/account/provider)
beyond the paths the regression suite already touches.

**What changed:**

- **B.** The viewer's Spotify read goes through the new `playbackSession.observeLive()` →
  `adoptLive()`, so an observation of B becomes the session's B under the existing fences — the
  same single request in the owner tab. `observeLive()` does not read while the session is
  settling a command or a boundary. A mirror tab reads for itself and forwards a sync to the owner
  only when its answer disagrees. The adoption effect refuses a session identity whose anchor
  predates the viewer's own read (latest confirmed wins); an anchor-less identity is adopted as
  before.
- **C.** End detection runs on its own song clock, independent of the lyric scheduler, as a bounded
  burst (4 × 500 ms). **The session's `confirmCompletion` no longer settles on `idle`:** a
  transitional idle between tracks used to stop it while the next song was about to start. The
  viewer and session now share one settle rule; the viewer defers to a running session burst and
  follows its outcome, including a genuine stop.

**Verification (Verified locally / Deployed; real-device gate open):**

- Front `pnpm lint`, `astro check`, `pnpm test` (111 files, 1252 passed, 0 skipped) and required
  `check`, all on the merged head. A mounted-component regression suite (18 tests, no remount)
  fails 12/13 of its original cases against the pre-fix component, including the isolated row
  "provider B, session A". 12 mutants over the fix were each killed.
- Independent `reviewer` pass found one blocker (the session burst settling on transitional idle
  stranded a deferring viewer) and three should-fixes. All four were fixed before merge, each with a
  test that fails without the fix.
- Real-browser clickthrough (stub backend, in-page Spotify stub with a lag window at each boundary):
  - **Control, `757b37b`:** the one end read landed in the lag window, got A, and nothing asked
    again. Viewer and Global Player stayed on A while B played.
  - **Fix:** reads `26.50:A · 27.03:A · 27.55:A · 28.08:B`; viewer and bar on B at 28.3 s.
    Plain-lyrics B's end detected. Genuine stop: 4 idle reads, then none.
- Deploy run `36660035883` success. Production smoke 30/0. New-bundle marker (`"superseded"`,
  `"mirror"`: 0 in source at `757b37b`, present in the deployed `session` and `PlaybackPanel`
  chunks). Evidence comment on front #447.

**Open gate (Unverified):** authenticated real-Spotify evidence on the deployed revision —
observed identity, transition timing and request counts on a real device, for a natural end, an
external-app skip, the viewer's ⏭ and a genuine stop. Needs the owner's account and device. Step
2A's Exit (`FEAT-lyrics-listening-experience` records the corrected evidence) waits on it and on
the undelivered parts above.

#### Step 2A execution record — 2026-10-01 (home-discovery part)

**Scope:** finding A — acceptance cases 1 and 2 (A1, A2, A3, A4, A5). Front #448. **Still not
delivered:** external-skip detection latency (case 5, OQ2); case 8 beyond what the suites touch;
finding A6 (the profile `NowPlaying` fallback) — unchanged.

**What changed:**

- **A2 — bounded recovery.** `{state:'unavailable'}` now carries `retryable` for failures asking
  again can fix. After such a failure with nothing known, the session retries at 2/5/15 s (visible
  page, reader tab only), stops at the first answer of any kind, and when the budget is spent sets
  `discoveryFailed`; the Global Player then shows a "다시 시도" pill instead of rendering nothing.
  A member without connected Spotify never sees it (not retryable). Rationale: finding E.
- **A3 — boundary for adopted playback.** The end-of-track read used to require `isOwner &&
  rung === 'remote'`, both set only by a play from this site, so playback adopted from a phone at
  home entry (no owner, `rung: null`) was never confirmed at its end. Now: any tab allowed to adopt
  (owner, or any tab while nobody owns playback) arms it, unless the adopted device is this tab's
  in-page SDK device; ownerless tabs skip it while hidden.
- **A4 — no queue wait.** Adoption no longer waits for queue URI prefetch and capability. A song
  first shown as external is re-matched to its queue row when the cache warms, without a second
  read. The anchored row's own URI is still warmed before a read (T2 completion delete).
- **A5 — fresh read at the press.** 가사 reads what is playing at the press (through the session,
  so the Global Player moves too) and opens that; it falls back to the stored identity only when the
  read fails or the session is settling a command or boundary.

**Verification (Verified locally / Deployed; real-device gate open):**

- Front `pnpm lint`, `astro check`, `pnpm test` (111 files, 1294 passed, 0 skipped) on HEAD
  `8d09494`; 42 new tests. Mutation: 27 of 29 mutants over the new logic killed; the two survivors
  are equivalent (a redundant guard re-checked when the timer fires; the re-match anchor once the
  anchored URI is pre-warmed).
- Independent `reviewer`, three passes. Pass 1: no blockers, six should-fixes, all fixed (cold-cache
  completion delete and boundary in a tab promoted from mirror; in-page decided by the adopted
  device, not the sticky `rung`; 401/429 not retried; the re-match no longer holds the sync or the
  가사 press; tests; this reconciliation). Pass 2 caught that the cold-cache fix was a no-op in
  production — `prefetchUris([id])` skips an id the queue-wide prefetch already has in flight, and
  the test stub did not model the skip, so the tests were falsely green. Fixed by joining the
  in-flight `resolveUri` (capped at 1 s) and a stub that models the skip. Pass 3: pass.
- Real-browser clickthrough (stub backend, in-page Spotify stub with a 3 s boundary lag, origin/main
  `048fc31` as control):
  - **A1/A3, no viewer open.** Control: bar on A from the first read, then **no read at all**; bar
    still on A at 25 s while B had played since 13 s. HEAD: reads `1.38:A · 11.50:A · 12.01:A ·
    12.52:A · 13.03:B`, bar on B at 14 s; next boundary `36.50–38.03` → C; nothing in between.
  - **A2.** Reads fail until 4 s. Control: one failed read, no bar, no lyrics entry at 15 s. HEAD:
    `0.27:FAIL · 2.27:FAIL · 7.27:A`, bar at 8.5 s, no further reads.
  - **Budget.** All reads fail: `0.23 · 2.24 · 7.24 · 22.24`, pill at 23.5 s, no read to 35 s;
    pill press after recovery: one read, song shown, pill gone; 가사 then spends one fresh read
    (A5) and opens the viewer on that song.
  - **Mobile 390/360 px:** pill sits one row above Pocket's entry (360 px: pill 682–718, Pocket
    726–762; no horizontal scroll); recovery → bar → 가사 → viewer with the song's lyrics.
  - Not isolable in this harness: A5 on the control (CDP's own focus event fires a lifecycle read).
    Covered by unit tests and mutants instead.
- Found, not fixed (pre-existing, outside 2A): at 360 px the lyrics viewer's ✕ extends to x=370 on
  origin/main as well.

- Deployed: merged as front `9dd3546`, deploy run `36806429741` success. New-bundle markers (0 in
  source at `048fc31`) present in production: the pill text and class in `PocketBuckit.*.js/.css`,
  the retry delays `2e3,5e3,15e3` in `session.*.js` (56 assets crawled to a fixed point).
  Production smoke 30/0. Evidence comment on front #448.

**Open gate (Unverified):** authenticated real-Spotify evidence on the deployed revision, for a
connected member and the owner, desktop and mobile: home entry during phone playback, an initial
failure, and the natural end of an adopted song. Same owner-device gate as the rollback part.

#### Step 2A execution record — 2026-10-01 (external-skip part, OQ2)

**Scope:** acceptance case 5, external skip — the part blocked on OQ2. Front #449, merged as
`c7994a3`. The viewer's ⏭ and rapid A → B → C were delivered with the rollback part. **Still not
delivered:** case 8 beyond what the suites touch; finding A6.

**Decision (owner, in-session):** offered a conditional periodic read (A), a read on user input
inside the viewer (B), and no change with the limit recorded (C). Owner chose **A at 10 s**. During
implementation the "only while playing" condition was widened to "a paused track for 5 minutes";
the owner confirmed that before merge. Record: finding E.

**What changed:** `playbackSession.watchExternalPlayback()` — a ref-counted, quiet watch owned by
the session; the viewer asks for it while bound to live playback and releases it on close, and
spends no read of its own. A detected change is adopted through the ordinary `adoptLive()` with the
read that saw it, under the existing fences.

**Verification (Verified locally / Deployed; real-device gate open):**

- Front `pnpm lint`, `astro check`, `pnpm test` (111 files, 1321 passed, 0 skipped; 27 new) and the
  required `check` on the PR head.
- Mutation: 29 mutants over the new logic, 28 killed. The first pass left 10 survivors — the tests
  were tightened for 9 and one redundant guard was removed. The remaining survivor is equivalent
  (the YouTube guard: a YouTube session is `rung: 'in-page'` and already excluded).
- Real-browser clickthrough (stub backend; in-page Spotify stub mutated at runtime; 240 s songs so
  no boundary interferes; origin/main `9dd3546` as control). Home → 가사 → the "phone" skips to B:
  - **Control:** reads `1.5:A 6.3:A`, then none; viewer and bar on Song A 30 s after the skip.
  - **Fix:** skip at 4.4 s → reads `12.7:B 22.7:B 32.7:B`; viewer and bar on B at the first of
    them (8.3 s after the skip), on the line B's own position implies.
  - Phone seek → re-anchored at the next read. Phone pause → shown paused, line held across two
    further reads. Phone resume → following again. 429 → one failed read, then none for 25 s;
    manual ↻ answered → the cadence resumed. Viewer closed → 0 reads in 22 s.
  - Not exercised in the browser: a hidden tab (unit-tested).
- No independent `reviewer` pass: no contract, infra or auth touch, so not mandatory; skipped
  deliberately. The two earlier parts each had one, and each found defects — weigh this record
  accordingly.
- Deployed: deploy run `36814741411` success. `watchExternalPlayback` (0 in source at `9dd3546`)
  present in production `session.*.js` and `PlaybackPanel.*.js` (54 assets crawled to a fixed
  point). Production smoke 30/0. Evidence comment on front #449.

**Open gate (Unverified):** real-Spotify evidence on a real device — an external-app skip, seek,
pause and resume with the viewer open: identity, latency against the 10 s target, and request
count. Same owner-device gate as the two parts above. Two things only a real device can show: how
far Spotify's reported `progress_ms` strays from the session's clock on an untouched song (if it
exceeds 2 s the watch re-anchors on agreement, which is the behaviour the 2026-08-01 decision
rejected), and whether the read rate draws a 429.

#### Step 2A execution record — 2026-10-06/07 (real-device gate)

**Run on deployed `c7994a3`, owner account, real Spotify.** Desktop measurements came from the
owner's Chrome. A passive wrapper logged every `GET /v1/me/player` answer; delays are measured
from Spotify's own `timestamp` field to the DOM change. The phone was the Spotify source, and
some cases were driven by the owner on the phone.

| Case | Result |
|---|---|
| #448 home entry while the phone plays | ❌ twice: `spotify-token` **503**, no retry, no bar until a focus event |
| #447 natural end ×2 | ✅ 1.3 s, 1.0 s; new song kept (both without lyrics) |
| #449 external skip ×2 · external pause | ✅ 1.4 s, 6.8 s · 7.4 s |
| #447 viewer ⏭ | ✅ 5.5 s: the first confirm read still saw the old song; the next read came 5 s later |
| #447 genuine stop | ✅ bounded burst of 5 idle reads, then none. Two reads went out 61 ms apart (minor) |
| `progress_ms` drift, untouched song, 2 min 12 s | **5 ms** against the 2 s tolerance. The 2026-08-01 concern does not arise |
| Read rate | about one read every 10.1–10.2 s, **0 × 429** |
| Resume from a long pause or idle | not seen until a lifecycle event or ↻ (out of scope by decision) |
| Seek within a track | not captured on the device |

**Defect found: home entry.** The account's Lambda concurrency is **10** (unreserved), and a cold
home load fans out about 15 backend requests. CloudWatch shows Throttles 6 and account
ConcurrentExecutions max 10 at 07:47Z. API Gateway answered the throttled token mint 503
`{"message":"Service Unavailable"}`. The front read every token 503 as `dormant`, which is not
retryable, so the 2/5/15 s discovery retry never ran. This is the likely real path behind the
2026-09-28 report.

**Fixed: front #450, merged `af440e9`.**
- Only the route's own `"Spotify playback not configured"` 503 is `dormant`; any other 503 is
  `error` and retried.
- The prefetch concurrency limit applies across the tab, not per call.
- Per the owner decision in finding E, the global bar now asks for the 10 s watch.

Verification of #450:
- `pnpm lint` 0 · `astro check` 0 · `pnpm test` 1331/0 skipped; 12 mutants, all killed.
- Independent `reviewer`: no blockers; its should-fixes are fixed.
- Stub clickthrough against an origin/main control: control showed no read and no bar for 15 s;
  the fix retried at +2.01 s and showed the bar at 3.8 s. The bar followed a skip in 9 s with the
  viewer closed.
- Deploy run `37452070255` green. Marker present in production `session.*.js`. `smoke.sh prod`
  30/0.
- **Device recheck:** home entry hit the 503 again and **retried at +2.55 s** (200, then the
  player read). Phone playing with the viewer closed: the bar read every 10 s.
- The bar's skip latency on the device was not measured. The phone's Spotify stopped advancing on
  skip; see below.

**Still open: Lambda concurrency.** It is still 10. During testing on 2026-10-07, one album ▶ drew
5–9 throttles and once failed with "재생 대기열을 바꾸지 못했어요". The owner is asked to raise it
in Service Quotas. A second fan-out remains: `resolveTail` resolves the whole tail at play time
with `Promise.all` (15 requests at once).
**Rechecked 2026-10-11 (read-only).** The account limit is still 10 (unreserved 10). CloudWatch over
the last 7 days, in UTC 07:48-aligned daily buckets: Throttles 0 / 6 / 73 / 0 / 0 / 0 / 0, against
1,186–2,201 invocations a day. Peak ConcurrentExecutions was 4 / 10 / 10 / 7 / 7 / 8 / 4. The
throttles fell on the 10-05 and 10-06 test days; since front #453 (one ▶ = one request) there have
been 0 in 4 days. Headroom is still thin (peak 8 of 10). **Owner decided to request the raise** in
Service Quotas (owner action; `claude_aws_manager` has no Service Quotas access). Until the new
limit shows in `aws lambda get-account-settings`, this item stays open.
**Closed 2026-10-20 (read-only).** `aws lambda get-account-settings` now shows
ConcurrentExecutions **1000** (unreserved 1000). The raise landed after 2026-10-19 13Z: account
throttles still fell at concurrency 10 on 10-19 at 01Z (3), 07Z (2) and 13Z (1), and per function
since 10-14 `ratemymusic-api` drew 12 and `musicApi` 3. Peak concurrency since the raise is 8, so
no load above the old limit has been observed yet. That is absence of load, not a measured
headroom test.

**Found: the in-page player (rung 2, "Buckit") could not start in any browser.**

- *Owner report (phone):* ⏭ in the site left the current song at 0 ms, paused.
- *Reproduced on a computer:* owner Chrome, a default-policy test Chrome, and a
  `--autoplay-policy=document-user-activation-required` test Chrome all behaved the same:
  `PUT /play` 404 → SDK loads → no further request and no notice.
- *Root cause, observed inside the SDK iframe:*
  `GET /v1/melody/v1/check_scope?scope=web-playback` → **403 `{"error":"Token does not satisfy scope."}`**.
  The owner streaming token carried `streaming` but not `user-read-email` / `user-read-private`.
  Only the scope string was printed, with the owner's permission.
- *Fix:* ws #1026 (merged 2026-10-07; `security-review`: no findings) adds both scopes to
  `scripts/spotify_bootstrap_token.py`. The owner re-minted the token from that branch.
- *After the re-mint:* the device was ready in **1.2 s**, `PUT /play?device_id` returned 204, and
  `Computer/Buckit` played (32.9 s → 36.8 s).
- *Corrected:* the in-session hypothesis that mobile autoplay policy was the cause was wrong for
  this failure.
- *Also seen:* a closed Spotify desktop app stayed the active Connect device. It accepted
  `PUT /play` (204) but never played, which is the same "0 ms, paused" signature the phone showed.

**Open for the next session (not fixed):**
1. The front waits for SDK `ready` with no timeout. It does not handle `authentication_error` or
   `autoplay_failed` beyond a generic notice, and it never calls `activateElement`.
   **Ready timeout fixed 2026-10-07 (front #451, merge 327f2aa).** Before the fix a device that
   never readied left `play()` pending forever and the session `busy` with it, so the play buttons
   stayed disabled with no notice. Reproduced with a control: unit harness (ready → in-page; never
   ready → still pending at 60 s), then a stubbed real-browser clickthrough on the album overlay
   ▶ (this branch: notice and button back at 16.5 s; `origin/main` af440e9: still busy at 30 s).
   Now: a 15 s deadline over SDK download and connect, a failed or late player is disconnected and
   never adopted, a failed SDK script load can be retried, `authentication_error` drops the cached
   token, and rung-2 failures have their own sentences. Each guard was mutation-checked. Prod smoke
   30/30; the deployed `session` chunk carries the new code. **Still open: `autoplay_failed` and
   `activateElement`.** Not attempted, not "not reproducible": it needs the real SDK with a
   Premium streaming token (the owner account) in a Chrome started with
   `--autoplay-policy=document-user-activation-required`, next to a default-policy control, with no
   ghost Connect device, and the play rewrites the owner's queue. Since the scope fix nobody has
   checked whether `autoplay_failed` fires at all. Reproduce first; do not fix blind.
   **Attempted 2026-10-07 (later session) on desktop Chrome 154 — not reproduced.**
   - *Setup:* two throwaway-profile Chromes on the owner account. One ran with
     `--autoplay-policy=document-user-activation-required`, the other with no flag. No Connect
     device was active: the desktop app was quit and the phone app closed, and rung 1 answered 404
     both times. A local CDP script wrapped `Spotify.Player` before the SDK loaded, so every SDK
     event (`autoplay_failed` included) and any `activateElement` call was logged. It then clicked
     queue row 01 in the Pocket mini player (`playAt`, which does not rewrite the queue) with
     trusted input, after a hit-test.
   - *Strict:* `ready` at 1.09 s, `PUT /play?device_id` 204, **no `autoplay_failed`**,
     `getCurrentState` position 0.17 s → 18.2 s over 20 s. A second strict run (ready 0.62 s,
     0.07 s → 9.7 s) **was heard by the owner**. *Default:* the same (ready 1.31 s, 204, no event,
     0.35 s → 17.9 s).
   - *The flag was live:* an unmuted `Audio.play()` in a fresh tab with no gesture was rejected
     with `NotAllowedError`. Inside the SDK iframe (`sdk.scdn.co`, `hasBeenActive: false`) the same
     call was not rejected.
   - *Limit of the control:* the default-policy Chrome also rejected the fresh-tab play. A new
     profile has no media engagement for the site, so default policy behaves like the strict flag
     there. The two windows were therefore not a discriminating pair. The run shows that a
     gesture-started rung-2 play works under the strict policy. It does not compare against the
     owner's everyday Chrome.
   - *Not covered:* iOS/Android browsers, where `activateElement` matters most; rung-2 plays that
     start without a fresh gesture (SDK auto-advance, a play issued after the SDK took longer than
     the activation window); in-page ⏭.
   - *Side effects:* none. The owner's queue was snapshotted read-only before and after: 20 rows,
     identical. Both test devices were disconnected (`DELETE …/devices/…` 204).
   - *Consequence:* there is no desktop evidence for handling `autoplay_failed` or calling
     `activateElement`. Item 4's "mobile → app" decision still rests on nothing measured on a
     phone.
2. While playing in-page, ⏭ sent **no** Spotify request. A live playback-owner lease from an
   unidentified tab is the leading suspect. **Not reproduced 2026-10-07 (later session):** in the
   owner's Chrome, ⏭ after an album ▶ sent `PUT /me/player/play` from track 2 as expected, with
   this tab holding the lease. One false reproduction came from clicking ⏭ while the album
   overlay's backdrop covered the bar. Rung 1 (iPhone) only; in-page ⏭ was not re-run.
3. Album "Popstar" ▶ started "Backwards (feat. T.I.)", a track not in that album. **Cause found
   2026-10-07 (later session): the queue replace is non-atomic.** One ▶ on *Popstar* sent 16
   `resolve` requests at once (8 × 503) and 14 row DELETEs (4 × 503, Lambda throttle at
   concurrency 10). The four undeleted *QRÖMELIFE* rows, Backwards first, came back at the head
   of the queue (read-only DB check). Owner chose the structural fix →
   `docs/archive/done/rfcs/ARCH-playback-queue-atomic-replace.md`. The four leftover rows are left
   for the owner to remove.
   **Resolved 2026-10-07 by that RFC (done, archived).** Front #453 (`11d38bd`): one ▶ is one
   `PUT /api/buckets/{id}/playback-queue` that replaces the queue in a single transaction, with
   zero `resolve` calls. Prod clickthrough on *Popstar* (16): 1 backend request, the queue went
   20 → exactly 16 rows with no mixed state seen, and Undo restored the original 20 in order.
   Throttling can now fail a ▶ as a whole but cannot leave another album's tracks at the head.
4. Owner decision 2026-10-07: mobile browsers do not fall back to the in-page player; they show
   an "open the Spotify app" notice instead. Not yet implemented, and the decision was made before
   the scope cause was found. Reconfirm with the owner.
   **Asked 2026-10-11: owner gave no preference.** Options offered were a phone test first
   (recommended), keep the 10-07 decision, or withdraw it. Item 4 stays undecided and
   unimplemented. Mobile browsers keep today's behaviour: they fall back to Buckit. Nothing on a
   phone has been measured yet. Do not implement this and do not ask again unprompted; wait for the
   owner to raise it.
   **Owner decision 2026-10-20: phone test first.** Run it inside the 2A Exit phone session below
   (row P3). Implement nothing until that result is in.
5. **Silent ▶ on a live desktop app — fixed 2026-10-09 (front #454, merge `fce0cd9`).**
   - *Owner report (desktop Chrome):* ▶ changed the song in the bar; nothing sounded. A second
     report: with the app quit, the browser played, but the bar did not appear right away.
   - *Measured, read-only, owner streaming token:*
     - The only active Connect device was the Mac desktop app, and its process was running.
     - After the site's rung-1 `PUT /play` returned 204, `GET /me/player` showed
       `is_playing: false`, `progress_ms: 0`, `item: null`, and the app itself showed nothing.
     - This is the 10-07 "closed app accepts 204" signature on an app that was **open**, so
       telling the member to quit the app cannot prevent it.
     - After the owner restarted the app it played normally again. The app-side state was
       transient.
     - With the app quit, rung 1 → 404 → Buckit played (`Buckit active, is_playing true`).
   - *Causes:*
     - Rung 1 counted a 204 as success.
     - The bar appears on `currentItemId`, which `playFrom` writes only after `play()` returns;
       on rung 2 that includes the SDK download and `ready`.
   - *Fix (owner chose both recommendations):*
     - **Read-back after a rung-1 204.** At most 3 reads of `GET /me/player?market=from_token`
       (0.6 / 1.5 / 3 s), on a fresh press only. If the play has not started, hand off to rung 2.
       A failed read keeps the 204.
     - **The bar answers ▶ at once.** `pendingLabel` carries the press's title until the queue
       replace returns; then `pendingItemId` carries the starting row. The bar shows
       "재생 준비 중…".
     - **Nothing aims at the old track while pending.** The old track's controls are withheld,
       and ⏯ ⏭ ⏮ are refused and shown disabled on the bar, the queue panel and the lyrics
       viewer.
     - **`putPlay` has an 8 s timeout.**
     - **The read-back does not run** on a reissue, a natural advance or ⏮. The device played
       a moment ago, and the wait would lengthen the OQ1 restart glitch.
   - *Verification:*
     - `pnpm lint` 0, `astro check` 0, `pnpm test` 1378/0 skipped.
     - 28 mutants, all killed.
     - Independent `reviewer` (opus), two passes: 7 findings, then 2; all fixed.
     - Stubbed real-browser clickthrough with an `origin/main` control:

       | Case | `origin/main` | Fix |
       |---|---|---|
       | Dead device, queue ▶ | Bar showed Ⅱ playing at 183 ms; no fallback | "준비 중" at 36 ms; Buckit at 5.0 s |
       | Dead device, album overlay ▶ | Ⅱ at 824 ms | Title at 18–19 ms; Buckit at 5.6 s |
       | Cold start (404), bar visible | 1,859 ms | 36 ms |

     - Deploy run `37902763269` green; `smoke.sh prod` 30/0.
     - The live bundle carries `market=from_token`, `pendingLabel` and `재생 준비 중`.
   - *Owner device check 2026-10-11:* confirmed normal. With the desktop app open, a regular ▶
     plays in the app (no needless switch to Buckit), and the cold-start bar appears at once.
   - *Not verified:*
     - The dead-app state against the real app. It cleared on restart and cannot be triggered
       on purpose.
     - Relinked tracks. 0 of 44 recent owner tracks are relinked under `market=from_token`, so
       the reviewer's relink false-negative was neither confirmed nor refuted. The `market`
       parameter is the mitigation.
   - *Known limits:*
     - A mirror tab's forwarded ⏯/⏭ during the window is dropped without a notice, because
       pending is not broadcast.
     - Hardware media keys bypass the session; this predates the fix.

#### Step 2A Exit — what is left (2026-10-20)

**Owner decision 2026-10-20:** close Exit only after a phone and member session. Lambda quota is
closed (above). Against the required acceptance cases, the 2026-10-06/07 device run plus
front #450–#454 cover: case 1 for the owner on desktop, 2, 3, 4, external skip and viewer ⏭ in
5, and lyrics-less songs in 7. Case 6 rests on suites and stubs only. Still unrun on a real
device:

| # | Case | Who / where |
|---|---|---|
| P1 | 1 — Spotify already playing → open home on a **phone browser** → bar and direct lyrics | owner, phone |
| P2 | 1 — same on desktop with a **connected member** account | owner provides the account |
| P3 | Item 4 — on the phone browser, ▶ with no active Connect device: does Buckit start and sound? Note `autoplay_failed` if the notice says so | owner, phone |
| P4 | 5 — rapid A → B → C from the source device; viewer ends on C | owner |
| P5 | 7 — manual scroll and the queue view while the song changes | owner or Claude (desktop) |
| P6 | 8 — repeat-one, background tab return, two tabs, account switch, Spotify ↔ YouTube | owner or Claude (desktop) |

Claude can run P5 and P6 on desktop with the owner's Chrome. P1–P4 need the owner's hands.
After they pass, `FEAT-lyrics-listening-experience` records the corrected evidence and 2A exits.

---

### Step 2B — Worker transaction boundaries

After Step 2A. **Rescoped 2026-09-29** by finding 4: the service change already landed with worker
#104, so this step is mostly proof, not a port.

- Re-compare `4d4c1819471767301b0221b4514f917bbc1adc99` with current worker `main`; port only what is
  still missing. As of `e29b669` that is the real-DB regression test
  (`tests/test_lyrics_transaction_boundary_db.py`), not the service code (the commit's
  `tests/test_lyrics_incremental.py` change is also already on `main`). Do not merge the old branch
  wholesale.
- Inspect both `LyricsIncrementalService` and `LyricsReassessmentService` for any remaining path that
  holds a transaction across a provider wait: fetch → materialize → close → external work → fresh
  short write session.
- Preserve retry, idempotency and write correctness.
- Confirm the deployed worker revision contains the fix.

**Verification:**

- A real-DB regression proves no transaction stays open while a provider response is held; it must
  fail when the `commit()` calls are removed, and the later write must still succeed.
- Worker verification gates (required `test`), deployed fingerprint, production smoke and a bounded
  observation. No bulk replay or artificial demand solely to produce evidence.

**Rollback:** revert independently.

**Execution record (2026-10-01) — proof only; no worker change, no deploy.**

The step's premise was wrong in one respect: the regression test it set out to add already exists
(finding 4, second correction). Nothing was ported. What was established, all against worker
`main` `e29b669`:

| Claim | Evidence |
|---|---|
| The test runs in CI rather than skipping | Run `35569268246` (push, `e29b669`): all four cases of `tests/integration/test_lyrics_transaction_boundary_db.py` `PASSED`; 713 passed, 3 skipped; the skip gate reports `db_bound_skips: 0` (the 3 are the allowed MusicBrainz live skips). `test` is a required check, and CI sets `TEST_DB_URL` to a Postgres 16 service loaded from the canonical schema. |
| The test fails when a `commit()` is removed, on its assertion | Each of the four `self.session.commit()` calls was removed in turn, on a local Postgres 14.19 loaded from shared_db `98875c8` `tests/canonical_schema.sql` + the worker fixtures, with a venv built from `requirements.lock`. Baseline 4 passed. Every mutant: 1 failed / 3 passed, failing with `AssertionError: assert 'idle in transaction' not in ['idle in transaction']` — never a crash. `lyrics_incremental_service.py:71` → `[incremental]`; `:98` (lost-race guard) → `test_incremental_lost_race_…`; `lyrics_reassessment_service.py:123` → `[reassess]`; `:174` → `[album]`. One test per commit, no overlap. |
| The running Lambda carries the fix | `blogWorkerLambda` `$LATEST`, `LastModified` 2026-09-21T06:39:54Z (the deploy job of the same run), `CodeSha256` `KEDveHQG7FQSSumjEYdYk8cEqFQBZ3rqNh0v5JIGooY=`. The deployed bundle was downloaded and its `worker/` tree diffed against `e29b669`: identical. |
| No other path holds a transaction across a provider wait | Read, not run. `run_eval_batch` has three callers; all commit after their selection (`LyricsDemandSourceService.collect` is the third, with its own `pg_stat_activity` test). Inside the loop every branch that touches the session ends in a commit: `write_outcomes` and `touch` commit per row; the incremental lost-race guard commits; reassessment's `should_replace` is in-memory; the demand-source gate's query is followed by a write or a `touch` (`touch_on_guard_kept=True`). The transient-error and consistency-violation branches do not touch the session. |
| Bounded production observation | CloudWatch `/aws/lambda/blogWorkerLambda`, from that deploy (2026-09-21T06:40Z) to 2026-10-01T05:09Z, all pages: 0 events matching `ProtocolViolation`, 0 `idle in transaction`, 0 `Task timed out`. Control in the same pass: 6,040 `REPORT` lines, i.e. the search reads the window and the function ran 6,040 times in it. Read-only; no replay and no demand was injected. |

**Not established, stated rather than implied:**

- *"The later write must still succeed"* is not asserted by this file for the incremental and
  reassessment entry points: its provider fake raises before the writer, and the lost-race case
  ends in a guard-kept row. The write after the same commit shape is exercised on a real database
  only through the demand-source suite (`tests/integration/test_lyrics_demand_source_db.py`),
  which shares `run_eval_batch` and `TrackLyricsWriter`. No test was added for it here.
- With `concurrency > 1` the per-row write transactions overlap other rows' in-flight provider
  calls by design; what is ruled out is a transaction left *open and idle* across a wait.
- The log observation is an absence of three strings over 6,040 invocations, not a measurement of
  `pg_stat_activity` in production.

---

### Step 2C — Recurring catalog refresh

After Step 2B.

- Remeasure registrations, page counts, retries and configuration read-only.
- Separate Spotify enumeration, LRCLIB lookups and Claude translation costs.
- Do not apply a vocal-music translation rate to instrumental catalogs.
- Present measured cadence/cost to the owner before activating recurring reads.

Repair the all-complete-but-stale scheduling cycle, preserving:

- `_CONSUMED` semantics;
- member isolation;
- unfollow/exclusions and disconnected-member handling;
- backoff and resumable pagination;
- producer and consumer kill switches;
- bounded overlapping ticks and SQS retries;
- protection against partial pagination deleting unseen data.

Also classify empty-first-pass / uncatalogued-artist behavior; do not claim complete new-release
coverage while those cannot refresh.

**Back-catalogue ingestion (added 2026-09-30, finding 5).** This is the same coverage question from
the other side. The refresh finds new releases; this finds old ones the catalog never held. Present
both spend decisions together, each measured on its own: the refresh as provider pages per day, the
back-catalogue as catalog reads for the 686 waiting `follow` jobs plus the translations they unlock.
Measure the translations on a sampled subset first, not from the catalog's existing rate. Either
decision can be declined independently. A declined back-catalogue decision leaves Step 5's coverage
recorded as partial, not complete. The fix, if approved, sends enumerated albums missing from
`albums` to album sync; `_resolve_one_catalog`'s "not ingested yet" assumption then becomes true.
Do not reuse `run_follow_ingest`, which reads one 50-album page and only for uncatalogued artists.

**Rollback lever.** Until the `infra/lambda.tf` kill switches are applied by a human, the only
producer lever is the console value of `LYRICS_FOLLOW_DEMAND_ENABLED`. Record which lever the
rollback relies on before activating anything.

**Verification:**

- All complete + stale + no new follow starts a refresh.
- A newly returned release reaches album demand.
- Fresh or unconsumed rows do not trigger unnecessary reads.
- Repeated messages/ticks stay bounded.
- The switches stop both scheduling and queued consumption.
- After approved activation, observe an actual interval without creating a new follow to trigger it.
- Run the post-deploy member/follow/back-catalogue smoke that `FEAT-lyrics-listening-experience`
  Step 5's verification list requires and the 2026-09-30 audit found unrun; record the result in
  that RFC.

Record request counts, errors, completion, runtime identity and the user-visible result. A declined
budget means unresolved/deferred, not complete.

**Rollback:** disable the relevant follow-demand producer/consumer, confirm fencing, then revert if
needed. Preserve data/checkpoints and the separate saved/recent producer switch.

**Execution record (2026-10-01) — measurement leg and owner decisions; nothing activated, no code.**

Read-only against production at 2026-10-01 05:22Z, worker `main` `e29b669`. Nothing was written
and no registration was made due. Outside reads: 35 Spotify `GET /albums` calls (client
credentials, the 686 waiting ids, results kept local) and 74 LRCLIB `/api/search` calls.

*Current state, re-read before measuring.* 34/34 registrations `complete`, `last_complete_at`
2026-09-19 03:58–04:00Z, none due, all 34 consumed under `_CONSUMED`, all 34 catalogued. Follow
scope: 1,082 demands over 1,061 jobs — 372 resolved, **686 `album_not_in_catalog` (28 artists)**,
2 `album_partially_ingested`, 1 `album_has_no_tracks`. One connected Spotify member. Findings 3
and 5 hold as written, except the refusal count (corrected under finding 5).

**Refresh.**

| Measure | Value | Basis |
|---|---|---|
| Spotify pages per pass | **42** | `sum(max(1, ceil(album_total / 50)))` over the 34 registrations; 7 need 2–3 pages, largest `album_total` 132 |
| Runs per pass | 4 chained | `LYRICS_DISCOGRAPHY_ARTISTS_PER_RUN=10`, hop cap 20 |
| Retries | ≤ 3 attempts per page in `_request_with_retry`; a failed page defers 900 s and keeps its checkpoint | code |
| Cadence | `LYRICS_DISCOGRAPHY_REFRESH_HOURS=24` → 42 pages/day | config |
| New releases it would find | **98 in the 365 days before enumeration** (≈ 2/week) | `release_date ≥ 2025-09-19`: 74 already in `albums`, 24 among the waiting 686 |
| LRCLIB / Claude | ≈ 300 tracks and ≈ 160 translations a year | extrapolated from the 24 waiting recent releases (64 tracks) and the per-artist rates below — an estimate, not a measurement |

Without the refresh a new release can reach the catalog and still create no lyrics demand, because
demand is derived from `lyrics_artist_albums`. With the refresh but without the ingestion fix, a
release the catalog does not hold joins the `album_not_in_catalog` pile. The two are coupled.

**Back-catalogue (the 686).**

| Cost | Value | Basis |
|---|---|---|
| Spotify | 35 `GET /albums` calls (20 ids each), plus `get_artists` batches for new artists without a photo | `sync_albums_batch` |
| Catalog rows | 686 albums (64 `album`, 622 `single`), **2,064 tracks**, none truncated at 50, none already in `tracks` | the 35 reads |
| LRCLIB | 2,064 first lookups, one `/api/search` each; the not-found share then joins the retry ladder | `LrclibClient.search_candidates` |
| Claude | **≈ 1,100–1,200 translations** | two methods, below |

*Translations were not taken from the catalog's rate.* Two estimates, both specific to these
artists:

- **Per-artist measured outcome.** The 3,059 follow tracks the catalog already held split as
  29.6% translated (`linked` 659 + `already_translated` 245), 65.4% `not_found`, 3.7%
  `korean_source`, 1.3% `no_lyrics` — and the aggregate describes no artist. Charli xcx, The
  Weeknd, Mac Miller, Olivia Rodrigo, Lorde, sombr, Frank Ocean and Radiohead translate at
  93–100%; the Korean hip-hop artists (B-Free, Paloalto, Sik-K, Kid Milli, CHANGMO, Legit Goons,
  Skyminhyuk, JDL, Bassagong) at 0–8%, because LRCLIB does not have them or the source is Korean;
  Michael Korstick, a classical pianist, at 0% of 925. Applying each artist's own rate to their
  waiting tracks gives **1,094**. One artist (Yu Su, 54 tracks) has no resolved tracks and is
  counted as 0.
- **Direct LRCLIB sample**, seeded, of the waiting tracks: 27 of 30 from the high-rate artists and
  4 of 20 from the rest returned a duration-matched non-Korean body → 1,103 × 0.90 + 961 × 0.20 ≈
  **1,185**. The second stratum is n = 20 and wide. **Control in the same pass:** 24 tracks with a
  known pipeline outcome — 8/8 `linked`, 7/8 `korean_source`, 7/8 `not_found` reproduced (22/24).
  The probe is `/api/search` plus a ±3 s duration filter, not `decide_match`, so it runs slightly
  lenient.

*Three things the count alone hides.*

1. **`MAX_CATALOG_ALBUMS = 5000`.** `albums` is 4,788. All 686 make it 5,474, and
   `run_album_ingest` returns before sweeping once the cap is reached — which stops the daily
   new-release sweep and the release-calendar confirmation that only that sweep drives. The cap is
   checked only there; `sync_albums_batch` would write straight past it.
2. **312 of the 686 are below `ALBUM_POP_MIN = 20`**, the gate the scheduled ingest already
   applies. They carry ≈ 93 of the translations.
3. **468 of the 2,064 tracks (23%) repeat a title** the catalog already holds for that artist or
   that appears earlier in the 686 — singles and remix bundles. Reuse is per track
   (`already_translated` compares this track's own published row), so each is a separate model
   call. Excluding them leaves ≈ 713. Title equality is a proxy; ISRC was not read.

| Scope | Releases | Tracks | Translations (per-artist rate) | `albums` after |
|---|---|---|---|---|
| All | 686 | 2,064 | ≈ 1,094 | 5,474 |
| Popularity ≥ 20 | 374 | 1,239 | ≈ 1,002 | 5,162 |
| `album` group only | 64 | 930 | ≈ 521 | 4,852 |

Claude is a shared subscription, not a metered bill: the poller has completed 150 work rows per
active day on average (maximum 270), so ≈ 1,000 is about a week of that budget.

**Owner decisions (2026-10-01, in-session).**

- **Refresh: approved at 24 h** — 42 provider pages a day at today's 34 registrations.
- **Back-catalogue: approved for releases with popularity ≥ 20 only** (374 of the 686, ≈ 1,000
  translations), with the catalog cap raised to make room. Step 5's follow coverage is therefore
  recorded as *complete within the existing curation gate*, not complete: the 312 releases under
  the gate stay out by decision.

**What the implementation leg inherits.** Not started; a separate session and worker PR.

- Popularity is not in the `/artists/{id}/albums` listing, so the gate is applied to the
  `GET /albums` response — all waiting ids are read, only those passing are written.
- The releases under the gate need a resting disposition. Today they would stay
  `album_not_in_catalog` and be re-checked on the catalog ladder for ever.
- The new `MAX_CATALOG_ALBUMS` value is not chosen. 5,162 is the floor; the catalog was 212 short
  of the cap before this decision.
- The rollback lever is still the console value of `LYRICS_FOLLOW_DEMAND_ENABLED`; the
  `infra/lambda.tf` switches remain unapplied.
- This step's Verification list is untouched: nothing here was activated, so none of it is met.

**Observed while measuring, not acted on (Step 2D).**

- Michael Korstick: 925 resolved tracks, 913 `not_found`, 12 `no_lyrics`, none translated — the
  Debussy shape. He is 46% of the 2,002 follow tracks on the LRCLIB retry ladder (gaps of 8 and 16
  days today). `user_artist_follow_exclusions` would stop it with no code change; that is the
  owner's call and was not asked.

**Execution record (2026-10-05) — implementation leg narrowed to the catalog cap; the rest held.**

Production moved between the decision and the implementation (read-only, 2026-10-05):

- **The refresh ran once by the old accident.** A 35th artist was followed at 2026-10-03 03:53Z;
  that new registration made the enumeration job due, and the job re-opened and re-read all 35
  stale registrations (`last_complete_at` 2026-10-03 for all 35). Finding 3's cycle still holds:
  nothing re-opens them again without another new follow. The waiting follow releases grew from
  686 to **848**.
- **The catalog reached the cap.** `albums` 5,002; CloudWatch 2026-10-05 05:31:53Z
  `album_ingest: catalog cap reached (5001 >= 5000) — skipping tick`. The daily new-release sweep
  and release-calendar confirmation stopped — before any back-catalogue ingest, from ordinary
  growth of ~190 albums/week (151–229 over ten weeks).
- **Automatic Claude translation is being retired** in favour of explicitly requested translation
  (ws #1022, draft; launchd translation jobs already disabled). The back-catalogue spend was
  approved for the ≈ 1,000 translations it would unlock automatically; that benefit no longer
  follows from ingesting the releases.

**Owner decision (2026-10-05, in-session):** work as conservatively as possible and close this
leg; the translation move is handled separately. **Shipped:** worker #108 (`89b8e6b`) —
`MAX_CATALOG_ALBUMS` 5000 → 8000, the value the owner chose on 2026-10-01 (~14 weeks at the
current rate). Nothing else changed.

- CI `test` green on the PR and on `main` (713 passed / 3 skipped, all `musicbrainz_live`,
  `db_bound_skips: 0`); deploy run 37291037299 green; `blogWorkerLambda` `CodeSha256`
  `KEDveHQG…` → `L3l9UxDm…` at 09:37:39Z; `scripts/smoke.sh prod` 30/0, quoted on #108.
- **Closed 2026-10-06 (read-only, no manual invoke):** the scheduled tick swept again.
  CloudWatch `/aws/lambda/blogWorkerLambda` 2026-10-06 05:32:09Z `album_ingest summary:
  eligible=2901 swept=64 tracked_swept=34 discovered=2060 fresh=105 novel=37 passed_gate=20
  enqueued=20 … confirm_inserted=18`; no `catalog cap reached` line after 10-06 00:00Z; `albums`
  5,027 (was 5,002; `max(created_at)` 2026-10-06 07:58Z, in a READ ONLY transaction). Rule
  `worker-album-catalog-ingest` `rate(1 day)` ENABLED; `blogWorkerLambda` LastModified
  2026-10-05 09:37:39Z = the #108 deploy. The log evidence was collected by a parallel session.

**Held, not shipped:** the refresh-reachability fix (a `refresh_due_count` the nudge also asks)
and the gated back-catalogue ingest (claim → `GET /albums` → write ≥ `ALBUM_POP_MIN`, rest the
rest for 30 days, stop at the cap). Both were written and tested (740 passed against a local
Postgres with the canonical schema; 31 mutants, all killed) and are kept on an unpushed worker
branch, `feat/OPS-project-stabilization-step2c-refresh-backcatalogue` (`2ca9b40`). Re-decide
them once the translation path is settled: with on-request translation the back-catalogue
would only pre-fill catalog and lyrics sources out of the irreplaceable Spotify quota. Until
then Step 5's follow coverage stays **partial**, and this step's Verification list is unmet
except for the cap.

**Execution record (2026-10-18): refresh and back-catalogue activated.**

*Why the hold ended.* The 10-05 hold rested on automatic translation leaving Claude. Automatic
translation resumed on the local GPT worker on 2026-10-09. The lyrics Step 5 smoke (ws #1115)
then re-measured both gaps: 846 of 1,234 follow jobs on `album_not_in_catalog`, no refresh since
10-10, and two 10-16 releases already missed. On 2026-10-18 the owner approved, in-session, doing
all of the open follow-ups ("모두 다 하자"). The scope stays the 2026-10-01 decision: refresh at
24 h, back-catalogue gated at `ALBUM_POP_MIN` 20.

*Shipped.*
- **Worker #124 (`7720114`): INFO logs.** INFO is raised for the `worker.*` loggers only, via
  `WORKER_LOG_LEVEL`, default `INFO`. Third-party loggers stay at WARNING, because httpx logs
  `request.url` at INFO and Last.fm's `api_key` travels in the query string. `security-review`
  found nothing. After deploy, CloudWatch shows INFO lines from 07:57Z and 0 matches for
  `api_key|HTTP Request|access_token|Bearer`.
- **Worker #125 (`27253d5`): the held `2ca9b40`, rebased.** It has two changes on top:
  - The enqueue uses the shared timed SQS client, an invariant that landed after the branch was
    written.
  - **Fix for a review finding.** A batch that fails every time used to be re-read on every
    15-minute tick, for ever, ahead of the rest of the backlog. The cause: claims are
    oldest-first and the 300 s lease is shorter than the tick. Such a batch now rests 24 h as
    `album_ingest_failed`. Mutation-checked: removing the rest fails both failure tests.
  - CI `test`: 1,024 collected, `db_bound_skips: 0`. The backcatalogue suite ran locally against
    the Neon test branch: 18 passed.
  - The PR webhook did not fire on the first push. The cause was a merge conflict with #124, not
    lost delivery. A branch-ref `workflow_dispatch` ran the tests on that head (deploy is
    guarded to `main`), and the PR was then rebased.
- Deployed 2026-10-18 08:18:35Z. `scripts/smoke.sh prod` → **PASSED: 32, FAILED: 0**.

*Observed in production, without a manual invoke or a new follow.*

| Tick | Refresh | Back-catalogue |
|---|---|---|
| 08:24Z | `0 artist(s) due, 35 refresh(es) due — enqueuing`. 35 re-opened; Rude John stays fenced, unconsumed. Chained runs read 18 + 11 + … pages; all 36 `complete` by 08:25:59Z. 5 new rows, including the two missed 10-16 releases (스카이민혁 *2MC*, Olivia Rodrigo *expectations*). | claimed 40, read 40, **ingested 37**, below gate 3, failed 0. 806 still waiting. |
| 08:39Z | **No refresh enqueue**: the nudge is quiet once the pass finishes. The member poll gave the 5 new releases follow demand (`follow(+5/-0)`). | claimed 40, read 40, **ingested 23**, below gate 17. 769 still waiting. |

By 08:40Z the resolver had attached 38 newly ingested jobs. Follow jobs resolved went from 387 to
**425**. Their 99 tracks are `source_pending`, which is the LRCLIB stage. `albums` went from
5,615 to 5,675.

At 2 calls per 15 minutes the remaining ~770 take about 5 h. Releases under the gate rest for
30 days, as decided.

*This step's Verification list, as it stands.*
- **Met:** a refresh starts with everything complete and stale and no new follow; a newly
  returned release reaches album demand; fresh or unconsumed rows trigger no reads (Rude John;
  the quiet 08:39Z tick); the switches stop scheduling and consumption (by code and tests,
  not thrown in production).
- **Met 2026-10-19 (see below):** one *actual interval*, observed without a new follow.

*New, for the owner.* Both items below were decided on 2026-10-20 (cap → 12,000 via worker #126; Korstick excluded); record → lyrics RFC *Owner decisions (2026-10-20)*.
- **Catalog cap timing.** The catalog grows ~305 albums/week (10-05 to 10-17), up from the ~190
  measured on 10-01. With roughly 460 back-catalogue albums on top, `albums` reaches 8,000 in
  about six weeks, around early December. Reaching the cap stops the daily new-release sweep.
- **Michael Korstick.** 913 of 925 follow tracks are `not_found`, on a 16-day LRCLIB ladder.
  This is the Debussy shape. An exclusion would stop it with no code change. It was measured
  2026-10-18; see the lyrics RFC's *Step 5 smoke*.

**Execution record (2026-10-19): actual interval observed — Step 2C closed.**

Read-only: CloudWatch `/aws/lambda/blogWorkerLambda` and a `BEGIN READ ONLY` session against
production, no manual invoke, no new follow. Runtime unchanged since the #125 deploy:
`blogWorkerLambda` LastModified 2026-10-18 08:18:35Z; `LYRICS_DISCOGRAPHY_REFRESH_HOURS` is not
set on the function, so the code default of 24 h applies.

- **The refresh fired on its own.** The previous pass finished 2026-10-18 08:25:59Z. The 08:24Z
  tick on 10-19 was about two minutes early and stayed quiet. The next tick, 08:39:00Z, logged
  `0 artist(s) due, 35 refresh(es) due — enqueuing` and `re-opened 35 completed artist(s)`.
  There was no other `refresh(es) due` line between 10-18 09:00Z and 10-19 08:30Z.
- **The pass completed.** Four chained runs: 18 + 11 + 13 + 5 = **47 Spotify pages**, 1,260
  album rows enumerated, `completed` 35, `deferred` 0, `pruned` 0, `remaining` 0 by 08:41:01Z.
  No ERROR line in 08:30–09:30Z. The 47 pages are higher than the 42 measured on 2026-10-01
  because one more artist is registered and the discographies grew.
- **Registrations:** 36/36 `complete`; 35 have `last_complete_at` from 08:39–08:41Z. The 36th is
  Rude John (10-10). It is still fenced as unconsumed and correctly was not re-opened.
- **No new release** came up in this pass: 0 `lyrics_artist_albums` rows have `first_seen_at`
  ≥ 08:38Z. That is plausible at ≈ 2 releases a week. Pickup of new releases was already shown
  on 10-18, when the pass found the two 10-16 releases.
- **The back-catalogue drained** on 10-18 at 13:39Z. 22 runs read 849 and ingested 477; 372 were
  below the gate, 0 unavailable, 0 failed, 0 capped. Follow jobs now: **863 resolved**,
  372 `album_below_popularity_gate` (resting 30 days, as decided), 3
  `album_partially_ingested`, 1 `album_has_no_tracks`, and **0 `album_not_in_catalog`** (was
  846). `albums` is 6,173.

Every item on this step's Verification list is now met. The kill switches were verified in code
and tests, but not thrown in production. The Step 5 smoke ran on 2026-10-18 (lyrics RFC).
**Step 2C is closed.** The two owner items above are still open: the catalog-cap timing, now
6,173 of 8,000, and the Michael Korstick exclusion. They are decisions, not part of 2C's
verification.

---

### Step 2D — Residual failures

After the Step 2C decision.

- Remeasure `album_not_in_catalog` and failed work by reason, age and retry eligibility. Count the
  686 `follow`-origin back-catalogue jobs under Step 2C, not here; they are a coverage gap, not
  failures. The non-follow `saved` job is residual.
- **Subscription guard.** A blank `claude exit 1:` must not count as a throttle unless the CLI's JSON
  envelope says so; read the stdout the guard currently discards. No spend. The change goes into
  `myblog_shared_db`, then each consuming service's pin moves to the new `main` SHA. The regression
  test must fail on the 2026-07-28 rule, and a genuine throttle envelope must still cool down. It
  needs no spend decision and caused a three-day outage, so it is a candidate to run earlier. The
  order stays as the owner set it unless the owner moves it.
- **Copyright refusals.** Measure the refusal rate and classify refusal output as terminal for that
  source revision, rather than letting lease expiry re-claim it indefinitely.
- Separate terminal/source-missing rows from stranded retryable work.
- Use bounded, justified remediation with before/after counts.
- Do not reset all failures or overwrite completed/manual translations.
- Give larger newly found defects their own scoped entries.

#### Step 2D redefinition — 2026-10-05

**Owner decision (2026-10-05, in-session):** narrow the step and record it instead of implementing
it. Automatic Claude translation is being retired in favour of explicitly requested Chat
translation (ws #1022 and backend #179, both draft), which removes the premise of two of the three
legs above. Nothing was changed in any service; this is a disposition, not a delivery.

What the read found (read-only, workspace `origin/main` `6bb5fcd`, shared_db `98875c8`):

- **#1022 retires every Claude dispatch on the translation path:** `lyrics_translate_poller`,
  `genius_translate_poller` and `lyrics_demand_translate` return before DB/model work, and the
  demand selector is fenced to `translator_version = 'claude.sonnet/v2'`.
- **The subscription guard outlives #1022.** `coordinated_run` / `ensure_subscription_available`
  are still called by `research_poller`, `editor_buckit`, `buckit_nightly`, `genre_heal_poller`
  and shared_db `scripts/backfill_genres.py`. The 2026-07-28 rule (a blank `claude exit 1:` read
  as a throttle) is still on `main` for all of them.
- **No Claude CLI job is running today.** On the owner's machine the only loaded `com.myblog.*`
  launchd job is `cdp-reaper`. The `buckit-nightly`, `genre-heal-poller`, `research-poller` and
  `genre-backfill` plists are installed but not loaded, and the translation jobs are already
  disabled. With no consumer running, the misclassification cannot cause another outage.

Disposition per leg:

| Leg | Disposition | Trigger to reopen |
|-----|-------------|-------------------|
| Subscription guard | **Deferred, conditional.** The design above stands unchanged (read the discarded stdout envelope, a regression test that fails on the 2026-07-28 rule, a real throttle still cools down, shared_db first, then every consumer's pin). | Before any Claude CLI launchd job is loaded again, or any of the consumers above is run on a schedule. Run it first in that session. |
| Copyright refusals | **Dropped.** The re-claim loop it targeted belongs to the runner #1022 retires. On the Chat path the owner requests each translation directly and sees a refusal immediately. | The Claude translation runner is revived. |
| Residual failures | **Recorded as frozen, no remediation.** The 2026-10-05 read was `done` 1,915 / `retryable_error` 169 (23 on 10-01) / `ready` 93 / `running` 70. With no runner, these rows stay where they are, and `running` rows whose lease expires have nobody to re-claim them. No reset, no overwrite. | A failure visible to a user on the Chat path, or a decision on what to do with the frozen `claude.sonnet/v2` rows once #1022 lands. |

The `album_not_in_catalog` waiting jobs stay under Step 2C (held back-catalogue leg), as above.

**Execution record (2026-10-15) — subscription-guard leg reopened by its trigger.**

- **Trigger met, out of order.** All four Claude launchd jobs (`research-poller`, `buckit-nightly`,
  `genre-heal-poller`, `genre-backfill`) had been unloaded since the 2026-09-27 reboot. The `album_research`
  queue then held a waiting row and nothing drained it. On the owner's instruction the four were
  re-bootstrapped at 21:58 KST **before** this leg ran: the gate was read only after the reload. The owner
  chose to keep them loaded while the leg ran. While they are loaded, a misread can do no more than cause a
  false shared cooldown.
- **Measured, $0:** `claude -p --output-format json --model no-such-model-xyz` (CLI 2.1.300) exits 1.
  Its stderr holds only a tag, and its stdout holds the full envelope (`is_error`, `api_error_status: 404`,
  `terminal_reason: api_error`, `result`). The 2026-07-28 diagnostic was blank because `CliEngine`
  discarded that stdout.
- **Fix, shared_db #87:** `CliEngine` appends the envelope to the exit diagnostic, and `is_throttle_error`
  drops the `claude exit 1:` rule. A 429 envelope or a usage-limit `result` text still cools down.
  Mutation-checked in both directions.
- **Pins:** the consumers are the workspace scripts running in the backend and worker venvs, so the
  backend and worker pins move. Music does not import `myblog_shared_db.llm`, so its pin stays.
- **Workspace twin:** `scripts/tests/test_llm_subscription_guard.py`'s blank-exit test is inverted. With
  `myblog_backend` and shared_db present (the file imports `app.*` and prefers
  `ROOT/myblog_shared_db/src`), the file runs **24 passed** on `08b2ee7`. The old test fails only its
  blank-exit case there, and the new test fails only its inverted case on `e4e98b9`. Its tests need the
  nested repos: in a bare worktree nine of them fail with `No module named 'app'`, which is not a defect.
- **Pins and the local runtime:** backend #185 and worker #110 move the pins to `08b2ee7`. The backend and
  worker venvs, which are what the launchd jobs import, were reinstalled at `08b2ee7`
  (`is_throttle_error("claude exit 1: ")` is `False` in both). The shared checkout the plists run was
  sitting on a detached `9ba84f6`, 42 commits behind and without the ws #1052 heartbeat writers. With
  the owner's approval it moved to `origin/main`.
- **genre-backfill heartbeat:** the FEAT-automation-admin 2e carry-over is done in shared_db #88, which
  runs the plist under `automation_heartbeat.py exec`.
- **Subscription-guard leg: delivered.** It needs no prod smoke: the consumers are local, and a misread
  now leaves a diagnostic in the agent logs instead of a silent cooldown.
**Step 2D's part of the 2B–2D Exit is met by this explicit deferred/dropped disposition.**

**Exit (Steps 2B–2D):** each operational leg has deployed/verified evidence or an explicit
blocked/deferred disposition.

---

### Step 3 — Inspect real user journeys

Read-only measurements and browser journeys; reversible writes only in an authorized test account.

**Journeys:**

- Search → save → organize → play → lyrics.
- Signed-out action → login → resume.
- Saved album → rating or long-form note → return later.
- Owner note/research → draft → preview.
- Sync/import accepted → completed.

Include desktop/mobile and owner/member/signed-out states where relevant.

**Record:** deployed revision and observation date; connected-service capability; attempted and
completed actions, errors, steps and elapsed time; missing access and unverified paths; fresh usage
counts with denominators.

Do not publish a review or recruit users merely to satisfy validation. Do not equate missing evidence
with missing demand. Evaluate long-form notes separately from bounded rating comments.

**Deliverable:** a dated user-journey report with at most three ranked improvements and one
recommended next item — or a recommendation to avoid new features if the evidence does not support
them. Rank by affected users, severity, frequency, effort and regression risk.

**Exit:** observations are reproducible; defects have owners and plan entries; the owner selects the
next product investment.

**Rollback:** remove authorized test fixtures; keep dated observations without secrets or private
content.

## Open questions

1. ~~**RFC lifecycle approval**~~ — **resolved 2026-09-30**: the owner accepted the RFC in-session
   (`draft` → `accepted`). Promotion to `in-progress` is a separate owner decision.
2. ~~**External playback observation policy**~~ — **resolved 2026-10-01** (owner, in-session): a
   conditional 10 s read while the lyrics viewer is open, quiet unless something changed. The
   exception and its bounds are owned by finding E; delivered as front #449. *History: the
   question was to define the latency/mechanism and reconcile the no-polling rule before
   introducing regular polling; the bounded discovery retry (front #448) did not answer it.*
3. ~~**Recurring catalog refresh cadence and spend**~~ — **resolved 2026-10-01** (owner,
   in-session): approved at 24 h, measured at 42 provider pages a day. Record under Step 2C.
4. ~~**Back-catalogue ingestion spend**~~ (added 2026-09-30) — **resolved 2026-10-01** (owner,
   in-session): approved for releases with popularity ≥ 20 only — 374 of the 686 waiting `follow`
   albums — with the catalog cap raised. The 312 under the gate stay out. Record under Step 2C.
5. **Next product investment** — decide after Step 3 rather than from old usage counts.

## Decisions log

| Date | Decision | Step |
|------|----------|------|
| 2026-09-28 | Owner requested a coordinating RFC and a first-priority plan entry for progress reconciliation, lyrics reliability/operations and evidence-based product review. | — |
| 2026-09-28 | Owner reported homepage lyrics access and open-viewer next-track failures and asked for both to be added to the plan/RFC. | 2A |
| 2026-09-28 | Frontend repair designated Step 2A, the first runtime priority; transaction, recurring refresh and residual-failure legs follow as 2B/2C/2D. | 2A–2D |
| 2026-09-29 | Documentation handoff prepared because the original integration could not write to GitHub (`403 Resource not accessible by integration`). This is not evidence of implementation, deployment or lifecycle promotion. | — |
| 2026-09-29 | Re-check of worker `main` (`e29b669`) found the `4d4c181` service change already merged via worker #104 (`4ece539`); only its real-DB regression test is missing. Step 2B rescoped from "port" to "prove and confirm deployed". The no-polling rule's "D28" attribution recorded as unresolved (finding E). | 2B, 2A |
| 2026-09-30 | Rebuilt on workspace `main` `9318958`; the original PR's branch conflicted with #1013 in `docs/plan.md`. The Step 5 post-delivery audit (#1013) was absorbed as the evidence baseline. Findings 1 and 5 were rewritten against it. Step 2C gains the back-catalogue ingestion decision (OQ4), the rollback-lever note and the unrun Step 5 smoke. Step 2D gains the subscription-guard fix and copyright refusals. Worker `4d4c181` finding re-confirmed. Status stays `draft`. | 1, 2C, 2D |
| 2026-10-01 | Step 2B found its own premise false: the real-DB regression test was already on worker `main` (`tests/integration/…`, in #104), looked for at the wrong path twice. Owner approved in-session narrowing the step to proof — CI execution, mutation, deployed bundle, residual-path read, bounded log observation — with no worker change. Record under Step 2B. | 2B |
| 2026-09-30 | **Owner promoted the RFC to `in-progress`** in-session and chose the Step 2A rollback part first (cases 3, 4, 6, 7; OQ2-independent). Delivered as front #447 (`048fc31`); record under Step 2A. Review changed the session's boundary burst: `idle` is no longer a settled answer. | 2A |
| 2026-10-01 | Owner chose the Step 2A home-discovery part (finding A, cases 1–2). No-polling rule located — a convention without a single owning record (finding E); the bounded retry after a failed read reconciled there. Delivered as front #448; record under Step 2A. | 2A |
| 2026-09-30 | **Owner accepted the RFC** in-session (`draft` → `accepted`) and chose Step 1 first. Step 1 delivered; execution record under Step 1. Canonical member URL premise found false (prod `/api/members` non-empty) — recorded, decision not re-opened. | 1 |
| 2026-10-01 | **OQ2 resolved by the owner:** external changes are observed by a conditional 10 s read while the lyrics viewer is open (option A of three). This reverses, for song identity and observed discontinuities only, the 2026-08-01 acceptance of the "phone operated while the tab stays visible" gap; the no-periodic-re-sync rule itself stands (an agreeing read changes nothing). Owner also confirmed watching a paused track for 5 minutes. Finding E now owns the exception. Delivered as front #449. | 2A |
| 2026-10-01 | **OQ3 and OQ4 resolved by the owner** from the Step 2C read-only measurement. Refresh approved at 24 h (42 pages/day). Back-catalogue approved for popularity ≥ 20 only (374 of 686 releases, ≈ 1,000 translations) with `MAX_CATALOG_ALBUMS` raised; follow coverage is recorded as complete within the curation gate, not complete. Nothing activated; implementation is a separate leg. Finding 5's refusal count corrected. | 2C, 2D |
| 2026-10-05 | **Owner narrowed Step 2D** in-session because automatic Claude translation is being retired (ws #1022, backend #179, draft). Subscription-guard fix deferred until any Claude CLI job is loaded again; refusal classification dropped; residual translation work recorded as frozen. No service change. Record under Step 2D. | 2D |
| 2026-10-09 | Owner reported a silent ▶ (the bar changed, no sound) and a late bar on cold start. Root cause measured: a running desktop app as the active Connect device accepted `PUT /play` 204 and played nothing; rung 1 trusted the 204. Owner chose the read-back with automatic Buckit fallback, and an immediate "재생 준비 중" bar. Delivered as front #454; record under Step 2A item 5. Item 4 (mobile → app) is still to be reconfirmed. | 2A |
| 2026-10-11 | Owner follow-ups for 2A. Front #454 confirmed normal by the owner on a real device. Lambda concurrency rechecked read-only: still 10, 0 throttles in the 4 days since front #453, peak 8/10. Owner will request the raise. Item 4 reconfirm: no preference given, so it stays undecided and unimplemented. Record under Step 2A. | 2A |
| 2026-10-18 | Owner approved, in-session, activating the held Step 2C work at the 2026-10-01 scope (24 h refresh, back-catalogue at popularity ≥ 20), plus worker INFO logs. Shipped as worker #124 and #125, deployed 08:18Z. Observed in production: refresh reachable with no new follow, back-catalogue ingest resolving jobs (387 → 425 follow jobs resolved). The actual 24 h interval is still to be observed. Open for the owner: the catalog-cap timing (~6 weeks) and a Michael Korstick exclusion. Record under Step 2C. | 2C |
| 2026-10-19 | Step 2C actual interval observed read-only: the refresh re-enqueued itself at 08:39Z, 24 h after the previous pass with no new follow, and completed (47 pages, 0 deferred). Back-catalogue drained (863 follow jobs resolved, 0 `album_not_in_catalog`). **Step 2C closed.** Catalog-cap timing and the Korstick exclusion stay open for the owner. | 2C |
| 2026-10-20 | Lambda account concurrency read back as 1000 — the 2A quota item closes. Owner chose to close 2A Exit only after a phone and member session (checklist P1–P6 under Step 2A), and for item 4 a phone test first (P3). | 2A |
| 2026-12-24 | Owner chose the desktop signal plus the mini window's idle-loop fix; finding E amended (new trigger, third watching surface). No interval changed. | 2A |
