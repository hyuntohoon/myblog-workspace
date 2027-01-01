# FEAT-playback-player-redesign: design 3, on one shared design folder

- **Status**: draft
- **Owner**: repository owner
- **Created**: 2026-12-31
- **Plan row**: `plan.md` → FEAT-playback-player-redesign

---

## Goal

Icons, colours and fonts each live in one folder, a required CI check stops new ones appearing elsewhere,
and the player on phone web, desktop web and the desktop app matches design 3.

The owner approved **developing design 3 as mocked** (2026-12-31) and asked for this plan first. The plan
itself is not yet approved; no step has started.

Mockups and behaviour: `docs/design/playback-player/`. Baseline rules: `docs/design/consistency/`.

## Non-goals

- The bucket shelf and the site-wide Apple Music restyle (separate proposal, not approved).
- A standalone sweep of the roughly 476 colour literals. They move when their file is touched.
- Splitting `lib/playback/session.ts` or `BucketBoard.tsx`.
- **Mocked but left out, because the server side does not exist:** the share menu item and the listening
  history behind "지나온 곡" beyond earlier queue rows.

## Current state (`myblog_front`, main 55a5ad1)

Counts are regex counts from a read-only audit, not exact.

- Icons: three sets (`src/assets/icons.ts`, `components/member/mini/icons.tsx`, `src/icons/SearchIcon.astro`),
  about 56 inline `<svg>` in 25 files, many glyphs used as controls, emoji in four files.
- Colours: about 476 literals in 65 files; several `var()` names are used but never defined.
- Fonts: declared in `astro.config.ts`, two layouts, `pocket.css` and `lyricFont.ts`; `/mini/` loads none
  (fix in progress on `fix/FEAT-mini-player-font`).
- Enforcement: the required `check` job runs `astro check`, ESLint, vitest and a build. Nothing checks CSS
  or design rules.
- Player: `NowPlaying.tsx` calls `sendPlayerCommand` directly, past the playback session; there is no error
  boundary anywhere in `src`; React hook lint rules are not enabled.
- Already there for design 3: shuffle, repeat and volume in `lib/playback/session.ts`; members' notes from
  `GET /api/reviews/albums/{id}`; artist albums from `GET /api/music/artists/{id}/albums`.

## Target state

```
src/design/
  README.md          rules and exceptions
  tokens.css         colours, sizes, radius (moved out of global.css)
  colors.ts          the same values for meta tags, manifest and canvas
  fonts.css fonts.ts WebFonts.astro
  icons/paths.ts     one set; Icon.tsx and Icon.astro draw it
  designGuard.test.ts
  baseline.json      totals per rule that may only go down
```

The guard runs in vitest, so it is part of the required check. It counts colour literals, inline `<svg>`,
control glyphs and emoji, literal `font-family`, font URLs outside the folder and undefined `var()` names
(with an allowlist for names set at run time or by Tailwind).

- Counts are totals per rule, so moving code between files does not fail.
- A CI step compares `baseline.json` with the base branch. It fetches that branch explicitly (the checkout
  is depth 1), fails if the fetch fails, and accepts a missing baseline only when the base has no guard.
- **What it does not catch:** swapping one literal for another, and edits to the guard or its exceptions.
  Those rely on review.

Exceptions: third-party brand marks, the lyric viewer and sheet palettes and picker fonts, user bucket
colours, the pocket palette, third-party widgets, standalone SVG/PNG/ICO files.

## Steps

One step per session, one PR each. Every front step runs `pnpm lint`, `pnpm exec astro check`,
`pnpm test`; visible ones also get before/after browser shots at 390 and 1280 in both themes. Rollback is
reverting the PR.

### Phase 0: design folder (in order)

| Step | What | Files (approx) |
|---|---|---|
| 0.1 | Guard, baseline, README, CI step. No visual change | 4 |
| 0.2 | Tokens and `colors.ts`; define the missing variables, then require zero undefined; values unchanged | 8 |
| 0.3 | Fonts into the folder (after the `/mini/` font PR merges) | 10 |
| 0.4 | One icon set: move the three without redrawing, add the design 3 icons, replace emoji controls | 16 |

### Phase 1: make the player safe to change

