# How to test the quality metrics on our events

## General plan

We film in the hall in the A building, by the crying woman, after school hours.

## Setup

- **Cameras:** 2 cameras on the top floor (floor 3), pointing down at the bottom floor (floor 2) from opposite directions.
- **Connection:** both cameras are connected to the Kubernetes site, so they can be configured from one computer.
  Before the test, the `.env` file must be fixed so that each camera-connected computer only sends data to its own camera.
- **Events:** the cameras are configured to look for many events at the same time.
  This lets us test all events in only a few test scenarios, which saves time.
  It also checks that the camera can look for several events at the same time, which we want it to do.
- **Video:** the cameras are configured to save the full videos from the tests.
- **Results:** for each event in each test, write the result and the expected result in a table.

## Test A

Before the test, turn on learning for the statistical baseline, but keep the statistical detector off.

All events in Test A are rule-based. At least 6 people are needed.

| Event          | Triggered by                                                         |
| -------------- | -------------------------------------------------------------------- |
| Wrong way      | Everyone. Each camera sees one of the two directions as the wrong way |
| Forbidden zone | One person entering the forbidden zone                               |
| Long dwell     | Everyone except the person running, in both directions               |
| High speed     | One person running                                                   |
| Man down       | One person lying down                                                |
| Bag handover   | One person handing over a bag                                        |

**Route.** Everyone walks the same route:

1. From outside the frame into point A.
2. From A to B, then out of the frame.
3. Back into B.
4. From B back to A.

## Test B

| Event          | Triggered by                                                                  |
| -------------- | ----------------------------------------------------------------------------- |
| Gathering      | Most of the people, coming from different corners of the frame to the center |
| Sudden scatter | The same people, suddenly scattering from the center                          |
| Tailgating     | At least two people tailgating into a lecture room                            |

**Gathering and scatter.** Most people come from different corners of the frame and gather in the center.
Then they suddenly scatter. This should give events for both Gathering and Sudden scatter.

**Tailgating.** At the same time and in the same video, at least two people tailgate into a lecture room.
They are not part of the gathering and scatter.

Repeat Test B as many times as needed.

## Test C

| Event         | Triggered by                                         |
| ------------- | ---------------------------------------------------- |
| Vehicle entry | A video of people entering vehicles, shown on a screen |

Point a camera at a video screen that plays a video of people entering vehicles.
The video comes from the open dataset library of CCTV footage.
