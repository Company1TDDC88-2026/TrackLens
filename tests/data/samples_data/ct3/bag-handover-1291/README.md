# Sparse bag reports (#1291, test issue #1324)

All observations and track identifiers are fictional. `frame_records` in
`tests/python/ct3_bag_handover_support.py` expands them into normalised frames,
as for `bag-handover-1009/boundaries.json`; times are seconds from `start`, and
`at`, the frame times, is the same in every scenario.

With #1291's defaults, two bag reports at most 4 s apart are a bag. The giver
reports a bag at 0.5 and 3.5 s, the two meet at 4 s and the receiver reports
one at 5 and 8 s: a handover. The `possession-*` and `gain-*` scenarios are the
limits of the window and the count. In the others nothing is handed over:
`neither-carries`, `both-carry`, `giver-keeps` (the giver's reports go on),
`one-receiver-report`, `one-giver-report` and `never-meet`.
