# Infrastructure facts

Source of truth: Terraform state in **S3** (`myblog-terraform-state-338183196042`, key `infra/terraform.tfstate`, region `ap-northeast-2`, versioned + AES256 + public-access-blocked) — migrated 2026-06-06 (STAB-6 Step 5). **S3-only, no DynamoDB state lock** (owner decision: single-author, no auto-apply → lock value low; `claude_aws_manager` also lacks `dynamodb:CreateTable`). The old local `infra/terraform.tfstate` is now a stale backup. The values below are a human-readable mirror; if they disagree with `terraform show`, Terraform wins. Refresh this file after any `terraform apply` that adds, replaces, or renames a resource.

**DNS (`dns.tf`):** the registrar (Namecheap) points at the Route53 zone `ratemymusic.blog`, which delegates `www` to the separate `www.ratemymusic.blog` zone. The `www` zone holds the site's A/AAAA, mail (MX/SPF) and certificate records and is **not** Terraform-managed. The bare domain 301-redirects to `www`.

**Recurring gotchas (FIX-bug-audit-2026-07 WS-F):**

- **DLQ alarms must use `ApproximateNumberOfMessagesVisible`, not `NumberOfMessagesSent`.** AWS does not increment `NumberOfMessagesSent` for messages moved to a DLQ by a redrive policy — and redrive is the only way messages enter these DLQs. A `NumberOfMessagesSent` alarm can never fire (`monitoring.tf`).
- **The `myblog-prod-web` public-read bucket policy is now Terraform-managed** (`s3.tf`, imported from the console) — do not delete it console-side thinking it's unmanaged.
- **This distribution is on the CloudFront Free pricing plan.** Custom cache policies AND custom response-headers policies are Business-tier — both rejected at apply. Security response headers (HSTS/CSP/XFO) therefore need a viewer-response CloudFront **Function**, not a response-headers policy (deferred).
- The `researchSQS`/`researchWorkerLambda` stack was torn down (WS-G) — research runs `$0`/local-poller.

