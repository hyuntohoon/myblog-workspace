# CHORE-agent-quality-audit: find bugs, readability and UI/UX problems with parallel agents

- **Status**: draft
- **Owner**: site owner
- **Created**: 2026-12-24
- **Plan row**: `plan.md` → CHORE-agent-quality-audit
- **Repositories**: reads all five service repos; commits only `docs/` until Step 3

---

## Goal

The owner has one ranked list of real problems in the live product (bugs, text that is hard to read, and UI/UX problems), each with evidence a second agent tried and failed to refute. The owner picks what to fix from that list, and the picked items ship as small PRs.

## Non-goals

- Fixing anything during the investigation. Agents do not change a repo, open PRs or deliberately write to production.
- A style or refactoring sweep. Something that works and reads acceptably is not a finding.
- Repeating the 2026-10-16 UI/UX audit. Its shipped and declined items are given to the agents as known.
- Reopening closed decisions: album URLs (D2), 평론-only Canon and hero (D1), the deferred AI steps, launch work.
- Security review as a goal. A security problem found on the way is reported to the owner at once, outside the list.

## Current state

- The last UI/UX audit is `docs/reviews/2026-10-16-front-uiux-audit.md`, taken at front `e73cbad`. `myblog_front` has 52 commits since then. That audit states it did **not** cover owner-account screens, the playback bar or lyrics with Spotify connected, `/write`, or `/admin`. `/mini/` and the Windows shell (`desktop/`) did not exist yet.
- The last cross-repo code audits are `docs/reviews/2026-07-23-current-state-audit.md` and `AUDIT-2026-07-26-system-audit.md`.
- Measured at front `1bb678d`: the largest files are `BucketBoard.tsx` 3,562 lines, `lib/playback/session.ts` 3,199 and `LyricsViewer.tsx` 2,164; 1,046 lines contain an inline `style={{`; about 300 lines set a font size between 8 px and 11.5 px. These are places to look, not findings.
- `CLAUDE.md` names four bug classes that were fixed once and came back elsewhere: a DB transaction held across an external API loop, unsorted bulk upserts, outbound requests without a timeout, and a fix applied to only one copy of duplicated code.

## Target state

A full report as a private artifact with screenshots, for the owner. **The workspace repo is public**, so the committed version, `docs/reviews/<date>-agent-quality-audit.md`, leaves out how to reproduce unfixed bugs and anything seen on owner-only screens. Every finding has:

| Field | Content |
|---|---|
| ID, type | `BUG`, `READ` (reading on screen), `UX`, `CODE` (code readability) |
| Where | `file:line` at a named commit, or URL + viewport + account |
| What happens | What the user sees, or the input that gives a wrong result |
| Evidence | A failing test (in a throwaway checkout, never committed), command output, a screenshot, or for `CODE` the quoted lines and the change they make risky. Without one it goes to a separate *Unconfirmed* list |
| Second check | `confirmed`, `refuted` or `not attempted`, by an agent other than the finder |
| Severity | High: data loss, wrong data, or a blocked task. Medium: a task is harder. Low: everything else |
| Fix size | One PR, several PRs, or needs an owner decision |

### Agent lanes

A, B, C and F are independent and run in parallel. D and E share one browser pane, so they run one after the other: logged out, then the smoke member, then the owner.

| Lane | Looks at | Agent |
|---|---|---|
| A. Playback and lyrics bugs | `lib/playback/`, `spotifyPlayback.ts`, `NowPlaying`, `LyricsViewer`, `/mini/`, `desktop/` | `debugger` |
| B. Backend and music bugs | Services, routes, the four recurring classes | `debugger` |
| C. Worker and shared_db bugs | Handlers, queues, retries, the four recurring classes | `debugger` |
| D. Reading on screen | Type size, contrast, line length, hierarchy, Korean line breaks, both themes | `general-purpose` with a browser |
| E. UI/UX | Real tasks from start to finish, first on the screens the last audit skipped | `general-purpose` with a browser |
| F. Code readability | At most five places where the structure makes a change risky | `architect` |

Each agent gets the commit SHAs, the known-items list, the finding format, and the rule that *no finding* is a valid answer.

## Steps

One step per session; Step 1 may need more than one. Steps 1 and 2 make no deliberate write to production.

### Step 1 — Investigate

1. Record the commit SHA of every repo and write the known-items list (last audits, `plan.md`, closed decisions).
2. **Control for the bug lanes.** Each of A, B and C also reviews one checkout from just before an already fixed bug in its area, without being told. A lane that misses it still reports, but the report says so next to its count, because "nothing found" from that lane then means little.
3. Run lanes A–F. D and E use 1440 px and 390 px, light and dark. The owner does both sign-ins (smoke member and owner) in the browser pane; agents never handle a password. An account that is not signed in is listed as *not covered*. Save each lane's result as soon as it finishes; if the usage limit is hit, continue from the first unfinished lane.
4. Give each High and Medium finding to a different agent whose task is to refute it: by running it where that is possible, otherwise by checking the cited evidence.
5. Merge duplicates, publish the private artifact, and commit the public version.