| Step | What |
|---|---|
| 1.1 | Enable React hook lint rules, existing hits baselined |
| 1.2 | Error boundary per player surface and on `/mini/` |
| 1.3 | Route `NowPlaying` through the playback session; `no-restricted-imports` on the command functions (`sendPlayerCommand`, `play`) with the legitimate callers listed. Not another `no-restricted-syntax` block, which would replace the existing one |
| 1.4 | Timeouts on player reads (`albumDetail.ts`, `spotifyCatalog.ts`); delete unused fetch helpers |
| 1.5 | Browser journeys for mini window, panel and lyrics |

1.2, 1.3 and 1.4 touch different files and may run in parallel.

### Phase 2: design 3 (after phases 0 and 1)

| Step | What |
|---|---|
| 2.1 | Shared `usePlayerControls`, time formatter, one stars component. No visual change |
| 2.2 | Phone mini bar |
| 2.3 | Phone open player: cover with neighbours, swipe with the 24 px edge guard, drag to close, transport with shuffle and repeat, volume only where the device allows, the three switches |
| 2.4 | ⋯ menu (without "rate") and every row of the states table |
| 2.5 | In-player lyrics with an expand button to the **existing** full-screen viewer (kept). Extract clock and queue hooks from `LyricsViewer.tsx` first |
| 2.6 | In-player queue: reorder, remove, play all |
| 2.7 | Album rating card: average, my stars, add to bucket, members' notes, artist albums; add the "rate" menu item |
| 2.8 | Desktop web: floating bar and right queue panel |
| 2.9 | App window: title bar and theme. **Shipped early 2027-01-01 with a simpler design** (front #553) |
| 2.10 | App window: main, lyrics, queue and bucket-picker views. **Shipped 2027-01-01** (front #553); shuffle/repeat, rating and the album/artist menu items not included |
| 2.11 | App window: low-height shapes. **Shipped 2027-01-01** (front #553) |
| 2.12 | Desktop shell: open album and artist links in the default browser. Needs a new capability and a **manual rebuild** by the owner; until then the app menu omits those two items |

**Verification** for 2.x: the matching board in `docs/design/playback-player/mockups/design3-apple-base/`,
the states table in that README, and a clickthrough with a real Spotify session by the owner, which a
session cannot do.

## Open questions

The recommendation is adopted unless the owner changes it. **Ask first** rows are not adopted.

| # | Question (step) | Position |
|---|---|---|
| 1 | Design 3's floating bar supersedes the flat, edge-to-edge bar recorded in FEAT-desktop-playback-bar (2.8) | **Ask first**: reverses a recorded decision |
| 2 | App title bar: pail means queue, note means bucket (0.4) | **Ask first**: the icons were owner-picked |
| 3 | New danger and success colours (0.2) | **Ask first**: new values |
| 4 | Make browser tests a required check (1.5) | **Ask first**: repo setting |
| 5 | One line in the workspace `CLAUDE.md` pointing at `src/design/` (0.1) | **Ask first**: needs review and sign-off |
| 6 | Rating numbers, against the earlier "stars only" (2.7) | Keep numbers on the album average, own score and bucket tiles |
| 7 | Wording for "not rated" (2.1) | `평가 전` |
| 8 | App window theme (2.9) | Follow the site; its lyrics view follows design 3 |
| 9 | App cover accent, blurred lyrics, hover-only controls (2.10) | Remove |
| 10 | Lyrics screen shows Spotify's queue, the player shows buckit's (2.5) | Keep both, label the difference |

## Decisions log

| Date | Decision | Step |
|------|----------|------|
| 2026-12-31 | Develop design 3 as mocked; other sessions may be used | all |
| 2026-12-31 | Keep the full-screen lyrics viewer; in-player lyrics get an expand button | 2.5 |
| 2026-12-31 | Icons, colours and fonts in one folder with enforced rules; plan first, build next | 0 |
| 2027-01-01 | The app window follows a simpler design the owner approved that day, not the design 3 app boards, and was built ahead of phases 0 and 1. The web and phone keep design 3 | 2.9-2.11 |
| 2027-01-01 | In the app window the pail icon means bucket; the queue has its own icon (answers open question 2) | 0.4 |
| 2027-01-01 | The app window follows the OS light/dark setting, not the site theme, which it cannot read (changes open question 8); hover-only controls and the cover accent are gone (open question 9) | 2.9 |
