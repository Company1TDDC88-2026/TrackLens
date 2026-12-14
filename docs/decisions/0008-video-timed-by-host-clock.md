# 0008. Video timed by the recording computer's clock

**Status:** Accepted, 2026-09-25
**Deciders:** Prithvi Raj A (Architect)
**Requirements:** FR-008, NFR-003, SC-007

## Context

A clip is cut from the video buffer around an event's `event_time`, which
comes from the camera's clock. NFR-003 allows 1 s of error between video and
metadata. The video buffer must therefore know, for each piece of video, when
it happened on a clock comparable to the camera's.

Two sources were considered: the time the video arrives at the recording
computer, or the absolute time the camera puts into the RTSP stream (RTCP
sender reports).

## Decision

The buffer stamps video with the recording computer's clock as it arrives
(ffmpeg `-use_wallclock_as_timestamps`) and keeps those times in its segment
index. The camera and the recording computer both run NTP.

`company1.video.clock` measures the difference between the two clocks from
metadata arrival times and fails above 0.5 s, half of NFR-003's budget.

## Consequences

- Simple and testable without the camera: any stream ffmpeg reads can stand in
  for it, which is how the tests run.
- Depends on NTP on two machines. A drifting clock shifts every clip without
  any error; the clock check is the only guard, so run it on every new machine.
- Video is stamped when it arrives, after the camera's encoding and network
  delay. That delay is not measured by the clock check. Measure it once with
  the camera, by filming a clock, and correct for it if it is significant.
- The segments' own timestamps are not usable: they wrap in MPEG-TS, so the
  index is the only source of segment times.

## Alternatives considered

- **RTCP sender reports from the camera.** Uses the camera's clock directly,
  so no NTP dependency and no arrival delay. More complex, not exposed simply
  by ffmpeg, and cannot be verified until the camera is available. Worth
  revisiting if the measured offset or delay turns out to be unstable.

## Update 2026-09-25

The camera's NTP turned out to be off, with its clock 6.3 s fast. Capture now
sets the camera's clock to the recording computer's on every start (Time API
`setDateTime`), so only the recording computer needs NTP. `company1.video.clock`
now measures the difference directly from the camera's clock instead of from
metadata arrival times, which also included the analytics delay.
