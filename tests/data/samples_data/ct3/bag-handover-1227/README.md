# Bag handover regression (#1227, test issue #1228)

All observations and track identifiers are fictional. No camera recordings or
production identifiers are included. The CT3 timeline helper expands these
observations into normalized frames; times are seconds from the synthetic start.

The regression configuration follows the developer-approved calibration:
minimum class score 0.65, three bag reports within 2 s, a 60 s handover window,
and gap expiry strictly above 60 s. Meeting margin remains 0.5, no-bag time 2 s,
and minimum observation time 1 s. TrackEnded still ends a track immediately.
The input defaults file is separate from the expected values oracle under
`tests/data/expected_results/ct3/bag-handover-1227-defaults.json`.
Historical #1009/#1010/#1013 fixtures retain their explicit older configurations.

In the delayed transfer, people meet at 4 s. The giver reports a bag through
4.5 s; the receiver first reports it at 4.6 s and has three reports by 4.8 s.
A full 2 s observed no-bag interval is complete at 6.6 s. People remain close;
there is no requirement to separate or wait for 60 s before emitting an event.

Controls cover unchanged possession, both already carrying, no meeting, a
1.5 s occlusion, insufficient reports, low classification scores, and gain
outside the 60 s window. An immediate transfer is a positive control.
Calibrated window cases confirm the third bag report exactly at the deadline
(meeting + 60 s), or report the first bag after that deadline (no event).

Early-history cases report a bag before the same track qualifies as Human.
Later qualification enables that history; never qualifying gives no event.
An early receiver bag report prevents treating existing possession as gain.
Checkpoint tests compare uninterrupted processing with a JSON-restored detector,
both before delayed loss confirmation and before Human qualification.

Boundary cases isolate score 0.65/0.649, three reports spanning 2/2.1 s, gaps
of exactly 60/more than 60 s, and explicit TrackEnded. These use public queries.
