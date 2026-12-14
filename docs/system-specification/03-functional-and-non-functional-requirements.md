# Functional and Non-Functional Requirements

This chapter specifies the system's functional behaviour and measurable quality requirements. Requirement IDs, story links and dependencies support implementation and verification.

## Functional requirements

### FR-001 {#fr-001 .unlisted .unnumbered}

WHEN the rule evaluator starts evaluating a completed person-track record for a configured camera, the system SHALL select the Wrong way configuration saved for that camera at that moment and use that version throughout that record's evaluation. A configuration saved while the record is waiting for rule evaluation SHALL apply if it is saved before that evaluation starts; a save after evaluation starts SHALL apply only to subsequent evaluations. Configuration selection SHALL NOT use the track's camera timestamps or its earlier receipt by capture, upload or the records store.

Associated US: US-001, US-005

Direct dependencies: FR-105

### FR-002 {#fr-002 .unlisted .unnumbered}

WHILE monitoring is active, WHEN a valid track update is recieved from the selected camera, The system SHALL update the movement information associated with that track.

Associated US: US-001

Direct dependencies: None

### FR-003 {#fr-003 .unlisted .unnumbered}

WHEN a completed person track contains a bounding-box centre position in any configured source cell (A) at time t₁ and a bounding-box centre position in any configured destination cell (B) at a later time t₂, WHERE t₂ > t₁, the system SHALL identify a wrong-way event for that track, regardless of where the track starts or ends.

Associated US: US-001, US-005

Direct dependencies: FR-105, FR-109

### FR-004 {#fr-004 .unlisted .unnumbered}

WHEN a track classified as a person satisfies a statistically unprobable movement direction (p_k < α), The Statistical Anomaly Detector SHALL identify a wrong-way event for that track

Associated US: US-006

Direct dependencies: FR-014, FR-015, FR-016, FR-017, FR-019

### FR-005 {#fr-005 .unlisted .unnumbered}

WHEN a wrong-way event is first identified for a track during the current monitoring session, The system	SHALL display a notification containing the event type, track identifier, and event time.

Associated US: US-001

Direct dependencies: FR-003, FR-004

### FR-007 {#fr-007 .unlisted .unnumbered}

WHILE monitoring is active, The system SHALL maintain access to at least the preceding 5 seconds of video from the monitored camera, once 5seconds of video have been received.

Associated US: US-001

Direct dependencies: None

### FR-008 {#fr-008 .unlisted .unnumbered}

WHEN video through 5 seconds after an identified event time becomes available, The system SHALL make a clip covering the interval from 5 seconds before to 5 seconds after that event time available through the corresponding notification.

Associated US: US-001

Direct dependencies: FR-007

### FR-009 {#fr-009 .unlisted .unnumbered}

WHILE the video clip associated with a notification is being prepared, the system, SHALL display “Video pending” on that notification.

Associated US: US-001

Direct dependencies: FR-008

### FR-010 {#fr-010 .unlisted .unnumbered}

WHEN the operator selects an available video clip from a notification, the system, SHALL play the corresponding clip.

Associated US: US-001

Direct dependencies: FR-008

### FR-011 {#fr-011 .unlisted .unnumbered}

WHEN an event occurs less than 5 seconds after video capture starts, the UI, SHALL label the clip as having incomplete pre-event coverage.

Associated US: US-001

Direct dependencies: FR-007, FR-008

### FR-012 {#fr-012 .unlisted .unnumbered}

WHEN an event occurs less than 5 seconds after video capture starts, The system SHALL store any available pre-event footage.

Associated US: US-001

Direct dependencies: FR-007, FR-008

### FR-013 {#fr-013 .unlisted .unnumbered}

The system, SHALL keep each notification and its available video clip accessible for the remainder of the current monitoring session.

Associated US: US-001

Direct dependencies: FR-005, FR-008

### FR-014 {#fr-014 .unlisted .unnumbered}

WHEN a person track ends, The Statistical Anomaly Detector SHALL compute the track's heading θ from its first and last position.

Associated US: US-006

Direct dependencies: None

### FR-015 {#fr-015 .unlisted .unnumbered}

IF a person track's net displacement is below d_min, The Statistical Anomaly Detector SHALL NOT score that track.

Associated US: US-006, US-014

Direct dependencies: FR-019

### FR-016 {#fr-016 .unlisted .unnumbered}

WHEN a baseline build is run on a dataset for a camera, The Statistical Anomaly Detector SHALL count the scored person tracks per direction bin and store the baseline with camera id, K, N, build time and dataset id.

Associated US: US-006

Direct dependencies: FR-014, FR-015, FR-019

### FR-017 {#fr-017 .unlisted .unnumbered}

IF the baseline for a camera holds fewer than N_min tracks, The Statistical Anomaly Detector SHALL NOT identify statistical wrong-way events for that camera and SHALL log that the baseline is insufficient.

Associated US: US-006

Direct dependencies: FR-016, FR-019

### FR-018 {#fr-018 .unlisted .unnumbered}

WHEN a statistical wrong-way event is identified, The Statistical Anomaly Detector SHALL output with the event the track id, heading θ, direction bin k, bin probability p_k, α and baseline id.

Associated US: US-006

Direct dependencies: FR-004

### FR-019 {#fr-019 .unlisted .unnumbered}

The Statistical Anomaly Detector SHALL read K, α, d_min and N_min from a configuration file, with no values hard-coded in source.

Associated US: US-015

Direct dependencies: None

### FR-032 {#fr-032 .unlisted .unnumbered}

WHEN a completed person track does not contain a bounding-box centre position in a configured source cell (A) followed at a later time by one in a configured destination cell (B), the system SHALL NOT identify a wrong-way event for that track based on the configured forbidden movement rule.

Associated US: US-005

Direct dependencies: FR-105, FR-109

### FR-034 {#fr-034 .unlisted .unnumbered}

WHILE the user edits a configuration for a camera that already has a saved configuration, the system SHALL continue to evaluate received tracks using the previously saved configuration until a replacement is successfully saved or the saved configuration is deleted.

Associated US: US-005

Direct dependencies: FR-105, FR-108, FR-109

### FR-035 {#fr-035 .unlisted .unnumbered}

WHEN the operator opens the event overview, the UI SHALL display the available detected events.

Associated US: US-002

Direct dependencies: None

### FR-036 {#fr-036 .unlisted .unnumbered}

WHILE viewing detected events, the UI SHALL allow the operator to filter events by camera.

Associated US: US-002

Direct dependencies: FR-035

### FR-037 {#fr-037 .unlisted .unnumbered}

WHILE viewing detected events the UI SHALL allow the operator to filter events by event type

Associated US: US-002

Direct dependencies: FR-035

### FR-038 {#fr-038 .unlisted .unnumbered}

WHILE viewing detected events the UI SHALL allow the operator to filter events by time interval.

Associated US: US-002

Direct dependencies: FR-035

### FR-039 {#fr-039 .unlisted .unnumbered}

WHEN one or more filters are applied the UI SHALL display only events that satisfy all selected filters.

Associated US: US-002

Direct dependencies: FR-036, FR-037, FR-038

### FR-040 {#fr-040 .unlisted .unnumbered}

WHEN the operator clears the active filters the UI SHALL display all available events.

Associated US: US-002

Direct dependencies: FR-036, FR-037, FR-038

### FR-041 {#fr-041 .unlisted .unnumbered}

WHEN the operator opens a detected event, the UI SHALL display the event image associated with that event when the image is available. IF the image is pending or unavailable, the UI SHALL indicate this without hiding the event's timestamp, type, camera or other available metadata.

Associated US: US-003

Direct dependencies: FR-052

### FR-042 {#fr-042 .unlisted .unnumbered}

WHEN the operator opens a detected event the UI SHALL display the timestamp of the selected event.

Associated US: US-003

Direct dependencies: None

### FR-043 {#fr-043 .unlisted .unnumbered}

WHEN the operator opens a detected event the UI SHALL display the event type of the selected event.

Associated US: US-003

Direct dependencies: None

### FR-044 {#fr-044 .unlisted .unnumbered}

WHEN the operator opens a detected event the UI SHALL display the camera associated with the selected event.

Associated US: US-003

Direct dependencies: None

### FR-045 {#fr-045 .unlisted .unnumbered}

WHILE viewing an event, the UI SHALL allow the operator to mark the event as reviewed.

Associated US: US-008

Direct dependencies: None

### FR-046 {#fr-046 .unlisted .unnumbered}

WHEN an event is marked as reviewed, the UI SHALL visually distinguish the event from events that have not been reviewed.

Associated US: US-008

Direct dependencies: FR-045

### FR-047 {#fr-047 .unlisted .unnumbered}

WHILE viewing detected events, the UI SHALL display whether each event has been reviewed.

Associated US: US-008

Direct dependencies: FR-035, FR-045

### FR-048 {#fr-048 .unlisted .unnumbered}

The system SHALL receive, process and store person tracks from at least two cameras at the same time, so that an event from either camera is shown in the operator UI together with the camera it came from.

Associated US: US-002, US-005

Direct dependencies: None

### FR-049 {#fr-049 .unlisted .unnumbered}

IF the connection to a camera is lost or its video stream stops, the system SHALL show in the operator UI that this camera is not delivering data, so that the operator can tell a lost camera apart from a camera where nothing is happening.

Associated US: US-001, US-017

Direct dependencies: None

### FR-050 {#fr-050 .unlisted .unnumbered}

WHEN the rule-based or the statistical detector identifies a violation for a completed person track, the system SHALL store it as an event together with all information the detector provides (e.g. violation type, measured duration, applied limit, anomaly score), so that the operator can open the event and see why it was flagged, also after a page reload or a system restart.

Associated US: US-001, US-006, US-009, US-011

Direct dependencies: None

### FR-051 {#fr-051 .unlisted .unnumbered}

WHEN the operator marks an event as reviewed, the system SHALL store the review status, so that the event is still shown as reviewed after the page is reloaded or the system restarts.

Associated US: US-008

Direct dependencies: FR-045, FR-050

### FR-052 {#fr-052 .unlisted .unnumbered}

WHEN a stored event has an available video clip containing a suitable frame for its event image, the system SHALL extract one image from that event's own clip and store it with the event. The image SHALL use the event's applicable bounding box for a tracked object or group, or the whole-image box for a camera-level event; a person track SHALL NOT be required for a group or camera-level event. Camera object snapshots SHALL NOT be used. IF no clip or suitable image frame is available, the system SHALL retain the event without an image and record the absence of an image reference. The image SHALL be stored and deleted together with its clip.

Associated US: US-003

Direct dependencies: FR-143

### FR-053 {#fr-053 .unlisted .unnumbered}

WHEN a dwell baseline build is run for a camera, the Statistical Anomaly Detector SHALL store the durations (end_time minus start_time) of the scored completed person tracks per hour of day, using the local hour of start_time in the time zone of the camera's statistics settings (its timezone key), together with the camera id, the sample count per hour, the data period, the build time in record time (the end_time of the latest record used) and the baseline id.

Associated US: US-004

Direct dependencies: FR-060, FR-063

### FR-054 {#fr-054 .unlisted .unnumbered}

WHEN a completed person track is received, the Statistical Anomaly Detector SHALL compute the percentile rank of its duration against the baseline durations from its start hour and the configured number of neighbouring hours on each side, with ties counted as half.

Associated US: US-004

Direct dependencies: FR-053, FR-059, FR-063

### FR-055 {#fr-055 .unlisted .unnumbered}

IF the pooled hours hold fewer than N_min tracks, the Statistical Anomaly Detector SHALL score the duration against the camera's all-day duration distribution instead and SHALL record that the fallback was applied.

Associated US: US-004

Direct dependencies: FR-053, FR-054, FR-063

### FR-056 {#fr-056 .unlisted .unnumbered}

WHEN a completed person track's duration percentile rank is above the configured dwell percentile, the Statistical Anomaly Detector SHALL identify a statistical Long dwell event for that track.

Associated US: US-004

Direct dependencies: FR-054, FR-063

### FR-057 {#fr-057 .unlisted .unnumbered}

WHEN a statistical Long dwell event is identified, the Statistical Anomaly Detector SHALL output with it the feature name (duration_s), the duration, the percentile rank, the dwell percentile threshold, the number of baseline tracks compared, the hours pooled, whether the fallback was applied, the typical (median) duration of the compared tracks and the baseline id.

Associated US: US-004

Direct dependencies: FR-055, FR-056

### FR-058 {#fr-058 .unlisted .unnumbered}

IF a camera's all-day baseline holds fewer than N_min tracks, the Statistical Anomaly Detector SHALL NOT identify statistical Long dwell events for that camera and SHALL log that the baseline is insufficient.

Associated US: US-004

Direct dependencies: FR-053, FR-056, FR-063

### FR-059 {#fr-059 .unlisted .unnumbered}

WHEN a completed person track is received, the Statistical Anomaly Detector SHALL compute its duration in seconds as end_time minus start_time and its hour of day as the local hour of start_time in the time zone of the camera's statistics settings (its timezone key).

Associated US: US-004

Direct dependencies: FR-063

### FR-060 {#fr-060 .unlisted .unnumbered}

IF a completed track's class_type is not Human or its path has fewer than two recorded positions, the Statistical Anomaly Detector SHALL NOT score its duration and SHALL log the number of skipped tracks per reason.

Associated US: US-004

Direct dependencies: None

### FR-061 {#fr-061 .unlisted .unnumbered}

IF a completed person track's duration is 600 s or more (the camera's maximum track length), the Statistical Anomaly Detector SHALL mark any resulting event as truncated.

Associated US: US-004

Direct dependencies: FR-059

### FR-062 {#fr-062 .unlisted .unnumbered}

WHEN a statistical Long dwell event is written, the Statistical Anomaly Detector SHALL include a reason text stating the duration, the hours compared against and the typical duration for those hours.

Associated US: US-004

Direct dependencies: FR-056, FR-057

### FR-063 {#fr-063 .unlisted .unnumbered}

The Statistical Anomaly Detector SHALL read the dwell percentile, the neighbouring-hours window, N_min and the time zone from the camera's detector config file, with no values hard-coded in source.

Associated US: US-004

Direct dependencies: None

### FR-064 {#fr-064 .unlisted .unnumbered}

WHEN statistical Long dwell events are loaded or requested, the event loader and Query API SHALL load them from long_dwell.statistical.jsonl and return them with detector, attributes and the full anomaly block unchanged.

Associated US: US-004

Direct dependencies: FR-056, FR-057

### FR-065 {#fr-065 .unlisted .unnumbered}

WHILE events are requested from the Query API, the Query API SHALL accept a detector parameter (rule or statistical) and return only events from that detector, combinable with the existing camera, event type and time interval filters.

Associated US: US-004, US-002

Direct dependencies: FR-064

### FR-066 {#fr-066 .unlisted .unnumbered}

WHEN the operator opens a track entry with a statistical Long dwell event, the UI SHALL display the event's reason text, the measured duration, and whether each Long dwell event is statistical or manual.

Associated US: US-004

Direct dependencies: FR-062, FR-064, FR-113

### FR-067 {#fr-067 .unlisted .unnumbered}

WHILE viewing detected events, the UI SHALL allow the operator to filter events of every event type by detector (statistical or rule-based).

Associated US: US-004, US-002, US-042

Direct dependencies: FR-035, FR-064, FR-113

### FR-068 {#fr-068 .unlisted .unnumbered}

IF a manual Long dwell limit of exactly 600 s is saved, the configuration API SHALL return a warning that the camera splits tracks after 10 minutes, so the limit may never be exceeded.

Only limits from 1 to 600 seconds may be saved. Values above 600 seconds SHALL be rejected under FR-106, retaining the previously saved configuration.

Associated US: US-004, US-011

Direct dependencies: FR-105

### FR-069 {#fr-069 .unlisted .unnumbered}

WHILE learning is enabled for a camera, the Statistical Anomaly Detector SHALL rebuild that camera's direction and dwell baselines at the configured update interval, measured in record time (the end_time of the tracks received), not by the computer's clock.

Associated US: US-014

Direct dependencies: FR-078

### FR-070 {#fr-070 .unlisted .unnumbered}

WHEN a learned baseline is rebuilt, the Statistical Anomaly Detector SHALL include every scored completed person track whose end_time lies within the configured learning window, whether or not it produced an event.

Associated US: US-014

Direct dependencies: FR-069

### FR-072 {#fr-072 .unlisted .unnumbered}

WHEN a learned dwell baseline is rebuilt, the Statistical Anomaly Detector SHALL add each track's duration only to the hour of its start_time.

Associated US: US-014

Direct dependencies: FR-053, FR-069

### FR-073 {#fr-073 .unlisted .unnumbered}

WHEN a baseline rebuild completes, the Statistical Anomaly Detector SHALL give each rebuilt baseline a new baseline id and a manifest of the records it was built from, and use it for completed person tracks received after the rebuild; tracks used to build a learned baseline SHALL NOT lose their earlier events.

Associated US: US-014

Direct dependencies: FR-069

### FR-074 {#fr-074 .unlisted .unnumbered}

IF a rebuilt baseline holds fewer than N_min tracks, the Statistical Anomaly Detector SHALL keep using the previous baseline for that feature and SHALL log that the rebuild was insufficient; IF the previous baseline also holds fewer than N_min tracks or there is none, it SHALL use the rebuilt baseline instead.

