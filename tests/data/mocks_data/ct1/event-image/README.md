# Event image from its clip

Used by the event image tests for #328 and #635. All media is generated and
fictional.

`scenario.json` lays a video buffer of four one-second segments from `start`
(epoch seconds): red, red, red, green. The segments are the 64×48, 10 fps
H.264 files `red.ts` and `green.ts` of `../camera-snapshot/`. With clip
windows of `pre_s` before and `post_s` after each event:

| Event | Offset | Clip | Image |
|---|---|---|---|
| `red` | 2.5 s | 0–4 s | red: the frame at the event, not the last frame |
| `green` | 3.5 s | 1–4 s | green: not the first or middle frame |
| `after_video` | 4.6 s | 2–4 s, does not cover the event | none |
| `old` | −3600 s | unavailable | none |

The clip service runs with `now` = `start` + `now_offset_s`, past every
window and its grace period. In Docker, the joined clip gives red at 2.6 s
and green from 2.95 s, so the event moments are clear of the colour change.

`track.json` is used by W-T 42-234: the `green` event's track (the id the
tests store on every event) and another track, laid as `track_completed`
records with times `start` + `offset_s`. Within the green clip's start (1 s)
and the event (3.5 s), the largest box clear of the frame edge is at 2.0 s,
in a red segment. Every other choice is green: the bigger box at 3.2 s touches
the left edge, the biggest at 3.8 s is after the event, 3.5 s is the event
itself, and the other track's box at 3.4 s belongs to someone else.

The #635 tests store `event_box` on the green event. This box is smaller than
the best track box and differs from the track box at the event time. The
listed pixels sample the four edges and interior of the stored box on the
64×48 image. The preservation test seeds an existing JPEG using
`../camera-snapshot/red.jpg`.

`failing-ffmpeg/ffmpeg` is put first on `PATH` by W-T 42-107. It runs the
real ffmpeg (`REAL_FFMPEG`) when the last argument ends in `.mp4`, so clips
are cut as usual, and fails every other call, so the image cannot be made.
