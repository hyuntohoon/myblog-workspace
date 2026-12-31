# Player research

Checked 2026-12-31. "Unconfirmed" means no official source or direct observation was found, not that the
feature is missing.

## Feature comparison

| Feature | buckit today | Spotify | Apple Music |
|---|---|---|---|
| Play, previous, next, shuffle, repeat | yes | yes | yes |
| Seek, volume | yes | yes | yes |
| Like / save | yes | yes | yes |
| Output device picker | yes | yes | yes |
| Queue: view, reorder, remove | yes | yes | yes |
| Lyrics | yes, with Korean translation | yes | yes |
| Small always-on-top window | yes (desktop app) | yes | yes |
| ⋯ menu | no | yes | yes |
| Credits | no | yes | yes |
| Lyrics preview inside the player | no | yes | unconfirmed |
| Swipe to skip | no | yes | yes |
| About the artist | not inside the player | yes | unconfirmed |
| Sleep timer | no | yes | unconfirmed |
| Previously played list | no | unconfirmed | yes |

## Placement by platform

**Spotify, phone:** mini bar opens a full screen: context name and ⋯ at the top, cover (swipe skips),
title and save, seek, shuffle/previous/play/next/repeat, device and queue; scrolling down shows a lyrics
preview, credits and artist cards. The queue holds shuffle, repeat and the sleep timer.

**Apple Music, iPhone:** mini bar (play, next; swipe skips) opens one screen: cover, title with favourite
and ⋯, seek, previous/play/next, volume slider, then lyrics, AirPlay and queue. The queue holds reorder,
swipe to remove, history, shuffle, repeat and autoplay.

**Spotify, browser:** bottom bar; "Now playing" panel on the right with artist, credits and next song.
**Apple Music, browser:** floating bar; "Up next" sidebar on the right; the cover opens a full-screen
player.
**Desktop apps:** Spotify has a resizable right panel and a miniplayer without lyrics. Apple Music
(Windows) has right-hand lyrics and queue panels and a mini player with lyrics and queue.

Sources:

- <https://support.spotify.com/us/article/now-playing/>
- <https://support.spotify.com/us/article/play-queue/>
- <https://support.apple.com/guide/iphone/iph676daac9b/ios>
- <https://support.apple.com/guide/music-windows/mus71d7dcfce/windows>
- The Spotify miniplayer details come from a Spotify Community post, not a support article.

## Apple Music web sidebar (observed signed out)

| Width | Behaviour |
|---|---|
| 1280 px and 900 px | Sidebar (about 260 px, translucent) is always open beside the content; no close button seen |
| Phone width | A top bar with a menu button; the menu covers the whole screen |

Not observed: the signed-in library sidebar, and the Mac and iPad apps.

## The current buckit player (repo `myblog_front`)

- `src/components/member/playback/GlobalPlaybackBar.tsx`: track identity and like, shuffle, transport,
  repeat, seek, lyrics, queue, device picker, YouTube, volume, collapse to a pill; a retry pill when
  track lookup fails.
- `PlaybackPanel.tsx`: the queue, with reorder, remove and "play all"; preparing and no-device states.
- `PlaybackControls.tsx`: devices and volume, including the fixed-volume message.
- `PlaybackOwnerBanner.tsx`: "playing in another tab".
- `YouTubePlayerDock.tsx`: video shows only when at least 480 px wide and 410 px tall.
- The track identity has no links to the album or artist.

## Review of design 3

A second model reviewed the first draft of design 3 against the code. Its must-fix findings are applied:

1. On a 390×664 visible viewport the bottom switches and the rating card were cut off.
2. The lyrics and queue views had three competing vertical gestures.
3. Phone queue rows had no remove button, which the app has today.
4. A volume slider was drawn for an iPhone, which cannot take remote volume.

Its other findings (unknown neighbouring songs, albums outside the catalogue, missing states, YouTube
mode and collapse) became rules in the spec and the states board.
