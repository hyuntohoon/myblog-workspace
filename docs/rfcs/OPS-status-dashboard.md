# OPS-status-dashboard: a live status board derived from plan.md and the RFCs

- **Status**: in-progress (Step 1) — accepted and Step 1 authorized by the owner in-session 2026-12-18
- **Owner**: site owner
- **Created**: 2026-12-18
- **Plan row**: `docs/plan.md` → OPS-status-dashboard
- **Repositories**: `myblog-workspace` only (plus one claude.ai artifact, which lives outside git)

---

## Goal

The owner can open one page, from any device and after any gap, and see what is in progress, what
was decided, what is waiting on the owner and what finished. The page is a claude.ai artifact backed
by its own database, and any Claude session can update it. `docs/plan.md` and `docs/rfcs/*.md` stay
the only source of truth. The board shows a copy of them plus an append-only log of what sessions
did, and it shows clearly when that copy is stale or out of agreement.

## Non-goals

- Replacing `plan.md` or the RFCs, or editing them from the board. The board is read-only for
  people; only sessions write to it, and only through the procedure below.
- Session telemetry (tool calls, tokens, latency). Hook-based observability tools already cover
  that, and it does not answer "where does the work stand".
- Syncing from the owner's Mac. Deferred; see Open question 5.
- Codex. It is dormant (ws #1171) and has no artifact tools.
- Changing the lifecycle rules in `docs/rfcs/README.md`. This RFC only reads them.

## Current state

- **Source documents.** `docs/plan.md` has these sections: `## Active`, `## Owner-only`, the
  2026-07-23 audit section, `## Backlog`, `## Later`, `## Frozen`. Rows are `- **<ID>** — <prose>`.
  Each RFC has a `- **Status**: <state> <prose>` line.
- **A machine-readable layer already exists, for Active rows only.** Each Active row carries
  `<!-- rfc: docs/rfcs/<ID>.md | status: <state> -->` or `<!-- rfc: none -->`.
  `scripts/check_workspace_invariants.py` (`extract_active_rows`, `parse_rfc_status`,
  `extract_rfc_markers`, `validate_plan`) checks in `workspace-check` CI that the marker's state
  equals the RFC's `Status`. The accepted states are `draft|accepted|in-progress|done|retired|reverted`.
- **Outside Active, nothing is checked.** For example, `FEAT-genre-recommendation` (Backlog) has
  RFC Status `frozen`, which neither `docs/rfcs/README.md` nor the checker's state list knows.
- **Rows are mostly prose.** The first bold phrase after the em dash is usually status-like
  (`**accepted 2026-10-17; Steps 1–2 deployed …**`) but free-form. One row runs to several hundred
  words. Product state and RFC state also differ: `FEAT-lyrics-chat` is "live" while its RFC is
  `draft`. The checker treats that as consistent, and that is correct.
- **Completed work leaves `plan.md`.** A finished row is deleted, and history goes to
  `docs/archive/done/YYYY-MM.md` and `git log`. The newest archive file is `2026-09.md`, so
  completions since October exist only in `git log`.
- **Artifact platform constraints** (checked 2026-12-18). A page cannot `fetch` other hosts, so it
  cannot read GitHub itself. A page can declare a `db` capability: shared documents with live
  `onSnapshot` updates. Claude writes to it with the artifact MCP tools (`db_write`, `db_get`,
  `db_list`, `db_query`) using the artifact's slug. Cloud Claude sessions have these tools. Whether
  local Claude Code on the Mac has them is **unverified**: they are not a claude.ai connector.

## Target state

```
origin/main: docs/plan.md + docs/rfcs/*.md
      │  scripts/status_snapshot.py   (reuses the check_workspace_invariants parser)
      ▼
snapshot.json ── gate (V1–V4) ── db_write ──▶ artifact db ──onSnapshot──▶ board page
                                   ▲
 session events (progress / decision / blocked / claim-done) ┘ append-only
```

- **`scripts/status_snapshot.py`** reads `plan.md` and the RFCs **as committed on `origin/main`**
  (`git show origin/main:<path>`), never from the working tree. It emits one JSON document:
  `source {sha, generated_at}`, `items[]` (`id`, `section`, `line`, `headline` = the first bold
  phrase, capped at 200 chars, `rfc_path`, `rfc_status`, `marker_status`) and `warnings[]`.
- **Artifact db**, with rules set so everyone with access can read and only the owner can write:
  - `meta/sync`: `source_sha`, `synced_at`, `synced_by` (session URL), `warnings[]`.
  - `items/<ID>`: the latest snapshot row, plus `state: present|removed`, `removed_at_sha`.
  - `events/<ts>-<rand>`: `{ts, plan_id, type, text ≤ 500 chars, session, branch, merged, ref}`.
    One document per event (db documents are capped, so a growing log is never one document).
- **Board page**. Source is in `tools/status-dashboard/index.html`, published from that file.
  Panels: *In progress*, *Waiting on owner* (the `Owner-only` section plus `blocked` events),
  *Decisions* (`decision` events, newest first), *Finished or dropped* (items that left
  `plan.md`), and *Warnings*: gate warnings, plus "board is N days behind" when `synced_at` is old.
  Each item shows its source line and the commit SHA, so a reader can check it against `plan.md`.

### The gate (verification between parsing and writing)

| Check | Rule | On failure |
|---|---|---|
| **V1 shape** | Every row parses to an ID and a section. Every referenced RFC has a `Status` whose leading state is known. | That row is written with `warning`; the run continues. A parser crash writes nothing. |
| **V2 agreement** | For Active rows, `validate_plan()` must return no errors: the same function CI runs. Outside Active, report-only: marker vs RFC state where a marker exists. | Errors go to `meta/sync.warnings` and show on the board. Items keep the `plan.md` text, so the board never invents a reconciled state. |
| **V3 provenance** | `items/*` is overwritten only from an `origin/main` snapshot whose SHA descends from (or equals) `meta/sync.source_sha` (`git merge-base --is-ancestor`). | Snapshot refused: a stale checkout cannot roll the board back. Events are still allowed. |
| **V4 no self-promotion** | Item state comes only from the snapshot. A `claim-done` event is shown as a claim beside the item, never as its state. | Matches hard rule 7: a session's word never moves a status. |

**Completion detection.** An ID in `items/*` that is missing from a newer snapshot becomes
`state: removed` with `removed_at_sha`. The snapshot cannot tell done from dropped; see Open
question 3.

## Steps

Steps run in order. Steps 1 and 2 may ship as one PR if the owner prefers; the artifact itself is
created outside git.

### Step 1 — Snapshot exporter

Add `scripts/status_snapshot.py` and `scripts/tests/test_status_snapshot.py`. Generalise the row
extraction in `check_workspace_invariants.py` from `## Active` to any `##` section, keeping
`extract_active_rows` as a thin wrapper so the current checker and its 23 tests are unchanged.

**Verification**:
```
python -m unittest discover -s scripts/tests -p 'test_workspace_invariants.py' -v
python -m unittest discover -s scripts/tests -p 'test_status_snapshot.py' -v
python scripts/status_snapshot.py --ref origin/main | python -m json.tool > /dev/null
```

**Execution record (2026-12-18)**: `scripts/status_snapshot.py` and 20 tests added.
`extract_active_rows` and the new `extract_section_rows` share one row collector, and the 23
checker tests pass unchanged. The exporter emits V1 and V2 warnings (Decisions log). Snapshot of
`origin/main` `a02aa83`: 29 items in 6 sections, 1 warning (V1: `FEAT-genre-recommendation`
Status `frozen`). Headlines follow the rule literally, so a row whose first bold phrase is not a
status shows that phrase (for example `not`, `Residual:`). Shipped in ws #1173; a follow-up PR
added a `workspace-check` step that runs `test_status_snapshot.py`.

---

### Step 2 — Board artifact and first sync

Write `tools/status-dashboard/index.html`. Publish it as an artifact, private to the owner, and
declare `db` with owner-only write. Run the first sync from `origin/main` and record the artifact
slug and URL in `docs/ops/status-dashboard.md`. Sharing the page is the owner's choice on claude.ai.

**Verification**: `db_list` on `items` returns one document per snapshot item. `meta/sync.source_sha`
equals `git rev-parse origin/main`. A real-browser look at the page shows every panel, with no
script errors.

**Rollback**: delete the artifact (owner confirms) and revert the doc.

---

### Step 3 — Sync procedure

Document the procedure in `docs/ops/status-dashboard.md`. Any Claude session with artifact tools
follows it:

1. `git fetch origin main`.
2. Run `status_snapshot.py --ref origin/main`.
3. Read `meta/sync` and apply the gate.
4. Write `items/*` and `meta/sync` if V3 passes.
5. Append events.

Add `--since <sha>` so the exporter also lists IDs removed since the last sync.

**Verification**: run it twice in a row; the second run changes nothing. Run it from a checkout one
commit behind main; V3 refuses the snapshot.

---

### Step 4 — Session protocol

Add one rule to `CLAUDE.md` (§ Verification → Done, or the wrap pointer): when a unit of work
concludes, the session runs the sync procedure and appends at least one event for the plan ID it
worked on. A session without artifact tools says so in its wrap report instead of skipping quietly.
The matching line in `~/.claude/skills/wrap/SKILL.md` lives on the owner's Mac, outside this repo,
so the owner applies it there.

**Verification**: the next real session's wrap shows a fresh `synced_at` and its event on the board.

---

### Step 5 — Safety-net resync (owner decision)

Add a scheduled cloud task that runs the sync procedure from a fresh `origin/main` checkout and
posts nothing else. It repairs `items/*` when a session forgot. It cannot recover a forgotten
event.

**Verification**: after one scheduled run, `synced_by` names the scheduled session.

---

## Open questions

1. **`frozen` as a lifecycle state.** `FEAT-genre-recommendation` uses it. `docs/rfcs/README.md`
   and the checker do not list it. Possible answers: add it to the README and `RFC_STATE_RE`; or
   map it to `draft` with a note; or leave it as a V1 warning. Blocks: how Step 1 classifies it.
   **Resolved 2026-12-18 (owner): V1 warning.** See the Decisions log.
2. **Safety-net cadence.** Daily, weekly or none. Each run is one cloud session. Blocks Step 5.
3. **Done vs dropped.** Row removal alone cannot say which. Possible answers: a commit-subject
   convention for removal (`docs(plan): done <ID>` / `docs(plan): drop <ID>`); or look the ID up in
   `docs/archive/done/`; or show "left plan" only. Separate finding: the archive habit lapsed after
   2026-09. Blocks the *Finished* panel wording in Step 2.
4. **Backfill.** Should Step 2 seed *Finished* from `docs/archive/done/` and `git log` since
   2026-06, or start empty from the first sync? Blocks Step 2 scope.
5. **Mac sessions.** Check once whether a local Claude Code session on the Mac lists the
   `claude-artifacts` tools. If it does, Mac sessions follow Step 3 as-is. If not, the Step 5
   resync covers merged state and Mac-side events are lost. Not blocking; deferred by the owner
   2026-12-18.

## Decisions log

| Date | Decision | Step |
|------|----------|------|
| 2026-12-18 | Source of truth is `plan.md` + RFCs; the board is a derived copy (owner, in-session). | — |
| 2026-12-18 | Sessions write to the artifact db directly. A page-side GitHub fetch is impossible, because the artifact CSP blocks other hosts. | — |
| 2026-12-18 | Mac sync deferred if costly; it is a consideration, not a requirement (owner). | — |
| 2026-12-18 | Reuse the `check_workspace_invariants.py` parser instead of writing a second one. | 1 |
| 2026-12-18 | Off-the-shelf tools reviewed and not adopted. Backlog.md needs a file-per-task format and a localhost-only UI. Hook observability dashboards show activity, not plan state. | — |
| 2026-12-18 | **Status draft → accepted → in-progress (Step 1)** (owner, in-session approval). | 1 |
| 2026-12-18 | Open question 1: `frozen` is not added to the known states. The exporter reports the RFC's own leading word as `rfc_status` (for example `frozen`) and adds a V1 warning. `docs/rfcs/README.md` and `RFC_STATE_RE` stay unchanged (owner). | 1 |
| 2026-12-18 | Open questions 3 and 4 are deferred to Step 2 (owner). | 2 |
| 2026-12-18 | The exporter computes V1 and V2 itself, because both depend only on the committed `origin/main` text, and emits them in `warnings[]`. V3 and V4 need the board's state, so the sync procedure applies them (Step 3). | 1 |