| Resource | Identifier |
|----------|------------|
| AWS region | `ap-northeast-2` (Seoul); Neon in `ap-southeast-1` (separate by design — Neon Free-tier availability) |
| API Gateway | `lambdaAPI` (HTTP API ID: `ld8pjw3mx4`) — **49 route resources** (2026-07-27: +`POST /api/buckets/nightly-grow`; ~40 authed mutation routes carry the Cognito authorizer, count per 2026-07-23 audit, see `infra/apigateway.tf`); Cognito-backed JWT authorizer |
| Cognito | `MyBlogAdminPool` (Pool ID: `ap-northeast-2_54vEJKEU5`, SPA Client ID: `68ccmcanfbvla9qbovnb9b18bt`) |
| Cognito hosted UI domain | `ap-northeast-254vejkeu5.auth.ap-northeast-2.amazoncognito.com` |
| SQS | `blogSQS` + DLQ via redrive policy; consumer uses `ReportBatchItemFailures` |
| S3 bucket | `myblog-prod-web` (**versioning disabled** — a partially-completed front deploy has no object-level rollback; recovery is redeploying the previous commit) |
| GitHub OIDC provider | `arn:aws:iam::338183196042:oidc-provider/token.actions.githubusercontent.com` — created by hand 2025-10-14, **referenced** by `infra/github_oidc.tf` via a data source, deliberately not Terraform-managed (account-wide trust anchor; a `destroy` of this stack must not be able to remove it) |
| GitHub deploy roles | Four, all in `infra/github_oidc.tf`, one per lane. Trust on every one pins exactly **`aud`, `sub`, `job_workflow_ref`** with `StringEquals` — **not `repository_owner`**: that condition was tried and made every assume-role attempt fail (`Not authorized to perform sts:AssumeRoleWithWebIdentity`), removed in ws #941 after a bisect. It is redundant regardless, since `sub` and `job_workflow_ref` both already begin with the owner. `job_workflow_ref` is the load-bearing one: `sub` pins the *ref*, not the *workflow*, and a `pull_request_target` run reports `GITHUB_REF` as the base branch. |
| ├ `myblog-github-front-deploy` | `myblog_front` `main` / `main.yml`. `s3:ListBucket` on `myblog-prod-web`, `s3:PutObject`+`s3:DeleteObject` under it, `cloudfront:CreateInvalidation` on `E2Q2JH5EAYVU1O`. No `s3:GetObject` (sync compares against `ListObjectsV2`), no `s3:PutObjectAcl` (bucket is `BucketOwnerEnforced`, ACLs disabled). |
| ├ `myblog-github-backend-deploy` | `myblog_backend` `main` / `deploy.yml`. `lambda:UpdateFunctionCode` on `ratemymusic-api` only. |
| ├ `myblog-github-music-deploy` | `myblog_music` `main` / `deploy.yml`. `lambda:UpdateFunctionCode` on `musicApi` only. |
| └ `myblog-github-worker-deploy` | `myblog_worker` `main` / `deploy.yml`. `lambda:UpdateFunctionCode` + `lambda:GetFunction` + `lambda:InvokeFunction` on `blogWorkerLambda` only. `GetFunction` is for `aws lambda wait function-updated-v2` — **the v1 waiter polls `GetFunctionConfiguration`, which no role here grants**, so the workflow must keep the v2 waiter. `InvokeFunction` is the post-deploy health check. |
| Deploy credentials | **No static AWS key exists in any repo** (2026-08-28). All six repos have zero `AWS_ACCESS_KEY_ID`/`AWS_SECRET_ACCESS_KEY` secrets, and IAM user `github-actions-deploy` has zero access keys — its `lambda-deploy-only` policy is retained but unused, and still lists a dead `publisher-github` ARN. **The AWS root account still has two active access keys** (`access_key_1`, unused since 2025-12-10; `access_key_2`, last used 2026-08-26 for the final static-key front deploy). They can only be removed by a root sign-in with MFA — owner action, `SEC-system-hardening` Step 3d-5. |
| CloudFront | `d2y4n52sgjlrz6.cloudfront.net` → `www.ratemymusic.blog` |
| Neon DB | Serverless Postgres; pooler URL stored in each service's SSM Parameter Store SecureString param |
| Secrets (SSM) | `/myblog/backend`, `/myblog/music`, `/myblog/worker` (one per service; SSM SecureString, leading slash; `SECRETS_PARAM` env var; fetched once per cold start via `@lru_cache`). Plus `/myblog/spotify` — Spotify user OAuth client_id/secret + refresh_token (`SPOTIFY_SECRETS_PARAM`; read by worker for `/me/player/*`, by backend for connection status), `/myblog/smoke` — the smoke user's Cognito credentials, and `/myblog/nightly-agent` — the nightly draft agent's Cognito credentials (see "Nightly draft agent" below). Secrets Manager emptied per CHORE-secrets-ssm-migration. **All three boot-time loaders fail closed on a required key** — a value that parses as JSON but omits one raises `ValueError` at Lambda import (naming the parameter and the missing keys, never a value) instead of booting into a broken state. Required: `/myblog/backend` -> `DATABASE_URL`, `EDGE_SECRET`; `/myblog/music` and `/myblog/worker` -> `DATABASE_URL`, `SPOTIFY_CLIENT_ID`, `SPOTIFY_CLIENT_SECRET`. Optional (absence degrades one feature, never the service): backend `GITHUB_TOKEN` (owner-only publishing; logs a WARNING), worker `LASTFM_API_KEY` and `GENIUS_ACCESS_TOKEN` (their jobs no-op). The three checks are **not identical**, and the difference is deliberate: backend inspects the SSM *payload* and also rejects whitespace-only, non-string and non-object values, because `Settings.DATABASE_URL` carries a localhost default that makes the `if not settings.X` form music and worker use a silent no-op there. Consequence when hand-editing: **dropping a required key takes that function down at its next cold start**, not at request time — deliberate, since the backend previously booted on the localhost DB default and 403'd every CloudFront request. `/myblog/spotify` is read per request rather than at boot and degrades to a 503. |
| EventBridge | **13 rules (2026-07-23 audit — this table lists only 2 of them)**: alias 15m, spotify_listening 1h, lastfm 15m, member_poll 15m, release_mb 1h, release_itunes 30m, album_ingest daily, saved_tracks incremental/full, lyrics incremental 15m + reassessment daily, artist_photo weekly, backend_warm_ping 5m. Canonical list → `infra/eventbridge.tf`. |

## Lambda functions

| Function | Runtime | Service | Timeout | Trigger |
|----------|---------|---------|---------|---------|
| `ratemymusic-api` | Python | myblog_backend | 15s | API Gateway |
| `musicApi` | Python | myblog_music | 15s | API Gateway |
| `blogWorkerLambda` | Python | myblog_worker | 120s | SQS + EventBridge |
| `handler` (CloudFront function, `functions/handler.js`) | JS | — | — | CloudFront viewer-request (rewrites `uri` → `uri + '/index.html'` for Astro directory build) |