Associated US: US-014

Direct dependencies: FR-069

### FR-075 {#fr-075 .unlisted .unnumbered}

WHILE learning is disabled for a camera, the Statistical Anomaly Detector SHALL NOT change that camera's baselines.

Associated US: US-014

Direct dependencies: FR-078

### FR-076 {#fr-076 .unlisted .unnumbered}

WHEN a baseline is rebuilt, the statistics configuration changes or the statistical run restarts, the Statistical Anomaly Detector SHALL keep every previously written event unchanged in its event file, without rescoring past tracks, and continue from where it stopped.

Associated US: US-004, US-015

Direct dependencies: FR-056, FR-057, FR-094

### FR-077 {#fr-077 .unlisted .unnumbered}

WHEN an evaluation run is started, the Statistical Anomaly Detector SHALL save a frozen, labelled snapshot of the camera's baselines and score the evaluation data only against that snapshot.

Associated US: US-014

Direct dependencies: None

### FR-078 {#fr-078 .unlisted .unnumbered}

The Statistical Anomaly Detector SHALL read learning on/off, the learning window and the update interval from the camera's detector config file.

Associated US: US-014

Direct dependencies: FR-096

### FR-079 {#fr-079 .unlisted .unnumbered}

The Statistical Anomaly Detector SHALL rebuild learned baselines from the camera's track_completed records of the learning window, recomputing each track's duration and direction with the camera's current statistics settings, without keeping a separate store of feature rows.

Associated US: US-014

Direct dependencies: FR-063, FR-069, FR-081

### FR-081 {#fr-081 .unlisted .unnumbered}

The records follower SHALL keep each camera's track_completed records files for at least the configured learning window plus one day.

Associated US: US-014

Direct dependencies: FR-078

### FR-083 {#fr-083 .unlisted .unnumbered}

WHEN GET /cameras/{camera_id}/baselines is requested, the configuration API SHALL return, for each baseline of the camera, its feature, baseline id, sample count, build time, data period and whether it was learned or built from a dataset.

Associated US: US-014

Direct dependencies: FR-073

### FR-084 {#fr-084 .unlisted .unnumbered}

WHILE displaying a camera's statistical baselines, the UI SHALL show whether learning is on, the time of the last baseline update and the number of samples in each baseline.

Associated US: US-014

Direct dependencies: FR-083, FR-097

### FR-085 {#fr-085 .unlisted .unnumbered}

IF a camera's baseline holds fewer than N_min samples, the UI SHALL show that statistical detection is not yet active for that camera and how many more samples are needed.

Associated US: US-014, US-004

Direct dependencies: FR-083, FR-086

### FR-086 {#fr-086 .unlisted .unnumbered}

WHEN GET /cameras/{camera_id}/statistics is requested, the configuration API SHALL return the saved statistical settings, the direction and dwell sensitivity levels (each a level name, or "custom" when the saved threshold matches no level), the file version and each detector's configuration version, the level table, and the allowed range, recommended range and default of each editable parameter.

Associated US: US-015

Direct dependencies: FR-090, FR-096

### FR-087 {#fr-087 .unlisted .unnumbered}

WHEN PUT /cameras/{camera_id}/statistics is received with valid settings, the configuration API SHALL overwrite that camera's detector config file with the received settings, without touching CT2's rule files or Long dwell configuration.

Associated US: US-015

Direct dependencies: FR-096

### FR-088 {#fr-088 .unlisted .unnumbered}

WHEN a PUT names a direction or dwell sensitivity level other than custom, the configuration API SHALL set only that detector's threshold from the level table (alpha for direction_sensitivity_level, dwell_percentile for dwell_sensitivity_level), ignoring any value sent for that threshold.

Associated US: US-015

Direct dependencies: FR-087

### FR-089 {#fr-089 .unlisted .unnumbered}

IF any value in a PUT is missing, of the wrong type or outside its allowed range, the configuration API SHALL reject the whole request with HTTP 422, leave the saved configuration unchanged and return a validation result naming each invalid field and its allowed range.

Associated US: US-015

Direct dependencies: FR-087

### FR-090 {#fr-090 .unlisted .unnumbered}

WHEN a valid statistics save is stored, the configuration API SHALL compute the file version as the content hash of the whole saved file, and a separate configuration version per detector with the ADR 0013 recipe: for direction over k, alpha, d_min and n_min (unchanged), for Long dwell over dwell_percentile, dwell_neighbour_hours, n_min and timezone; it SHALL return HTTP 200 with the saved settings and these versions.

Associated US: US-015

Direct dependencies: FR-087

### FR-091 {#fr-091 .unlisted .unnumbered}

IF the file version sent with a PUT differs from the saved file version, or the camera_id is not a configured camera, the configuration API SHALL reject the request with HTTP 409 or HTTP 404 respectively and leave the saved configuration unchanged.

Associated US: US-015

Direct dependencies: FR-087, FR-090

### FR-092 {#fr-092 .unlisted .unnumbered}

IF a saved threshold is outside its recommended range (alpha above 0.20, or dwell_percentile below 0.80), the configuration API SHALL accept the save and return a warning naming the threshold and its effect, that a large share of tracks will be flagged.

Associated US: US-015

Direct dependencies: FR-053, FR-087

### FR-093 {#fr-093 .unlisted .unnumbered}

The configuration API SHALL save every configuration file, rule and statistics alike, by writing a temporary file, syncing it and replacing the saved file in one step, so that a reader always sees either the old or the new configuration.

Associated US: US-005, US-015

Direct dependencies: FR-087, FR-105

### FR-094 {#fr-094 .unlisted .unnumbered}

WHEN new statistics settings are saved, the Statistical Anomaly Detector SHALL, without a restart, score completed person tracks with the new settings from the first record it reads after it has seen the saved file, and earlier tracks with the previous settings; after a change of k or d_min, the new settings SHALL apply from the first record read after the direction baseline has been rebuilt.

Associated US: US-015

Direct dependencies: FR-063, FR-087

### FR-095 {#fr-095 .unlisted .unnumbered}

WHEN the system restarts, the Statistical Anomaly Detector SHALL load each camera's saved detector config file.

Associated US: US-015

Direct dependencies: None

### FR-096 {#fr-096 .unlisted .unnumbered}

The configuration API SHALL store each camera's statistical settings in its own file in that camera's configuration folder, next to and separate from the camera's rule configuration files (ADR 0014 and ADR 0016, as updated in sprint 3).

Associated US: US-015

Direct dependencies: None

### FR-097 {#fr-097 .unlisted .unnumbered}

WHEN the system operator opens a statistical detector's settings for a camera, the UI SHALL display that detector's saved sensitivity level and the parameter values from GET /cameras/{camera_id}/statistics that apply to it.

Associated US: US-015, US-013

Direct dependencies: FR-086

### FR-098 {#fr-098 .unlisted .unnumbered}

WHILE editing statistical settings, the UI SHALL offer separate sensitivity levels for statistical direction and statistical Long dwell, each with the choices Extremely rare, Very rare and Rare and their approximate rate (for example “about 1 in 50 tracks”), and fill only that detector’s advanced field (alpha or dwell_percentile) with the selected level’s value from the level table.

Associated US: US-015

Direct dependencies: FR-099

### FR-099 {#fr-099 .unlisted .unnumbered}

WHILE editing statistical settings, the UI SHALL provide an Advanced settings view with a separate numeric field, allowed range and recommended range for each editable parameter, allowing alpha from 0.001 up to but not including 1 (recommended up to 0.20) and dwell_percentile above 0 up to 0.999 (recommended from 0.80), and show a detector's level as "Custom" with the value when its threshold no longer matches a level, without changing the other detector's level.

Associated US: US-015

Direct dependencies: None

### FR-100 {#fr-100 .unlisted .unnumbered}

WHEN the operator saves statistical settings, the UI SHALL send the complete statistical settings and the file version they were loaded with to PUT /cameras/{camera_id}/statistics, separately from the grid and Long dwell configurations.

Associated US: US-015

Direct dependencies: FR-086, FR-087, FR-097

### FR-101 {#fr-101 .unlisted .unnumbered}

WHEN the configuration API answers a statistics save, the UI SHALL show the saved versions and any warning on success, each validation message next to its field with the operator's input kept on HTTP 422, and an offer to reload the saved settings on HTTP 409.

Associated US: US-015

Direct dependencies: FR-089, FR-090, FR-091, FR-092, FR-100

### FR-102 {#fr-102 .unlisted .unnumbered}

WHILE direction_enabled or dwell_enabled is false in a camera's detector config file, the Statistical Anomaly Detector SHALL NOT identify events of that detector for the camera, and SHALL keep scoring the other detector.

Associated US: US-015

Direct dependencies: FR-056

### FR-103 {#fr-103 .unlisted .unnumbered}

WHILE configuring rules for a camera, the system SHALL provide separate editors for Wrong way, Forbidden zone, and Long dwell. The grid editors SHALL display a camera still image, allow independent grid resolutions, and allow selection and deselection of non-adjacent source/destination cells or Forbidden Cells respectively. Each editor SHALL display its saved settings when reopened and visually distinguish its cell selections. The Long dwell editor SHALL allow entry of whole minutes and seconds for the entire camera view.

Associated US: US-005, US-009, US-011, US-013

Direct dependencies: FR-105

### FR-104 {#fr-104 .unlisted .unnumbered}

WHILE cells are selected in the grid configuration being edited, WHEN the user requests a different grid resolution, the system SHALL request confirmation before clearing that configuration’s editable cell selections. Confirmation SHALL apply the new resolution and clear those selections; cancellation SHALL retain the previous resolution and selections. Other configurations SHALL remain unchanged.

Associated US: US-005, US-009

Direct dependencies: FR-103

### FR-105 {#fr-105 .unlisted .unnumbered}

WHEN the user saves a valid rule configuration for a camera, the system SHALL store it independently, replacing only the previous configuration of that type for that camera: grid resolution and source/destination cells for Wrong way; grid resolution and Forbidden Cells for Forbidden zone; or maximum permitted time as 60 × minutes + seconds for Long dwell. Overlapping image areas across the two grids SHALL be permitted. Saving empty cell selections SHALL disable the corresponding grid rule.

Associated US: US-005, US-009, US-011

Direct dependencies: None

### FR-106 {#fr-106 .unlisted .unnumbered}

IF a submitted Wrong way configuration has exactly one of its source/destination selections empty, or a submitted Long dwell configuration has missing or non-integer values, minutes below zero, seconds outside 0–59, or a total time of zero or greater than 600 seconds, the system SHALL reject the save, retain the previously saved configuration, and display a message explaining the invalid input. Both Wrong way selections may be empty, and a Forbidden zone selection may be empty.

Associated US: US-005, US-009, US-011

Direct dependencies: FR-103, FR-105

### FR-107 {#fr-107 .unlisted .unnumbered}

WHEN the system restarts, the system SHALL restore all saved Wrong way, Forbidden zone, and Long dwell configurations, including their camera associations, independent grid resolutions and cell selections, or maximum permitted times.

Associated US: US-005, US-009, US-011

Direct dependencies: FR-105

### FR-108 {#fr-108 .unlisted .unnumbered}

WHEN the user selects deletion of a saved rule configuration in the configuration editor, the system SHALL remove the selected configuration and disable its rule for that camera without changing any other rule configuration.

Associated US: US-005, US-009, US-011

Direct dependencies: FR-103, FR-105

### FR-109 {#fr-109 .unlisted .unnumbered}

WHEN a frame is received for a camera, the system SHALL evaluate its person detections against the enabled Forbidden zone and manual Long dwell rules, without waiting for the track to be completed. WHEN a completed person track is received for a camera, the system SHALL evaluate it against the enabled Wrong way rule. Each rule SHALL select the configuration saved for that camera at the start of that input's rule evaluation and use that version throughout the evaluation; completed-track selection SHALL follow FR-001. A newly saved configuration SHALL apply to the next frame or completed-track evaluation that starts after the save, including inputs already waiting for evaluation. Unsaved configuration edits SHALL NOT affect evaluation. A detection counts as a person from the first observation of its frame track classified as Human, for the rest of that track.

Associated US: US-001, US-005, US-009, US-011

Direct dependencies: FR-105, FR-139

### FR-110 {#fr-110 .unlisted .unnumbered}

WHEN a completed person track is evaluated against the Wrong way rule, the system SHALL identify a Wrong way violation if and only if the rule is enabled and the track contains a recorded bounding-box centre in a configured source cell at time t₁ followed by one in a configured destination cell at time t₂, WHERE t₂ > t₁, regardless of where the track starts or ends.

Associated US: US-001, US-005

Direct dependencies: FR-105, FR-109

### FR-111 {#fr-111 .unlisted .unnumbered}

WHEN a person detection in a frame is evaluated against the Forbidden zone rule, the system SHALL identify a Forbidden zone violation at the first observation of that frame track whose bounding-box centre lies inside a Forbidden Cell of that camera's saved Forbidden zone grid, including when the track is first seen inside a Forbidden Cell. The violation SHALL use that observation's time and bounding box. The system SHALL identify at most one Forbidden zone violation per camera and frame track.

Associated US: US-009

Direct dependencies: FR-105, FR-109

### FR-112 {#fr-112 .unlisted .unnumbered}

WHEN a person detection in a frame is evaluated against the manual Long dwell rule, the system SHALL measure the time elapsed since the first person observation of that frame track, and SHALL identify a manual Long dwell violation at the first observation where the elapsed time strictly exceeds that camera's saved maximum permitted time, regardless of whether the person is moving or stationary. The violation SHALL use that observation's time and bounding box. The system SHALL identify at most one manual Long dwell violation per camera and frame track. The elapsed time SHALL restart when the gap between two observations of the track exceeds the gap tolerance in the rule defaults file (FR-118), WHEN the camera's frame time steps back, WHEN frames are missing from the buffer, or when a new configuration is saved for the rule.

Associated US: US-011

Direct dependencies: FR-105, FR-109, FR-118

### FR-113 {#fr-113 .unlisted .unnumbered}

WHEN a configured rule identifies a violation, the system SHALL make its violation type, camera identifier, track identifier, event time, bounding box and applied configuration version available to the event pipeline, including, for manual Long dwell, the elapsed time at detection and the applied limit in seconds. For Forbidden zone and manual Long dwell, the track identifier is the camera's frame track identifier (object_track_id). Violations SHALL not be suppressed because another rule has flagged the same track.

Associated US: US-001, US-009, US-011

Direct dependencies: FR-110, FR-111, FR-112

### FR-114 {#fr-114 .unlisted .unnumbered}

WHEN a Wrong way, Forbidden zone, or manual Long dwell event is first made available to the operator UI, the system SHALL display a notification containing its camera identifier, track identifier, event time, and event type, even if another event from the same track has already produced a notification.

Associated US: US-001, US-009, US-011

Direct dependencies: FR-113

### FR-115 {#fr-115 .unlisted .unnumbered}

WHEN an operator opens the camera configuration page, the UI SHALL allow the operator to select which available camera to configure and display the configuration settings associated with the selected camera.

Associated US: US-015, US-013

Direct dependencies: None

### FR-116 {#fr-116 .unlisted .unnumbered}

IF a configured camera has no detector config file, the Statistical Anomaly Detector and the configuration API SHALL use the default statistical settings for that camera until a configuration is saved, and GET /cameras/{camera_id}/statistics SHALL return those defaults with saved set to false and no file version.

Associated US: US-004, US-015

Direct dependencies: FR-063, FR-086

### FR-117 {#fr-117 .unlisted .unnumbered}

IF a rule configuration is saved with a version other than the one currently saved for that camera and type, the configuration API SHALL reject the save with HTTP 409, return the currently saved version and leave the saved configuration unchanged.

Associated US: US-005, US-009, US-011

Direct dependencies: FR-105

### FR-118 {#fr-118 .unlisted .unnumbered}

The configuration API SHALL read the defaults and allowed ranges of rule configurations, including the manual Long dwell limit of 1 to 600 seconds, from a defaults file, with no limits hard-coded in source.

Associated US: US-005, US-009, US-011

Direct dependencies: FR-106

### FR-119 {#fr-119 .unlisted .unnumbered}

WHEN GET /cameras/{camera_id}/statistics is requested, the configuration API SHALL return a display label and a short help text for each statistical setting, read from the defaults file.

Associated US: US-015

Direct dependencies: FR-086

### FR-120 {#fr-120 .unlisted .unnumbered}

WHILE displaying a camera's advanced statistical settings, the UI SHALL show each setting with the label and help text returned by the configuration API instead of its key.

Associated US: US-015

Direct dependencies: FR-119

### FR-122 {#fr-122 .unlisted .unnumbered}

WHEN a valid Tailgating configuration is submitted for a camera, The system SHALL store the grid resolution, source cells (A), destination cells (B), minimum passage interval (min_delta) in seconds, maximum passage interval (max_delta) in seconds and enabled status for that camera.

Associated US: US-019

Direct dependencies: None

### FR-123 {#fr-123 .unlisted .unnumbered}

WHEN the system restarts, the system SHALL restore the previously saved tailgating configuration for each camera.

Associated US: US-019

Direct dependencies: FR-122

