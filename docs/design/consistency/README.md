# Design consistency: baseline and improvements

**Status: proposal. No application code has changed.** Recorded 2026-12-31 from three audits run the
same day: source (`myblog_front/src`, regex counts), the public signed-out site at 1280×800 and
390×844, and the player on phone web, desktop web and the desktop app.

Not seen: rendered signed-in screens (rating, buckets, settings, writing, player, lyrics), a real
phone, and the Tauri window itself.

## Baseline

**Phone web and desktop web are the reference.** The desktop app follows them (owner, 2026-12-31).
Proposed rules, one per topic:

| Topic | Rule |
|---|---|
| Colour | Tokens only. Text on a `--color-text` surface uses `--color-bg`. Add themed danger and success colours. Exception: the lyrics viewer is dark on purpose, with its own accent |
| Page title | Utility pages (genres, releases, collection, search, updates, help, member, 404): one style, 40 px desktop / 28 px phone (new `--text-page-title` token), 600, upright, one subtitle style. Review, home feature and artist heroes are exempt. The `/reviews` and canon mastheads are the owner's call |
| Section heading | One `SectionTitle` component, 28 px (`--text-2xl`) |
| Dividers | 1 px dark under section headings; 1 px light between rows |
| Text sizes | Only the `--text-*` tokens, plus the page-title token above |
| Buttons | `.btn` variants, `--radius-sm` (3 px), 36 px high (44 px touch target) |
| Chips and filters | Pill radius; one segmented control |
| "See all" | A text link, not a boxed button |
| Icons | One SVG set. No emoji or glyph inside controls (★ as text is fine). A bag or pail always means bucket, never queue |
| Ratings | One stars component, one wording for "not rated" |
| Album card | Title, then "artist · year", optional stars; two sizes |
| Feedback | One toast that sits above the player; one wording for loading, empty and error |
| Writing | 해요체; full sentences end with a period; "해 주세요" |

Already consistent: page side padding (60 / 20 px), 1160 px container, header and footer, 해요체,
담기 / 빼기 / 삭제. Dark theme showed no breakage on home, releases and search.

## Improvements

### A. Bugs, worth fixing whatever the redesign decides

| # | What | Where |
|---|---|---|
| A1 | The mini player loads no font, so the whole app window falls back to the serif body font. Fix by loading IBM Plex Sans only; do not copy the site's font links (`miniPlayer.css` keeps Newsreader out on purpose) | `pages/mini.astro`, `styles/miniPlayer.css` |
| A2 | Dark mode: white text on the cream `--color-text` surface (search button, active tab, hover) | `styles/modal.css` |
| A3 | In the app's title bar a pail means "queue" and a music note means "bucket". The icon set was owner-picked (`icons.tsx`), so confirm before changing the mapping | `components/member/mini/TitleBar.tsx`, `icons.tsx` |
| A4 | In the mini player a failed track lookup is not shown (the web has a retry pill), a pending start only greys the controls, and a like that needs reconnecting has no link. Command errors and device states are already handled | `components/member/mini/` |

All were checked in the source.

### B. Differences a visitor notices

| # | What | Size |
|---|---|---|
| B1 | Page titles: 26 to 120 px, weights 400–600, italic on some pages | about 13 files |
| B2 | "Not rated" reads three ways: `평가 전`, `미평가`, `별점 없음` | about 10 files |
| B3 | Button and chip radius 0, 3, 4, 6 and pill; five kinds of filter or toggle | about 10 CSS files and markup |
| B4 | "See all" and "more" look like links on home and like boxes elsewhere | small |
| B5 | Album cards differ by page (what is listed, cover radius, size) | medium |
| B6 | Emoji in controls (🔎 🌐 🪣 🗑 🗂), and both `✕` and `×` | 4 files for emoji, about 35 for the rest |
| B7 | Divider weight and colour differ; reading columns are left-aligned on updates and help | small |
| B8 | The hosted login page is in English with another style and button order | Cognito setting (infra), not front code |

### C. Under the surface

Hard-coded colours (about 385), radius tokens on 69 of 414 declarations, spacing tokens 35 references
against about 2,600 pixel literals, three text tokens that are all 12 px (`2xs`, `xs`, `sm`), toasts
built by hand in several places, two `SectionTitle` components (28 and 26 px). Fix while touching the
files for B; a separate sweep is not worth its risk.

## Desktop app

Redrawn to follow the phone player: `../playback-player/`, design 3, the `D3Win*` screens. Window rules:

| Height | Layout |
|---|---|
| 600 and up | The phone player, including the album rating card |
| 500–599 | The same without the rating card |
| 444–499 | Volume moves into the device popover |
| 300–443 | Compact header instead of the large cover |
| Below 300 | One row (lyrics off) or a two-line lyrics strip (lyrics on) |

Width under 320 drops shuffle and repeat. Only the 360×640, 360×200 and 360×130 layouts are drawn.

The redraw keeps: title bar (bag for buckets, pin, minimise, close; the queue moves to the bottom
switches), bucket picker, queue with reorder, remove and play all, lyrics with translation and font
choice, device and volume, the low-window shapes. Keep as today and still to be drawn: signed-out screen,
toasts, the other-tab banner.

Album and artist links from the app need to open the default browser, which the shell cannot do today
(`desktop/capabilities/mini.json`).

## Decisions for the owner

| # | Question | Recommendation |
|---|---|---|
| 1 | Ratings as numbers? FEAT-reviews-redesign (2026-05-31) says stars only and FEAT-home-redesign says "no numbers, ever", but numbers are shown today: (a) the album average, (b) your own score on the album and member pages, (c) the badge on bucket tiles. Design 3's card shows (a). Decide each | Keep (a), (b) and (c); record that the rule now covers review and home cards only |
| 2 | Wording for "not rated" | `평가 전` |
| 3 | Album titles italic (reviews) or upright (search, cards)? | Upright outside review prose |
| 4 | App window theme: always dark (today) or follow the site | Follow the site |
| 5 | Keep the app's cover-derived accent colour, blurred lyrics and hidden-until-hover controls? | Drop all three to match the phone |
| 6 | The lyrics screen's queue is Spotify's own queue, by a recorded decision (FEAT-playback-bucket-player row 19: display only), while the player shows buckit's. Keep two queues? | Keep it, and label which queue is shown when the song did not start from buckit |
| 7 | If the app window follows the site theme, does its lyrics view stay dark like the web lyrics viewer? | Yes |
| 8 | `/reviews` and canon mastheads (up to 120 px): keep or bring down to the page title? | Keep; they are editorial covers |

## Suggested order

1. A1, A2, A3 as one small front PR.
2. B1, B2, B6 (most visible, self-contained).
3. B3, B4, B5 together with the redesign, since they share components.
