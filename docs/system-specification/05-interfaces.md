# Interfaces

This chapter describes the system's inputs and outputs, including camera data, operator interactions and event storage. Each interface identifies the data exchanged and references the applicable requirements and constraints.

### IF-001 Scene metadata {#if-001}

The system receives scene metadata from the camera's on-board analytics over WebSocket, as specified in [SC-005](04-system-constraints.md#sc-005).
It subscribes to `com.axis.scene.object_track.v1`, where each message is a consolidated track: the full path of an object, sent after the object has left the scene.
When the camera advertises `com.axis.scene.frame.v1`, frame-based detectors read its metadata observations under [SC-005](04-system-constraints.md#sc-005) and [SC-011](04-system-constraints.md#sc-011). These messages are metadata, not decoded video images.

| Field | Value |
|---|---|
| Direction | Input |
| From / to | Camera → System |
| Linked constraints | [SC-004](04-system-constraints.md#sc-004), [SC-005](04-system-constraints.md#sc-005), [SC-011](04-system-constraints.md#sc-011) |
| Linked requirements | FR-002, FR-048, FR-138, NFR-004 |

### IF-002 Event image {#if-002}

When an event's clip contains a suitable frame, the system extracts one event image from that clip ([IF-003](#if-003)), as specified by FR-052 and the event-specific image requirements. The image uses the applicable object, group or whole-image bounding box. If the clip or suitable frame is unavailable, the event remains accessible without an image and the UI indicates the missing media (FR-041).
The camera’s object snapshots are not used.
The image is visual evidence for the operator only.
It is not analysed, and it is stored and deleted together with its clip.

| Field | Value |
|---|---|
| Direction | Output |
| From / to | System → Security operator |
| Linked constraints | [SC-001](04-system-constraints.md#sc-001), [SC-006](04-system-constraints.md#sc-006), [SC-012](04-system-constraints.md#sc-012), [SC-013](04-system-constraints.md#sc-013) |
| Linked requirements | FR-041, FR-052 |

### IF-003 Video stream {#if-003}

The system receives the camera's video over RTSP and keeps a short buffer.
This makes it possible to save a clip covering the time before and after a flagged event.
Video is not retained as a continuous archive. The separate Blocked camera view check may read completed live segments through the existing rolling buffer’s index and decode individual frames in memory on the lab computer and the deployed system (staging), as permitted by [SC-006](04-system-constraints.md#sc-006).
A missing, unreadable or stale segment shall provide no observation; it shall not imply blockage or recovery. The check shall retain only derived numeric measurements and a numeric calibration reference, without saved-video replay, stored calibration images or extended buffer retention.

| Field | Value |
|---|---|
| Direction | Input |
| From / to | Camera → System |
| Linked constraints | [SC-006](04-system-constraints.md#sc-006), [SC-007](04-system-constraints.md#sc-007), [SC-012](04-system-constraints.md#sc-012), [SC-013](04-system-constraints.md#sc-013) |
| Linked requirements | FR-007, FR-008, FR-010, FR-012, NFR-002, NFR-003, FR-400, FR-411, FR-413, FR-414 |

Source: [Customer approval](https://gitlab.liu.se/tddc88-2026/company1/-/work_items/1264#note_737857); [ADR 0024](https://gitlab.liu.se/tddc88-2026/company1/-/blob/main/docs/decisions/0024-visual-check-of-the-camera-view.md).

### IF-004 Operator UI {#if-004}

A web-based interface where the operator can:

- receive event notifications
- filter events by camera, time and type
- open an event with its image and clip
- see which cameras are not delivering data
- see why it was flagged
- mark it as reviewed

| Field | Value |
|---|---|
| Direction | Output |
| From / to | System → Security operator |
| Linked user stories | [US-001](02-user-stories.md#us-001), [US-002](02-user-stories.md#us-002), [US-003](02-user-stories.md#us-003), [US-004](02-user-stories.md#us-004), [US-006](02-user-stories.md#us-006), [US-007](02-user-stories.md#us-007), [US-008](02-user-stories.md#us-008), [US-009](02-user-stories.md#us-009), [US-011](02-user-stories.md#us-011), [US-017](02-user-stories.md#us-017) |
| Linked requirements | FR-005, FR-009 to FR-013, FR-035 to FR-047, FR-049, FR-066, FR-067, FR-114, NFR-001, NFR-002 |

### IF-005 Configuration UI {#if-005}

An interface where the operator configures detection for one camera at a time, after selecting the camera.
The operator can:

- define Wrong-direction movement by selecting source cells (A) and destination cells (B) on a grid over a still image from the camera
- select Forbidden Cells on a separate grid
- set a maximum permitted time for manual Long dwell
- choose sensitivity levels, or enter advanced values, for statistical direction and statistical Long dwell
- configure the other supported event types and their available detector methods according to their event-specific requirements
- see the distribution of a statistical detector's baseline and which values it flags at the selected sensitivity level
- view the Sudden scatter size and speed baselines, Overcrowding person-count baseline and statistical Camera obstruction activity baseline (US-045)
- request Capture new reference for Blocked camera view after confirming the view is clear, without changing detection settings (US-046)

The Blocked camera view calibration action uses `POST /cameras/{camera_id}/rules/blocked_view/calibration` after the operator confirms the view is clear. It requests a new reference without changing `blocked_view.json` or its saved settings version. Admin reads calibration status with `GET` on the same route: `no_reference`, `calibrating`, `insufficient_reference` or `ready` ([ADR 0024](https://gitlab.liu.se/tddc88-2026/company1/-/blob/main/docs/decisions/0024-visual-check-of-the-camera-view.md), decision 8; FR-410 and FR-415 to FR-419).

Each type of configuration is saved separately per camera and is restored after a restart.
Saved settings take effect at the boundary defined for each detector, without restarting the system; unsaved edits do not affect detection. Forbidden zone and manual Long dwell select the saved configuration when each frame's rule evaluation starts; Wrong way selects it when each completed-track rule evaluation starts (FR-001 and FR-109). A configuration saved while an input is waiting applies if saved before that evaluation starts; a later save does not change an evaluation already in progress. High speed and Camera obstruction apply a new version on the next detector pass (FR-210).

Statistical settings changes preserve compatible baselines. Changes that alter the meaning of samples invalidate or restart the affected baseline as specified by FR-210, FR-284 and FR-324. Gathering and Sudden scatter keep or trim learned days for learning-window changes according to FR-372, FR-373, FR-379 and FR-380. Detection is subject to the corresponding baseline-readiness requirements; saving settings does not by itself guarantee an immediately usable baseline.

| Field | Value |
|---|---|
| Direction | Input |
| From / to | System operator → System |
| Linked user stories | [US-005](02-user-stories.md#us-005), [US-009](02-user-stories.md#us-009), [US-011](02-user-stories.md#us-011), [US-013](02-user-stories.md#us-013), [US-015](02-user-stories.md#us-015), [US-023](02-user-stories.md#us-023), [US-027](02-user-stories.md#us-027), [US-029](02-user-stories.md#us-029), [US-032](02-user-stories.md#us-032), [US-038](02-user-stories.md#us-038), [US-045](02-user-stories.md#us-045), [US-046](02-user-stories.md#us-046) |
| Linked requirements | FR-001, FR-084, FR-086 to FR-101, FR-103 to FR-109, FR-115, FR-184, FR-193 to FR-194, FR-205 to FR-211, FR-239 to FR-245, FR-284, FR-317 to FR-326, FR-372 to FR-376, FR-379 to FR-383, FR-390 to FR-399, FR-403, FR-404, FR-410, FR-415 to FR-419 |

### IF-006 Event store and event format {#if-006}

The event store is the system's main output.
It is used by the operator UI, by the evaluation, and potentially by Axis's future analysis layers.
Event fields follow the event type and detector contract rather than requiring object-specific or statistical fields for every event:

- **Identity:** event ID, event type and detector method.
- **Where:** camera identifier, with location or zone information where applicable.
- **When:** event time, with confirmation time or an interval when the detector supplies one.
- **What:** track identifiers and object class when the event concerns tracked objects. Camera-level events, including Camera obstruction and Blocked camera view, may have a null object_track_id; a track identifier is not required merely to display or retrieve them (FR-204 and FR-212).
- **Why:** the evidence supplied by the detector. Statistical events include their measured feature, threshold and baseline evidence where required; rule-based events may have anomaly = null and do not require a statistical baseline. Camera obstruction retains its observed and expected activity evidence (FR-204).
- **Evidence:** available event-image and clip references with media status. An event without a clip has no image; unavailable media does not hide event metadata (FR-052 and FR-216).
- **Handling:** review status.
- **Origin:** live or replay.

The system preserves the information supplied by each detector (FR-143). The Event List shows each published detection as a separate entry with its own detector method and evidence.

Camera, area, time and type shall be separate selectable fields, so that operators can filter on them.
When present, the camera's classification confidence and the system's anomaly score shall be stored separately, so that the two are never confused.

| Field | Value |
|---|---|
| Direction | Output |
| From / to | System → Operator UI and downstream Axis analysis layers |
| Linked constraints | [SC-002](04-system-constraints.md#sc-002), [SC-010](04-system-constraints.md#sc-010) |
| Linked requirements | FR-018, FR-036 to FR-039, FR-057, FR-062, FR-064, FR-113, FR-143, FR-192, FR-204, FR-212, FR-216 |

### IF-007 Metadata replay input {#if-007}

The system shall accept recorded or synthetic metadata in the same format as [IF-001](#if-001), one JSON message per line with original timestamps.
This is needed because many scenarios cannot be filmed, baselines require more historical data than live cameras can provide in time, and reproducible tests need identical input.
Replay shall support real-time pacing for performance tests and accelerated pacing for building baselines.
Events from replayed data shall be marked as such, so that they are never mixed with live events.

| Field | Value |
|---|---|
| Direction | Input |
| From / to | Recorded or synthetic data source → System |
| Linked constraints | [SC-009](04-system-constraints.md#sc-009) |
| Linked requirements | FR-016, NFR-001, NFR-004 |

### IF-008 Upload from the lab computer {#if-008}

The lab computer sends the cameras' metadata, frames, video and connection status to the deployed system (staging) over HTTPS, as FR-183 requires. The environment names are defined in [Deployment environments](01-purpose-and-scope.md#deployment-environments).
The connection status lets the deployed system show a camera that is not delivering data (FR-049, FR-141).
The connection is always opened from the lab computer, and the upload uses its own password, separate from the operator UI's.
The deployed system never connects to the lab computer or to a camera.

| Field | Value |
|---|---|
| Direction | Input |
| From / to | Lab computer → Deployed system (staging) |
| Linked constraints | [SC-005](04-system-constraints.md#sc-005), [SC-011](04-system-constraints.md#sc-011), [SC-012](04-system-constraints.md#sc-012), [SC-013](04-system-constraints.md#sc-013) |
| Linked requirements | FR-049, FR-139, FR-141, FR-183 |