### FR-124 {#fr-124 .unlisted .unnumbered}

WHILE Tailgating is enabled for the camera, WHEN a person track contains a bounding-box centre in a configured source cell (A) followed at a strictly later timestamp by a bounding-box centre in a configured destination cell (B), The system SHALL assign the earliest B timestamp satisfying this condition as the track’s single passage time.

Associated US: US-020

Direct dependencies: FR-122

### FR-125 {#fr-125 .unlisted .unnumbered}

IF a different person track passed through the same configured A-to-B passage on the same camera earlier by a positive time difference within the inclusive range from min_delta to max_delta, The system SHALL identify exactly one potential Tailgating event per follower passage, including when multiple earlier passages qualify or the tracks do not overlap.

Associated US: US-020

Direct dependencies: FR-122, FR-124

### FR-126 {#fr-126 .unlisted .unnumbered}

WHEN a potential Tailgating event is identified, The system SHALL output the event type and camera ID, with the follower as object_track_id, related_track_id set to null, the qualifying leader in attributes.leader_track_id, the positive passage interval in attributes.time_difference_s, and the follower’s passage time and bounding box as event_time and bounding_box. The follower ID and passage time identify the event independently of the leader.

Associated US: US-020

Direct dependencies: FR-125

### FR-132 {#fr-132 .unlisted .unnumbered}

WHEN an operator opens the Tailgating configuration for a camera, The Configuration UI SHALL allow the operator to select and deselect source cells (A) and destination cells (B) separately.

Associated US: US-019

Direct dependencies: FR-122

### FR-133 {#fr-133 .unlisted .unnumbered}

WHEN an operator configures Tailgating for a camera, The Configuration UI SHALL allow the operator to set the minimum and maximum permitted passage intervals in seconds.

Associated US: US-019

Direct dependencies: FR-122

### FR-134 {#fr-134 .unlisted .unnumbered}

WHEN a system operator configures a tailgating rule, the Configuration UI SHALL allow the operator to enable or disable tailgating detection for the selected camera.

Associated US: US-019

Direct dependencies: None

### FR-136 {#fr-136 .unlisted .unnumbered}

WHEN a potential Tailgating event is available for display, The Operator UI SHALL display a potential Tailgating notification showing the camera ID, follower passage time and passage interval in seconds from attributes.time_difference_s.

Associated US: US-020

Direct dependencies: FR-126, FR-143

### FR-138 {#fr-138 .unlisted .unnumbered}

The system SHALL receive the frame-by-frame metadata stream from every configured camera that advertises `com.axis.scene.frame.v1`, in addition to the completed person tracks.

Associated US: US-018

Direct dependencies: None

### FR-139 {#fr-139 .unlisted .unnumbered}

WHEN a frame is received from a camera, the system SHALL make each detection in it available to the event detectors within 1 second, with its camera identifier, track identifier, object class, bounding box and frame timestamp, in the order the frames were received for that camera.

Associated US: US-018

Direct dependencies: FR-138

### FR-140 {#fr-140 .unlisted .unnumbered}

The system SHALL NOT permanently store the complete frame-by-frame metadata stream, and SHALL keep each frame for at most 600 seconds after receiving it.

Associated US: US-018

Direct dependencies: FR-138

### FR-141 {#fr-141 .unlisted .unnumbered}

IF a camera's frame-by-frame stream stops, the system SHALL show in the operator UI that this camera is not delivering data.

Associated US: US-017

Direct dependencies: FR-049, FR-138

### FR-142 {#fr-142 .unlisted .unnumbered}

The system SHALL accept recorded or synthetic frame-by-frame metadata in the camera's format, so that frame-based detectors can be developed and tested without a camera.

Associated US: US-018, US-023

Direct dependencies: FR-138

### FR-143 {#fr-143 .unlisted .unnumbered}

WHEN an event detector publishes an event of any type, including Man down and tailgating, the system SHALL store it with all information the detector provides, including a second track identifier when the event involves two tracks, and make it available through the existing event retrieval and notification interfaces.

Associated US: US-018, US-020, US-024

Direct dependencies: None

### FR-144 {#fr-144 .unlisted .unnumbered}

WHILE configuring events for a selected camera, the UI SHALL include Man down among the selectable event configurations.

Associated US: US-023

Direct dependencies: FR-103

### FR-145 {#fr-145 .unlisted .unnumbered}

WHEN the operator opens Man down configuration for a camera, the UI SHALL display that camera's current settings returned by the configuration service.

Associated US: US-023

Direct dependencies: FR-144, FR-181

### FR-146 {#fr-146 .unlisted .unnumbered}

WHILE displaying Man down configuration, the UI SHALL provide an enable/disable control and a numeric lying confirmation duration field labelled in seconds.

Associated US: US-023

Direct dependencies: FR-145

### FR-147 {#fr-147 .unlisted .unnumbered}

WHILE displaying Man down configuration, the UI SHALL provide an expandable Advanced settings section containing numeric fields for the upright ratio threshold, lying ratio threshold and upright confirmation duration in seconds.

Associated US: US-023

Direct dependencies: FR-145

### FR-148 {#fr-148 .unlisted .unnumbered}

WHILE displaying Man down configuration, the UI SHALL identify its detection method as Rule-based.

Associated US: US-023

Direct dependencies: FR-145

### FR-149 {#fr-149 .unlisted .unnumbered}

WHEN the operator selects Save in Man down configuration, the UI SHALL submit the edited Man down settings for the selected camera to the configuration service.

Associated US: US-023

Direct dependencies: FR-146, FR-147, FR-178

### FR-150 {#fr-150 .unlisted .unnumbered}

WHEN the configuration service confirms a successful save, the UI SHALL display confirmation that the Man down settings have been saved.

Associated US: US-023

Direct dependencies: FR-178

### FR-151 {#fr-151 .unlisted .unnumbered}

WHEN the configuration service returns validation errors, the UI SHALL display each error next to its associated field while preserving the operator's entered values.

Associated US: US-023

Direct dependencies: FR-179

### FR-152 {#fr-152 .unlisted .unnumbered}

WHEN the configuration service reports that a save has failed, the UI SHALL display that the changes were not saved and preserve the operator's entered values for retry.

Associated US: US-023

Direct dependencies: FR-178

### FR-153 {#fr-153 .unlisted .unnumbered}

WHEN the operator activates an information icon for a Man down setting, the UI SHALL display the setting's agreed glossary explanation, including its unit and how changing the value affects detection.

Associated US: US-023

Direct dependencies: FR-146, FR-147

### FR-154 {#fr-154 .unlisted .unnumbered}

WHEN a new Man down event becomes available to the UI, the UI SHALL display a notification containing the event type, camera identifier, track identifier and event time, even if another event type has already been reported for the same track.

Associated US: US-024

Direct dependencies: FR-175

### FR-155 {#fr-155 .unlisted .unnumbered}

WHEN the operator opens a Man down event, the UI SHALL display its event type, camera identifier, track identifier and event time.

Associated US: US-024

Direct dependencies: FR-175

### FR-156 {#fr-156 .unlisted .unnumbered}

WHILE a snapshot is available for a Man down event, WHEN the operator opens the event, the UI SHALL display the snapshot associated with that event.

Associated US: US-024

Direct dependencies: FR-052, FR-175

### FR-157 {#fr-157 .unlisted .unnumbered}

WHILE a video clip is available for a Man down event, the UI SHALL allow the operator to play the clip associated with that event.

Associated US: US-024

Direct dependencies: FR-008, FR-175

### FR-158 {#fr-158 .unlisted .unnumbered}

WHILE the video clip for a Man down event is being prepared, the UI SHALL display Video pending for that event.

Associated US: US-024

Direct dependencies: FR-008, FR-175

### FR-159 {#fr-159 .unlisted .unnumbered}

WHILE displaying the event-type filter, the UI SHALL include Man down as a selectable event type.

Associated US: US-024, US-002

Direct dependencies: FR-037

### FR-160 {#fr-160 .unlisted .unnumbered}

WHEN the operator applies the Man down event-type filter, the UI SHALL display only Man down events that also match all other active filters.

Associated US: US-024, US-002

Direct dependencies: FR-039, FR-159, FR-175

### FR-161 {#fr-161 .unlisted .unnumbered}

WHILE viewing a Man down event, the UI SHALL allow the operator to mark the event as reviewed.

Associated US: US-024, US-008

Direct dependencies: FR-155

### FR-162 {#fr-162 .unlisted .unnumbered}

WHILE Man down detection is enabled for a camera, WHEN a frame contains a valid bounding box for an object classified as a person, the Man down detector SHALL calculate its height-to-width ratio using height and width expressed in the same coordinate unit. For normalised bounding-box coordinates, the ratio SHALL be (bottom - top) / (right - left) multiplied by image_height / image_width, using the configured camera image dimensions.

Associated US: US-018

Direct dependencies: FR-139, FR-181

### FR-163 {#fr-163 .unlisted .unnumbered}

The Man down detector SHALL maintain detection state separately for each combination of camera identifier and track identifier.

Associated US: US-018

Direct dependencies: FR-139

### FR-164 {#fr-164 .unlisted .unnumbered}

WHEN a person track's valid height-to-width ratio is greater than or equal to R_upright continuously for at least T_upright seconds, the Man down detector SHALL record a confirmed upright state for that person track. Equality at R_upright SHALL satisfy the upright condition, and equality at T_upright SHALL complete upright confirmation.

Associated US: US-018

Direct dependencies: FR-162

### FR-165 {#fr-165 .unlisted .unnumbered}

WHILE a person track has a confirmed upright state and detection continuity has not been broken, WHEN the same track's valid height-to-width ratio is less than or equal to R_lying continuously for at least T_lying seconds, the Man down detector SHALL generate a Man down event without waiting for the track to end. Equality at R_lying SHALL satisfy the lying condition, and equality at T_lying SHALL complete lying confirmation. A ratio strictly between R_lying and R_upright SHALL satisfy neither confirmation condition; pending confirmation intervals SHALL be discarded under FR-167. The intermediate ratio SHALL NOT by itself clear an already confirmed upright state.

Associated US: US-018

Direct dependencies: FR-164

### FR-166 {#fr-166 .unlisted .unnumbered}

IF a person track has no confirmed upright state since the start of the track or the latest continuity reset, the Man down detector SHALL NOT generate a Man down event for that track.

Associated US: US-018

Direct dependencies: FR-165

### FR-167 {#fr-167 .unlisted .unnumbered}

WHEN a valid observation fails the condition currently being confirmed, the Man down detector SHALL discard the pending confirmation interval for that condition.

Associated US: US-018

Direct dependencies: FR-165

### FR-168 {#fr-168 .unlisted .unnumbered}

IF a bounding box has missing coordinates, non-finite coordinates, non-positive width or non-positive height, the Man down detector SHALL exclude that bounding box from state confirmation.

Associated US: US-018

Direct dependencies: FR-165

### FR-169 {#fr-169 .unlisted .unnumbered}

WHEN the time since the latest valid observation of a person track exceeds G_max, the Man down detector SHALL clear that track's confirmed upright state and pending confirmation intervals.

Associated US: US-018

Direct dependencies: FR-165

### FR-170 {#fr-170 .unlisted .unnumbered}

The Man down detector SHALL measure confirmation durations using frame timestamps rather than frame counts or processing time.

Associated US: US-018

Direct dependencies: FR-165

### FR-171 {#fr-171 .unlisted .unnumbered}

WHEN a Man down event is generated, the Man down detector SHALL use the timestamp of the first observation in the qualifying lying interval as the event time.

Associated US: US-018

Direct dependencies: FR-165

### FR-172 {#fr-172 .unlisted .unnumbered}

WHILE a track has generated a Man down event and has not subsequently reached a confirmed upright state, the Man down detector SHALL suppress further Man down events for that track.

Associated US: US-018

Direct dependencies: FR-165

### FR-173 {#fr-173 .unlisted .unnumbered}

WHEN a track reaches a confirmed upright state after a Man down event, the Man down detector SHALL allow a subsequent confirmed upright-to-lying transition to generate a new Man down event.

Associated US: US-018

Direct dependencies: FR-172

### FR-174 {#fr-174 .unlisted .unnumbered}

WHEN a Man down event is generated, the system SHALL store an event record containing a unique event identifier, event type Man down, camera identifier, track identifier, event time, detector method Rule-based and the configuration version used for detection.

Associated US: US-018, US-024

Direct dependencies: FR-143, FR-165

### FR-175 {#fr-175 .unlisted .unnumbered}

WHEN a Man down event has been stored, the system SHALL make the event available through the existing event retrieval and notification interfaces.

Associated US: US-024

Direct dependencies: FR-174

### FR-176 {#fr-176 .unlisted .unnumbered}

WHILE Man down detection is disabled for a camera, the Man down detector SHALL NOT generate new Man down events for that camera.

Associated US: US-023

Direct dependencies: FR-165

### FR-177 {#fr-177 .unlisted .unnumbered}

WHEN a camera's Man down configuration is submitted for saving, the configuration service SHALL validate that R_lying and R_upright are finite positive numbers with R_lying less than R_upright, and that T_upright and T_lying are finite positive durations.

Associated US: US-023

Direct dependencies: None

### FR-178 {#fr-178 .unlisted .unnumbered}

WHEN a valid Man down configuration is saved, the configuration service SHALL persist the enabled state, R_upright, R_lying, T_upright and T_lying as a new configuration version for the selected camera without modifying other cameras or event configurations.

Associated US: US-023

Direct dependencies: None

### FR-179 {#fr-179 .unlisted .unnumbered}

IF a Man down configuration fails validation, the configuration service SHALL reject the save with field-specific validation messages and retain the previously saved configuration.

Associated US: US-023

Direct dependencies: FR-177, FR-178

### FR-180 {#fr-180 .unlisted .unnumbered}

WHEN a new Man down configuration version is activated for a camera, the Man down detector SHALL clear that camera's detection state before evaluating subsequent frames with the new configuration.

Associated US: US-023

Direct dependencies: FR-163, FR-178

### FR-181 {#fr-181 .unlisted .unnumbered}

WHEN a camera's Man down configuration is requested, the configuration service SHALL return its saved settings and configuration version, or the agreed default settings if no configuration has been saved.

Associated US: US-023

Direct dependencies: FR-178

### FR-183 {#fr-183 .unlisted .unnumbered}

WHILE the connection between the lab computer and the deployed system works, the system SHALL deliver the lab cameras' metadata and frames to the deployed system within 1 second, and their video within 3 seconds, of the lab computer receiving them, and the deployed system SHALL identify, store and show events from them in its operator UI. After a lost connection, the lab computer SHALL send all missed metadata in order, and the frames and video of the last 600 seconds.

Associated US: US-001

Direct dependencies: FR-002, FR-138

### FR-184 {#fr-184 .unlisted .unnumbered}

WHEN the system operator views a statistical detector's baseline for a camera, the system SHALL show the distribution of that detector's baseline and which values the detector flags at the selected sensitivity level.

Associated US: US-015

Direct dependencies: FR-084, FR-097

### FR-185 {#fr-185 .unlisted .unnumbered}

IF a High speed input contains missing or non-finite values, negative calculated speed, non-increasing timestamps or a gap greater than G_max = 5 seconds, the High speed detector SHALL exclude the invalid input and prevent speed confirmation across that gap; the frame rule SHALL interrupt its pending confirmation, and completed-track speed calculation SHALL use only contiguous valid portions.

Associated US: US-025, US-026

Direct dependencies: FR-250, FR-251

### FR-186 {#fr-186 .unlisted .unnumbered}

WHILE rule-based High speed detection is enabled for the camera and object class, WHEN valid observations remain strictly above the saved speed limit for at least T_speed seconds, the High speed detector SHALL generate a rule-based high_speed event in the frame rules runtime without waiting for track completion, using the shared speed function and observation timestamps to measure T_speed.

Associated US: US-025

Direct dependencies: FR-250, FR-251, FR-185, FR-138

### FR-187 {#fr-187 .unlisted .unnumbered}

WHEN completed-track records are used to build or rebuild a statistical High speed baseline, the Statistical Baseline Builder SHALL calculate a nearest-rank percentile threshold per camera, retained object class and applicable local hour from one sample per valid completed track: the highest speed held for T_speed, computed by the same function as the frame rule; it SHALL store sample count, data period, speed unit, metric version, T_speed, percentile, timezone and baseline identifier. A rebuild SHALL recompute the samples from retained completed-track records using the current speed metric version and current applicable settings, including T_speed and timezone, without reusing incompatible stored speed samples or thresholds. Records captured before a metric or settings change SHALL remain eligible for this recomputation; a rebuild SHALL NOT require that all source tracks were captured after the change.

Associated US: US-026

Direct dependencies: FR-250, FR-251, FR-185

### FR-188 {#fr-188 .unlisted .unnumbered}

WHILE statistical High speed is enabled and a sufficient compatible baseline exists for the completed track, WHEN a completed track is evaluated by the statistical run, the Statistical Anomaly Detector SHALL generate a statistical high_speed event linked to that completed track if its highest speed held for T_speed strictly exceeds the applicable percentile threshold, using the same speed function as frame-based rule detection.

Associated US: US-026

Direct dependencies: FR-185, FR-187, FR-250

### FR-189 {#fr-189 .unlisted .unnumbered}

