# OPS-auto-maintenance: watch, back up, report

- **Status**: draft — the owner approved implementing Steps 1–2 on 2026-12-31 (approval relayed
  through another session); promoting this status is the owner's call.
- **Owner**: site owner
- **Created**: 2026-12-31
- **Plan row**: `plan.md` → OPS-auto-maintenance

---

## Goal

The owner learns by mail when the site, the database or the translation worker is unwell, and a
recent database backup that is known to restore always exists, without anyone opening a console.

## Non-goals

- Automatic repair, restart or resume of anything. Detection and report only.
- Writing to production: every database access here is read-only.
- Paid plans.
- Dependency update automation.
- Mac scheduled jobs (not needed for this scope).

## Current state (2026-12-31)

- 24 CloudWatch alarms go to SNS `myblog-alerts`; nothing watches the site from outside.
- No database backup outside Neon's 6-hour restore window (Free plan).
- Only the translation worker pauses itself on repeated failures; nothing tells the owner.
- GitHub scheduled runs start hours late, so they cannot serve as an outage alarm.

## Target state

Both workflows live in the private `myblog_shared_db` repository (`ops/README.md` there).

- `ops-watch`, daily: public site and APIs, TLS and domain expiry, and through a read-only role
  the database size, compute uptime, translation worker pause or silence, requests stuck over
  48 hours, backlog, backup age. One issue; a comment (mail) on change and weekly.
- `db-backup`, weekly and before migrations: `pg_dump`, restore into a throwaway server, row
  counts compared, encrypted artifact kept 28 days. `track_provider_refs` rows excluded.
- An outside uptime service, on an account the owner creates, for minute-level alarms.

Deviations from the approved proposal: a private-repository artifact instead of private S3, and a
GitHub issue mail instead of backend Lambda to SNS. Both avoid AWS changes and new credentials.

## Steps

### Step 1 — watch, backup, report

`myblog_shared_db` #96.

**Verification**:
```
CI `test` job: database checks and backup/restore as the read-only role
gh workflow run db-backup -R hyuntohoon/myblog_shared_db
gh workflow run ops-watch -R hyuntohoon/myblog_shared_db -f test_alert=true
```
Done when the backup run reports "Restore check passed" and the owner confirms the test mail.

**Rollback**: disable the two workflows.

---

### Step 2 — access and outside monitoring (owner actions)

Run `ops/maintenance_role.sql`, set the two repository secrets, create the uptime monitor, and
optionally connect the Neon MCP connector with read-only access.

---

### Step 3 — AWS-side visibility (not started, needs approval)

API 5xx alarm and dead-letter queue visibility in the report (an OIDC read role). Needs
`terraform apply`.

## Open questions

1. **Compute hours** — the worker reaches the database every 5 minutes, which may keep Neon
   compute from suspending (see ADR 0008). `ops-watch` reports it; the fix, if usage is near the
   limit, is a separate decision.

## Decisions log

| Date | Decision | Step |
|------|----------|------|
| 2026-12-31 | Read-only SQL role; no Neon API key stored (a project key can delete branches) | 1 |
| 2026-12-31 | Mail through GitHub issue comments | 1 |
| 2026-12-31 | Weekly backup, not daily (network transfer limit on the Free plan) | 1 |
