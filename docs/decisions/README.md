# Architecture Decision Records

Important technical decisions made during the project are documented here.

Each significant decision should be documented in a separate file.

## Records

- [0007. Single loader per event store](0007-single-loader.md)
- [0008. Video timed by the recording computer's clock](0008-video-timed-by-host-clock.md)
- [0009. track_completed records handed to Derivation as files](0009-track-completed-records-as-files.md)
- [0010. Forbidden movement rules stored as JSON files](0010-forbidden-movement-rules-as-json-files.md)
- [0011. Deployment topology and environments](0011-deployment-topology-and-environments.md)
- [0012. Kustomize for the Kubernetes manifests](0012-kustomize-for-kubernetes-manifests.md)
- [0013. Statistical detector config fingerprint](0013-statistical-detector-config-fingerprint.md)
- [0014. Statistics settings in one file per camera, with a version per detector](0014-statistics-settings-per-camera.md)
- [0015. The statistical run keeps what it has published](0015-statistical-run-keeps-published-events.md)
- [0016. Rule configurations in one file per camera and rule type](0016-rule-configurations-per-camera-and-type.md)
- [0017. Development overview from CI evidence](0017-development-overview.md)
- [0018. Frame-by-frame metadata through a rolling buffer, outside the raw store](0018-frames-through-a-rolling-buffer.md)
- [0019. Two-track events pair completed tracks in a window inside each detector](0019-pairs-of-completed-tracks.md)
- [0020. The lab computer uploads its camera data to staging](0020-lab-uplink-to-staging.md)
- [0021. A statistical detector learns from what one sample is](0021-statistical-detectors-on-frames.md)
- [0022. Who an event is about: one track, a role, a group or the camera](0022-who-an-event-is-about.md)
- [0023. Incidents: the detections of one person and event type](0023-incidents.md)
- [0024. A visual check of the camera view reads the video buffer and keeps only numbers](0024-visual-check-of-the-camera-view.md)

## Requirements

Each record's **Requirements** line names the requirements (GitLab, Plan → Requirements), system constraints (SC) and interfaces (IF) it serves.
To go from a requirement to its decisions, use the table "Architecturally significant requirements" in the [Architecture Notebook](../architecture/01-architecture-notebook.md).
It names the decision (AD-xx), and each AD names its ADR.

## 0001 to 0006

These were decided before this folder existed and were never written as separate records.
Their numbers are not reused.
The decisions are recorded in the Architecture Notebook:

| No. | Decision | Notebook |
|---|---|---|
| 0001 | Python for capture, derivation, store and API | AD-14 |
| 0002 | No message broker between the stages | AD-04, AD-06 |
| 0003 | PostgreSQL as the event store | AD-10 |
| 0004 | `object_track.v1` over `frame.v1` as the derivation input | AD-02 |
| 0005 | Video kept out of the metadata pipeline | AD-01 |
| 0006 | Raw store as append-only, replayable JSON Lines files | AD-02 |