IF no sufficient compatible baseline exists for the completed track's camera, retained class and applicable local hour, the Statistical Anomaly Detector SHALL suppress statistical High speed events for that group and the Admin High speed baseline view SHALL show that class and hour as Not active because the baseline is insufficient or incompatible, without disabling independently enabled frame-based rule detection.

Associated US: US-026

Direct dependencies: FR-187

### FR-190 {#fr-190 .unlisted .unnumbered}

WHILE the live High speed rule is enabled and the track has not yet produced a live High speed rule event, WHEN a valid frame speed is at or below the applicable rule threshold, the High speed detector SHALL reset the pending confirmation timer. The track SHALL remain eligible for its first live rule event once its speed again stays strictly above the threshold for at least `T_speed`.

Associated US: US-025

Direct dependencies: FR-186

### FR-191 {#fr-191 .unlisted .unnumbered}

The High speed detector SHALL publish at most one live High speed rule event per `(camera_id, object_track_id)`. After publication, the detector SHALL suppress further live rule events for that pair, including after renewed speeding, detector restart or reset, observation replay, and rule configuration version changes. A new track ID on the same camera or the same track ID on a different camera SHALL be independently eligible.

Completed-track statistical High speed events SHALL remain independently eligible. The detector SHALL suppress duplicate statistical events for the same completed track and detector configuration version. The detector SHALL use deterministic event identifiers and persist published-event state across restart or reset.

Associated US: US-025, US-026

Direct dependencies: FR-186, FR-188, FR-190

### FR-192 {#fr-192 .unlisted .unnumbered}

WHEN a High speed event is generated, the system SHALL store event_type high_speed, a deterministic event identifier, camera identifier, retained class, detector method, event time, track identifier and configuration version, with confirmation_time, qualifying speed, speed unit and threshold in attributes, plus baseline identifier and percentile for statistical events; rule events SHALL carry the frame track reference and statistical events the completed track reference. Event files SHALL be high_speed.rule.jsonl and high_speed.statistical.jsonl.

Associated US: US-025, US-026

Direct dependencies: FR-186, FR-188

### FR-193 {#fr-193 .unlisted .unnumbered}

WHEN the operator opens High speed configuration for a camera and object class, the UI SHALL display saved settings for that camera and class, including separate rule and statistical enable states, the rule limit in box heights per second, T_speed in seconds and statistical percentile, and identify rule detection as live and statistical detection as completed-track processing. IF a saved limit in the previous image-units-per-second unit has been cleared under FR-250, the UI SHALL indicate that a new limit must be saved before rule detection can be enabled.

Associated US: US-027

Direct dependencies: FR-250, FR-209

### FR-194 {#fr-194 .unlisted .unnumbered}

WHILE High speed configuration is open, the UI SHALL allow independent enablement of rule-based and statistical High speed and editing of the per-class rule speed limit, T_speed and statistical percentile within the allowed ranges returned by the configuration service; selecting a method editor SHALL NOT disable the other method.

Associated US: US-027

Direct dependencies: FR-193

### FR-195 {#fr-195 .unlisted .unnumbered}

WHEN the operator activates an information icon for a High speed setting, the UI SHALL explain box heights per second as aspect-ratio-corrected box-centre displacement per second divided by the mean height of the two boxes, the per-camera/class rule limit, T_speed and percentiles, and state that P95 is neither detection accuracy nor a guaranteed future alert rate and that statistical detection waits for track completion.

Associated US: US-027, US-022

Direct dependencies: FR-193

### FR-196 {#fr-196 .unlisted .unnumbered}

The Camera Obstruction Detector SHALL learn and detect from camera-level frame observation windows independently of completed tracks, using frame_time rather than wall-clock time; records missed while the detector is stopped SHALL NOT be retrospectively detected.

Associated US: US-028

Direct dependencies: None

### FR-197 {#fr-197 .unlisted .unnumbered}

WHEN the first frame at or after the end boundary of an observation window arrives, the Camera Obstruction Detector SHALL close the frame_time-anchored, non-overlapping window and count distinct track identifiers observed during it only if delivery was healthy throughout: no gap between consecutive covering frames exceeds 5 seconds and the frame reader reports no gap. Empty frame messages SHALL be valid zero-activity observations.

Associated US: US-028

Direct dependencies: FR-196, FR-138, FR-049

### FR-198 {#fr-198 .unlisted .unnumbered}

WHEN a complete healthy frame observation window becomes available for learning, the Camera Obstruction Detector SHALL incrementally add its distinct-track count, including genuine zero counts, to the activity baseline for that camera and local window-start hour and calculate its nearest-rank lower percentile, recording sample count, window duration, timezone and baseline identifier; it SHALL NOT depend on rebuilding from historical frames.

Associated US: US-028

Direct dependencies: FR-197

### FR-199 {#fr-199 .unlisted .unnumbered}

WHILE obstruction monitoring is enabled, metadata delivery is healthy and the matching baseline has at least N_activity windows with a lower-percentile count of at least A_min throughout the confirmation sequence, WHEN the observed count is zero for K consecutive complete observation windows, the Camera Obstruction Detector SHALL generate one camera_obstruction event for the camera, labelled Suspected camera obstruction in the UI, and retain its pending and active episode state persistently.

Associated US: US-028

Direct dependencies: FR-197, FR-198

### FR-200 {#fr-200 .unlisted .unnumbered}

IF any covering frame gap exceeds 5 seconds, the frame reader reports a gap, or a frame observation window is incomplete, the Camera Obstruction Detector SHALL exclude that window from scoring and learning, reset pending confirmation and expose Data unavailable rather than interpret absent input as zero activity; it SHALL process delivered frames by frame_time and SHALL NOT detect records missed while the detector was stopped.

Associated US: US-028

Direct dependencies: FR-196

### FR-201 {#fr-201 .unlisted .unnumbered}

IF the matching baseline is insufficient or its lower-percentile count is below A_min, the Camera Obstruction Detector SHALL suppress camera_obstruction event generation and expose Insufficient baseline or Low expected activity respectively, without presenting either state as proof of physical obstruction.

Associated US: US-028

Direct dependencies: FR-198

### FR-202 {#fr-202 .unlisted .unnumbered}

WHILE a reported zero-activity episode has not been followed by a complete healthy observation window containing at least one track, the Camera Obstruction Detector SHALL suppress further camera_obstruction events for that episode, preserving active episode and published-event state across restart or reset through the detector state file and deterministic event identifiers.

Associated US: US-028

Direct dependencies: FR-199

### FR-203 {#fr-203 .unlisted .unnumbered}

WHEN a complete healthy observation window contains at least one track after an obstruction event, the Camera Obstruction Detector SHALL end the active episode and re-arm monitoring while retaining its stored event and published-event identity; resumed activity SHALL NOT be described as proof that the lens is unobstructed.

Associated US: US-028

Direct dependencies: FR-202

### FR-204 {#fr-204 .unlisted .unnumbered}

WHEN a Suspected camera obstruction event is generated, the system SHALL store event_type camera_obstruction, a deterministic event identifier supporting a missing track, camera identifier, object_track_id = null, a whole-image bounding_box spanning 0 to 1 and the first qualifying window start as event_time; confirmation_time, observed counts, expected lower-percentile count, W, K and baseline evidence SHALL be stored in attributes, with configuration version recorded using the existing event contract. The event file SHALL be camera_obstruction.statistical.jsonl.

Associated US: US-028

Direct dependencies: FR-199

### FR-205 {#fr-205 .unlisted .unnumbered}

WHEN the operator opens Camera obstruction configuration for a camera, the UI SHALL display saved enabled state, observation-window duration, consecutive-window count, minimum expected activity and baseline/input readiness for that camera, using GET /cameras/{camera_id}/rules/camera_obstruction; the method SHALL be identified as Statistical.

Associated US: US-029

Direct dependencies: FR-201, FR-209

### FR-206 {#fr-206 .unlisted .unnumbered}

WHILE Camera obstruction configuration is open, the UI SHALL allow editing the enabled state and confirmation-window count, with W, minimum expected activity, lower activity percentile and minimum baseline count in Advanced settings, and explain that changing W starts a new baseline while changing percentile or minimum count reuses existing samples.

Associated US: US-029

Direct dependencies: FR-205

### FR-207 {#fr-207 .unlisted .unnumbered}

WHEN the operator activates an information icon for Camera obstruction, the UI SHALL explain that camera_obstruction indicates suspected obstruction through unexpected activity loss, that healthy empty frames differ from missing delivery, and that W and K determine the confirmation period rather than a guaranteed delay from physical blockage.

Associated US: US-029, US-022

Direct dependencies: FR-205

### FR-208 {#fr-208 .unlisted .unnumbered}

WHEN High speed or Camera obstruction settings are submitted for saving, the Configuration Service SHALL validate the full submitted configuration and its version through /cameras/{camera_id}/rules/{type}, reject invalid values with field-specific errors, reject a stale version with HTTP 409 and preserve saved settings whenever the request is rejected.

Associated US: US-027, US-029

Direct dependencies: None

### FR-209 {#fr-209 .unlisted .unnumbered}

WHEN valid High speed or Camera obstruction settings are saved, the Configuration Service SHALL persist settings atomically as one versioned file per event type and camera, high_speed.json or camera_obstruction.json, restore them after restart and expose them through /cameras/{camera_id}/rules/{type}; the High speed file SHALL contain both detector methods and per-class settings, with defaults, labels and help text sourced from `config/defaults/<type>.json`.

Associated US: US-027, US-029

Direct dependencies: FR-208

### FR-210 {#fr-210 .unlisted .unnumbered}

WHEN a new High speed or Camera obstruction configuration version takes effect, the detector SHALL apply the saved version on the next detector pass, clear affected pending state and preserve published-event history and persistent active-episode state; a change to the meaning of samples, including speed definition, T_speed or W, SHALL invalidate the affected baseline version. Statistical High speed SHALL support rebuilding a compatible baseline by recomputing samples from retained completed-track records using the current speed metric and applicable settings under FR-187, including records captured before the change. It SHALL NOT score against incompatible samples or thresholds and SHALL suppress statistical events for each affected group until a sufficient compatible baseline is available under FR-189; the replacement baseline need not wait for newly captured tracks when the retained records already provide enough valid samples. Camera obstruction SHALL start a new baseline without historical frame rebuild. Percentile or minimum-count changes SHALL reuse compatible stored samples.

Associated US: US-027, US-029

Direct dependencies: FR-209, FR-187, FR-198

### FR-211 {#fr-211 .unlisted .unnumbered}

WHEN a High speed or Camera obstruction configuration save completes, the UI SHALL show success only after persistence is confirmed, preserve entered values on validation or save failure, and on HTTP 409 explain the version conflict and offer to reload saved settings without silently overwriting them.

Associated US: US-027, US-029

Direct dependencies: FR-208, FR-209

### FR-212 {#fr-212 .unlisted .unnumbered}

WHEN a High speed or Suspected camera obstruction event is stored, the Event Service SHALL load high_speed.rule.jsonl, high_speed.statistical.jsonl and camera_obstruction.statistical.jsonl into the existing event retrieval and notification interfaces, preserving their evidence and detector method; object_track_id SHALL be optional in the API, and accepting missing track identifiers in event_id SHALL leave existing event identifiers unchanged.

Associated US: US-003

Direct dependencies: FR-192, FR-204

### FR-213 {#fr-213 .unlisted .unnumbered}

WHEN a new High speed or Suspected camera obstruction event becomes available to the UI, the UI SHALL retain every unique event and make its type, camera identifier and event time available for notification, with track identifier when present; camera_obstruction SHALL be displayed as Suspected camera obstruction and SHALL NOT require a track identifier.

Associated US: US-025, US-026, US-028

Direct dependencies: FR-212

### FR-214 {#fr-214 .unlisted .unnumbered}

WHEN the operator opens a High speed or Suspected camera obstruction event, the UI SHALL show detector method and reason, including qualifying speed, its recorded speed unit and threshold for High speed (box heights per second for the metric in FR-250), or observed/expected activity and observation period for obstruction, and handle null track identifiers safely in the toast, event list, details and timeline; it SHALL distinguish source event time from later statistical processing or obstruction confirmation.

Associated US: US-003

Direct dependencies: FR-212

### FR-215 {#fr-215 .unlisted .unnumbered}

WHILE the event overview is open, the UI SHALL support high_speed and camera_obstruction filters, displayed as High speed and Suspected camera obstruction, together with detector method, camera and time filters, showing only events matching all active filters.

Associated US: US-002

Direct dependencies: FR-212

### FR-216 {#fr-216 .unlisted .unnumbered}

WHILE a High speed or Suspected camera obstruction event is open, the UI SHALL provide available snapshots and clips with Pending, Incomplete or Unavailable status without hiding metadata; obstruction image generation SHALL skip track lookup and use its whole-image box, and clips SHALL be selected around event_time from the 600-second video buffer.

Associated US: US-003, US-007

Direct dependencies: FR-212

### FR-217 {#fr-217 .unlisted .unnumbered}

WHEN the operator marks a High speed or Suspected camera obstruction event as reviewed, the system SHALL persist the reviewed state and display it after page reload for both track-associated High speed events and camera-level obstruction events with null object_track_id.

Associated US: US-008

Direct dependencies: FR-212

### FR-218 {#fr-218 .unlisted .unnumbered}

The Gathering Detector SHALL form groups with one group function, which takes the people present at one moment, each with a position, and returns every maximal group of at least two distinct people within radius r_gather of a common point, a group that no larger such group contains.

Associated US: US-031

Direct dependencies: None

### FR-219 {#fr-219 .unlisted .unnumbered}

WHEN a frame's person detections arrive from the frame buffer, the Gathering Detector SHALL pass them, with the same Human latch as the frame rules and a position for each, to the group function.

Associated US: US-031

Direct dependencies: FR-218

### FR-220 {#fr-220 .unlisted .unnumbered}

WHEN the group function returns an identified group of at least n_min_group people that has stayed within r_gather of its common point for t_confirm, the Gathering Detector SHALL judge it once, at that moment, using the group's size at that moment, WHILE the group is still there.

Associated US: US-031

Direct dependencies: FR-219, FR-221

### FR-221 {#fr-221 .unlisted .unnumbered}

IF all members of a candidate group were already within r_gather of the common point when first observed, the Gathering Detector SHALL NOT identify that group.

Associated US: US-031

Direct dependencies: FR-218

### FR-222 {#fr-222 .unlisted .unnumbered}

WHEN the group function returns an identified group of at least two people that has stayed within r_gather of its common point for t_confirm and learning is enabled for the camera, the Gathering Detector SHALL add its size once to the Gathering baseline of the camera and the hour of day of the group's moment, saved together with the frame position it includes, so that a restart never counts a frame twice.

Associated US: US-031

Direct dependencies: FR-218, FR-219, FR-221

### FR-230 {#fr-230 .unlisted .unnumbered}

WHEN a group is judged, the Statistical Anomaly Detector SHALL calculate the percentile rank of its size among the groups of at least n_min_group people in the Gathering baseline of its camera and hour of day.

Associated US: US-031

Direct dependencies: FR-220, FR-222

### FR-231 {#fr-231 .unlisted .unnumbered}

IF a group's percentile rank is at or above gathering_percentile, the Statistical Anomaly Detector SHALL generate one Gathering event for that group.

Associated US: US-031

Direct dependencies: FR-230

### FR-232 {#fr-232 .unlisted .unnumbered}

IF the Gathering baseline of a camera and hour of day holds fewer than n_min_baseline groups of at least n_min_group people, the Statistical Anomaly Detector SHALL NOT generate Gathering events for that camera and hour.

Associated US: US-031

Direct dependencies: FR-222

### FR-233 {#fr-233 .unlisted .unnumbered}

WHILE Gathering detection is disabled for a camera, the Statistical Anomaly Detector SHALL NOT generate Gathering events for that camera.

Associated US: US-031

Direct dependencies: None

### FR-234 {#fr-234 .unlisted .unnumbered}

WHEN a group is judged and its common point is within r_gather (in normalised image coordinates) of the common point of an earlier gathering at the same camera, with no more than t_gap between the earlier gathering's last group's moment and this group's moment, the Gathering Detector SHALL count it as a continuation of that gathering and SHALL NOT generate another event, so that a gathering longer than the 10-minute track split gives one event, published once with the size of its first judged group.

Associated US: US-031

Direct dependencies: FR-231

### FR-235 {#fr-235 .unlisted .unnumbered}

WHEN a Gathering event is generated, the Gathering Detector SHALL derive its event ID with the existing event_id helper from the smallest member track ID and the group's moment as event time, so that a group judged again is stored once.

Associated US: US-031

Direct dependencies: FR-231

### FR-236 {#fr-236 .unlisted .unnumbered}

WHEN a Gathering event is generated, the Gathering Detector SHALL output event type, camera ID, the group's moment as event time, the smallest member frame track ID as object_track_id with related_track_id null, all member frame track IDs sorted in attributes.track_ids, an anomaly with feature_name group_size, the group size as value, the percentile rank, the threshold, the smallest group size that would have qualified as group_size_threshold, the baseline identifier and the number of samples compared, and a bounding box around the whole group at event time as location.

Associated US: US-031

Direct dependencies: FR-231, FR-235

