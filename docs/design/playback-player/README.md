# Playback player redesign: design record

**Status: design 3 approved for development (2026-12-31); not started.** The implementation plan is
[../../rfcs/FEAT-playback-player-redesign.md](../../rfcs/FEAT-playback-player-redesign.md). The bucket shelf is not approved.

Recorded 2026-12-31. Everything needed to pick the work up again is in this folder; no new research
should be required unless Spotify, Apple Music or the current player has changed since that date.

Canvas copy of the mockups (private to the owner): <https://claude.ai/artifact/31aMouFQuixFSeSh74t1dY>

## Where it stands

Owner decisions so far, in order:

1. For the bar that appears when a playing song is detected, the small bar (option A) was picked.
2. Two full player designs in buckit's own look were requested: one built like Spotify, one like Apple Music.
3. **Base the player on Apple Music, and also take the Spotify mobile open player into account.** The
   result is **design 3**.
4. Develop design 3 as mocked (2026-12-31). Keep the existing full-screen lyrics viewer; the lyrics inside
   the player get an expand button that opens it.

Open decisions:

| # | Question | Recommendation on record |
|---|---|---|
| 1 | Approve design 3, or change it? | **Approved** (2026-12-31) |
| 2 | Bucket shelf on desktop: side by side with the page, or over it? | Side by side (both ends of a drag stay visible) |
| 3 | How far to take Apple Music's design: small, medium or full? | Medium, desktop shelf first ([bucket-shelf.md](bucket-shelf.md)) |
| 4 | Reverse "the pocket is never a sidebar" (FEAT-pocket-buckit D6)? Medium scope requires it. | Yes, only if buckets open in place and show covers |
| 5 | Show the shelf to signed-out visitors? | No |
| 6 | The floating bar in designs 2 and 3 contradicts the earlier flat-bar decision (FEAT-desktop-playback-bar). Which wins? | Not decided |

## Design 3 (approved)

Contact sheet: [screenshots/design3-apple-base.png](screenshots/design3-apple-base.png). Clickable copy:
[mockups/design3-apple-base/D3Mini.html](mockups/design3-apple-base/D3Mini.html).

**Phone**

- Mini bar: floating; cover, title, artist, pause, next, progress line. Tap opens the full-screen player.
- Open player (from Apple Music): grab handle, one screen, lyrics and queue replace the cover, three
  switches at the bottom (lyrics, device, queue).
- From the Spotify open player: shuffle and repeat on the transport row; neighbouring covers peek in as
  the hint that the cover swipes; an album rating card peeks from the bottom and scrolls into the
  average score, my stars, "add to bucket", other members' one-line notes and the artist's albums.
- Controls are anchored from the bottom, so a short visible viewport only shrinks the cover. It has to
  work at 390×664 (Safari with its toolbars), not only 390×844.
- Volume shows only when the device can change it (hidden on iPhone).
- The lyrics view has an expand button (to the existing full-screen viewer) next to the translation toggle.
- In the lyrics and queue views there is no rating card and the page does not scroll; the list takes the
  space. Drag to close starts only from the grab handle (or from the cover view at scroll top).
  Reordering starts only on the row handle. Every queue row has a remove button. "Play all" stays.
- A neighbouring cover is shown only when the next or previous song is known. A swipe starts on the
  cover and ignores about 24 px at each screen edge (browser back gesture).
- ⋯ menu: go to album, go to artist, rate the album, add to bucket, share, choose a YouTube video,
  collapse the bar.

**States that need a place** (board `D3States`)

| State | What shows |
|---|---|
| Preparing | "재생 준비 중…" in the artist line |
| No device | message and "기기 다시 검색" |
| Playing in another tab | message and "이 탭에서 재생하기" |
| Track lookup failed | message and retry |
| Like needs a Spotify reconnect | message and connect button |
| Album not in buckit | no rating card; album, rating and bucket menu items disabled |
| No ratings yet | invitation to leave the first one |
| Lyrics loading / none / untimed | a line saying which; untimed lyrics do not follow playback |
| Lyrics scrolled by hand | icon button back to the current line |
| Unknown neighbour | one centred cover |
| YouTube playback | no previous/next, like or device; video only at 480 px width or more |

**Browser** (unchanged from design 2): floating bar with a right-hand queue panel and the ⋯ menu. The
full-screen lyrics view that opens from the cover is not drawn.

**Desktop app** (redrawn 2026-12-31 at the real 360×640 window): the phone screens with a title bar (bag
for the bucket picker, pin, minimise, close), volume for the computer, lyrics and queue views, a bucket
picker, and two low-window shapes. The ⋯ menu gained "가사 글꼴". Window rules by height are in
[../consistency/README.md](../consistency/README.md). Signed-out screen, toasts and the other-tab banner
are not drawn.

**Costs of this design**

- Lyrics are two taps from the mini bar.
- The current bar can collapse to a pill; here that survives only as a ⋯ menu item.
- The YouTube video choice moves under ⋯.

## Server work

Read from the code, not called: the endpoints for album ratings, saving a rating, an artist's albums and
lyrics already exist. Likely to need work: real listening history (the "지나온 곡" list beyond earlier
queue rows), and a share link target. A song with no catalogue match has no rating or artist card.

## Files

| Path | Content |
|---|---|
| [research.md](research.md) | Spotify and Apple Music comparison, current player inventory, review findings |
| [bucket-shelf.md](bucket-shelf.md) | Buckets as a left shelf, and what else to take from Apple Music |
| `mockups/00-bar-options/` | First round: bar options A, B, C1, C2 and their states |
| `mockups/10-comparison/` | Placement diagrams of Spotify and Apple Music by platform |
| `mockups/design1-spotify/` | Design 1 |
| `mockups/design2-apple/` | Design 2 |
| `mockups/design3-apple-base/` | Design 3, the current candidate |
| `mockups/bucket-shelf/` | Bucket shelf, desktop and phone |
| `screenshots/` | One contact sheet per mockup folder |
| `generators/` | Python that produces the screens; `export.py` turns them into the HTML above |

The HTML files open directly in a browser (only the web fonts come from the network). Titles, artists,
ratings, notes and cover art are invented.

To change a screen, edit its generator, run it (`python3 generators/d3/make.py`, or `gen.py` / `ref.py`
from inside `generators/` after creating `generators/project/`), then run
`python3 export.py <folder with .dc.html> <output folder>`.

One manual step: `mockups/00-bar-options/Now.html` shows a screenshot of the bar as it was on 2026-12-31
(`now.png`); the generator writes a canvas upload path there, so point the image back at `now.png`.
