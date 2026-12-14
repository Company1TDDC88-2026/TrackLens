# Fake ffmpeg for the video buffer

Used by W-T 42-93 and 42-94 (#320). The tests put this folder first on `PATH`
and start `python -m company1.video.buffer`, so the buffer starts this script
instead of ffmpeg. No camera, stream or video is needed.

The script:

- appends its arguments to the file in `FAKE_FFMPEG_LOG`, one line per start,
  with the arguments separated by the unit separator (`\x1f`). Each line is
  one write, so the lines of cameras that start at the same moment never
  interleave (#320);
- exits with code 1 at once when its arguments contain the host in
  `FAKE_FFMPEG_FAIL_HOST`, like an ffmpeg whose camera stream fails;
- otherwise runs until it is stopped, like an ffmpeg that is recording. It
  writes no segments. It also stops when the buffer that started it is gone.