### FR-238 {#fr-238 .unlisted .unnumbered}

WHEN the Gathering Detector starts, the Gathering Detector SHALL restore the common point and last group moment of each gathering active at a camera within t_gap of the restart, from its own state file saved with its cursor, so that a gathering already reported is not reported again.

Associated US: US-031

Direct dependencies: FR-234

### FR-239 {#fr-239 .unlisted .unnumbered}

WHEN GET /cameras/{camera_id}/rules/gathering is requested, the configuration API SHALL return the saved Gathering settings (enabled, learning enabled, sensitivity level, gathering_percentile, r_gather, t_confirm, t_gap, n_min_group, n_min_baseline, learning window, timezone) with the file version and the allowed range, recommended range, default, label and help text of each, or, WHEN no file is saved, the defaults with "saved": false.

Associated US: US-032

Direct dependencies: FR-240

### FR-240 {#fr-240 .unlisted .unnumbered}

The configuration API SHALL store each camera's Gathering settings in `<RULES_DIR>/<namespace>/<camera_id>/gathering.json`, and read their defaults, labels and help texts from config/defaults/gathering.json.

Associated US: US-032

Direct dependencies: FR-096

### FR-241 {#fr-241 .unlisted .unnumbered}

WHEN PUT /cameras/{camera_id}/rules/gathering is received with valid Gathering settings and the file version they were loaded with, the configuration API SHALL overwrite only that camera's Gathering settings, without touching the configuration of other event types or statistics.json.

Associated US: US-032

Direct dependencies: FR-240

### FR-242 {#fr-242 .unlisted .unnumbered}

WHEN a PUT names a Gathering sensitivity level other than custom, the configuration API SHALL set gathering_percentile from the level table and ignore any value sent for it.

Associated US: US-032

Direct dependencies: FR-241

### FR-243 {#fr-243 .unlisted .unnumbered}

WHEN new Gathering settings are saved, the Gathering Detector SHALL apply them without a restart from the first record it reads after it has seen the saved file.

Associated US: US-032

Direct dependencies: FR-241

### FR-244 {#fr-244 .unlisted .unnumbered}

WHEN the operator opens Gathering settings for a camera, the UI SHALL display the saved enabled state, sensitivity level and parameter values, and in Advanced settings enable learning, radius, confirmation time, minimum group size, minimum baseline samples, learning window and time zone.

Associated US: US-032

Direct dependencies: FR-239

### FR-245 {#fr-245 .unlisted .unnumbered}

WHEN the Statistical Anomaly Detector exposes Insufficient baseline for a camera and the current hour, the UI SHALL indicate that Gathering detection is not yet active for that camera.

Associated US: US-032

Direct dependencies: FR-371

### FR-246 {#fr-246 .unlisted .unnumbered}

WHEN a Gathering event is stored, the Event Service SHALL make it available through the existing event retrieval and notification interfaces with its evidence fields, and the UI SHALL NOT present its object_track_id as the track of a single person.

Associated US: US-033

Direct dependencies: FR-236

### FR-247 {#fr-247 .unlisted .unnumbered}

WHEN a new Gathering event becomes available to the UI, the UI SHALL display a notification with event type, camera identifier and event time.

Associated US: US-033

Direct dependencies: FR-246

### FR-248 {#fr-248 .unlisted .unnumbered}

WHEN the operator opens a Gathering event, the UI SHALL display its location, group size, percentile rank, the baseline used, the member track IDs and the available media.

Associated US: US-033

Direct dependencies: FR-246

### FR-249 {#fr-249 .unlisted .unnumbered}

WHEN the deployed system is redeployed or restarted, the system SHALL keep its stored events, event clips and images, review marks, configurations and baselines, and SHALL resume processing the lab computer's uploads from where it stopped.

Associated US: US-001, US-007

Direct dependencies: FR-183

### FR-250 {#fr-250 .unlisted .unnumbered}

The High speed detector SHALL calculate speed in box heights per second by dividing the bounding-box centre displacement by the observation time difference and by the mean height of the two boxes. Displacement and box heights SHALL be expressed in the same image units, correcting for the camera image proportions as specified in ADR 0018 decision 7; a missing or non-positive box height SHALL provide no valid speed. The detector SHALL use the same versioned speed function and T_speed definition for frame-based rule detection and completed-track statistical samples.

WHEN migrating from image units per second to box heights per second, the speed metric version SHALL change and statistical High speed SHALL treat baselines built with the previous metric as incompatible. A replacement baseline SHALL be rebuildable from retained completed-track records by recomputing their samples with the new metric under FR-187; incompatible sample values and thresholds SHALL NOT be reused or numerically converted. Statistical events SHALL remain suppressed for each affected group until a sufficient compatible baseline is available under FR-189. Retained records captured before the migration may supply that baseline without waiting for newly captured tracks. Saved rule limits in the previous unit SHALL be cleared without numerical conversion, and the affected rule SHALL remain inactive until the operator saves a new valid limit and enables it. Existing published events SHALL remain unchanged.

Associated US: US-025, US-026

Direct dependencies: None

### FR-251 {#fr-251 .unlisted .unnumbered}

The High speed detector SHALL retain the first reported object class for each track and isolate detection state by camera identifier, track identifier, retained class and detector method; rule-based High speed SHALL maintain live frame state, WHILE statistical High speed SHALL evaluate completed tracks independently.

Associated US: US-025, US-026

Direct dependencies: None

### FR-252 {#fr-252 .unlisted .unnumbered}

WHEN one or more valid metadata frames from a camera have a frame_time within the same fixed 10-second interval, the Overcrowding Detector SHALL use the first valid frame in that interval as the camera’s single occupancy observation for both baseline learning and event evaluation.

Associated US: US-034

Direct dependencies: None

### FR-253 {#fr-253 .unlisted .unnumbered}

WHEN an occupancy observation is selected, the Overcrowding Detector SHALL count each distinct track ID present anywhere in the frame once if it is classified as Human in that frame or was previously classified as Human during the same track, yielding zero when no track ID qualifies.

Associated US: US-034

Direct dependencies: FR-252

### FR-254 {#fr-254 .unlisted .unnumbered}

IF a 10-second interval contains no valid metadata frame for a camera, the Overcrowding Detector SHALL exclude that interval from baseline learning and event evaluation as a missing observation.

Associated US: US-034

Direct dependencies: FR-252

### FR-255 {#fr-255 .unlisted .unnumbered}

WHEN processing of an occupancy observation is complete, the Overcrowding Detector SHALL add the observed person count, including zero, as one sample to the Overcrowding baseline for that camera and the local hour of day of frame_time in the baseline’s time zone.

Associated US: US-034

Direct dependencies: FR-252, FR-253

### FR-256 {#fr-256 .unlisted .unnumbered}

IF the Overcrowding baseline for the observation’s camera and local hour contains fewer than 30 valid historical samples, the Overcrowding Detector SHALL suppress Overcrowding events for that observation.

Associated US: US-034

Direct dependencies: FR-255

### FR-257 {#fr-257 .unlisted .unnumbered}

WHILE the Overcrowding baseline for the observation’s camera and local hour contains at least 30 valid historical samples, WHEN an occupancy observation is evaluated, the Overcrowding Detector SHALL classify the observation as high if and only if its person count strictly exceeds the 95th percentile of those samples, calculated before the current observation is added.

Associated US: US-034

Direct dependencies: FR-253, FR-255, FR-256

### FR-258 {#fr-258 .unlisted .unnumbered}

WHILE no Overcrowding event is active for the camera, WHEN two consecutive 10-second intervals for that camera both contain an observation classified as high, the Overcrowding Detector SHALL generate one Overcrowding event for the camera with the frame_time of the first high observation as event_time.

Associated US: US-034

Direct dependencies: FR-252, FR-254, FR-257

### FR-259 {#fr-259 .unlisted .unnumbered}

WHILE an Overcrowding event is active for a camera, the Overcrowding Detector SHALL suppress further Overcrowding events for that camera until a valid observation is evaluated at or below its applicable 95th-percentile threshold.

Associated US: US-034

Direct dependencies: FR-257, FR-258

### FR-260 {#fr-260 .unlisted .unnumbered}

WHEN an Overcrowding event is generated, the Overcrowding Detector SHALL output the event for storage with the camera ID and event_time if publication was enabled for that camera when the event was decided. For the first high observation, object_track_id is the smallest counted track ID, related_track_id is null, attributes.track_ids lists all counted IDs, and bounding_box encloses their boxes. The anomaly contains feature_name people_count, the observed count as value and the applicable threshold as threshold.

The system SHALL let the operator save an Enabled setting for Overcrowding event publication per camera in Admin. Publication SHALL be enabled by default for cameras without a saved setting. A saved change SHALL take effect from the next processed frame.

The detector SHALL continue evaluating frames and learning its baseline in either mode and SHALL preserve its state when the setting changes. Events decided while publication is disabled SHALL be suppressed permanently. Events already queued while publication was enabled SHALL still be published.

Associated US: US-034

Direct dependencies: FR-255, FR-257, FR-258, FR-259, FR-363 (per-camera switch pattern)

### FR-261 {#fr-261 .unlisted .unnumbered}

WHEN a person track starts within the next-to area of a vehicle that is stopped at the person's first observation, and the person track lasts at least the minimum length, the vehicle exit/entry rule SHALL identify a vehicle exit event for that person track.

Associated US: US-035

Direct dependencies: FR-263, FR-264, FR-266, FR-267, FR-274

### FR-262 {#fr-262 .unlisted .unnumbered}

WHEN a person track ends within the next-to area of a vehicle that is stopped at the person's last observation, the vehicle exit/entry rule SHALL identify a vehicle entry event for that person track.

Associated US: US-035

Direct dependencies: FR-263, FR-264, FR-265, FR-266, FR-267, FR-274

### FR-263 {#fr-263 .unlisted .unnumbered}

The vehicle exit/entry rule SHALL treat a track as a vehicle from its first detection whose class is one of the vehicle classes in the defaults file with a class score at or above the minimum class score, and SHALL count the track's later detections as the vehicle's even without a class.

Associated US: US-035

Direct dependencies: FR-274

### FR-264 {#fr-264 .unlisted .unnumbered}

The vehicle exit/entry rule SHALL treat a track as a person from its first detection with class Human and a class score at or above the minimum class score, SHALL start the person track there, and SHALL count the track's later detections as the person's even without a class.

Associated US: US-035

Direct dependencies: FR-274

### FR-265 {#fr-265 .unlisted .unnumbered}

WHEN the camera reports TrackEnded for a person track, or the track has not been observed for longer than the gap tolerance, whichever comes first, the vehicle exit/entry rule SHALL end that person track.

Associated US: US-035

Direct dependencies: FR-264, FR-274

### FR-266 {#fr-266 .unlisted .unnumbered}

The vehicle exit/entry rule SHALL consider a person next to a vehicle when the centre of the person's bounding box lies inside the vehicle's bounding box expanded on every side by the margin, given as a fraction of the vehicle box's width and height.

Associated US: US-035

Direct dependencies: FR-274

### FR-267 {#fr-267 .unlisted .unnumbered}

The vehicle exit/entry rule SHALL consider a vehicle stopped when its box centre has moved less than the movement limit over the movement window while it is observed, and SHALL consider a vehicle that was stopped when last observed as stopped at its last box until the memory time has passed since that observation. A vehicle that was moving when last observed SHALL NOT be considered stopped.

Associated US: US-035

Direct dependencies: FR-263, FR-274

### FR-268 {#fr-268 .unlisted .unnumbered}

WHEN the memory time has passed since a vehicle's last observation, the vehicle exit/entry rule SHALL forget that vehicle. The memory time SHALL NOT exceed 600 s.

Associated US: US-035

Direct dependencies: FR-263, FR-274

### FR-269 {#fr-269 .unlisted .unnumbered}

IF a person track starts (exit) or ends (entry) with its box centre within the edge margin of the image, the vehicle exit/entry rule SHALL NOT identify an event for that person track.

Associated US: US-035

Direct dependencies: FR-261, FR-262, FR-274

### FR-270 {#fr-270 .unlisted .unnumbered}

The vehicle exit/entry rule SHALL identify at most one vehicle exit event and one vehicle entry event per camera and person track, also after a restart or a reset.

Associated US: US-035

Direct dependencies: FR-261, FR-262

### FR-271 {#fr-271 .unlisted .unnumbered}

The vehicle exit/entry rule SHALL use the person's first observation for an exit, and its last observation for an entry, as the event time and bounding box, and SHALL refer to the nearest vehicle when several vehicles qualify.

Associated US: US-035

Direct dependencies: FR-261, FR-262, FR-266

### FR-272 {#fr-272 .unlisted .unnumbered}

The vehicle exit/entry rule SHALL give each event the person's frame track id as object_track_id, related_track_id null, class_type Human, detector rule, zone_id null, anomaly null, the vehicle's frame track id in attributes.vehicle_track_id, the vehicle's bounding box that the match was made against in attributes.vehicle_bounding_box, in the same units as bounding_box (for a late entry, the vehicle's first box), the person-to-vehicle distance in image units in attributes.distance, the frame record's version as schema_version, and as config_version the first 16 hex characters of the SHA-256 of the defaults as JSON with sorted keys (ADR 0010).

Associated US: US-035

Direct dependencies: FR-271, FR-274

### FR-273 {#fr-273 .unlisted .unnumbered}

WHEN it processes the frame record that completes an exit or entry condition, the vehicle exit/entry rule SHALL identify the event at once, without waiting for a completed track.

Associated US: US-035

Direct dependencies: FR-261, FR-262

### FR-274 {#fr-274 .unlisted .unnumbered}

The vehicle exit/entry rule SHALL read the vehicle classes, margin, movement limit, movement window, memory time, entry wait time, maximum start speed, minimum travel, gap tolerance, edge margin, minimum length and minimum class score from config/defaults/vehicle_exit_entry.json, one file for both event types. These values SHALL NOT be configurable through the API or the UI; only whether the rule is enabled is saved per camera (FR-363).

Associated US: US-035

Direct dependencies: None

### FR-275 {#fr-275 .unlisted .unnumbered}

WHEN the configuration version changes, the camera's frame time steps back or frames are missing, the vehicle exit/entry rule SHALL clear the vehicles and person tracks it holds for that camera.

Associated US: US-035

Direct dependencies: FR-274

### FR-276 {#fr-276 .unlisted .unnumbered}

The event UI SHALL show vehicle exit and vehicle entry events in the event list with their own display names, and SHALL allow filtering the list by each of the two types.

Associated US: US-035

Direct dependencies: FR-277

### FR-277 {#fr-277 .unlisted .unnumbered}

The vehicle exit/entry rule SHALL write vehicle exit and vehicle entry events so that the loader stores them and the Query API returns them, as for the other rule events.

Associated US: US-035

Direct dependencies: FR-272

### FR-278 {#fr-278 .unlisted .unnumbered}

WHEN footage for a vehicle exit or vehicle entry event is available, the clip service SHALL produce the event's clip from that footage. WHEN the clip contains a usable frame at event_time, the clip service SHALL extract the event image at that time and show the person's bounding box in red and, WHEN the event has attributes.vehicle_bounding_box, the vehicle's bounding box in blue. Missing footage or an unavailable event-time image SHALL NOT prevent storage or display of the event metadata; the system SHALL retain the event without the unavailable media and indicate its absence under FR-041 and FR-052.

Associated US: US-035

Direct dependencies: FR-271, FR-277, FR-052

### FR-279 {#fr-279 .unlisted .unnumbered}

WHILE a camera does not deliver frames, because its configuration does not list the frame topic or its frame stream has stopped, the event UI SHALL show that vehicle exit and entry detection does not run on that camera, using the frames status in /health/cameras.

Associated US: US-035

Direct dependencies: FR-141

### FR-280 {#fr-280 .unlisted .unnumbered}

IF config/defaults/vehicle_exit_entry.json is missing or holds an invalid value, such as a memory time or entry wait time above 600 s, or a negative margin, the vehicle exit/entry rule SHALL NOT run and SHALL log which value is invalid, validating the file with the shared checked_rule in rules/config.py (ADR 0016).

For config/defaults/vehicle_exit_entry.json, the following limits SHALL apply:

- minimum_class_score and stopped_movement_limit SHALL be between 0 and 1 inclusive.
- edge_margin SHALL be between 0 and 0.5 inclusive.
- stopped_window and max_gap_seconds SHALL be greater than 0 s.
- minimum_exit_length SHALL be at least 0 s.
- memory and second_entry_wait SHALL be greater than 0 s and at most 600 s.
- vehicle_classes SHALL be a non-empty list of distinct, non-empty strings.
- next_to_margin SHALL be finite and at least 0.
- second_entry_max_start_speed SHALL be finite and at least 0, in image widths per second.
- second_entry_min_travel SHALL be finite and at least 0, in image widths.
- enabled SHALL be true or false.

Associated US: US-035

Direct dependencies: FR-274

### FR-281 {#fr-281 .unlisted .unnumbered}

The vehicle exit/entry rule SHALL evaluate each camera on its own, comparing a person only with vehicles of the same camera.

Associated US: US-035

Direct dependencies: FR-261, FR-262

### FR-282 {#fr-282 .unlisted .unnumbered}

