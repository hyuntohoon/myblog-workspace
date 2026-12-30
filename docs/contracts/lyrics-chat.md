# Automatic translations: local Claude worker

Lyrics and Genius-annotation translation runs on the owner's Windows PC with
`claude-sonnet-5-6` through `claude -p` and the owner's Claude subscription. There
is no API key and no other engine. Design, refusal table and delivery steps:
[FEAT-lyrics-sonnet-local](../rfcs/FEAT-lyrics-sonnet-local.md). It replaces the
GPT executor of [FEAT-lyrics-chat](../rfcs/FEAT-lyrics-chat.md); the queue, schema
and viewer are unchanged. **Cutover (RFC Step 4) has not happened**: nothing below
is installed or scheduled yet, and each cutover action needs the owner's go-ahead.

## Install on the PC

Needs Python 3.12, git, the native Claude Code CLI signed in at
`%USERPROFILE%\.local\bin\claude.exe` (an npm `claude.cmd` is refused), AWS
credentials that can read the SSM parameter `/myblog/backend`, and local checkouts
of the workspace, `myblog_backend` and `myblog_shared_db` (Step 1 or later).

    py -3.12 scripts\install_gpt_translation_worker.py --backend <checkout> --shared <checkout>

It freezes the three revisions into
`%USERPROFILE%\.local\share\myblog-translate\runtime` with its own venv, leaves the
worker disabled, and writes `runtime\task.xml`: every 5 minutes, as the signed-in
user, `pythonw.exe` (no console window), **disabled**. It registers nothing. To
register and later turn on the task:

    schtasks /Create /TN "MyBlog\gpt-translate-poller" /XML <runtime>\task.xml
    schtasks /Change /TN "MyBlog\gpt-translate-poller" /ENABLE

Changing code on `main` changes nothing until the installer is rerun. It refuses
while the worker is enabled or running. The `greenlet` pin of the backend lock has
no Windows wheel, so the installer replaces it on Windows.

## Control

With the runtime's `.venv\Scripts\python.exe`:

| Command | Effect |
|---|---|
| `runtime\scripts\worker_control.py status` | switch, model, cap, pause reason, today's tokens |
| `... enable` | turns the worker on and clears a pause |
| `... stop` | no new model call; a running one finishes; nothing is cancelled |
| `... cap 200` / `... cap none` | calls per UTC day. **Default: no cap** |
| `... invalid-pause 5` | unusable outputs before the worker pauses (default 5) |

The task and `enabled` are separate switches: both must be on. After the install,
run `runtime\scripts\gpt_queue_worker.py --smoke` once while disabled (one eligible
source, real subscription use), check the row and the viewer, then enable. The
admin page's site pause (`gpt-translate-poller`) also applies.

Without a cap a backlog runs one call after another until the subscription
throttles, which also stalls the owner's other Claude work. The guard sees neither
interactive sessions nor other machines.

## Outcomes

One source per call, one call at a time, behind the shared subscription guard,
which is asked before any claim.

| Outcome | Claim | Worker |
|---|---|---|
| CLI missing, signed out, account rejected, unknown model | released, attempt refunded | paused until `enable` |
| Subscription throttle or cooldown; guard wait left too little lease | released, attempt refunded; cursor and request priority restored | run ends |
| `stop_reason: "refusal"`, or prose with no `[` | `refused`, terminal | paused after 5 in a row |
| Empty or broken JSON, wrong shape or alignment | `invalid_output`, two attempts | paused after `invalid_pause` (default 5) with no usable output between |
| Timeout or a 5xx | `temporary_error`: wait 10 min, 1 h, 6 h; four attempts | run ends |
| Unrecognised CLI error | as above | run ends; paused after 3 in a row |

**Paused worker.** `status` shows `enabled: false` and a `pause_reason`:
`refusal_streak`, `claude_errors`, `invalid_streak`, or the CLI condition in the
first row. A pause claims nothing, so waiting sources use no attempt. Fix the
cause, then run `enable`, which also resets the counts. For `invalid_streak`,
check `worker.log` and whether the model or the output format changed.

A manual request whose source is stopped is set to `failed` with the work row's
reason. The viewer offers a retry, which fails again without a model call. Album
demand for a refused track stays untranslated, and a refused annotation stays
`pending`. Sources GPT already refused or exhausted stay stopped:
`translator_version` is still `chatgpt/*-v1` (it names the prompt and schema), and
the `model` column records the Claude model.

## Sentence marks

A lyrics segment may carry `cont: true`: it continues the previous line's sentence.
Lines stay 1:1 with their timestamps. Any other value is dropped, and so are marks
on the first line, on an empty line or the line after one, and beyond the fourth
line of a group. A bad mark never fails a translation. Annotations have no marks.
`GET /api/lyrics/{id}` serves the mark as `segments[].cont` under the same rule as
`text_ko` (finished and current translation only). The mini player shows a marked
sentence together.

## State and isolation

`%USERPROFILE%\.local\share\myblog-translate\`: `settings.json` (`enabled`,
`model`, `daily_cap`, `pause_reason`, `invalid_pause`, the three streaks, optional
`binary`), `scan.json`, `status.json`, `usage.json`, `heartbeat.json`,
`claude-cwd\` (empty), `worker.log` (rotated, written by the worker itself) and the
lock files. It holds no credentials.

The CLI runs with `--safe-mode --tools "" --strict-mcp-config --setting-sources ""
--no-session-persistence` from the empty directory, with UTF-8 pipes and no console
window. `ANTHROPIC_*` and `CLAUDE_CODE_USE_*` are removed from its environment,
because `-p` would prefer an API key over the subscription. No result text or
stderr is logged.

Those flags do **not** stop the CLI from expanding `@path` in the piped text and
sending that file to the model (reproduced on claude 2.1.357). Lyrics and
annotations are written by strangers, so every `@` is sent as the JSON escape
`\u0040`. Do not remove that, and recheck it when the CLI's input handling changes.

No DB transaction spans a model call. Failed or partial results never publish, and
expired or replaced claims, changed sources, withdrawn album demand, newer requests
and manual edits reject publication. Saved work keeps the actual model in a reserved
first-segment field that is stripped before viewer publication. A source is limited
to 16,000 characters and 300 segments; larger ones stay queued, never truncated.
