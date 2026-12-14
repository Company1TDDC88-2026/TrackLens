# Watcher for every camera (#321)

`cases.json` holds two fictional cameras (ids 1 and 2, hosts ending in
`.invalid`) and one wrong-way rule each, on a grid of 3 rows × 3 columns. The
small grid only keeps the test tracks easy to place; the watcher takes any
grid size from the saved rule. Camera 1's rule fires when a person walks from
the left column to the right column; camera 2's rule is the opposite, right to
left. Each camera has two tracks: one walking left to right and one walking
right to left. So exactly one track per camera fires, and only under its own
camera's rule.

The records are copies of the first two tracks in `../watch/cases.json` with
their camera id, record id and track id changed. No credentials, video or real
camera recording is included.
