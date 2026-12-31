# Bucket shelf, and what else to take from Apple Music

A proposal for discussion, 2026-12-31. Nothing is approved. The question was whether Apple Music's left
library could sit on top of the bucket idea, and how much of Apple Music's design should change the site.

Mockups: [screenshots/bucket-shelf.png](screenshots/bucket-shelf.png), `mockups/bucket-shelf/`.

## Recommendation

**Magazine on top, my buckets on the left.** The large `buckit` masthead and the site navigation stay.
Signed-in members on wide screens get a left shelf that holds buckets only, not site navigation.
Recommended scope is **medium**: ship the desktop shelf first, use it for a few days, then decide the rest.

## What the site has said it is

| Statement | Source |
|---|---|
| "앨범을 끝까지 듣고 쓰는 개인 음악 평론지 … 듣고 · 쓰고 · 모으다" | `myblog_front` `src/constants.ts` |
| "Identity = editorial publication" | `docs/archive/done/rfcs/FEAT-home-redesign.md` |
| "The bucket foundation must stay load-bearing"; rejected outcome: "Just become Pitchfork" | `docs/archive/plans/2026-06-14-ui-ux/03-positioning.md` (marked superseded; background only) |
| The bucket is the core workflow unit: save, research, listen, note, review | `docs/archive/done/rfcs/FEAT-bucket-identity.md` |

## Earlier decisions it touches

| Earlier decision | Effect |
|---|---|
| The pocket is a horizontal bottom tray and never a sidebar (FEAT-pocket-buckit D6) | **Reversed.** Needs the owner's approval |
| A left list that opens one bucket at a time was rejected: "a name in a sidebar, not a bucket you could see and open in place" (`myblog_front` PR 402) | Kept: buckets open inside the shelf, several at once, with covers |
| One page width of 1160 px | Becomes the width left of the shelf for signed-in members |
| Phone: top bar, left menu drawer, bottom reserved for the pocket | Kept; no bottom tabs |
| Flat playback bar, no blur (FEAT-desktop-playback-bar) | Kept in this proposal; see the player record for the conflict |
| Borrow Apple Music's structure, not its visual identity (FEAT-pocket-buckit appendix A) | Kept at small and medium scope; reversed at full |

## The shelf

Contents, top to bottom: queue and listen-later (plus the Spotify library row for the owner); my buckets
with colour, name, status and count; opened buckets showing albums with my rating or note; new bucket and
collapse. No genres, releases, recommendations, analytics or settings. Two levels at most; deeper buckets
open on the board.

| Width | Behaviour |
|---|---|
| 1280 px and up | 272 px shelf open beside the page, collapsible, choice remembered |
| 1024–1279 px | Starts collapsed; opens over the page |
| Below 1024 px and phones | No shelf; the pocket button raises the same rows in a bottom sheet |
| Queue panel open below 1440 px | Shelf collapses |
| Writing screen | No shelf, as with the pocket today |
| Signed out | No shelf |

The shelf replaces the pocket tray on wide screens. The My Buckit board stays as the large workbench.

Must not be lost: open in place and several at once; drop onto a closed bucket; covers visible; the status
that leads to a review; originals stay and there is undo; adding without leaving the page; bucket
visibility stays the member's choice.

## Apple Music elements

| Element | Verdict | Reason |
|---|---|---|
| Left library | Adapt | Buckets only; moving site navigation there turns a magazine into an app |
| Choosing and pinning library items | Take | Needed once there are many buckets |
| Larger cover rows | Take | Covers are already the main image |
| Full cover grids | Adapt | Fine for collections and buckets, not for review lists |
| Section title with horizontal scroll | Already there | Serif title and black rule are our mark |
| Sans-serif headings | Leave | The serif says "a place to read" |
| Translucency and blur | Leave | Fights the paper feel; hurts small shelf text |
| Floating pill playback bar | Leave | Covers content; a flat bar was already decided |
| Cover-tinted album page | Adapt | Light tint at the top of the album overlay only |
| Album page layout | Adapt | One review sentence and rating before the play button |
| Artist page | Adapt | No popular songs, similar artists or artist score |
| Search | Adapt | Only the "all / my buckets" split |
| Recommendation home | Leave | The home page shows a person's choices |
| Large corner radius | Leave | 3 px keeps the print feel |

## Scope

PR counts are estimates.

| | Small | Medium (recommended) | Full |
|---|---|---|---|
| What | Vertical bucket rows inside the pocket | Fixed shelf, larger covers, album overlay, artist, search | Whole site as an app: masthead gone, navigation on the left, new type and colour |
| Size | 2–3 PRs | 6–8 PRs | 15–20 PRs |
| Risk | Drag and drop; habit of the horizontal tray | Narrower content at 1280 px; competes with the queue panel and video | Loses the magazine; reverses many decisions |

All three look like front-end work only; confirm that before starting.

Medium order: share one bucket-row component between board and pocket; desktop shelf; **stop and use it**;
phone sheet and removal of the old tray; larger covers on home and collections; album overlay, artist and
search.