Inspect any config: `aws lambda get-function-configuration --function-name <name>`.

## Auth flow — two entry points

- **CloudFront → backend** (most routes): `edge_guard` middleware checks `x-origin-verify: <EDGE_SECRET>`. Bypassed when `ENV=local`/`dev`. Bearer-token requests pass through without `x-origin-verify` check.
- **API Gateway → backend** (`POST /api/posts`, `PUT /api/posts/{id}`, `DELETE /api/posts/{id}`, `POST /api/publish`): Cognito JWT validated at API Gateway authorizer (`6eia7l`) before reaching Lambda.

## Nightly draft agent (Cognito service identity)

The 03:00 Editor-Buckit job (`scripts/buckit_nightly.py`, launchd on the owner's machine)
authenticates as a dedicated Cognito user — **not** the owner, **not** the smoke user
(FIX-nightly-draft-identity, 2026-07-27).

| Fact | Value |
|---|---|
| Cognito user | `nightly-agent@ratemymusic.blog` in `MyBlogAdminPool` (created 2026-07-27 by CLI — **not in Terraform**, see out-of-IaC below) |
| sub | `64885d4c-00c1-7082-8c40-8cb1a31d8078` — mirrored in `infra/lambda.tf` `DRAFT_AGENT_SUB` |
| Credentials | SSM SecureString `/myblog/nightly-agent` (JSON keys `NIGHTLY_AGENT_EMAIL` / `NIGHTLY_AGENT_PASSWORD`) |
| Server-side rights | `require_owner_or_draft_agent` on exactly two routes: `POST /api/posts` (status **and** editorial fields coerced — draft-only, no album links / rating / BEST NEW) and `POST /api/buckets/nightly-grow` (acting user pinned to `OWNER_SUB` server-side). `require_owner` rejects it everywhere else; the member item PATCH 404s it (owns no buckets). |

Procedures (manual — the user and the parameter are out-of-IaC):

- **Rotate password**: `aws cognito-idp admin-set-user-password --user-pool-id ap-northeast-2_54vEJKEU5 --username nightly-agent@ratemymusic.blog --password '<new>' --permanent`, then update the SSM param JSON. No deploy needed — the script reads SSM on every run.
- **Kill switch**: `aws cognito-idp admin-disable-user` on the account (that night's delivery exits 3 at token mint; generation + `docs/buckit/` files are unaffected) — or unset `DRAFT_AGENT_SUB` on the backend Lambda (agent 403s → exit 2; an empty value never widens access).
- **Repoint after account replacement**: create the user → set a permanent password → update SSM → update `DRAFT_AGENT_SUB` in `infra/lambda.tf` + apply. NB an **owner**-account repoint must update both `infra/lambda.tf` `OWNER_SUB` *and* the `OWNER_SUB` constant in `scripts/buckit_nightly.py` (deliberate mirror; the script warns loudly when the filter excludes checked memos).
- **Run exits non-zero**: exit 2 = identity rejected (check the wiring above) · exit 3 = token mint / delivery infrastructure failure · exit 4 = draft created but its memo is still checked — recover with one `POST /api/buckets/nightly-grow {album_id, post_id}` using the post id from the run's `draft created: id=…` log line, or uncheck the memo in the UI.

## CloudWatch

- Log retention: 14 days (all four Lambdas)
- Alarms: Lambda errors, throttles, DLQ depth (9 alarms total, added in IAC-1)

## Known out-of-IaC items

These exist in AWS but are **not managed by Terraform** → `terraform plan` is blind to out-of-band changes or deletion of them. STAB-7 Step 2 chose to **document** them here rather than `terraform import` (import is apply-class / heavier than the drift-value warrants at this scale). Track in `plan.md` if remediation is planned.

- **S3 bucket policy** on the web bucket (`myblog-prod-web`) — console-created; still carries a dead `AllowCloudFrontServicePrincipal` OAC statement (the distribution serves the bucket's website endpoint, not via OAC).
- **WAFv2 Web ACL — attached but NOT a control** (OPS-safety-net-drift Step 2, 2026-07-28) — the CloudFront-scope ACL `CreatedByCloudFront-72420c9a` has `RuleCount: 0` + default `Allow` (audit SEC-1): it inspects nothing and blocks nothing. The owner chose to delete it, and **AWS refused**: `InvalidArgument: Distributions with a pricing plan subscription must have a web ACL resource` — this distribution is on the CloudFront **Free flat-rate pricing plan** (same plan that blocks custom cache/response-headers policies, see gotchas above), which force-attaches an ACL. So the empty shell is a **pricing-plan artifact, not a forgotten security control**; the console auto-created it at plan subscription. Treat the security posture as "no WAF": abuse exposure is bounded by Lambda reserved concurrency + the Cognito authorizer on every mutation route. The ACL is console-created and rule-invisible to `plan`, so the honesty check is manual: `aws wafv2 get-web-acl --scope CLOUDFRONT --region us-east-1 --name CreatedByCloudFront-72420c9a --id 02494b05-2403-41eb-8e1f-21b161bee794` → if `RuleCount` is 0 this line stays; if someone adds real rules, update this line to call it a control. (WAFv2 cannot attach to the HTTP API in any case — no API Gateway v2 support; see `reference-waf-http-api-invoke-domain`.)
- **S3 versioning / access logging** on the web bucket — console-set, not in Terraform.
- **Cognito user `nightly-agent@ratemymusic.blog` + SSM `/myblog/nightly-agent`** — created by CLI 2026-07-27 (FIX-nightly-draft-identity A-S1); see "Nightly draft agent" above. Deleting either silently breaks nightly draft delivery (the 03:00 run then exits 2/3 — loud in `launchctl list`, invisible to `terraform plan`).
- **Worker console policy** `AWSLambdaBasicExecutionRole-976d757e-…` — attached by ARN (`iam_roles.tf` `worker_basic_exec`), policy body not in repo or state. It carries the worker's real `blogSQS` consume grant, so a console edit could cause a silent consumer outage invisible to `plan`. Audit with `aws iam get-policy-version` before relying on `plan` for the worker's SQS perms.

> The 3 Lambda execution roles (backend/music/worker) are managed in `infra/iam_roles.tf`. **STAB-7** dropped the music role's account-wide `AWSLambdaSQSQueueExecutionRole` attachment (P7-5 over-grant — `musicApi` is producer-only) and the dead `music_rds_ctrl` `rds:Start/Stop/DescribeDBInstances` grant on the phantom `db:blogdb` (P7-1; Neon is the DB). `music_rds_ctrl` is now logs-only. Both land via the STAB-7 `terraform apply`.


## Local lyrics translation runtime (Step 3, 2026-09-09)

The cloud source collector `worker-lyrics-demand-source` is ENABLED with a 15-minute EventBridge
schedule, applied with explicit owner approval on 2026-09-09. Its target invokes `blogWorkerLambda`
with `{"job":"lyrics_demand_source"}`; the Lambda permission is scoped to the rule ARN and the
`worker-lyrics-demand-source-failed-invocations` alarm monitors delivery failures. The apply added
four resources with no changes/deletes; the subsequent full plan reported no changes. The Step 3
RFC records the production checks. Merging the workspace does not itself apply infrastructure.

The existing launchd label `com.myblog.lyrics-translate-poller` now reads its script from
`/Users/park_hyun/myblog-workspace/.worktrees/lyrics-poller-runtime/scripts/lyrics_translate_poller.py`.
The deployed workspace snapshot is `ab2bf8d`, with real nested worktrees for backend `1cd5c6e`
and shared-db `6c57b78`. It keeps the existing backend virtualenv interpreter, 60-second interval,
PATH, log file and shared Claude subscription guard. The dirty shared workspace is not used as
its code source. Do not remove these runtime worktrees during development-worktree cleanup.

The installed plist is `~/Library/LaunchAgents/com.myblog.lyrics-translate-poller.plist`; its
`WorkingDirectory` is the runtime checkout. The tracked plist remains the clean-shared-checkout
installation template; an isolated rollout must set both script path and working directory.
Check `launchctl list` and `~/Library/Logs/myblog-lyrics-translate-poller.log` after a rollout.
No database URL or model credential belongs in the plist: SSM and the existing Claude login
remain the sources. The poller runs the legacy queue first, then the V57 demand pass.

To stop just the new demand translation path, append `--no-demand` to the installed
ProgramArguments and reload the existing launchd label. To stop all local translations,
boot out that label; requests and results stay durable. Cloud source collection is independent:
disable its EventBridge rule to pause it. A stopped or transiently failed model call keeps its
20-minute work lease; later firings reclaim expired leases after the shared subscription cooldown.
Do not shorten leases or clear the subscription guard merely to force a smoke test through.