Browser lanes only look: do not type in any field (album memos autosave) or press a control that saves, syncs, requests, plays or publishes. Opening the owner's bucket board starts its normal library sync by itself; that is accepted. A flow that must write is run against a local stack that does not use the production `DATABASE_URL`, or listed as not covered.

**Verification**: every High and Medium finding has evidence and a second check; the report states what was not covered, the control result per lane, and the count found / confirmed / refuted.

---

### Step 2 — Owner picks

Bring the owner the confirmed list, ordered by severity, with a recommendation of what to fix and what to leave. Record each choice in this RFC and group the chosen items into PR-sized batches.

**Verification**: every High and Medium item is marked fix, later or declined. A declined item goes on the known-items list so that it is not reported again.

---

### Step 3 — Fix, one batch per session

Bugs first. A bug fix carries a test that fails without it. A UI change is shown to the owner as a mockup before it is built. The normal merge gate and production smoke apply.

**Verification**: each batch's own PR gate, plus the finding re-run on production and marked closed in the report.

**Rollback**: revert the batch's PR.

---

## Open questions

Each has a recommendation that is adopted unless the owner says otherwise.

1. **What does "readability" (가독성) cover?** Recommended: reading on screen is the main subject (lane D), and code readability is a small separate lane capped at five items (lane F). Blocks: Step 1 lanes.
2. **Owner-only screens.** Recommended: the owner signs in once in the browser pane during Step 1, and the agents only look. Otherwise these screens stay uncovered, as in October. Blocks: that part of lanes D and E.
3. **When to run.** Six lanes and the second checks share the Claude subscription limit with the translation worker, which has no daily cap at first. Recommended: run Step 1 before FEAT-lyrics-sonnet-local Step 4 starts the worker, or with the worker stopped. Blocks: scheduling of Step 1.
4. **Overlap with OPS-project-stabilization Step 3** ("Inspect real user journeys"). Lane E covers most of its five journeys. Recommended: run those journeys in lane E and let one report serve both. Blocks: lane E scope.

## Decisions log

| Date | Decision | Step |
|------|----------|------|
| 2026-12-24 | Owner asked to register an agent-run investigation of bugs, readability and UI/UX problems. | — |
| 2026-12-24 | Owner asked to start the investigation, then to fix confirmed problems and deploy them. Steps 1–3 therefore overlap, instead of one step per session. The Status line is unchanged; promoting it is the owner's call. | 1–3 |
| 2026-12-25 | Next on the last queued song pauses the music and clears the bar (recommendation adopted). | 3 |
| 2026-12-26 | Owner chose every recommended design: A1 calendar starts at today, B1 small text up, C1 genre outline scrolls with the page, D1 albums in a genre, E1 four artists first in search, F2 name and one-line introduction, G1 plain words. | 3 |
| 2026-12-26 | Owner asked to shorten or remove unneeded wording on every screen, and to see the changed wording before it ships. | 3 |
| 2026-12-26 | Owner approved the whole wording proposal, and with it two removals: the Pocket tray design panel (the tray keeps its default look) and the Spotify tab in the member dashboard (Settings has the same controls). The privacy notice is excluded: the owner reads its full text first. | 3 |
| 2026-12-27 | Owner read the full text of the corrected privacy notice and approved it as written. Announced 2026-12-27, effective 2027-01-03 (front #531). | 3 |
| 2026-12-27 | Owner approved the mock-up for one page width (1160px, front #532) and for choosing the English and Korean lyric fonts separately (front #533). | 3 |
| 2026-12-27 | Owner asked for a review of the functional code inside every page. Four agents read the writer, member, public and player pages; confirmed bugs were fixed in front #534 to #538 and backend #197. | 1, 3 |

## Progress

Public summary only. Unfixed bugs are not described here in a way that shows how to trigger them.

| Area | Shipped | Production check |
|---|---|---|
| Backend | #194, #195, #196, #197 | Comment on each PR |
| Worker | #127, #128 | #128: 0 timeouts in 242 runs over 9.6 h; 11 in 260 runs over the same time before it |
| Front | #521 to #538 | Comment on each PR (#536 shipped with the #537 deploy) |
| Workspace | #1179, #1180, #1182 | #1180 takes effect at the next local poller install |

Not covered so far: real Spotify devices (moving sound to a phone, waking from sleep), the real sign-in round trip, saving a post or rating on production, and signed-in screens in the dark theme or at phone width.

Page code review of 2026-12-27, seen but not proven, so not changed: cancelling a social login may send the reader back to the login page again, and Enter during Korean input may search twice from the header.

### Waiting for an owner decision

1. Design F2 needs the public display name and the one-line introduction.
2. Last.fm: its API now refuses the sync unless the account is Pro. Pay, or remove the integration.
3. Clearing the worker dead-letter queue. Its messages come from the timeouts fixed in worker #128; its alarm stays on until they are gone.
4. Repairing data written before the fixes: artists marked as not found during MusicBrainz outages, and albums stored with only their first 50 tracks.
5. Tracked releases below the popularity floor (see `plan.md`, DATA-tracked-release-day-ingest).
