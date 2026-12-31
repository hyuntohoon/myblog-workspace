# FEAT-lyrics-sonnet-local: translate with Claude Sonnet from the owner's Windows PC

- **Status**: accepted (owner, 2026-12-24)
- **Owner**: site owner
- **Created**: 2026-12-23
- **Plan row**: `plan.md` → FEAT-lyrics-sonnet-local
- **Replaces on acceptance**: the executor described in [FEAT-lyrics-chat](FEAT-lyrics-chat.md). Queue, schema and viewer stay; the lyrics prompt gains the sentence-mark instruction.

---

## Goal

Lyrics and Genius-annotation translation runs on the owner's Windows PC with Claude Sonnet through the owner's Claude subscription (`claude -p`). No GPT, no Claude API key, no dependency on the Mac. New translations also say which lines continue the previous line's sentence, and the mini player and web viewer show such lines together.

## Non-goals

- Claude API, Batch API, or any cloud executor.
- Automatic fallback to another model, or prompt changes meant to get around a refusal.
- DB migration, or a new `translator_version` (only option C of Step 6 would need one). The contract changes are one new `location` value (Step 3) and one optional segment field (Step 5).
- Recreating a catalog-wide translation sweep.
- Marks for Korean songs (they skip translation) and for Genius annotations.
- The other changes in the lyric mockup (readability, short window, scroll pause). They are front-only and separate from this RFC.
- Retranslating or marking existing songs, until the owner decides (Step 6).

## Current state

- `scripts/gpt_queue_worker.py` + `gpt_translation_store.py` run under launchd `com.myblog.gpt-translate-poller` on the Mac, from a frozen runtime. Whether it still runs, and the current backlog, are **not verified**.
- `scripts/claude_fallback_client.py` already calls `claude -p` with no tools, settings or MCP from an empty directory. It runs only during a GPT usage-limit wait, one slot, 50 calls a day, and refunds every failure.
- Unix-only code: `PrivateState` in `gpt_plan_auth.py` (`fcntl`, `getuid`, `O_NOFOLLOW`), `myblog_shared_db/llm/subscription_guard.py` (`fcntl`, `getuid`), and the installer (`launchctl`, `.venv/bin`).
- The Windows PC has Python 3.12 and git; it has no `claude` CLI, no AWS CLI and no AWS credentials.
- The retired Claude Sonnet engine answered 199 of 2,247 rows with prose refusing to translate copyrighted lyrics. It also refused one test song, "It Might Be Time", 4 of 4 times. Current Sonnet is **unmeasured** on real lyrics. (A 12-line sample of invented text on 2026-12-23: aligned 12/12, no refusal. It says nothing about real songs.)

## Target state

**Engine.** `claude -p` with a pinned Sonnet model id (`claude-sonnet-5-6`), the existing `INSTRUCTIONS` (plus the sentence-mark instruction for lyrics), one source per call, one call at a time, through the subscription guard. The child process environment drops `ANTHROPIC_API_KEY` and `ANTHROPIC_AUTH_TOKEN`, because `-p` uses a key over the subscription when one is present. Subprocess I/O is explicit UTF-8 (the Korean Windows default is not).

**Scope.** Unchanged: explicit requests, member album demand, matched Genius annotations.

**Refusals and failures**, checked in this order:

| Order | Outcome | Handling |
|---|---|---|
| 1 | Not signed in, account rejected, unknown model, CLI missing | claim released, attempt refunded, worker paused with a reason until the owner re-enables |
| 1 | Subscription throttle or cooldown | claim released, attempt refunded, run ends, scan cursor and request priority restored |
| 2 | `stop_reason: "refusal"`, even when the envelope says `is_error` | `refused`: terminal |
| 3 | Non-empty prose with no `[` | `refused`: terminal (the store already treats it so) |
| 4 | Empty or broken JSON, or an array that fails shape or alignment | `invalid_output`: existing two-attempt cap; pause after 5 in a row (configurable) |
| 5 | Timeout | existing temporary-error backoff |
| 5 | Unrecognised CLI error | temporary-error backoff; pause after 3 in a row |

A refusal cannot be undone, so the worker also **pauses after 5 refusals in a row**. A refusal written inside a valid array passes validation; Step 0 decides what text check is needed. The guard is asked (`ensure_subscription_available()`) before any claim.