IF the file version sent with a PUT to /cameras/{camera_id}/rules/gathering differs from the saved file version, the configuration API SHALL reject the request with HTTP 409 and leave the saved Gathering settings unchanged.

Associated US: US-032

Direct dependencies: FR-241

### FR-284 {#fr-284 .unlisted .unnumbered}

WHEN a change to r_gather, t_confirm or timezone is saved for a camera, the Gathering Detector SHALL start that camera's Gathering baseline again from empty.

Associated US: US-032

Direct dependencies: FR-222, FR-241

### FR-285 {#fr-285 .unlisted .unnumbered}

IF a camera's saved Tailgating configuration lacks source cells (A), destination cells (B), min_delta or max_delta, such as a configuration saved before these settings existed, the system SHALL treat Tailgating as unconfigured for that camera and identify no Tailgating events there until the operator saves a configuration with A, B and both limits.

Associated US: US-019

Direct dependencies: FR-122, FR-123

### FR-286 {#fr-286 .unlisted .unnumbered}

WHEN the Overcrowding Detector starts, the Overcrowding Detector SHALL restore, for each camera, the number of high intervals in a row and whether an Overcrowding event is active, from its own state file, so that a restart neither reports an active event again nor loses a pending confirmation (ADR 0021, decision 7).

Associated US: US-034

Direct dependencies: FR-258, FR-259

### FR-287 {#fr-287 .unlisted .unnumbered}

The Gathering Detector SHALL write its events only to its own frame event file, with the event_type gathering.

Associated US: US-031

Direct dependencies: FR-236

### FR-288 {#fr-288 .unlisted .unnumbered}

WHEN a vehicle track starts with its first observation within the next-to area of the last observation of a person track that ended at most the entry wait time earlier, and at every observation during its first second its distance from its first position is at most the maximum start speed × 1 s, and it then moves beyond the movement limit and at least the minimum travel from its first position before the rule forgets it, the vehicle exit/entry rule SHALL identify a vehicle entry event for that person track. Distances are between box centres, in image widths, with the vertical part scaled by the image's aspect ratio.

Associated US: US-035

Direct dependencies: FR-263, FR-264, FR-265, FR-266, FR-267, FR-274

### FR-289 {#fr-289 .unlisted .unnumbered}

WHEN the detector processes a valid metadata frame for a camera, the Dead Zone Detector SHALL set the Human-presence flag for the camera, local date and local hour of frame_time if any track in the full camera view qualifies as Human under FR-253. It SHALL credit coverage for each healthy fixed 10-second interval that closes with an occupancy sample selected under FR-252 to FR-254. A completed date-hour SHALL count as observed if the Human-presence flag is set or, WHEN it is unset, IF sampled coverage reaches the configured minimum share of expected intervals. A skipped daylight-saving hour SHALL contribute no observation, and both occurrences of a repeated hour SHALL contribute to one date-hour aggregate. The detector SHALL retain all date-hour aggregates during Sprint 4.

Associated US: US-036

Direct dependencies: FR-138, FR-139, FR-140, FR-252, FR-253, FR-254, FR-296, ADR 0021

### FR-290 {#fr-290 .unlisted .unnumbered}

IF the camera and local hour lack a compatible baseline or have fewer observed prior dates than the configured minimum, the Dead Zone Detector SHALL suppress Dead Zone events for that camera and hour and report insufficient baseline readiness and the observed-date count for that hour through GET /cameras/{camera_id}/baselines.

Associated US: US-036

Direct dependencies: FR-083, FR-289, FR-296, #887 (coordinate shared baseline response)

### FR-291 {#fr-291 .unlisted .unnumbered}

WHILE no Dead Zone visit is active for the camera and a compatible baseline for the local hour has at least the configured minimum number of observed prior dates, with Human presence on no more than the configured maximum share of those dates, WHEN a valid frame first identifies one or more eligible Human tracks, the Dead Zone Detector SHALL immediately generate one statistical Dead Zone event, mark the visit active and use the triggering frame's frame_time as event_time, regardless of the sampling interval's eventual delivery health. The baseline for this decision SHALL use only observed dates before the frame's local date. A continuing track SHALL retain its already-seen status across a local hour boundary.

Associated US: US-036

Direct dependencies: FR-139, FR-253, FR-289, FR-290, FR-296

### FR-292 {#fr-292 .unlisted .unnumbered}

IF a fixed 10-second interval lacks an occupancy sample or is unavailable under ADR 0021, the Dead Zone Detector SHALL exclude that interval from coverage and rearming. A gap of more than 5 s without valid frames SHALL make every interval it touches unavailable, including across interval boundaries. A delivery gap alone SHALL preserve an active visit and the Human-presence flags recorded from valid frames. After a delivery gap, IF no visit is active, the detector SHALL evaluate the first eligible Human sighting immediately under FR-291.

Associated US: US-036

Direct dependencies: FR-139, FR-254, FR-289, FR-291, ADR 0021

### FR-293 {#fr-293 .unlisted .unnumbered}

The Dead Zone Detector SHALL suppress further events for an active visit until a healthy interval with an empty occupancy sample closes or the frame runtime signals a camera reset. It SHALL close the interval on the first frame at or after its end, before evaluating that frame for a new visit. Sightings before a healthy interval with an empty sample closes SHALL belong to the active visit. On a plain restart, it SHALL restore the committed detector state and cursor, publish pending events with their original IDs, then resume reading after that cursor. A camera reset due to a new configuration version, backwards frame_time or unread frames that expired SHALL clear visit and first-sighting state and preserve committed learning and pending events.

Associated US: US-036

Direct dependencies: FR-259 (repeat suppression pattern), FR-286 (restart pattern), FR-291, FR-292, ADR 0021

### FR-294 {#fr-294 .unlisted .unnumbered}

WHEN a Dead Zone event is generated, the Dead Zone Detector SHALL publish it to dead_zone.statistical.jsonl using the shared event_id helper, with event_type set to dead_zone, detector set to statistical, the camera ID, class_type set to Human, and zone_id and related_track_id set to null, IF publication was enabled for that camera when the event was decided. The event SHALL list all eligible Human track IDs from the triggering frame in attributes.track_ids, use the smallest ID as object_track_id under ADR 0022 and enclose those tracks in bounding_box. The anomaly SHALL include feature_name identifying the share of observed historical dates with Human presence, that share as value, the configured maximum share as threshold, the number of observed dates as baseline_sample_count, baseline_id and local_hour. Both value and threshold SHALL be fractions. The system SHALL let the operator save an Enabled setting for Dead Zone event publication per camera in Admin. Publication SHALL be disabled by default for cameras without a saved setting. A saved change SHALL take effect from the next processed frame. The detector SHALL continue processing frames and learning its baseline in either mode and SHALL preserve its state when the setting changes. Events decided while publication is disabled SHALL be suppressed permanently. Events already queued while publication was enabled SHALL still be published.

Associated US: US-036

Direct dependencies: FR-143, FR-260 (event format), FR-289, FR-291, FR-296, ADR 0022

### FR-295 {#fr-295 .unlisted .unnumbered}

WHEN a new Dead Zone event becomes available to the operator UI, the Operator UI SHALL display one notification labelled Dead zone with the camera identifier, the first eight characters of the representative track identifier (object_track_id) and the event time.

Associated US: US-036

Direct dependencies: FR-143, FR-294

### FR-296 {#fr-296 .unlisted .unnumbered}

The Dead Zone Detector SHALL read its time zone, minimum coverage for date-hours without Human presence, minimum observed prior dates and maximum share of observed dates with Human presence from config/defaults/dead_zone.json. The Sprint 4 defaults SHALL be 90% minimum coverage, seven observed prior dates and a maximum Human-presence share of 5%. The defaults file SHALL be the source of these settings for Sprint 4.

Associated US: US-036

Direct dependencies: ADR 0016, ADR 0021

### FR-297 {#fr-297 .unlisted .unnumbered}

The Sudden Scatter Detector SHALL measure a person track's speed in body heights per second using the aspect-ratio-corrected bounding-box centre displacement in image units, divided by the observation time difference and by the mean height of the two boxes expressed in those same image units. The box-height normalisation SHALL be applied exactly once, using the same segment calculation as High speed (FR-250).

Associated US: US-037

Direct dependencies: FR-250

### FR-298 {#fr-298 .unlisted .unnumbered}

WHEN a frame's person detections arrive from the frame buffer, the Sudden Scatter Detector SHALL pass them, with the same Human latch as the frame rules and a position for each, to the group function.

Associated US: US-037

Direct dependencies: None

### FR-299 {#fr-299 .unlisted .unnumbered}

The Sudden Scatter Detector SHALL treat a person track as present at its last observed position during gaps between the frames in which it is detected, between its first and last detection only and never after it has ended.

Associated US: US-037

Direct dependencies: FR-298

### FR-300 {#fr-300 .unlisted .unnumbered}

WHEN the group function finds at least two distinct person tracks from the same camera within radius r_origin of a common point at the same moment, the Sudden Scatter Detector SHALL identify that point and moment as a candidate origin, once for each group.

Associated US: US-037

Direct dependencies: FR-299

### FR-301 {#fr-301 .unlisted .unnumbered}

WHEN the speed of a member track of a candidate origin in the after window, (t0, t0 + t_window], exceeds its speed in the before window, [t0 − t_window, t0], by at least speed_floor and its distance from the origin point increases in the after window, WHERE t0 is the origin moment, The Sudden Scatter Detector SHALL count that track as moving away.

Associated US: US-037

Direct dependencies: FR-297, FR-300, FR-333, FR-365, FR-367, FR-368, FR-369

### FR-302 {#fr-302 .unlisted .unnumbered}

WHEN a candidate origin is judged, The Sudden Scatter Detector SHALL calculate two values for it: its size value, the number of its member tracks counted as moving away, zero included, and its speed value, the n_min_scatter-th largest speed increase among the member tracks counted as moving away, rounded to the nearest 0.1 body heights per second, or zero if fewer than n_min_scatter member tracks are counted as moving away.

Associated US: US-037

Direct dependencies: FR-301

### FR-304 {#fr-304 .unlisted .unnumbered}

WHEN a candidate origin's after window has ended, t_window after its origin moment, the Sudden Scatter Detector SHALL judge it once, using every track present at its moment.

Associated US: US-037

Direct dependencies: FR-302, FR-298

### FR-305 {#fr-305 .unlisted .unnumbered}

WHEN a candidate origin is judged, the Sudden Scatter Detector SHALL add its size value and its speed value, zero included, once each to the Sudden scatter baseline of the camera and the hour of day of the origin's moment, each counted per candidate size and value, with sample count, learning window, timezone and baseline identifier, saved together with the frame position it includes, so that a restart never counts a frame twice.

Associated US: US-037

Direct dependencies: FR-304

### FR-306 {#fr-306 .unlisted .unnumbered}

WHEN a candidate origin of at least n_min_scatter member tracks is judged, the Statistical Anomaly Detector SHALL calculate the percentile rank of its size value among the size values, and the percentile rank of its speed value among the speed values, of candidates of at least n_min_scatter member tracks in the baseline of its camera and hour of day.

Associated US: US-037

Direct dependencies: FR-305

### FR-307 {#fr-307 .unlisted .unnumbered}

IF at least n_min_scatter member tracks of a candidate origin are counted as moving away and the percentile rank of its size value or of its speed value is at or above scatter_percentile, The Statistical Anomaly Detector SHALL generate one Sudden scatter event for that origin, stating whether speed, group size or both triggered it.

Associated US: US-037

Direct dependencies: FR-306

### FR-308 {#fr-308 .unlisted .unnumbered}

IF the baseline of a camera and hour of day holds fewer than n_min_baseline samples of candidates of at least n_min_scatter member tracks, the Statistical Anomaly Detector SHALL NOT generate Sudden scatter events for that camera and hour.

Associated US: US-037

Direct dependencies: FR-305

### FR-309 {#fr-309 .unlisted .unnumbered}

IF the baseline of a camera and hour of day holds fewer than n_min_baseline samples of candidates of at least n_min_scatter member tracks, the Statistical Anomaly Detector SHALL expose Insufficient baseline for that camera and hour.

Associated US: US-037

Direct dependencies: FR-305

### FR-310 {#fr-310 .unlisted .unnumbered}

WHILE Sudden scatter detection is disabled for a camera, The Statistical Anomaly Detector SHALL NOT generate Sudden scatter events for that camera.

Associated US: US-037

Direct dependencies: None

### FR-311 {#fr-311 .unlisted .unnumbered}

WHEN a candidate origin is judged whose origin point is within r_origin of the origin of an earlier Sudden scatter event at the same camera and whose moment is within t_window of it, The Sudden Scatter Detector SHALL NOT generate another event for it.

Associated US: US-037

Direct dependencies: FR-307

### FR-312 {#fr-312 .unlisted .unnumbered}

WHEN a Sudden scatter event is generated, the Sudden Scatter Detector SHALL derive its event ID with the existing event_id helper from the smallest frame track ID among the tracks counted as moving away and the origin's moment as event time.

Associated US: US-037

Direct dependencies: FR-307

### FR-313 {#fr-313 .unlisted .unnumbered}

WHEN a Sudden scatter event is generated, the Sudden Scatter Detector SHALL output event type, camera ID, the origin's moment as event time, the smallest frame track ID among the tracks counted as moving away as object_track_id with related_track_id null, the frame track IDs of those tracks sorted in attributes.track_ids, the origin point in attributes, an anomaly with feature_name scatter_speed and the speed value in body heights per second as value when the speed value's percentile rank is at or above scatter_percentile, otherwise feature_name scatter_size and the number of those tracks as value, the value's unit, triggered_by as speed, size or speed_and_size, the percentile rank, the threshold, the baseline identifier and the number of samples compared for that value, and a bounding box around those tracks at event time as location.

Associated US: US-037

Direct dependencies: FR-312

### FR-314 {#fr-314 .unlisted .unnumbered}

The Sudden Scatter Detector SHALL write its events only to its own frame event file, with the detector set to statistical.

Associated US: US-037

Direct dependencies: FR-313

### FR-316 {#fr-316 .unlisted .unnumbered}

WHEN the Sudden Scatter Detector starts, The Sudden Scatter Detector SHALL restore the origin point and moment of each scatter already reported within t_window, from its own state file saved with its cursor, so that a scatter already reported is not reported again.

Associated US: US-037

Direct dependencies: FR-311

### FR-317 {#fr-317 .unlisted .unnumbered}

WHEN GET /cameras/{camera_id}/rules/sudden_scatter is requested, The configuration API SHALL return the saved Sudden scatter settings (enabled, sensitivity level, scatter_percentile, r_origin, t_window, speed_floor, n_min_scatter, n_min_baseline, learning window, timezone) with the file version and the allowed range, recommended range, default, label and help text of each, or, WHEN no file is saved, the defaults with "saved": false.

Associated US: US-038

Direct dependencies: FR-318

### FR-318 {#fr-318 .unlisted .unnumbered}

The configuration API SHALL store each camera's Sudden scatter settings in a configuration file of its own and read their defaults, labels and help texts from the type's defaults file.

Associated US: US-038

Direct dependencies: None

### FR-319 {#fr-319 .unlisted .unnumbered}

WHEN PUT /cameras/{camera_id}/rules/sudden_scatter is received with valid settings and the file version they were loaded with, The configuration API SHALL overwrite only that camera's Sudden scatter settings, without touching the configuration of other event types.

Associated US: US-038

Direct dependencies: FR-318

### FR-320 {#fr-320 .unlisted .unnumbered}

IF the file version sent with a PUT to /cameras/{camera_id}/rules/sudden_scatter differs from the saved file version, The configuration API SHALL reject the request with HTTP 409 and leave the saved settings unchanged.

Associated US: US-038

Direct dependencies: FR-319

### FR-321 {#fr-321 .unlisted .unnumbered}

IF any value in a PUT is missing, of the wrong type or outside its allowed range, The configuration API SHALL reject the whole request with HTTP 422, leave the saved settings unchanged and return a validation result naming each invalid field and its allowed range.

Associated US: US-038

Direct dependencies: FR-319

### FR-322 {#fr-322 .unlisted .unnumbered}

WHEN a PUT names a Sudden scatter sensitivity level other than custom, The configuration API SHALL set scatter_percentile from the level table and ignore any value sent for it.

Associated US: US-038

Direct dependencies: FR-319

### FR-323 {#fr-323 .unlisted .unnumbered}

WHEN new Sudden scatter settings are saved, The Sudden Scatter Detector SHALL apply them without a restart from the first frame it reads after it has seen the saved file.

Associated US: US-038

Direct dependencies: FR-319

### FR-324 {#fr-324 .unlisted .unnumbered}

WHEN a change to r_origin, t_window, speed_floor or timezone is saved for a camera, the Sudden Scatter Detector SHALL start that camera's Sudden scatter baseline again from empty.

Associated US: US-038

Direct dependencies: FR-305, FR-319

### FR-325 {#fr-325 .unlisted .unnumbered}

WHEN the operator opens Sudden scatter settings for a camera, the UI SHALL display the saved enabled state, sensitivity level and parameter values, and in Advanced settings radius, time window, speed-increase threshold speed_floor (body heights per second), minimum group size, minimum baseline samples, learning window and time zone.

