# Query API inputs

`event.json` is the unchanged representative payload from the imported #110 API
tests. The helper assigns each test's identifier/class/time and explicit overrides.
`clip.txt` and `segment.txt` contain fictional byte placeholders used to verify
file serving and video-health index behavior; they are not playable video.
Actual playback is verified with generated synthetic media by Playwright.
`ui/` is a fictional stand-in for the UI's build output (`index.html` and one
asset), used to verify that the API serves a UI from `UI_DIR` (#185).
`invalid-rules.json` lists invalid Wrong way bodies for the current rule route
(W-T 41-274). Empty A and B cells together save a disabled rule, so that case is
not in the list. `old-rule-route.json` is a valid rule for camera 7 that differs
from its saved configuration, so W-T 45-9 can show that the removed
`PUT /cameras/{camera_id}/rule` changes nothing (#387).
`disk-usage.json` is a fictional `shutil.disk_usage` result for a 5Gi volume,
at 75% and at exactly 80%, the level from which `GET /health/storage` warns
(W-T 49-CT1-23 and 49-CT1-24, #1262).
