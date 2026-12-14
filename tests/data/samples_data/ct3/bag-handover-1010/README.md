# Bag handover detection (#1010)

The detector replays the observation timelines in
`../bag-handover-1009/boundaries.json`. This directory adds geometry,
the separated pair, and the two-giver cases using the same frame format.

The large rectangular box ends at x=0.5 and y=0.625. With a margin of 0.5,
its expanded right and bottom edges are x=0.625 and y=0.8125. The small box's
centre is on the edge or one step (1/256) to either side. In the swapped
cases, both the box assignments and the order of the two detections change.

In `nearest`, the giver is 0.0625 away horizontally on its first meeting
frame at 4.0 s. The other giver first meets the receiver at 4.2 s, 0.09375
away vertically. By then the first giver has moved farther away, and using
pixel distances on a 1920 × 1080 image would also rank the givers in reverse.
In `tie`, the two distances are equal and the lower-ID giver occurs later
in the frame's detection list.

`detection.json` under `expected_results` gives the first meeting and result
offsets. In `handover` the first report is at 4.2 s, the fifth moves the
receiver's box at 5.3 s, and the loss completes the handover on the frame
at 6.0 s. In `giver-leaves` the explicit track end completes it at 5.5 s.
