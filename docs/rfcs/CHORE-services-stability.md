# CHORE-services-stability: rules in the services that CI enforces

- **Status**: draft
- **Owner**: repository owner
- **Created**: 2026-12-31
- **Plan row**: `plan.md` → CHORE-services-stability

---

## Goal

The recurring bug classes in the workspace `CLAUDE.md` are caught by a test or lint rule in `backend`,
`music`, `worker` and `shared_db`, not only by memory.

## Non-goals

- Restructuring services or changing API contracts.
- A shared runtime package for duplicated code. `verifier-drift.yml` records why: the services pin
  different `shared_db` revisions (backend and worker `3b57706`, music `8319a56`), so a shared change needs
  a release, pin bumps and deploys.
- Redoing what already holds: no `os.getenv`, no `print` outside the local runner, timeouts on HTTP calls
  and SQS clients, sorted core album sync.

## Current state

From a read-only audit on 2026-12-31. "Checked" rows were opened again in the source; confirm the others at
the start of their step.

| # | Finding | Checked |
|---|---|---|
| 1 | Backend keeps a DB transaction open across KMS, Spotify and GitHub calls (`playback_service.py`, `publish.py`, `content_sync.py`) | first file |
| 2 | Several `boto3` clients have no timeout (default 60 s, Lambda stops at 15 s) | four sites |
| 3 | Some HTTP timeouts are longer than the Lambda's own (`music` Spotify client, GitHub publish) | no |
| 4 | The worker only warns on an unknown SQS message, so it is acknowledged and lost | yes |
| 5 | Duplicated code relies on "keep in sync" comments; the Spotify token code has drifted | no |
| 6 | No Python linter in any of the four repos' CI; the worker has no type check either | lint yes |
| 7 | Two worker upserts run unsorted: `saved_tracks_sync_service.py` (`_UPSERT_SQL` over all rows) and `listening_sync_service.py` (`spotify_recent_albums` loop) | yes |
| 8 | Unused catalogue writers remain in `music` | no |

## Target state

Each row above has a fix and a check that fails in CI if it returns. The checks run inside the already
required `test` jobs, so no ruleset change.

## Steps

One step per session. Each repo touched gets its own PR; verification is its `pytest` plus the new check.
Listed in order of risk; step 1 is cheap and can run alongside any other.

| Step | Fix | Check that keeps it fixed | Note |
|---|---|---|---|
| 1 | `ruff` with print, missing-timeout and `os.getenv` rules | lint inside `test` | |
| 2 | One client factory per repo with short timeouts | test failing on `boto3.client` elsewhere | secrets/KMS code: not delegated |
| 3 | End the transaction before external calls | fake client asserts no open transaction | playback is auth-adjacent: not delegated |
| 4 | Unknown messages count as failures | test per job name, both sides | message contract: not delegated; deploy worker first |
| 5 | Per-request time budgets under the Lambda timeout, after confirming the finding | budget test | |
| 6 | Sort the two upserts; delete unused writers after confirming no caller | sorted-parameter tests | |
| 7 | Keep per-repo copies; extend the daily drift job to named functions and constants (job names, discovery origins) | drift job | |

This RFC is independent of FEAT-playback-player-redesign.

## Open questions

1. **Step 4: should a message that keeps failing go to the dead-letter queue as it does today for other
   errors?** Recommendation: yes. Blocks step 4.

## Decisions log

| Date | Decision | Step |
|------|----------|------|
| 2026-12-31 | Owner asked for code-side consistency and stability points to be planned with the design work | all |
