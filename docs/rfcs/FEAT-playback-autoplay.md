# FEAT-playback-autoplay: keep playing when the queue ends

- **Status**: draft
- **Owner**: repository owner
- **Created**: 2027-01-01
- **Plan row**: `plan.md` → FEAT-playback-autoplay
- **Mockups**: `docs/design/playback-autoplay/` (`*.dc.html`; canvas copy private to the owner:
  <https://claude.ai/artifact/AFfvfkcAu4azJaQFLJQH6c>). Songs, artists and covers are invented.

---

## Goal

When a member plays a song or a queue in buckit, the queue does not run out: songs picked from buckit's
own catalogue follow it, based on the songs the member put there. The same behaviour applies on desktop web,
mobile web and the app window. The member can see which songs were added and why, remove them, and turn
the feature off. The picking rule sits behind one function so it can be replaced later.

## Non-goals

- Machine learning, and any LLM call, for picking songs.
- Using Spotify listening history, top items or saved tracks and albums as input (see _Spotify rules_).
- Autoplay while shuffle or repeat is on.
- Autoplay for YouTube playback, signed-out visitors, or members without a playback queue.
- Crossfade or any other change to how Spotify plays a track.
- Redesigning the queue view. That belongs to `FEAT-playback-player-redesign`.

## Current state

Read from `origin/main` on 2027-01-01: front `faa9d01`, backend `a71b086`, music `d8fd80c`,
worker `33dbcd2`, shared_db `129fea3`. Nothing below was tried on a device.

### Playback

- The queue is a server-side bucket (`review_buckets.kind = 'playback_queue'`, rows
  `review_bucket_items.item_type = 'playback'`). ▶ replaces it in one transaction
  (`PUT /api/buckets/{id}/playback-queue`, at most 200 tracks) and gets rows with their Spotify URI back.
- The browser sends Spotify the visible tail once, as `uris` (`front/src/lib/playback/session.ts`,
  `playFromIndex`). Spotify then holds a frozen copy. **With shuffle on, Spotify may start anywhere in that
  list** (`spotifyPlayback.ts`).
- **Any change to the rows after the current one re-sends the list and seeks back**, an audible restart of
  about 200–400 ms (`onQueueChanged` → `reissueFromCurrent`; accepted by the owner on 2026-08-30).
- A finished row is deleted from the queue when the session sees the track change (`adoptLive`).
  There is no "queue ended" event.
- One tab holds the playback lease and acts. Queue changes made in another tab are not pushed to it
  (`bucketStore` is per tab). The app window is a separate WebView profile, so it and a browser tab can
  both act.
- A page that the phone has suspended cannot pick the next song. Only what Spotify already holds keeps
  playing.
- Songs are added to the queue from at least four places, which write through the bucket API and only
  then tell the session (`onDropped`). The server appends at the end.
- No autoplay, radio or similar-artist code exists.

### Data

| Signal | State |
|---|---|
| Artist credits on tracks and albums | Stored. Order and role are not (`role` is never written), so "main artist" is derived |
| Genre | Albums carry only 12 top-level labels (K-Pop only through the LLM pass). `artists.genres` keeps the finer Spotify strings |
| Popularity | Artist and album snapshots, no scheduled refresh. **No track popularity** |
| Buckets | Per member; albums, tracks, artists; private by default. Kinds include `spotify_library` (mirrors Spotify saved albums) |
| Play history | Only imported from Spotify or Last.fm. Plays made in buckit are not recorded |

Coverage, measured through the public API on 2027-01-01 (200 artists drawn at random from 7,359, fixed
seed; one random album for each of 150 of them):

| Measure | Result |
|---|---|
| Artists with a catalogue genre | 144 / 200 (72%) |
| Artists with Spotify genre strings | 145 / 200 (72%) |
| Artists with popularity | 200 / 200 (quartiles 40 / 51 / 63) |
| **Artists with at most one album in the catalogue** | **113 / 200 (57%)**; median 3 tracks |
| Albums whose first artist has genre strings | 121 / 150 (81%) |
| Tracks with a Spotify id | 903 / 903 |

So "more by the same artist" is thin for most of the catalogue, and collaborator and genre sources have to
carry much of a batch. About a quarter of artists have no genre. Bucket co-occurrence could not be measured
from outside (one public bucket); it is probably sparse with this few members.

### Spotify

- Recommendations, Related Artists and Audio Features are closed to this app (closed 2024-11-27, measured
  dead 2026-08-02). There is nothing to ask Spotify for "what is similar".
- No API controls Spotify's own Autoplay, and whether it continues after a `uris` list is undocumented.
- `POST /me/player/queue` takes one URI and has no remove or reorder, so it cannot represent our queue.

### Spotify rules

The [Developer Policy](https://developer.spotify.com/policy) dated **effective 2027-01-07** says, in §III:
do not build products that "mimic, or replicate or attempt to replace a core user experience of Spotify"
without written permission; do not "analyze the Spotify Content or the Spotify Service for any purpose,
including … building profiles of users"; do not use Spotify content to train or feed a machine learning or
AI model.

What the design does about it:

- Input is what the member did in buckit (queue, own buckets) and catalogue facts (credits, genre labels,
  artist popularity). No Spotify listening data or saved library, no ML, no LLM.
- **A risk remains.** Autoplay resembles a Spotify feature, and the catalogue facts come from Spotify. If
  Spotify judged it a breach, it could withdraw this app's extended access, which an individual cannot
  apply for again; catalogue sync and playback depend on it. The owner accepted this risk on 2027-01-01
  (OQ1, see _Decisions log_).

## Target state

### What the member gets

1. Pressing ▶ puts the chosen songs in the queue, and **25 autoplay songs after them** in a section marked
   "자동 재생" (none when the member's own queue is over 50 songs). Because they are in the list Spotify
   receives, they keep playing with the phone locked.
2. When 3 or fewer songs remain after the current one, 25 more are added. The page must be awake for this.
   Adding costs the usual short restart, which falls **a few seconds into a song** (the session notices the
   change about 1.5 s after the expected end, then asks the server and re-sends). A large batch keeps this
   rare.
3. Each autoplay row says why it is there (same artist, worked together, from your buckets, similar genre)
   and can be removed or moved like any row. Moving one makes it the member's own.
4. Songs the member adds come **before** upcoming autoplay songs, and join the seeds for the next batch.
5. The switch is on the "자동 재생" header in every queue view and in the ⋯ menu. Off removes the upcoming
   autoplay rows; the current song finishes. The choice is stored on the account.
6. While shuffle or repeat is on, no autoplay rows are added, and turning either on removes the upcoming
   ones. With an empty queue nothing starts by itself. If nothing suitable is found, playback ends as it
   does today and one line says so.

### Server (backend; database only, no external call)

- `PUT /api/buckets/{id}/playback-queue` takes an optional `autoplay: true`. The picks are computed
  **before** the bucket row is locked, time-boxed, and **fail open**: on any error or timeout the response
  holds the member's rows alone, so ▶ never fails or waits long because of autoplay.
  `displaced_track_ids` (Undo) leaves autoplay rows out.
- `POST /api/buckets/{id}/playback-queue/autoplay` with `{ anchor_item_id }` re-checks the setting, appends
  a batch **only if 3 or fewer rows follow the anchor**, and always returns the whole current queue. It
  locks the bucket row, so two devices asking at once get one batch.
- `DELETE /api/buckets/{id}/playback-queue/autoplay?after_item_id=` removes upcoming autoplay rows in one
  request.
- Adding a track or album to the playback bucket inserts **before the first upcoming autoplay row**
  (optional `after_item_id` says which row is playing).
- `GET` / `PATCH /api/me` carry `autoplay_enabled`.
- Autoplay rows do not count against the daily bucket-item cap and do not give the right to set a YouTube
  mapping. A row moved by the member loses its mark.
- A backend setting turns the whole feature off (rows and endpoints behave as today) without a data change.
- Schema (additive):
  - `review_bucket_items.autoplay_reason text NULL` (`NULL` = added by the member)
  - `review_buckets.autoplay_state jsonb NULL` — seed track ids and the last 300 queued track ids, written
    by the server. It survives reloads and is the same on every device
  - `users.autoplay_enabled boolean NULL` (`NULL` = follow the server default)
- New `POST` and `DELETE` routes go into `infra/apigateway.tf`.

The music service is not involved: taste signals are private and member-scoped, and the queue already lives
in backend.

### Client

- The session sends `autoplay: true` only when shuffle and repeat are off (reading the state first if it
  does not know it).
- It asks for a batch when the current row changes and 3 or fewer rows follow it: only in the tab that
  holds playback, one request in flight, in the same chain as ▶ so a late answer cannot undo a newer queue.
  The end-of-queue branch waits briefly for a request in flight.
- A "queue changed" message tells the playing tab when another tab of the same browser edits the queue.
  The app window and a browser tab agree again at the next request.
- The new rows reach Spotify through the existing re-send path; no new playback path.
- After Undo the playing song is outside the queue, so autoplay waits for the next queue play.

### Picking rule `rules-v1`

**Seeds.** The current song (weight 0.5) **only if the member added it**, plus the member's other songs for
this listening run, from `autoplay_state` (the rest of the weight). Autoplay songs are never seeds, so the
batches do not drift away from what the member chose.

**Main artist** of a track: a credit that is also on the album, then higher popularity, then name.

**Candidates**

| Source | What | Cap |
|---|---|---|
| Same artist | Other tracks by seed artists | 60 tracks |
| Worked together | Tracks by artists credited on the same track or album as a seed artist | 20 artists, 80 tracks |
| Own buckets | Albums, tracks and artists in the member's own `review` and `to_listen` buckets that also hold a seed's album or artist, then the rest of those buckets | 80 tracks |
| Genre | Albums sharing an `artists.genres` string with a seed; if none, a top-level label | 100 albums, popular artists first |

The playback queue and the `spotify_library` bucket are never read. Other members' buckets are not used.

An album or artist candidate yields one track: a track of it in the member's buckets if there is one,
otherwise a random one.

**Score**

```
0.40 artist link   (same artist 1.0, worked together 0.6)
0.30 genre         (shared strings and labels; each weighted ln(albums / albums with that label))
0.20 own buckets   (1.0 same bucket as a seed, 0.5 elsewhere in the member's buckets)
0.10 artist popularity / 100
+ random 0–0.10
```

**Filters.** Drop tracks in the queue or in the recent list, the same title by the same main artist (other
editions), tracks under 90 s, and titles marked intro, outro, skit, interlude or instrumental.

**Spread** (greedy, 25 picks): at most 3 per main artist, 2 per album, never the same main artist twice in a
row.

**Thin cases.** One seed uses the same rule. A seed without a genre uses the other three sources. A short
result is used as it is; under 3 picks, add nothing.

Weights are a first guess, tuned in Step 3.

**Cost.** One request, a few indexed queries and ranking in memory. `track_artists`, `album_artists`,
`album_genres` and `artists.genres` have no index for lookup from the artist or genre side; Step 2 reads the
query plans on production-size data and adds indexes if needed. Budget: ▶ slows by at most 300 ms at the
95th percentile.

### Replacing the rule later

One function, `pick_autoplay(context, count) -> list[(track_id, reason)]`, and a version string returned
with each batch. Routes, queue rows and the client know nothing else. Later versions, each on its own
evidence: `rules-v2` adds album ratings, other members' **public** album rows, and removals and skips
recorded in buckit (needs OQ4); `rules-v3` adds ListenBrainz similar artists (public data, fetched and
cached by the worker, never in a request); a learned ranker only if buckit's own events are large enough,
trained on those alone.

## How to judge the picks (gate for Step 4)

A script prints batches for fixed seeds (single songs and short playlists, Korean and non-Korean). Weights
are tuned on one seed set and judged on **another set of 10**. For each seed the owner sees one mixed list,
unlabelled, drawn from three pickers, and marks each song "keep" or "would skip":

- `rules-v1`
- baseline A: a random track with the same top-level genre
- baseline B: same artist and worked-together artists only

Ship `rules-v1` if its keep rate is at least 70% and at least 20 points above A. If it does not beat B,
ship B, which is simpler.

After release (only with OQ4): share of autoplay songs removed or skipped within 30 s, per picker version.

## Where it sits with the player redesign

- `FEAT-playback-player-redesign` owns the queue views (2.6 in-player, 2.8 desktop panel, 2.10 app window).
  This RFC adds one section to the shared queue list (`PlaybackQueue` in `PlaybackPanel.tsx`, which the app
  window's `QueueView` already renders) and one ⋯ menu item.
- Steps 1–3 touch no player screen and can run beside the redesign. Step 4 changes `session.ts` and
  `PlaybackPanel.tsx`: start it after redesign work in those files has merged, including the app window
  branch in progress on 2027-01-01. It does not wait for the whole redesign.

## Steps

One step per session, one PR per repo.

- **Step 0 does not block Steps 1–3**, which are server-side. Its answers are needed before Step 4: (b)
  whether a locked phone keeps playing is what adding songs at ▶ relies on, and (c) is how the client
  behaves with shuffle on.
- **Steps 4 and 5 are UI** and follow the mockups the owner approved on 2027-01-01. Their app-window part
  starts after front PR #553 (the new window design) has merged.
- **The Step 1 migration (`V65`) must be applied to Neon before any service takes the new shared_db
  commit**, through the separately approved migration procedure. The models select the new columns.

| Step | What | Repos |
|---|---|---|
| 0 | Device check by the owner: (a) what plays after the last song of a queue started from buckit, with Spotify Autoplay on and off; (b) whether a locked phone keeps going through a 5-song queue; (c) ▶ on one song with shuffle on | none |
| 1 | The three columns, by the contract procedure (`docs/contracts/README.md`) | ws, shared_db |
| 2 | `rules-v1` and the API changes, behind the backend switch (off); the judging script; query plans and latency | backend, ws |
| 3 | Judging with the owner; tune. New routes in `apigateway.tf` | backend, ws |
| 4 | Session behaviour **and** the queue section with its switch, together; then the backend switch goes on | front, backend |
| 5 | Reason labels, ⋯ menu item, player-bar mark, on the redesigned views | front |
| 6 | Optional (OQ4): event log and the after-release numbers | shared_db, backend, front |

**Applying `V65` (needs the owner's approval; not done yet).** Step 1 is merged
(`myblog_workspace` #1199, `myblog_shared_db` #100, `6dc82ec`). In this order:

1. In the Neon console, create a branch from the production branch and keep it as the restore point until
   step 3 has passed.
2. At a quiet time, run `migrations/V65__playback_autoplay.sql` on the production branch (Neon console SQL
   editor, or `psql` from a machine with AWS credentials; the connection string's source is written in
   `scripts/health.sh`). A lock timeout rolls back the whole file, so run it again.
3. Check that this returns three rows:
   ```sql
   SELECT table_name, column_name, data_type, is_nullable FROM information_schema.columns
   WHERE column_name IN ('autoplay_enabled', 'autoplay_state', 'autoplay_reason') ORDER BY table_name;
   ```
4. Do steps 2 and 3 on the Neon test branch as well.
5. Only then may Step 2 move the backend to the new shared_db commit (`requirements.txt`,
   `requirements.lock` and the schema `ref` in `deploy.yml`, together).

**Verification.** Repo tests. Step 2: spread rules, fail-open on ▶, the two-device lock, member isolation,
excluded bucket kinds, daily cap. Step 3: `terraform plan`. Step 4: tests for late answers and for ⏭ on the
last row during a request; browser clickthrough at desktop width, phone width and in the app window; then a
real Spotify session by the owner. The e2e journey that expects ⏭ on the last song to stop the sound changes
when autoplay is on.

**Rollback.** Turn the backend switch off: no rows are added and the client falls back to today's behaviour.
Existing autoplay rows are ordinary queue rows. The columns stay; they are additive.

## Open questions

| # | Question | Recommendation | Blocks | Answer |
|---|---|---|---|---|
| 1 | Accept the Spotify-policy risk above and build it? The risk-free alternative is to start albums as a Spotify context and leave continuation to Spotify's own Autoplay, which uses none of our data | Build, with the limits above | 1 | **Build** (2027-01-01) |
| 2 | On by default? | Yes, with the switch in the queue | 2 | **Yes** (2027-01-01) |
| 3 | ▶ adds the autoplay songs at once (visible under the queue), or only when the queue is about to end? | At once: it survives a locked phone and causes no restart | 2 | **At once** (2027-01-01) |
| 4 | Record removals and skips made in buckit, per member, private, kept 90 days, to improve the picks? | Not in the first release | 6 | open |

## Decisions log

| Date | Decision | Step |
|------|----------|------|
| 2027-01-01 | Draft reviewed once by an Opus subagent against the code; shuffle/repeat, fail-open ▶, server-side insert order and seeds, excluded bucket kinds, switch and screen shipping together, and a stricter judging rule were adopted from it | — |
| 2027-01-01 | OQ1: the owner chose to have buckit pick the songs and to accept the Spotify-policy risk. The other two choices put to the owner were leaving continuation to Spotify's own Autoplay, and asking Spotify for written permission first | 1 |
| 2027-01-01 | OQ2 and OQ3 as recommended: on by default; songs are added when ▶ is pressed | 2 |
| 2027-01-01 | The owner approved the mockups as drawn. UI work follows the step order; the app window's part is built on the new window design, after front PR #553 has merged | 4, 5 |
