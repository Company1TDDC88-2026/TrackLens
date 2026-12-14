# Purpose & Scope

This chapter explains the system's purpose, intended users and boundaries. It defines the functionality included in the project and the activities outside its scope.

## Purpose

Axis network cameras continuously produce scene metadata, but financially viable processing of object tracks is currently unavailable since running vision-language models on all video around the clock is too expensive.
The system solves this by filtering 100% of the camera metadata through a set of predefined or configured events at low cost.
End users can then browse through the extracted events to find anomalies, without needing to monitor a live camera feed. The output of the system can be processed further in subsequent layers, combining events into episodes, performing more detailed and targeted analysis and ultimately producing textual summaries of prioritised key incidents.
This document specifies what the system shall do on the event-extraction layer, and the requirements it must satisfy.

## System user

The end users of the system are operators. These have two primary objectives: (1) live monitoring and tracking historical incidents captured by security cameras, and (2) configuring the sensitivity and types of events that should be flagged. Both of these objectives shall be available for all end users.
Axis acts as the system provider and does not require any additional internal profiles with access to general system configurations or customer profile administration.

## System overview

The system is an always-on service that filters through metadata, analyses object tracks and outputs detected events.
The system receives completed object tracks and frame-by-frame scene metadata from Axis network cameras. Completed tracks and person observations in frames are evaluated by the detectors specified in the functional requirements. Rule-based and statistical detectors can run concurrently; selecting a settings editor does not select an exclusive detection method. Both methods can flag events from the same person. Detection uses configured rules or statistical baselines for the detector’s applicable camera, local hour and object class where required. All data processing uses deterministic computation, geometric analysis and statistics. The separate Blocked camera view check is the sole video-analysis exception: it compares individual live buffer frames in memory and retains only numeric measurements, as permitted by SC-006.
No AI or VLM models are executed in the processing loop, which keeps the cost low enough to run on every track from every camera. Once an event is detected, its metadata is stored with the snapshot and short video clip when available. Event images are extracted from the event's video clip; camera object snapshots are not used. Operators browse, review and follow up events in a web-based operator UI providing both a timeline-based view and a list with filters based on event-type and camera. The Event List shows each published detection as a separate entry.

## Deployment environments {#deployment-environments}

The following terms are used throughout this specification:

- **Lab computer:** the computer connected to the cameras that captures their data and uploads it to the deployed system.
- **Deployed system (staging):** the project's cluster deployment, which receives the lab computer's uploads. The terms deployed system and staging refer to the same deployment. Staging is the project's only deployed environment; no production deployment is in scope.

Blocked camera view is specified to run on both the lab computer and the deployed system (staging), with a separate process reading each host's own live video buffer, subject to the per-camera monitoring and calibration controls in FR-400. These environment definitions follow the [Architecture Notebook](../architecture/01-architecture-notebook.md#running-and-deployment), [ADR 0020](../decisions/0020-lab-uplink-to-staging.md) and [ADR 0024](../decisions/0024-visual-check-of-the-camera-view.md).

## In scope

The system shall:

- Ingest camera scene metadata and accept recorded or synthetic metadata in the same format for development and testing.
- Detect the following events using their specified rules or statistical methods:
  - Wrong-direction movement and unusual behaviour (US-001, US-005, US-006).
  - Long dwell and Forbidden zone (US-004, US-009, US-011).
  - Man down (US-018).
  - Tailgating (US-020).
  - Rule-based and statistical High speed (US-025, US-026).
  - Suspected camera obstruction from metadata (US-028).
  - Gathering and Overcrowding (US-031, US-034).
  - Vehicle exit and entry, Dead Zone, Sudden scatter and Bag handover (US-035, US-036, US-037, US-040).
  - Blocked camera view using the separately approved deterministic visual check, including manual reference capture, within SC-006 (US-046).
- Learn statistical baselines and apply the grouping dimensions and anomaly conditions defined for each detector (US-006, US-014).
- Provide per-camera detection and statistical configuration, including the supported event-specific settings (US-005, US-009, US-011, US-013, US-015, US-019, US-023, US-027, US-029, US-032, US-038).
- Store event metadata with available event images and clips, without requiring media or an object track for every event.
- Provide operator workflows to:
  - Filter events by camera, time, type and detection method (US-002, US-042).
  - Open event details and evidence, play available clips and record reviewed status (US-003, US-007, US-008, US-024, US-033, US-039).
  - View detector baseline histograms and their applicable detection conditions (US-045).
  - See unavailable-camera notifications and open explanations of technical terms (US-017, US-022).
- Retain access to previously published Statistical proximity events; new Statistical proximity detection is retired (US-021).

## Out of scope

The system will not:

- Group detections into incidents or provide the incident-based Detection History summary.

- Interpret what an event means or why it happened.
  That will be performed by subsequent processing layers when events have been combined to sequences.
- Run AI, ML or VLM models, or perform its own object detection or classification on video.
  Object data comes only from the camera's on-board analytics.
- Perform facial recognition or identify individuals.
- Provide live video viewing.
