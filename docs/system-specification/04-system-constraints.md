# System constraints

This chapter defines the technical restrictions that the system must follow, including processing, communication, storage and deployment. Measurable quality requirements are specified in the previous chapter; project-level constraints are documented in the Project Plan.

Accepted means that a constraint has been agreed; it does not certify implementation or compliance. Draft means that confirmation is still required.

## Processing

### SC-001 Deterministic processing only {#sc-001}

No AI or machine-learning models, including VLMs, shall be executed in the processing loop.
Features, micro-events and anomalies shall be derived from scene metadata with deterministic computation and statistics, except that the separate Blocked camera view check may derive numeric measurements from individual video-buffer frames using deterministic computation under SC-006.
NFR-005 is the requirement that follows from this constraint for wrong-direction events.

| Field | Value |
|---|---|
| Status | Accepted |
| Source | Axis project brief; [Customer approval](https://gitlab.liu.se/tddc88-2026/company1/-/work_items/1264#note_737857); [ADR 0024](https://gitlab.liu.se/tddc88-2026/company1/-/blob/main/docs/decisions/0024-visual-check-of-the-camera-view.md) |
| Linked requirements | NFR-005, NFR-007, FR-401, FR-402, FR-414 |

### SC-002 Explainable statistical baselines {#sc-002}

Statistical anomaly detection shall use baselines with the grouping dimensions specified for each detector, including camera, local hour of day and object class where applicable.
This is so that every anomaly score can be explained.

| Field | Value |
|---|---|
| Status | Accepted |
| Source | Axis project brief, Part 2; [ADR 0013](../decisions/0013-statistical-detector-config-fingerprint.md); [ADR 0021](../decisions/0021-statistical-detectors-on-frames.md) |
| Linked requirements | FR-016, FR-018, FR-053, FR-054, FR-057, FR-062, FR-198, FR-255, FR-305, FR-390 to FR-399 |

### SC-003 No interpretation of events {#sc-003}

The system shall report the defined detection condition and its supporting measurements. It shall not infer intent, cause or meaning beyond the event’s specified detection criteria.

| Field | Value |
|---|---|
| Status | Accepted |
| Source | Axis project brief, "Key principle" |
| Linked requirements | FR-005, FR-114, FR-199, FR-402, FR-412 |

### SC-004 Camera analytics as only object source {#sc-004}

The system shall use the detections, classifications and tracks produced by the camera's on-board analytics as its only source of object data.
It shall not perform its own object detection on video. The visual check permitted by SC-006 does not provide object detections, classifications or identities.

| Field | Value |
|---|---|
| Status | Accepted |
| Source | Axis project brief |
| Linked requirements | FR-002, FR-060 |

## Data sources and protocols

### SC-005 Scene metadata over WebSocket {#sc-005}

Scene metadata shall be retrieved over secure WebSocket (WSS) through the Axis DataHub interface. The system shall subscribe to `com.axis.scene.object_track.v1` for completed tracks and, when advertised by the camera, `com.axis.scene.frame.v1` for frame metadata used by frame-based detectors.
The static frame topic `com.axis.scene.frame.experimental.static.v0` shall not be subscribed to. Frame metadata shall follow the buffer and storage restrictions in [SC-011](#sc-011).

| Field | Value |
|---|---|
| Status | Accepted |
| Source | Axis crash course; [AD-02](../architecture/01-architecture-notebook.md#ad-02); accepted R1/R2 decisions in [ADR 0018](../decisions/0018-frames-through-a-rolling-buffer.md); [ADR 0020](../decisions/0020-lab-uplink-to-staging.md) |
| Linked requirements | FR-002, FR-138, FR-139, FR-140, FR-183, NFR-004 |

### SC-006 Video use and visual camera check {#sc-006}

Video shall be retrieved over RTSP for event footage. As a narrow exception, the separate Blocked camera view check may decode individual frames from the live rolling video buffer in memory on the lab computer and the deployed system (staging), as defined in [Deployment environments](01-purpose-and-scope.md#deployment-environments).
The visual check may retain only derived numeric measurements, including a numeric calibration reference. It shall not replay saved video or store decoded frames or calibration images. Other video analysis remains outside the permitted scope.

| Field | Value |
|---|---|
| Status | Accepted |
| Source | Axis crash course; [Customer approval](https://gitlab.liu.se/tddc88-2026/company1/-/work_items/1264#note_737857); [ADR 0024](https://gitlab.liu.se/tddc88-2026/company1/-/blob/main/docs/decisions/0024-visual-check-of-the-camera-view.md) |
| Linked requirements | FR-007, FR-008, FR-010, FR-400, FR-414 |

### SC-007 Timestamp-based association of video and metadata {#sc-007}

Video and metadata arrive on separate channels and are not synchronised by the camera.
The system shall therefore associate them using their timestamps.
The required accuracy is given in NFR-003, and [ADR 0008](../decisions/0008-video-timed-by-host-clock.md) describes how video is timed. For Blocked camera view, event_time is the indexed start of the segment that supplied the first blocked sample; confirmation time is recorded separately (FR-412).

| Field | Value |
|---|---|
| Status | Accepted |
| Source | Axis crash course; [ADR 0008](../decisions/0008-video-timed-by-host-clock.md); [ADR 0024](https://gitlab.liu.se/tddc88-2026/company1/-/blob/main/docs/decisions/0024-visual-check-of-the-camera-view.md) |
| Linked requirements | FR-008, FR-412, NFR-003 |

### SC-008 Secure camera communication {#sc-008}

Camera control and authentication traffic shall use HTTPS, and scene metadata shall use WSS. Video shall use RTSP as specified in [SC-006](#sc-006). Certificate verification shall remain enabled outside the controlled development network; the development-network exception does not apply to other environments.

| Field | Value |
|---|---|
| Status | Draft |
| Source | Axis developer documentation; camera communication assumptions in [AD-02](../architecture/01-architecture-notebook.md#ad-02); [SC-006](#sc-006) |
| Linked requirements | FR-002, FR-138 |

### SC-009 Replay of recorded or synthetic metadata {#sc-009}

The system shall accept recorded or synthetic metadata in the same format as the live stream.
This supports development and testing without a connected camera. Metadata replay does not permit replay of saved video by the visual check (SC-006).

| Field | Value |
|---|---|
| Status | Accepted |
| Source | Axis crash course |
| Linked requirements | NFR-004 |

## Storage

### SC-010 PostgreSQL event store {#sc-010}

Events shall be stored in a PostgreSQL database.
Baselines are stored as files, and track features are not stored but recomputed from the track records, as decided in [AD-10](../architecture/01-architecture-notebook.md#ad-10).

| Field | Value |
|---|---|
| Status | Accepted |
| Source | [AD-10](../architecture/01-architecture-notebook.md#ad-10); [ADR 0015](../decisions/0015-statistical-run-keeps-published-events.md) |
| Linked requirements | FR-016, FR-035 to FR-040, FR-143 |

### SC-011 No permanent storage of live frame metadata {#sc-011}

Completed-track metadata messages shall be stored unchanged in an append-only raw store for metadata replay. Frame metadata from `com.axis.scene.frame.v1` shall never be written to that raw store; it shall be kept only in rolling buffers on the lab computer and deployed system (staging) for at most the limit in FR-140, measured from receipt on the lab computer.
Derived records, events, baselines and detector state may be persisted under the applicable architecture decisions. This includes the visual check’s numeric calibration reference, episode state, segment cursor and published-event identities (FR-409); it does not permit storage of decoded frames or calibration images. Video and event-image storage follows SC-006 and SC-012.

| Field | Value |
|---|---|
| Status | Accepted |
| Source | [ADR 0009](../decisions/0009-track-completed-records-as-files.md); [ADR 0018](../decisions/0018-frames-through-a-rolling-buffer.md); [ADR 0020](../decisions/0020-lab-uplink-to-staging.md); [ADR 0024](https://gitlab.liu.se/tddc88-2026/company1/-/blob/main/docs/decisions/0024-visual-check-of-the-camera-view.md) |
| Linked requirements | FR-002, FR-140, FR-183, FR-401, FR-409, FR-414, NFR-004 |

## Privacy and legal

### SC-012 GDPR compliance and video minimisation {#sc-012}

Handling of video, event images and other personal data shall comply with the GDPR, on the lab computer and on the deployed system (staging).
Video outside the rolling buffer shall be stored only as clips linked to flagged events; continuous archival recording is not permitted. A live rolling buffer of at most 600 s may be used to cut event clips and provide completed segments to the visual check allowed by SC-006. The visual check shall not extend buffer retention; the deployed system applies the pruning limits in ADR 0020 to remain within the same 600-second maximum.

| Field | Value |
|---|---|
| Status | Accepted |
| Source | GDPR (data minimisation); Axis crash course; deployment decision 13 Nov 2026 (#691); [Customer approval](https://gitlab.liu.se/tddc88-2026/company1/-/work_items/1264#note_737857); [ADR 0024](https://gitlab.liu.se/tddc88-2026/company1/-/blob/main/docs/decisions/0024-visual-check-of-the-camera-view.md); [ADR 0020](../decisions/0020-lab-uplink-to-staging.md) |
| Linked requirements | FR-007, FR-008, FR-012, FR-052, FR-183, FR-400, FR-413, FR-414 |

### SC-013 Deletion of video, event images and metadata {#sc-013}

It shall be possible to delete all stored video and event images.
When the project ends, all stored video, event images, raw metadata, track records and events shall be deleted, on the lab computer and on the deployed system (staging).

| Field | Value |
|---|---|
| Status | Accepted |
| Source | Axis crash course; deployment decision 13 Nov 2026 (#691) |
| Linked requirements | FR-008, FR-012, FR-052, FR-183 |

### SC-014 Open-source-compatible licences {#sc-014}

Third-party software used by the system shall have licences that allow the system to be released as open source.

| Field | Value |
|---|---|
| Status | Accepted |
| Source | Group contract §5 |
| Linked requirements | None |