A systematic format failure would work through the whole queue, so the worker also **pauses after 5 unusable outputs in a row** (owner, 2026-12-24; `worker_control.py invalid-pause N` changes the number). Only a usable output resets the count. The pause reason is `invalid_streak`; it claims nothing, so waiting sources use no attempt. `worker_control.py status` shows it and `enable` resumes.

A manual request whose source is **stopped** is set to `failed` with the work row's `last_reason` as `error` (today it stays `requested` for ever). The store needs a distinct "stopped" signal: its 409 also means "busy", "not due yet", "slots full" and "manual edit kept", which must not be marked. Accepted limits: the viewer offers 재요청 on a failed row, and pressing it fails again without a model call; re-requesting an older translation that is then refused hides its old Korean text; a refused Genius annotation stays `pending`. Album demand for a refused track stays untranslated. Sources GPT already refused or exhausted stay stopped, because `translator_version` is unchanged (`chatgpt/*-v1` names the prompt and schema; the `model` column records the real model).

**Sentence grouping** (lyrics only; owner-approved [mockup](https://claude.ai/artifact/Lnhj3mgcZ9n4JXDdusijMC), 2026-12-23).

- Each segment may carry `cont: true`: it continues the previous line's sentence. Lines stay 1:1 with their timestamps; nothing is merged.
- The prompt asks for translation with the whole sentence in view, at most 4 lines in a group, and no mark when unsure.
- A bad mark never fails a translation. Any `cont` that is not exactly `true` is dropped, both before `submit` compares with a completed result and in `attach_translation`. The worker also drops marks on the first line, on an empty (gap) line or the line after one, and beyond the fourth line of a group.
- Code that would reject or drop the field today: the output-format sentence that `argv()` in `claude_fallback_client.py` appends (`{i,text_ko}` only, which contradicts the mark instruction), `_shape` in `gpt_plan_client.py` (exact key set; the Claude client uses it), `_result` in `gpt_translation_store.py` (keeps `i`, `text_ko`), `attach_translation` in backend `lyrics_service.py` (copies `text_ko` only), and the `LyricsSegment` schema. `complete_work` in shared_db ignores extra keys, and `segments` is JSONB, so there is no DB migration. `argv()` and `_shape` also serve Genius annotations: `cont` is allowed for `kind == "lyrics"` only.
- The mark instruction is appended after the existing lyrics prompt, whose wording the owner compared models on. `test_gpt_prompt_mirror.py` then stays green.
- `translator_version` stays. A song translated before this keeps no marks and displays as it does now.

**Scheduling and state.** A Windows Task Scheduler task, every 5 minutes, as the signed-in user, without a console window; a lock file prevents overlap. State under `%USERPROFILE%\.local\share\myblog-translate\`: enabled, model, daily cap, scan cursor, usage. A small command-line control (status / enable / stop / cap) replaces the GPT setup web page. The frozen-runtime installer is kept and ported.

**Windows porting points.** The native `claude.exe` only (an npm `claude.cmd` would pass the multi-line prompt through `cmd.exe`), started with `CREATE_NO_WINDOW`. The worker writes its own log file, since Task Scheduler does not redirect output. UTF-8 is explicit for state files and installer reads and writes too. A busy lock must still end the second start quietly, and a blocking lock must wait past the about 10 seconds that `msvcrt.locking` allows by itself.

**Limits.** **No daily cap at first** (owner, 2026-12-23): the point is to see that it works. The current store refuses when `daily_cap <= 0` or is reached, so Step 2 adds an explicit "no cap" value, and the cap stays available to set later. Without it, a backlog runs one call after another until the subscription throttles, which also stalls the owner's other Claude work; the guard's cooldown, the refusal pause and the Stop control still apply. The guard sees neither interactive sessions nor other machines' jobs.

**Visibility.** Heartbeat key stays `gpt-translate-poller`, so the admin pause button keeps working without a shared_db key change. The catalog's name, executor and provider text change, and `location` gains `windows`.

## Risks accepted by the owner

Recorded so they are not re-litigated (2026-12-23).

- Claude Code's [legal page](https://code.claude.com/docs/en/legal-and-compliance) scopes subscription sign-in to ordinary use and does not permit developers to route requests through plan credentials on behalf of users. This queue includes member demand and runs unattended. The account could be limited. Owner-only scope was offered and declined: **member requests are included**.
- Translation stops while the PC is off.
- The PC needs AWS credentials able to read the SSM parameter `/myblog/backend`. That parameter holds the production database URL, and whatever else is in its JSON.

## Steps

Each step is one session and independently mergeable. Nothing touches production or the live worker before Step 4.

### Step 0 — Measure Sonnet on real sources (no repo change)

Owner installs Claude Code on the PC and signs in. Run about 20 songs and 10 annotations through the fallback client's exact CLI flags. Include "It Might Be Time" and some rows the old engine refused, and report those apart from the rest. Also record the raw envelopes for a refusal, a signed-out CLI and a bad model id. No DB writes. Run the prompt with the sentence-mark instruction and the adjusted output-format sentence, and record wrong marks and missed ones.

**Verification**: a table of refusals, alignment failures, latency and token usage, plus the saved envelopes, a check of array contents for refusal text, and the owner's judgement of quality. **The owner decides whether to continue.** Also confirms the model id and flags work on Windows.

### Step 1 — shared_db: subscription guard runs on Windows

Replace the direct `fcntl` / `getuid` use with a lock that works on both systems; behaviour on macOS and Linux unchanged.

**Verification**: `pytest` on Linux (required check) and the guard tests on the Windows PC, including two processes contending for a lock held longer than 10 seconds.

**Rollback**: revert; no data involved.

### Step 2 — workspace: Sonnet worker for Windows

Sonnet becomes the only engine; GPT auth, client and setup page are removed. Port state, locks and installer. Apply the refusal table above, and the sentence marks in the prompt, validator and store. Update `docs/contracts/lyrics-chat.md` and FEAT-lyrics-chat.

**Verification**: full `scripts/tests` against the Neon test branch, 0 skipped, run alone; a test per row of the refusal table with a stub CLI; the installer builds a runtime on the Windows PC (this is also where Linux-only pins in `requirements.lock` would show).

**Rollback**: revert. The queue is untouched.

### Step 3 — backend and front: automation catalog

Add `windows` to `Location` in `automation_catalog.py` and update the job row and labels. Follow `docs/contracts/README.md`: backend `openapi.json`, `docs/contracts/openapi.json`, front `api.gen.ts`. Give the front a label and sort place for the new value (it would otherwise show the raw word).

**Verification**: required checks in both repos; the admin automation page in a real browser.

### Step 4 — Cut over (each action needs the owner's go-ahead)

1. Stop the Mac worker (both would share the queue and the daily budget): launchd job disabled and booted out, its `enabled` false, and no live `running` lease. A stale heartbeat alone is not proof, since a sleeping Mac resumes on wake.
2. Owner sets up AWS credentials on the PC.
3. Install disabled. Run one smoke item. Check the row and the viewer, including how a `failed` request looks.
4. Enable the scheduled task.

**Verification**: one scheduled run saves an item without help; the heartbeat shows fresh on the admin page.

**Rollback**: stop the task. Sources, demand and finished translations stay.

### Step 5 — backend and front: serve and show the marks

Add optional `cont` to `LyricsSegment`, copy it in `attach_translation` only when the translation is `done` and current, and follow `docs/contracts/README.md` (backend `openapi.json`, workspace contract, `schema.sql` comment, front `api.gen.ts`). The mini player **and the web lyrics viewer** (owner, 2026-12-23) highlight a group together and keep it spaced as one sentence, as in the mockup (`MiniPlayer.tsx`, `LyricsViewer.tsx`; check whether `LyricsSheet.tsx` needs it). Independent of Step 4; before Step 2's marks exist it changes nothing.

**Verification**: required checks in both repos; a real-browser clickthrough with a marked and an unmarked song.

**Rollback**: revert; stored marks are ignored.

---

### Step 6 — existing translations (only after the owner chooses)

Songs already translated have no marks. First count them read-only (not known yet; the GPT worker ran hundreds of requests a day, so expect thousands). Each processed song is one model call, sharing the subscription limit with new translations.

| Option | What it does | Cost | Risk |
|---|---|---|---|
| A. Leave them (default) | Only new translations group | none | Old songs look as before |
| B. Marks-only pass | Sends the source lines, gets back line numbers, adds marks to the stored rows; Korean text untouched | One call per song; much less output than a translation | Unverified. The old Korean was not written with sentences in view, so a grouped pair may read awkwardly. Refusal rate unmeasured (the input still contains the lyrics) |
| C. Retranslate | New Korean and marks | One full translation per song | Replaces existing text with Sonnet's. Refused songs must keep the old text |

What each needs, beyond the above:

- **B**: its own write path, since finished work rows are otherwise immutable. Only `done`, current-fingerprint, `origin='poller'` rows; the update is guarded by the `updated_at` that was read. It also marks the matching `done` work row (keeping `_translator_model`), because a lyric re-pick with the same text requeues the song and `prepare` then republishes the stored work result, which would drop the marks. A local list of track id, outcome and time drives selection (a refused song is not tried again), and rollback. If a daily cap is set later, B must count against it too: the worker's cap only counts work-row attempts. Manual translations are left alone.
- **C**: a new `translator_version` (the same one republishes the cached result without a model call); the daily cap, running slots, `submit` and `fail` made aware of both versions; the backend catalog's `GPT_LYRICS_VERSION` and `_GPT_QUEUES`; a producer that does not set the row to `requested` (that hides the Korean until success); and a way past the early `cached` return in `prepare`. A new version would also reopen sources stopped under the old one, so C must select only songs that have a finished translation.

**Recommendation**: A now; try B on 10 songs after Step 4 and let the owner judge how it reads. Drop it if it reads badly; consider C only for songs the owner picks.

**Verification** (B or C): Korean text byte-identical after B; a count of processed, refused and unchanged rows from the list; the owner's check in the viewer.

**Rollback**: B removes the `cont` keys from the songs on its list only. C needs the old segments saved before the run.

---

## Step 0 results (2026-12-24)

One attempt per item, `claude -p` with `claude-sonnet-5-6` on the owner's Windows PC (Pro plan). Read-only DB access; nothing written.

- **Lyrics: 20/20 aligned, 0 refusals**: "It Might Be Time", 9 songs picked from rows where the retired Sonnet engine left a Korean prose answer, and 10 songs with a finished translation. Average 10.7 s and about 1,800 output tokens a song.
- **Sentence marks:** 11 of 20 songs got them; the longest group was 3 lines.
- **Annotations: 4/10 at first.** All 6 failures returned the Korean under `text` instead of `text_ko`. With one added sentence naming the key, 10/10 passed. Step 2 must include that sentence and keep the shape check.
- **Limits of the measurement:** a small sample (0 refusals in 20 does not rule out a rate of about 10%); line splitting was a simplified copy of the backend normalizer; translation quality is for the owner to judge; the share of the Pro usage limit per song was not measured.
- **Found on the way:** the last completed GPT work row is dated 2026-11-11, so the Mac worker appears to have stopped; 1,074 annotations are pending.
- **Access:** IAM user `myblog-translate-pc` exists (created 2026-12-24 with the CLI, outside Terraform), limited to reading and decrypting `/myblog/backend`. It has no access key yet.

---

## Step 3 results (2026-12-30, after the cutover)

- **Merged and deployed**, in contract order: backend [#193](https://github.com/hyuntohoon/myblog_backend/pull/193) `14d2767`, workspace [#1176](https://github.com/hyuntohoon/myblog-workspace/pull/1176) `fee9a56`, front [#519](https://github.com/hyuntohoon/myblog_front/pull/519) `24bb4c0`. The catalog has the `windows` location; the job key is unchanged.
- **Before merge:** required checks green in all three; backend tests 1247 passed, front 2014 passed; `reviewer` found nothing blocking; real-browser check of a local build at 1440 and 390 px.
- **Production, signed out:** `/api/db/ping` and three public reads 200, `/api/admin/automation` and three other protected reads 401.
- **Production, owner signed in (2026-12-31):** `/admin/automation` shows the `내 Windows PC` group, the Task Scheduler row and the pause button.
- **Not run yet:** `scripts/smoke.sh prod` (needs the test user's password, which only the owner handles), so this step is not Done.
- **The page shows the Mac's heartbeat, not the PC's.** At that check the `gpt-translate-poller` row was one minute old with `engine: gpt`, `enabled: false`, `plan_sign_in_required`: the Mac job had written last. The Windows row still read "recent" from it. The PC worker was checked on the PC instead: the task's last run (01:00 KST) returned 0 and its log showed `claude_cooldown` after a subscription throttle at 00:45. Until the Mac job is booted out, the page cannot be trusted for the PC's health.

---

## Step 4 results (2026-12-30)

- **Mac worker (deviation from 4.1, owner-approved).** The owner could not use the Mac, so the launchd job was **not** disabled or booted out. It was still beating, reported `enabled: false` with `pause_reason: plan_sign_in_required`, and held no live lease (every `running` row had expired). It claims nothing unless someone re-enables it on the Mac.
- **Shared heartbeat row.** While the Mac is on, both workers write `gpt-translate-poller`, last writer wins. Read `details.engine`: `claude` is the PC. A recent beat alone does not show the PC is working. When the Mac is reachable, run `launchctl disable` and `launchctl bootout` for `gui/$(id -u)/com.myblog.gpt-translate-poller`.
- **Access.** The owner issued the access key for `myblog-translate-pc` and saved it on the PC.
- **Install.** Runtime from workspace `1317822`, backend `4d34dc1`, shared_db `8cae895`, under `%USERPROFILE%\.local\share\myblog-translate\runtime`.
- **Smoke.** One album-demand track was saved and published (`claude-sonnet-5-6`, 56 lines, one `cont` mark). The session did not check the viewer or how a `failed` request looks.
- **Schedule.** Task `MyBlog\gpt-translate-poller` registered and enabled, every 5 minutes, no daily cap. The first scheduled run (21:55 KST) saved items without help, and its heartbeat row showed `engine: claude`, `running: saved 17` at 21:59 KST.
- **Order.** Step 3 had not been merged at cutover.

**Stop** (the call in progress finishes; saved translations stay):

```powershell
& "$env:USERPROFILE\.local\share\myblog-translate\runtime\.venv\Scripts\python.exe" "$env:USERPROFILE\.local\share\myblog-translate\runtime\scripts\worker_control.py" stop
```

The same script's `status` shows the state and `enable` resumes. To stop the schedule too: `Disable-ScheduledTask -TaskPath '\MyBlog\' -TaskName 'gpt-translate-poller'`.

---

## Step 5 results (2026-12-31): served and shown in the mini player

- **Merged and deployed**, in contract order: backend [#199](https://github.com/hyuntohoon/myblog_backend/pull/199) `9a393e8`, workspace [#1188](https://github.com/hyuntohoon/myblog-workspace/pull/1188) `4867b00`, shared_db [#95](https://github.com/hyuntohoon/myblog_shared_db/pull/95) `99442f8` (the schema comment's mirror), front [#539](https://github.com/hyuntohoon/myblog_front/pull/539) `8fc935d`.
- **Served:** `segments[].cont` on `GET /api/lyrics/{id}`, only for a finished, current translation and only for a literal `true`.
- **Shown (mini player, per the approved mockup):** the other lines of the sung sentence are lifted; a song with marks has more room between sentences and none inside one; the low window holds a sentence's first half while the second is sung. A song without marks looks as before.
- **Not shown yet:** the web `LyricsViewer`, and the group highlight in the flat style. The mockup drew neither. On 2026-12-31 the owner asked for a new lyrics-only screen; the web grouping goes into that work, not into the old viewer. `LyricsSheet` is unchanged.
- **Before merge:** required checks green; backend unit tests 1250 passed, front vitest 2019 passed; local HTTP smoke of the route with a stand-in database session; `reviewer` found no defect. Real browser (local build, stubbed API and playback, invented lyrics), marked and unmarked: mini player at 375x812, 300x480 and 375x150, live viewer and full sheet at 375x812.
- **Production, signed out:** `/api/db/ping`, `/api/sections` and a music search 200; the lyrics route 401; the deployed `/mini/` stylesheet has the new rules.
- **Not verified:** a marked song in production, signed in; the Tauri window; a physical phone. `scripts/smoke.sh prod` has not run (test user's password), so this step is not Done.

---

## Open questions

Each has a recommendation that is adopted unless the owner says otherwise.

1. **AWS credentials** (Step 4): the dedicated IAM user exists; the owner issues its access key and configures it on the PC.
2. **Existing songs** (Step 6): leave them for now; pilot the marks-only pass on 10 songs.

---

## Decisions log

| Date | Decision | Step |
|------|----------|------|
| 2026-12-23 | GPT is no longer used; replace the engine with Sonnet | — |
| 2026-12-23 | No Claude API; run on the Windows PC with the subscription | — |
| 2026-12-23 | Member requests are included, risk accepted | — |
| 2026-12-23 | Lyric mockup approved, with sentence grouping | 2, 5 |
| 2026-12-23 | No daily cap for now; first see that it works | 2 |
| 2026-12-23 | Sentence grouping goes into the web lyrics viewer too | 5 |
| 2026-12-30 | Cut over without access to the Mac: its worker is off but its launchd job stays loaded | 4 |