Associated US: US-038

Direct dependencies: FR-317

### FR-326 {#fr-326 .unlisted .unnumbered}

WHEN the Statistical Anomaly Detector exposes Insufficient baseline for a camera and the current hour, the UI SHALL indicate that Sudden scatter detection is not yet active for that camera.

Associated US: US-038

Direct dependencies: FR-309

### FR-327 {#fr-327 .unlisted .unnumbered}

WHEN a Sudden scatter event is stored, The Event Service SHALL make it available through the existing event retrieval and notification interfaces with its evidence fields.

Associated US: US-039

Direct dependencies: FR-313

### FR-328 {#fr-328 .unlisted .unnumbered}

The UI SHALL NOT present the object_track_id of a Sudden scatter event as the track of a single person.

Associated US: US-039

Direct dependencies: FR-327

### FR-329 {#fr-329 .unlisted .unnumbered}

WHEN a new Sudden scatter event becomes available to the UI, The UI SHALL display a notification with event type, camera identifier and event time.

Associated US: US-039

Direct dependencies: FR-327

### FR-330 {#fr-330 .unlisted .unnumbered}

WHEN the operator opens a Sudden scatter event, The UI SHALL display its location, what triggered it (speed, group size or both) with the value that triggered it, number of tracks, percentile rank, the baseline used, the member track IDs and the available media.

Associated US: US-039

Direct dependencies: FR-327

### FR-331 {#fr-331 .unlisted .unnumbered}

WHEN the operator filters events by Sudden scatter, The UI SHALL show only Sudden scatter events matching all active filters.

Associated US: US-039

Direct dependencies: FR-327

### FR-332 {#fr-332 .unlisted .unnumbered}

WHEN the operator marks a Sudden scatter event as reviewed, The UI SHALL persist its reviewed state and show it also after a reload.

Associated US: US-039

Direct dependencies: FR-327

### FR-333 {#fr-333 .unlisted .unnumbered}

The Sudden Scatter Detector SHALL treat a gap of more than 5 s between two frames in which a track is detected as speed 0 in both the before window and the after window, without counting the distance between the positions on either side of the gap as movement.

Associated US: US-037

Direct dependencies: FR-297

### FR-334 {#fr-334 .unlisted .unnumbered}

The frame normaliser SHALL keep carries_bag on each frame detection as the camera reports it (true, or null when not reported), and the frame record's schema_version SHALL stay 1.

Associated US: US-040

Direct dependencies: None

### FR-335 {#fr-335 .unlisted .unnumbered}

WHEN a track has its first detection with class Human and a class score at or above the minimum class score, the bag handover rule SHALL treat the track as a person from that detection, and SHALL count its later detections as the person's even without a class.

Associated US: US-040

Direct dependencies: FR-334, FR-344

### FR-336 {#fr-336 .unlisted .unnumbered}

WHILE a bag is reported in at least the bag frame count of a track's detections within the bag window, including detections from before the track was treated as a person, the bag handover rule SHALL consider the person to have a bag.

Associated US: US-040

Direct dependencies: FR-334, FR-335, FR-344

### FR-337 {#fr-337 .unlisted .unnumbered}

WHILE the centre of either person's box lies inside the other person's box expanded on every side by the meeting margin (a fraction of that box's width and height), the bag handover rule SHALL consider the two persons to have met.

Associated US: US-040

Direct dependencies: FR-335, FR-344

### FR-338 {#fr-338 .unlisted .unnumbered}

WHEN, within the handover window after two persons met, one of them has a bag, and no bag was reported on that person for the no-bag time before the meeting (or since the person's track started, IF that is shorter but at least the minimum time seen), the bag handover rule SHALL consider that person to have gained a bag.

Associated US: US-040

Direct dependencies: FR-336, FR-337, FR-344

### FR-339 {#fr-339 .unlisted .unnumbered}

WHEN a person had a bag at a meeting, and at any point within the handover window no bag is reported on that person for the no-bag time, or the person's track ends at least the minimum time seen after their last bag report, the bag handover rule SHALL consider that person to have lost the bag. A track ends at the camera's TrackEnded, or when it has not been observed for longer than the gap tolerance.

Associated US: US-040

Direct dependencies: FR-336, FR-337, FR-344

### FR-340 {#fr-340 .unlisted .unnumbered}

WHEN, for two persons who met, one has gained a bag and the other has lost a bag, both within the handover window after the meeting, the bag handover rule SHALL identify a bag handover event, at the latest when the giver's track ends.

Associated US: US-040

Direct dependencies: FR-338, FR-339, FR-344

### FR-341 {#fr-341 .unlisted .unnumbered}

The bag handover rule SHALL identify at most one bag handover per receiver and bag gained, also after a restart or a reset.

Associated US: US-040

Direct dependencies: FR-340, FR-345

### FR-342 {#fr-342 .unlisted .unnumbered}

The bag handover rule SHALL give each event the time and bounding box of the receiver's first observation with a bag after the meeting, and WHEN several persons qualify as giver, SHALL refer to the one nearest the receiver at the meeting.

Associated US: US-040

Direct dependencies: FR-340

### FR-343 {#fr-343 .unlisted .unnumbered}

The bag handover rule SHALL give each event event_type bag_handover, detector rule, the receiver's frame track id as object_track_id, the giver's in attributes.giver_track_id and the meeting time in attributes.meeting_time (ADR 0022), and the remaining fields as for the vehicle exit/entry rule.

Associated US: US-040

Direct dependencies: FR-340

### FR-344 {#fr-344 .unlisted .unnumbered}

The bag handover rule SHALL read its settings from config/defaults/bag_handover.json and validate them with checked_rule (ADR 0016). IF the file is missing or a value is outside its range (enabled true/false; minimum class score 0–1; bag frame count an integer ≥ 1; bag window, no-bag time and gap tolerance > 0 s; minimum time seen ≥ 0 s; meeting margin ≥ 0; handover window > 0 s and ≤ 600 s), the rule SHALL NOT run and SHALL log the invalid value. Only enabled is configurable, per camera through the UI.

Associated US: US-040

Direct dependencies: None

### FR-345 {#fr-345 .unlisted .unnumbered}

WHEN a camera is reset, the bag handover rule SHALL clear the persons, bags and meetings it holds for that camera and keep the history of events already identified; the rule's state SHALL be exported and restored through the frame rules runtime over a restart (ADR 0021).

Associated US: US-040

Direct dependencies: None

### FR-346 {#fr-346 .unlisted .unnumbered}

The UI SHALL show bag handover events in the event list with their own display name, and SHALL allow filtering the list by the type.

Associated US: US-040

Direct dependencies: FR-343

### FR-347 {#fr-347 .unlisted .unnumbered}

The bag handover rule SHALL run as an adapter in the frame rules dispatcher (#832) for every camera that delivers frames and has bag handover enabled (FR-364), and SHALL identify an event when it processes the frame that completes the condition.

Associated US: US-040

Direct dependencies: None

### FR-362 {#fr-362 .unlisted .unnumbered}

WHILE displaying a camera's statistical Wrong way or Long dwell settings, the UI SHALL show that detector's enabled switch and the Learning switch outside Advanced settings, with the label and help text returned by the configuration API, and SHALL state that the Learning switch applies to both the direction and the dwell baselines.

Associated US: US-014, US-015

Direct dependencies: FR-069, FR-075, FR-099, FR-102, FR-120

### FR-363 {#fr-363 .unlisted .unnumbered}

WHILE configuring a camera, The UI SHALL allow the operator to enable or disable vehicle exit and entry detection for that camera, saved per camera with the default disabled; WHILE it is disabled, the vehicle exit/entry rule SHALL NOT identify events for that camera.

Associated US: US-035

Direct dependencies: FR-274

### FR-364 {#fr-364 .unlisted .unnumbered}

WHILE configuring a camera, The UI SHALL allow the operator to enable or disable bag handover detection for that camera, saved per camera with the default disabled; WHILE it is disabled, the bag handover rule SHALL NOT identify events for that camera.

Associated US: US-040

Direct dependencies: FR-344

### FR-365 {#fr-365 .unlisted .unnumbered}

WHEN the person tracks within r_origin of a candidate origin's point stop being exactly the member tracks of that candidate, The Sudden Scatter Detector SHALL end the candidate and take the last moment at which all its member tracks were within r_origin as its origin moment.

Associated US: US-037

Direct dependencies: FR-300

### FR-366 {#fr-366 .unlisted .unnumbered}

IF a candidate origin has not been intact for at least t_window before its origin moment, The Sudden Scatter Detector SHALL NOT count it as a candidate origin.

Associated US: US-037

Direct dependencies: FR-300, FR-365

### FR-367 {#fr-367 .unlisted .unnumbered}

The Sudden Scatter Detector SHALL count the movement between two consecutive positions of a track that crosses the origin moment or the edge of a window only for the part of its time inside that window.

Associated US: US-037

Direct dependencies: FR-297

### FR-368 {#fr-368 .unlisted .unnumbered}

The Sudden Scatter Detector SHALL calculate a track's speed in the before window as the distance travelled in it, in body heights (FR-297), divided by t_window, and in the after window as the distance travelled in it, in body heights (FR-297), divided by the time the track is in view in it, counting as in view the part of the window before the track's last detection.

Associated US: US-037

Direct dependencies: FR-297, FR-299, FR-367

### FR-369 {#fr-369 .unlisted .unnumbered}

IF the time a member track is in view in the after window is less than 0.5 s, The Sudden Scatter Detector SHALL NOT count that track as moving away.

Associated US: US-037

Direct dependencies: FR-368

### FR-370 {#fr-370 .unlisted .unnumbered}

IF a group has fewer than n_min_group people, the Gathering Detector SHALL NOT judge it, generate an event for it, or count it as starting or continuing a gathering.

Associated US: US-031

Direct dependencies: FR-220, FR-222, FR-234

### FR-371 {#fr-371 .unlisted .unnumbered}

IF the Gathering baseline of a camera and hour of day holds fewer than n_min_baseline groups of at least n_min_group people, the Statistical Anomaly Detector SHALL expose Insufficient baseline for that camera and hour.

Associated US: US-031

Direct dependencies: FR-222

### FR-372 {#fr-372 .unlisted .unnumbered}

WHEN a shorter learning window is saved for a camera, the Gathering Detector SHALL remove the learned days outside the new window from that camera's Gathering baseline.

Associated US: US-032

Direct dependencies: FR-222, FR-241

### FR-373 {#fr-373 .unlisted .unnumbered}

WHEN a change to n_min_group, gathering_percentile, the sensitivity level, n_min_baseline, t_gap, enabled, learning_enabled or a longer learning window is saved for a camera, the Gathering Detector SHALL keep that camera's Gathering baseline.

Associated US: US-032

Direct dependencies: FR-222, FR-241

### FR-374 {#fr-374 .unlisted .unnumbered}

WHEN the operator chooses to save a change in a camera's Gathering settings that starts learning again (FR-284), the UI SHALL ask for confirmation before saving, stating that learning starts again from empty for that camera.

Associated US: US-032

Direct dependencies: FR-244, FR-284

### FR-375 {#fr-375 .unlisted .unnumbered}

WHEN the operator chooses to save a shorter learning window in a camera's Gathering settings, the UI SHALL ask for confirmation before saving, stating that the learned days outside the new window are deleted.

Associated US: US-032

Direct dependencies: FR-244, FR-372

### FR-376 {#fr-376 .unlisted .unnumbered}

The configuration API SHALL return, for each Gathering setting whose change starts learning again (FR-284), a help text that says to set it for the camera's view at installation and to leave it afterwards.

Associated US: US-032

Direct dependencies: FR-239, FR-240

### FR-377 {#fr-377 .unlisted .unnumbered}

The Gathering Detector SHALL treat a person track as present at its last observed position during gaps between the frames in which it is detected, between its first and last detection only and never after it has ended.

Associated US: US-031

Direct dependencies: FR-219

### FR-378 {#fr-378 .unlisted .unnumbered}

WHEN the members of an identified group change, the Gathering Detector SHALL treat the group as a new group.

Associated US: US-031

Direct dependencies: FR-218, FR-222

### FR-379 {#fr-379 .unlisted .unnumbered}

WHEN a shorter learning window is saved for a camera, the Sudden Scatter Detector SHALL remove the learned days outside the new window from that camera's Sudden scatter baseline.

Associated US: US-038

Direct dependencies: FR-305, FR-319

### FR-380 {#fr-380 .unlisted .unnumbered}

WHEN a change to n_min_scatter, scatter_percentile, the sensitivity level, n_min_baseline, enabled or a longer learning window is saved for a camera, the Sudden Scatter Detector SHALL keep that camera's Sudden scatter baseline.

Associated US: US-038

Direct dependencies: FR-305, FR-319

### FR-381 {#fr-381 .unlisted .unnumbered}

WHEN the operator chooses to save a change in a camera's Sudden scatter settings that starts learning again (FR-324), the UI SHALL ask for confirmation before saving, stating that learning starts again from empty for that camera.

Associated US: US-038

Direct dependencies: FR-324, FR-325

### FR-382 {#fr-382 .unlisted .unnumbered}

WHEN the operator chooses to save a shorter learning window in a camera's Sudden scatter settings, the UI SHALL ask for confirmation before saving, stating that the learned days outside the new window are deleted.

Associated US: US-038

Direct dependencies: FR-325, FR-379

### FR-383 {#fr-383 .unlisted .unnumbered}

The configuration API SHALL return, for each Sudden scatter setting whose change starts learning again (FR-324), a help text that says to set it for the camera's view at installation and to leave it afterwards.

Associated US: US-038

Direct dependencies: FR-317, FR-318

### FR-387 {#fr-387 .unlisted .unnumbered}

WHILE the Event List is open, the UI SHALL allow the operator to select Statistical or Rule-based as the detection-method filter. With no detection-method filter applied, the UI SHALL display detections from both methods as separate rows, subject to the other active filters. There SHALL be no separate both-methods option.

Associated US: US-042

Direct dependencies: FR-035

### FR-389 {#fr-389 .unlisted .unnumbered}

WHEN the operator clears only the detection-method filter in the Event List, the UI SHALL remove that restriction while preserving the other active filter criteria and display the detections matching those remaining criteria.

Associated US: US-042

Direct dependencies: FR-039, FR-387

### FR-390 {#fr-390 .unlisted .unnumbered}

WHEN baseline data is requested for a selected camera, detector and local hour, the baseline API SHALL return the applicable baseline distributions with sample counts, measurement units, baseline identifier, readiness status and the information needed to display the detector’s value-based detection conditions.

Associated US: US-045

Direct dependencies: FR-184, FR-198, FR-255, FR-305, FR-306

### FR-391 {#fr-391 .unlisted .unnumbered}

WHEN the operator views the Sudden scatter baseline, the UI SHALL display separate histograms for the size value and speed value defined by FR-302, using baseline samples from candidates with at least the selected n_min_scatter member tracks.

Associated US: US-045

Direct dependencies: FR-390, FR-302, FR-305, FR-306

### FR-392 {#fr-392 .unlisted .unnumbered}

WHEN the operator views the Overcrowding baseline, the UI SHALL display the distribution of person counts from the valid occupancy observations included in that baseline, including zero-count observations.

Associated US: US-045

Direct dependencies: FR-390, FR-252, FR-254, FR-255

### FR-393 {#fr-393 .unlisted .unnumbered}

WHEN the operator views the Camera obstruction baseline, the UI SHALL display the distribution of distinct-track counts from the complete healthy observation windows included in that baseline, including zero-count windows, and identify the applicable window duration.

Associated US: US-045

Direct dependencies: FR-390, FR-197, FR-198

### FR-394 {#fr-394 .unlisted .unnumbered}

WHILE displaying a Sudden scatter, Overcrowding or Camera obstruction baseline histogram, the UI SHALL label the horizontal axis with the measured quantity and its unit, label the vertical axis with the number of baseline samples (as samples, intervals or windows) and use integer frequency tick labels.

Associated US: US-045

Direct dependencies: FR-391, FR-392, FR-393

### FR-395 {#fr-395 .unlisted .unnumbered}

WHEN a ready baseline is displayed, the UI SHALL indicate the values satisfying the detector’s value-based detection conditions, using the same comparisons and applicable settings as the detector.

Associated US: US-045

Direct dependencies: FR-390, FR-199, FR-257, FR-306, FR-307

### FR-396 {#fr-396 .unlisted .unnumbered}

WHILE displaying detection conditions in a baseline view, the UI SHALL explain the additional conditions required to generate an event, including confirmation windows or minimum qualifying track counts where applicable.

Associated US: US-045

Direct dependencies: FR-395, FR-199, FR-258, FR-307

### FR-397 {#fr-397 .unlisted .unnumbered}

IF detection is unavailable because the baseline is insufficient, expected activity is too low or the detector is disabled, the UI SHALL display available baseline samples and the reason for the inactive state without highlighting values as currently eligible to generate an event.

Associated US: US-045

Direct dependencies: FR-390, FR-395, FR-201, FR-256, FR-308

### FR-398 {#fr-398 .unlisted .unnumbered}

WHEN baseline data is loading, absent or cannot be retrieved, the UI SHALL display distinct Loading, No baseline data or Unable to load baseline states rather than present missing data as a zero-valued baseline.

Associated US: US-045

Direct dependencies: FR-390

### FR-399 {#fr-399 .unlisted .unnumbered}

WHILE displaying a baseline histogram, the UI SHALL distinguish detection conditions using text, markers or patterns in addition to colour.

Associated US: US-045

Direct dependencies: FR-394, FR-395

### FR-400 {#fr-400 .unlisted .unnumbered}

WHEN visual camera monitoring is enabled or an operator-requested calibration is active for a camera on the lab computer or the deployed system (staging), the visual check SHALL sample one frame from the newest completed live video-buffer segment through its index every 2 seconds, decoding the frame only in memory and processing each segment at most once.

Associated US: US-046

Direct dependencies: SC-006, IF-003, ADR 0024

### FR-401 {#fr-401 .unlisted .unnumbered}

WHEN a camera has no valid numeric reference, the visual check SHALL build its reference from 15 distinct valid samples of the clear camera view, reduced in memory to 64 × 36 greyscale pixels and divided into 4 × 3 regions. A neighbouring pixel pair SHALL qualify as an edge when its brightness difference is at least 24 on the 0–255 scale; its numeric position SHALL enter the reference when it qualifies in at least 12 of the 15 samples. A region SHALL be usable when it contains at least 12 reference pairs, and the reference SHALL be ready only when at least six regions are usable. The check SHALL expose Calibrating or Insufficient reference until a ready reference is available and SHALL generate no visual event before then.

Associated US: US-046

Direct dependencies: FR-400, SC-001, ADR 0024

### FR-402 {#fr-402 .unlisted .unnumbered}

WHEN a valid sample is compared with a ready reference, the visual check SHALL classify it as blocked if at least two-thirds of the usable regions have lost more than half of their reference edge pairs; otherwise it SHALL classify the sample as not blocked. Equality at one-half region loss SHALL NOT qualify that region as changed.

Associated US: US-046

Direct dependencies: FR-401

### FR-403 {#fr-403 .unlisted .unnumbered}

WHILE configuring a camera in Admin, the UI SHALL provide a separate Blocked camera view Enabled switch and confirmation duration in seconds, saved through GET/PUT /cameras/{camera_id}/rules/blocked_view independently of Camera obstruction settings. The defaults SHALL be disabled and 6 seconds, and the allowed confirmation durations SHALL be whole seconds from 2 to 540 inclusive; defaults, limits, labels and help SHALL come from config/defaults/blocked_view.json.

Associated US: US-046

Direct dependencies: ADR 0016, ADR 0024

### FR-404 {#fr-404 .unlisted .unnumbered}

WHEN Blocked camera view settings are saved, the configuration API SHALL validate their values and version, reject invalid values with field-specific errors, reject a stale version with HTTP 409, and preserve the previously saved settings on rejection; valid settings SHALL be stored atomically in the camera’s blocked_view.json and restored after restart.

Associated US: US-046

Direct dependencies: FR-403, ADR 0016, ADR 0024

### FR-405 {#fr-405 .unlisted .unnumbered}

WHILE visual monitoring is enabled, no visual episode is open and calibration is not in progress, WHEN uninterrupted valid blocked samples span at least the saved confirmation duration from the first blocked sample’s indexed segment start, the visual check SHALL publish one blocked_view event. A valid not-blocked sample SHALL reset pending blocked confirmation.

Associated US: US-046

Direct dependencies: FR-400, FR-402, FR-403, FR-411

### FR-406 {#fr-406 .unlisted .unnumbered}

WHILE a visual episode remains open, the visual check SHALL suppress further blocked_view events for that episode, including after a process restart or a configuration change, using persisted episode state and the shared deterministic event_id for the episode and its configuration version.

Associated US: US-046

Direct dependencies: FR-405, FR-409, ADR 0024

### FR-407 {#fr-407 .unlisted .unnumbered}

WHEN the visual blocked-view condition or the statistical Camera obstruction condition qualifies, the system SHALL publish the corresponding event independently of the other check’s enabled state, baseline readiness, activity level or episode state. IF both conditions qualify, both distinct events SHALL be published.

Associated US: US-046

Direct dependencies: FR-405, FR-199, FR-204, FR-412

### FR-408 {#fr-408 .unlisted .unnumbered}

WHILE a visual episode is open and calibration is not in progress, WHEN three consecutive valid samples are classified as not blocked, the visual check SHALL end that episode and re-arm detection for the next episode. A blocked or missing observation SHALL reset pending recovery. A successful operator-requested calibration under FR-417 SHALL also end an open episode and re-arm detection without requiring those three samples. Ordinary recovery and manual calibration SHALL NOT overwrite the published event or change its event label to Recovered.

Associated US: US-046

Direct dependencies: FR-402, FR-406, FR-417, FR-411

### FR-409 {#fr-409 .unlisted .unnumbered}

WHEN the visual check saves its runtime state, it SHALL atomically persist the numeric references, last processed segments, pending and open episode state and published-event identities in one state file per host. After a restart it SHALL restore that state without taking a new reference solely because of the restart or republishing an already published episode.

Associated US: US-046

Direct dependencies: FR-401, ADR 0024

### FR-410 {#fr-410 .unlisted .unnumbered}

WHILE displaying a camera’s Blocked camera view settings, Admin SHALL provide a Capture new reference button independently of detection-setting changes. WHEN the operator selects it and confirms that the camera view is clear, the visual check SHALL collect 15 fresh distinct valid samples obtained after that confirmation and apply the numeric-reference criteria in FR-401. Manual calibration SHALL be available whether visual detection is enabled or disabled, including while a visual episode is open, without changing the saved detection settings.

Associated US: US-046

Direct dependencies: FR-400, FR-401, FR-403, FR-414, ADR 0024

### FR-411 {#fr-411 .unlisted .unnumbered}

IF a completed video segment is missing, unreadable, already processed or stale, the visual check SHALL treat it as no observation, exclude it from reference learning, reset pending blocked and recovery confirmation, and leave an open episode open. With the 2-second sampling interval, a segment SHALL be stale when its indexed end is more than 4 seconds before the sampling time; a gap of more than 4 seconds between valid sample times SHALL interrupt pending confirmation before the next valid sample is evaluated. No observation SHALL NOT be interpreted as either a blocked or recovered view.

Associated US: US-046

Direct dependencies: FR-400, ADR 0024

### FR-412 {#fr-412 .unlisted .unnumbered}

WHEN a visual event is published, the visual check SHALL append it to blocked_view.rule.jsonl with event_type blocked_view, detector rule, the camera identifier, a shared deterministic event_id, object_track_id, class_type, related_track_id, zone_id and anomaly set to null, and bounding_box {left: 0, top: 0, right: 1, bottom: 1}. event_time SHALL be the indexed start of the segment that supplied the first blocked sample. Attributes SHALL record the confirmation time on the same indexed timeline, configured confirmation duration, usable and changed region counts, per-region loss measurements and reference version; the event SHALL record the applicable configuration version.

Associated US: US-046

Direct dependencies: FR-405, FR-409, FR-143, ADR 0024

### FR-413 {#fr-413 .unlisted .unnumbered}

WHEN a blocked_view event becomes available through the shared event store and notification interfaces, the UI SHALL display it as Blocked camera view with method Rule-based, camera, event time, confirmation time and visual measurements, without requiring a track identifier. The shared clip service SHALL anchor available media to event_time, use the whole-image box without track lookup and retain event metadata when media is unavailable; the event list SHALL offer blocked_view as an event-type filter.

Associated US: US-046

Direct dependencies: FR-412, FR-052, FR-035, FR-037, IF-003, ADR 0024

### FR-414 {#fr-414 .unlisted .unnumbered}

WHILE the visual check processes live video-buffer samples, it SHALL retain only derived numeric measurements and numeric calibration references. It SHALL NOT persist decoded pixel values, sampled images or calibration images, replay saved video, extend buffer retention, or perform object detection, classification or other video analysis.

Associated US: US-046

Direct dependencies: SC-001, SC-006, SC-012, ADR 0024

### FR-415 {#fr-415 .unlisted .unnumbered}

WHEN a camera has no reference or a successful save changes its visual-check settings, the visual check SHALL require a new numeric reference before detecting a new episode. IF an episode is already open, automatic reference capture SHALL wait until that episode ends and retain the previous reference for ordinary recovery. The check SHALL NOT periodically refresh a reference or replace one solely because of a restart.

Associated US: US-046

Direct dependencies: FR-401, FR-404, FR-409, ADR 0024

### FR-416 {#fr-416 .unlisted .unnumbered}

WHILE calibration is in progress, Admin SHALL show Calibrating, video capture and the independent statistical Camera obstruction check SHALL continue, and the visual check SHALL pause new-event generation and ordinary recovery, reset pending blocked and recovery confirmation, and preserve the previous reference and any open episode until the result is known. Calibration samples SHALL NOT count towards blocked or recovery confirmation.

Associated US: US-046

Direct dependencies: FR-409, FR-410, FR-414, ADR 0024

### FR-417 {#fr-417 .unlisted .unnumbered}

IF an operator-requested calibration produces a candidate reference that passes FR-401 validation, the check SHALL atomically replace the previous numeric reference, end any open visual episode and resume monitoring according to its saved Enabled state against the new reference. The previously published event SHALL remain unchanged.

Associated US: US-046

Direct dependencies: FR-401, FR-409, FR-410, FR-416, FR-414, ADR 0024

### FR-418 {#fr-418 .unlisted .unnumbered}

IF an operator-requested calibration produces a candidate reference that fails FR-401 validation, Admin SHALL show Insufficient reference and allow retry, and the check SHALL retain the previous numeric reference when available, leave any open episode open and resume monitoring according to its saved Enabled state with fresh confirmation streaks. With no valid reference, event generation SHALL remain unavailable. The previously published event SHALL remain unchanged.

Associated US: US-046

Direct dependencies: FR-401, FR-409, FR-410, FR-416, FR-414, ADR 0024

### FR-419 {#fr-419 .unlisted .unnumbered}

WHILE displaying Blocked camera view settings, Admin help SHALL instruct the operator to capture a reference while the camera view is clear.

Associated US: US-046

Direct dependencies: FR-403, FR-410

## Retired functional requirements

The following Statistical proximity requirements are retained as history and do not define current implementation or verification obligations. Previously published events remain visible in the event list (FR-035).

### FR-127 {#fr-127 .unlisted .unnumbered}

WHEN two completed person tracks from the same camera contain temporally overlapping observations, the system SHALL calculate the minimum distance between their bounding-box centres across the entire camera view, independently of configured tailgating zones.

Associated US: US-021

Direct dependencies: None

### FR-128 {#fr-128 .unlisted .unnumbered}

WHEN a person-pair proximity observation is available, the Statistical Anomaly Detector SHALL select the available proximity baseline corresponding to the observation's camera and hour of day.

Associated US: US-021

Direct dependencies: FR-127, FR-182

### FR-129 {#fr-129 .unlisted .unnumbered}

WHEN a proximity observation and its corresponding baseline are available, the Statistical Anomaly Detector SHALL calculate the percentile rank of the observed minimum distance relative to that baseline.

Associated US: US-021

Direct dependencies: FR-128

### FR-130 {#fr-130 .unlisted .unnumbered}

IF a proximity observation has a percentile rank at or below the user-configured anomaly threshold, the Statistical Anomaly Detector SHALL identify a statistical proximity anomaly involving the two person tracks.

Associated US: US-021

Direct dependencies: FR-129

### FR-131 {#fr-131 .unlisted .unnumbered}

WHEN a statistical proximity anomaly is identified, the Statistical Anomaly Detector SHALL output the event type, camera ID, both track IDs, event timestamp, measured minimum distance, percentile rank and baseline ID for event storage.

Associated US: US-021

Direct dependencies: FR-130

### FR-135 {#fr-135 .unlisted .unnumbered}

WHEN a system operator configures statistical proximity detection, the Configuration UI SHALL allow the operator to specify the percentile threshold used to identify statistical proximity anomalies for the selected camera.

Associated US: US-021

Direct dependencies: None

### FR-137 {#fr-137 .unlisted .unnumbered}

WHEN a statistical proximity anomaly is available for display, the Operator UI SHALL display a notification showing the camera, timestamp, measured minimum distance and percentile rank of the detected anomaly.

Associated US: US-021

Direct dependencies: FR-131, FR-143

### FR-182 {#fr-182 .unlisted .unnumbered}

WHEN historical person-pair proximity observations are available, the Statistical Baseline Builder SHALL generate and store a statistical baseline of minimum distances between bounding-box centres for each camera and hour of day, making it available for statistical proximity anomaly detection.

Associated US: US-021

Direct dependencies: FR-127

## Non-functional requirements

### NFR-001 {#nfr-001 .unlisted .unnumbered}

WHEN the system receives the track update that first satisfies the wrong-direction event definition, the system SHALL display the corresponding notification within 1 second. On the deployed system, the 1 second is counted from when the deployed system receives the track update.

Associated US: US-001

Direct dependencies: Not specified

### NFR-002 {#nfr-002 .unlisted .unnumbered}

WHEN the system has received both all video required for an event clip and the metadata from which the event is identified, the system SHALL make the clip available for playback in the operator UI within 2 seconds of the later of the two.

Associated US: US-007

Direct dependencies: Not specified

### NFR-003 {#nfr-003 .unlisted .unnumbered}

The system SHALL align video and metadata timestamps with an error of no more than 1 second when selecting event footage.

Associated US: US-007

Direct dependencies: Not specified

### NFR-004 {#nfr-004 .unlisted .unnumbered}

WHILE the agreed single-camera test stream is supplied at its recorded rate for 10 minutes, the system SHALL process every valid track update without dropping updates while providing notifications and event clips.

Associated US: US-001, US-007

Direct dependencies: Not specified

### NFR-005 {#nfr-005 .unlisted .unnumbered}

The system SHALL derive wrong-direction events from track and scene metadata using computation and statistics without executing additional AI models.

Associated US: US-001

Direct dependencies: Not specified

### NFR-006 {#nfr-006 .unlisted .unnumbered}

On the labelled test set, the system SHALL flag at least 90% of scripted wrong-way walks and at most 5% of normal walks. Targets proposed, to confirm with Axis.

Associated US: US-001

Direct dependencies: Not specified

### NFR-007 {#nfr-007 .unlisted .unnumbered}

The Statistical Anomaly Detector SHALL derive all statistical events (direction and Long dwell) and baselines, including learned ones, using computation and statistics, without executing AI models.

Associated US: US-004, US-006, US-014

Direct dependencies: Not specified

### NFR-008 {#nfr-008 .unlisted .unnumbered}

On the labelled test set, the system SHALL flag at least 90% of scripted long stays and at most 5% of normal stays as statistical Long dwell, with hand-built and with learned baselines. Targets proposed, to confirm with Axis.

Associated US: US-004

Direct dependencies: Not specified

### NFR-009 {#nfr-009 .unlisted .unnumbered}

WHEN the Statistical Anomaly Detector receives a completed person track record that it flags, it SHALL score the record within 50 ms and the event SHALL be visible in the operator UI within 5 seconds, also while a baseline rebuild runs.

Associated US: US-001, US-004, US-006

Direct dependencies: Not specified

### NFR-010 {#nfr-010 .unlisted .unnumbered}

The Statistical Anomaly Detector SHALL produce byte-identical baselines, scores and events when run twice on the same records and the same configuration history, including the stored history of baselines with the record each began at, and including learned baselines.

Associated US: US-004, US-006, US-014

Direct dependencies: Not specified

### NFR-011 {#nfr-011 .unlisted .unnumbered}

WHEN a learned baseline rebuild runs for one camera over a 7-day window, it SHALL complete before the next rebuild is due (60 minutes by default), while scoring continues with the baseline in use (ADR 0015).

Associated US: US-014

Direct dependencies: Not specified

### NFR-012 {#nfr-012 .unlisted .unnumbered}

IF a baseline rebuild fails, the Statistical Anomaly Detector SHALL continue scoring with the previous baselines without dropping any track.

Associated US: US-014

Direct dependencies: Not specified

### NFR-013 {#nfr-013 .unlisted .unnumbered}

IF a configuration save is interrupted, the camera's previous configuration file, rule or statistics, SHALL remain complete and valid. Verification SHALL include 20 interrupted saves with no corrupted or partial configuration files.

Associated US: US-005, US-009, US-011, US-015, US-027, US-029, US-032

Direct dependencies: Not specified

### NFR-014 {#nfr-014 .unlisted .unnumbered}

WHEN statistical settings are saved, the configuration API SHALL respond within 1 second. If neither k nor d_min changes, every completed person track record received more than 5 seconds after the save SHALL be scored with the new settings, without restarting the statistical run. If k or d_min changes, the five-second settings-activation deadline SHALL NOT apply: the new settings SHALL apply from the first record read after the direction baseline has been rebuilt, and records processed during the rebuild SHALL continue to use the previous settings and baseline.

Associated US: US-015

Direct dependencies: Not specified

### NFR-015 {#nfr-015 .unlisted .unnumbered}

During a usability test, three participants outside CT3 and without statistics training SHALL each be able to change a camera’s direction or Long dwell sensitivity and one advanced setting, and save the changes without help within 1 minute.

Associated US: US-015

Direct dependencies: Not specified
