# User stories

This chapter describes the operator's goals and the acceptance criteria for each user story. Links to requirements connect those goals to the behaviour specified in the following chapter.

Priority: 1 = core detection and essential operator functions; 2 = configuration and review; 3 = supporting analysis and guidance. Retired stories have no active priority.

Status: Draft = scope or acceptance criteria require confirmation; Approved = ready for implementation; Ongoing = partly implemented or under development; Implemented = available but not fully verified; Verified = acceptance criteria verified; Retired = historical and no longer in scope.

### US-001 Wrong-direction notification {#us-001 .unlisted .unnumbered}

As an operator,
I want to be notified when a person has walked against the intended
direction in a monitored indoor area,
so that I can identify and review the anomaly.

| Field | Value |
|---|---|
| Priority | 1 |
| Status | Verified |
| Linked requirements | [FR-001](03-functional-and-non-functional-requirements.md#fr-001), [FR-002](03-functional-and-non-functional-requirements.md#fr-002), [FR-003](03-functional-and-non-functional-requirements.md#fr-003), [FR-005](03-functional-and-non-functional-requirements.md#fr-005), [FR-007](03-functional-and-non-functional-requirements.md#fr-007), [FR-008](03-functional-and-non-functional-requirements.md#fr-008), [FR-009](03-functional-and-non-functional-requirements.md#fr-009), [FR-010](03-functional-and-non-functional-requirements.md#fr-010), [FR-011](03-functional-and-non-functional-requirements.md#fr-011), [FR-012](03-functional-and-non-functional-requirements.md#fr-012), [FR-013](03-functional-and-non-functional-requirements.md#fr-013), [FR-049](03-functional-and-non-functional-requirements.md#fr-049), [FR-050](03-functional-and-non-functional-requirements.md#fr-050), [FR-109](03-functional-and-non-functional-requirements.md#fr-109), [FR-110](03-functional-and-non-functional-requirements.md#fr-110), [FR-113](03-functional-and-non-functional-requirements.md#fr-113), [FR-114](03-functional-and-non-functional-requirements.md#fr-114), [FR-183](03-functional-and-non-functional-requirements.md#fr-183), [FR-249](03-functional-and-non-functional-requirements.md#fr-249), [NFR-001](03-functional-and-non-functional-requirements.md#nfr-001), [NFR-004](03-functional-and-non-functional-requirements.md#nfr-004), [NFR-005](03-functional-and-non-functional-requirements.md#nfr-005), [NFR-006](03-functional-and-non-functional-requirements.md#nfr-006), [NFR-009](03-functional-and-non-functional-requirements.md#nfr-009) |

**Acceptance criteria**

1. GIVEN a person-track that moves against the intended direction in a
   monitored indoor area, WHEN the track is processed, THEN a
   wrong-direction event for that track is shown in the operator UI.

### US-002 Filter events {#us-002 .unlisted .unnumbered}

As an operator,
I want to filter detected events by camera, time interval, event type and detection method,
so that I can find relevant incidents without watching video manually.

| Field | Value |
|---|---|
| Priority | 2 |
| Status | Verified |
| Linked requirements | [FR-035](03-functional-and-non-functional-requirements.md#fr-035), [FR-036](03-functional-and-non-functional-requirements.md#fr-036), [FR-037](03-functional-and-non-functional-requirements.md#fr-037), [FR-038](03-functional-and-non-functional-requirements.md#fr-038), [FR-039](03-functional-and-non-functional-requirements.md#fr-039), [FR-040](03-functional-and-non-functional-requirements.md#fr-040), [FR-048](03-functional-and-non-functional-requirements.md#fr-048), [FR-065](03-functional-and-non-functional-requirements.md#fr-065), [FR-067](03-functional-and-non-functional-requirements.md#fr-067), [FR-159](03-functional-and-non-functional-requirements.md#fr-159), [FR-160](03-functional-and-non-functional-requirements.md#fr-160), [FR-215](03-functional-and-non-functional-requirements.md#fr-215) |

**Acceptance criteria**

1. GIVEN stored events from several cameras, times, event types and detector methods, WHEN the operator filters on a camera, a time interval, an event type and one detector method, THEN exactly the events matching all selected filters are shown.

2. GIVEN any available event type, WHEN the operator selects Statistical or Rule-based as the detector filter, THEN the filter applies to that event type and remains combined with the other active filters; it is not limited to Long dwell (FR-067).

### US-003 Open a detected event {#us-003 .unlisted .unnumbered}

As an operator,
I want to open a detected event and see its timestamp, event type, details and available snapshot,
so that I can judge for myself if it needs any follow-up.

| Field | Value |
|---|---|
| Priority | 1 |
| Status | Verified |
| Linked requirements | [FR-041](03-functional-and-non-functional-requirements.md#fr-041), [FR-042](03-functional-and-non-functional-requirements.md#fr-042), [FR-043](03-functional-and-non-functional-requirements.md#fr-043), [FR-044](03-functional-and-non-functional-requirements.md#fr-044), [FR-052](03-functional-and-non-functional-requirements.md#fr-052), [FR-212](03-functional-and-non-functional-requirements.md#fr-212), [FR-214](03-functional-and-non-functional-requirements.md#fr-214), [FR-216](03-functional-and-non-functional-requirements.md#fr-216) |

**Acceptance criteria**

1. GIVEN a stored event, WHEN the operator opens it, THEN its timestamp, event type and event details are shown, together with its snapshot when available. Missing or pending media does not hide the event metadata.

### US-004 Long-dwell notification {#us-004 .unlisted .unnumbered}

As an operator,
I want to be notified when a person stays in a monitored area significantly longer than is normal for that camera and time of day,
so that I can review the possible loitering.

| Field | Value |
|---|---|
| Priority | 1 |
| Status | Verified |
| Linked requirements | [FR-053](03-functional-and-non-functional-requirements.md#fr-053), [FR-054](03-functional-and-non-functional-requirements.md#fr-054), [FR-055](03-functional-and-non-functional-requirements.md#fr-055), [FR-056](03-functional-and-non-functional-requirements.md#fr-056), [FR-057](03-functional-and-non-functional-requirements.md#fr-057), [FR-058](03-functional-and-non-functional-requirements.md#fr-058), [FR-059](03-functional-and-non-functional-requirements.md#fr-059), [FR-060](03-functional-and-non-functional-requirements.md#fr-060), [FR-061](03-functional-and-non-functional-requirements.md#fr-061), [FR-062](03-functional-and-non-functional-requirements.md#fr-062), [FR-063](03-functional-and-non-functional-requirements.md#fr-063), [FR-064](03-functional-and-non-functional-requirements.md#fr-064), [FR-065](03-functional-and-non-functional-requirements.md#fr-065), [FR-066](03-functional-and-non-functional-requirements.md#fr-066), [FR-067](03-functional-and-non-functional-requirements.md#fr-067), [FR-068](03-functional-and-non-functional-requirements.md#fr-068), [FR-076](03-functional-and-non-functional-requirements.md#fr-076), [FR-085](03-functional-and-non-functional-requirements.md#fr-085), [FR-116](03-functional-and-non-functional-requirements.md#fr-116), [NFR-007](03-functional-and-non-functional-requirements.md#nfr-007), [NFR-008](03-functional-and-non-functional-requirements.md#nfr-008), [NFR-009](03-functional-and-non-functional-requirements.md#nfr-009), [NFR-010](03-functional-and-non-functional-requirements.md#nfr-010) |

**Acceptance criteria**

1. GIVEN a sufficient dwell-time baseline for a camera and applicable time of day, WHEN a completed person track exceeds the applicable statistical Long dwell threshold, THEN a Long dwell event is flagged and shown in the operator UI.

### US-005 Configure unintended directions {#us-005 .unlisted .unnumbered}

As an operator,
I want to manually define which directions are not intended for movement,
so that the operator can identify anomalies dynamically.

| Field | Value |
|---|---|
| Priority | 2 |
| Status | Verified |
| Linked requirements | [FR-001](03-functional-and-non-functional-requirements.md#fr-001), [FR-003](03-functional-and-non-functional-requirements.md#fr-003), [FR-032](03-functional-and-non-functional-requirements.md#fr-032), [FR-034](03-functional-and-non-functional-requirements.md#fr-034), [FR-048](03-functional-and-non-functional-requirements.md#fr-048), [FR-093](03-functional-and-non-functional-requirements.md#fr-093), [FR-103](03-functional-and-non-functional-requirements.md#fr-103), [FR-104](03-functional-and-non-functional-requirements.md#fr-104), [FR-105](03-functional-and-non-functional-requirements.md#fr-105), [FR-106](03-functional-and-non-functional-requirements.md#fr-106), [FR-107](03-functional-and-non-functional-requirements.md#fr-107), [FR-108](03-functional-and-non-functional-requirements.md#fr-108), [FR-109](03-functional-and-non-functional-requirements.md#fr-109), [FR-110](03-functional-and-non-functional-requirements.md#fr-110), [FR-117](03-functional-and-non-functional-requirements.md#fr-117), [FR-118](03-functional-and-non-functional-requirements.md#fr-118), [NFR-013](03-functional-and-non-functional-requirements.md#nfr-013) |

**Acceptance criteria**

1. GIVEN an incorrect direction of movement has been configured in the system,
   WHEN a person-track moves in that configured direction, 
   THEN a wrong-direction event for that track is shown in the operator UI.

### US-006 Unusual behaviour highlighting {#us-006 .unlisted .unnumbered}

As an operator,
I want unusual behaviour to be highlighted,
so that I can identify events that may require further investigation.

| Field | Value |
|---|---|
| Priority | 1 |
| Status | Verified |
| Linked requirements | [FR-004](03-functional-and-non-functional-requirements.md#fr-004), [FR-014](03-functional-and-non-functional-requirements.md#fr-014), [FR-015](03-functional-and-non-functional-requirements.md#fr-015), [FR-016](03-functional-and-non-functional-requirements.md#fr-016), [FR-017](03-functional-and-non-functional-requirements.md#fr-017), [FR-018](03-functional-and-non-functional-requirements.md#fr-018), [FR-050](03-functional-and-non-functional-requirements.md#fr-050), [NFR-007](03-functional-and-non-functional-requirements.md#nfr-007), [NFR-009](03-functional-and-non-functional-requirements.md#nfr-009), [NFR-010](03-functional-and-non-functional-requirements.md#nfr-010) |

**Acceptance criteria**

1. GIVEN a statistical baseline for a camera and time of day,\
   WHEN an event significantly differs from the baseline,\
   THEN the event is flagged as unusual in the operator UI.

### US-007 Event video playback {#us-007 .unlisted .unnumbered}

As an operator,
I want to watch the video from when a detected event occurred,
so that I can see what actually happened.

| Field | Value |
|---|---|
| Priority | 2 |
| Status | Verified |
| Linked requirements | [FR-216](03-functional-and-non-functional-requirements.md#fr-216), [FR-249](03-functional-and-non-functional-requirements.md#fr-249), [NFR-002](03-functional-and-non-functional-requirements.md#nfr-002), [NFR-003](03-functional-and-non-functional-requirements.md#nfr-003), [NFR-004](03-functional-and-non-functional-requirements.md#nfr-004) |

**Acceptance criteria**

1. GIVEN a stored event with a matching video recording,\
   WHEN the operator opens the event,\
   THEN the video from the time of the event is shown.

### US-008 Mark event as reviewed {#us-008 .unlisted .unnumbered}

As an operator,
I want to mark an event as reviewed,
so that I know which events still need my attention.

| Field | Value |
|---|---|
| Priority | 2 |
| Status | Verified |
| Linked requirements | [FR-045](03-functional-and-non-functional-requirements.md#fr-045), [FR-046](03-functional-and-non-functional-requirements.md#fr-046), [FR-047](03-functional-and-non-functional-requirements.md#fr-047), [FR-051](03-functional-and-non-functional-requirements.md#fr-051), [FR-161](03-functional-and-non-functional-requirements.md#fr-161), [FR-217](03-functional-and-non-functional-requirements.md#fr-217) |

**Acceptance criteria**

1. GIVEN an event shown in the operator UI,\
   WHEN the operator marks it as reviewed,\
   THEN the event is shown as reviewed.

2. GIVEN an event is marked as reviewed, WHEN the page is reloaded or the system restarts, THEN the saved reviewed status is retained and displayed (FR-051).

### US-009 Forbidden zone configuration and detection {#us-009 .unlisted .unnumbered}

As an operator,
I want to configure Forbidden Cells for a camera and have person observations checked against them as frames arrive,
so that operators are notified when a person has visited a restricted area.

| Field | Value |
|---|---|
| Priority | 1 |
| Status | Verified |
| Linked requirements | [FR-050](03-functional-and-non-functional-requirements.md#fr-050), [FR-103](03-functional-and-non-functional-requirements.md#fr-103), [FR-104](03-functional-and-non-functional-requirements.md#fr-104), [FR-105](03-functional-and-non-functional-requirements.md#fr-105), [FR-106](03-functional-and-non-functional-requirements.md#fr-106), [FR-107](03-functional-and-non-functional-requirements.md#fr-107), [FR-108](03-functional-and-non-functional-requirements.md#fr-108), [FR-109](03-functional-and-non-functional-requirements.md#fr-109), [FR-111](03-functional-and-non-functional-requirements.md#fr-111), [FR-113](03-functional-and-non-functional-requirements.md#fr-113), [FR-114](03-functional-and-non-functional-requirements.md#fr-114), [FR-117](03-functional-and-non-functional-requirements.md#fr-117), [FR-118](03-functional-and-non-functional-requirements.md#fr-118), [NFR-013](03-functional-and-non-functional-requirements.md#nfr-013) |

**Acceptance criteria**

1. GIVEN a camera,\
   WHEN I save Forbidden Cells and a grid resolution,\
   THEN they are stored independently of the Wrong-direction and Long dwell configurations.

2. GIVEN a saved configuration,\
   WHEN I reopen the configuration,\
   THEN its saved settings are shown.

3. GIVEN an enabled Forbidden zone rule,\
   WHEN a person observation first has its bounding-box centre inside a Forbidden Cell,\
   THEN a corresponding event notification is displayed, even if the same track triggers another event type.

### US-011 Manual Long dwell configuration and detection {#us-011 .unlisted .unnumbered}

As an operator,
I want to configure a maximum permitted time in a camera’s entire view and have person observations checked against it as frames arrive,
so that operators are notified when a person stays longer than permitted.

| Field | Value |
|---|---|
| Priority | 1 |
| Status | Verified |
| Linked requirements | [FR-050](03-functional-and-non-functional-requirements.md#fr-050), [FR-068](03-functional-and-non-functional-requirements.md#fr-068), [FR-103](03-functional-and-non-functional-requirements.md#fr-103), [FR-105](03-functional-and-non-functional-requirements.md#fr-105), [FR-106](03-functional-and-non-functional-requirements.md#fr-106), [FR-107](03-functional-and-non-functional-requirements.md#fr-107), [FR-108](03-functional-and-non-functional-requirements.md#fr-108), [FR-109](03-functional-and-non-functional-requirements.md#fr-109), [FR-112](03-functional-and-non-functional-requirements.md#fr-112), [FR-113](03-functional-and-non-functional-requirements.md#fr-113), [FR-114](03-functional-and-non-functional-requirements.md#fr-114), [FR-117](03-functional-and-non-functional-requirements.md#fr-117), [FR-118](03-functional-and-non-functional-requirements.md#fr-118), [NFR-013](03-functional-and-non-functional-requirements.md#nfr-013) |

**Acceptance criteria**

1. GIVEN a camera,\
   WHEN I save a valid time in minutes and seconds,\
   THEN the equivalent limit is stored independently of the Wrong-direction and Forbidden zone configurations.

2. GIVEN a saved limit,\
   WHEN the time since the first person observation strictly exceeds it under the continuity rules in FR-112,\
   THEN a corresponding event notification is displayed. A duration equal to or below the limit does not trigger a manual Long dwell event.

### US-013 Select detector settings per camera {#us-013 .unlisted .unnumbered}

As an operator,
I want to select which detector settings I edit for a camera,
so that I can configure rule-based and statistical detection separately.

| Field | Value |
|---|---|
| Priority | 2 |
| Status | Verified |
| Linked requirements | [FR-097](03-functional-and-non-functional-requirements.md#fr-097), [FR-103](03-functional-and-non-functional-requirements.md#fr-103), [FR-115](03-functional-and-non-functional-requirements.md#fr-115) |

**Acceptance criteria**

1. GIVEN a selected camera and event type,\
   WHEN the operator selects an available rule-based or statistical settings panel,\
   THEN the UI displays the settings for that camera, event type and detector.

2. GIVEN detectors configured for a camera,\
   WHEN the operator switches between settings panels without saving changes,\
   THEN that switch does not change which detectors are enabled or which saved configurations they use.

3. GIVEN an event type supported only by rule-based detection,\
   WHEN the operator selects that event type,\
   THEN only its applicable rule-based settings are offered.

**Detection scope:** Selecting a settings panel does not select an exclusive active detector. Rule-based and statistical detectors can operate concurrently according to their respective saved configurations.

### US-014 Direction and Long dwell baseline learning {#us-014 .unlisted .unnumbered}

As an operator,
I want a camera's statistical direction and Long dwell baselines to update automatically from its scored completed person tracks,
so that detection adapts to how each area is actually used, without baselines being built by hand.

| Field | Value |
|---|---|
| Priority | 1 |
| Status | Verified |
| Linked requirements | [FR-015](03-functional-and-non-functional-requirements.md#fr-015), [FR-069](03-functional-and-non-functional-requirements.md#fr-069), [FR-070](03-functional-and-non-functional-requirements.md#fr-070), [FR-072](03-functional-and-non-functional-requirements.md#fr-072), [FR-073](03-functional-and-non-functional-requirements.md#fr-073), [FR-074](03-functional-and-non-functional-requirements.md#fr-074), [FR-075](03-functional-and-non-functional-requirements.md#fr-075), [FR-077](03-functional-and-non-functional-requirements.md#fr-077), [FR-078](03-functional-and-non-functional-requirements.md#fr-078), [FR-079](03-functional-and-non-functional-requirements.md#fr-079), [FR-081](03-functional-and-non-functional-requirements.md#fr-081), [FR-083](03-functional-and-non-functional-requirements.md#fr-083), [FR-084](03-functional-and-non-functional-requirements.md#fr-084), [FR-085](03-functional-and-non-functional-requirements.md#fr-085), [FR-362](03-functional-and-non-functional-requirements.md#fr-362), [NFR-007](03-functional-and-non-functional-requirements.md#nfr-007), [NFR-010](03-functional-and-non-functional-requirements.md#nfr-010), [NFR-011](03-functional-and-non-functional-requirements.md#nfr-011), [NFR-012](03-functional-and-non-functional-requirements.md#nfr-012) |

**Acceptance criteria**

1. GIVEN learning is enabled for a camera, WHEN a completed person track is eligible for scoring for statistical direction or Long dwell under that detector's requirements, THEN it is included in that detector's baseline at the next applicable update if its end_time is within the learning window, whether or not it produced a statistical event or rule violation. Subsequent scores record the new baseline version. Direction samples also meet the displacement condition in FR-015.

2. GIVEN learning is disabled for a camera, WHEN completed person tracks are scored for statistical direction or Long dwell, THEN those two baselines remain unchanged.

3. GIVEN a rebuilt direction or Long dwell baseline contains fewer than N_min tracks and the previous baseline for that feature has at least N_min tracks, WHEN the rebuild completes, THEN the previous baseline remains in use and the insufficient rebuild is logged (FR-074).

4. GIVEN a rebuilt baseline contains fewer than N_min tracks and the previous baseline is also below N_min or does not exist, WHEN the rebuild completes, THEN the rebuilt baseline is used instead and the insufficient rebuild is logged. Event generation remains subject to the applicable baseline-readiness requirements (FR-074).

### US-015 Statistical parameter configuration {#us-015 .unlisted .unnumbered}

As an operator,
I want to view and change the statistical detection settings for each camera in the UI,
so that I can tune how sensitive statistical detection is without editing configuration files.

| Field | Value |
|---|---|
| Priority | 2 |
| Status | Verified |
| Linked requirements | [FR-019](03-functional-and-non-functional-requirements.md#fr-019), [FR-076](03-functional-and-non-functional-requirements.md#fr-076), [FR-086](03-functional-and-non-functional-requirements.md#fr-086), [FR-087](03-functional-and-non-functional-requirements.md#fr-087), [FR-088](03-functional-and-non-functional-requirements.md#fr-088), [FR-089](03-functional-and-non-functional-requirements.md#fr-089), [FR-090](03-functional-and-non-functional-requirements.md#fr-090), [FR-091](03-functional-and-non-functional-requirements.md#fr-091), [FR-092](03-functional-and-non-functional-requirements.md#fr-092), [FR-093](03-functional-and-non-functional-requirements.md#fr-093), [FR-094](03-functional-and-non-functional-requirements.md#fr-094), [FR-095](03-functional-and-non-functional-requirements.md#fr-095), [FR-096](03-functional-and-non-functional-requirements.md#fr-096), [FR-097](03-functional-and-non-functional-requirements.md#fr-097), [FR-098](03-functional-and-non-functional-requirements.md#fr-098), [FR-099](03-functional-and-non-functional-requirements.md#fr-099), [FR-100](03-functional-and-non-functional-requirements.md#fr-100), [FR-101](03-functional-and-non-functional-requirements.md#fr-101), [FR-102](03-functional-and-non-functional-requirements.md#fr-102), [FR-115](03-functional-and-non-functional-requirements.md#fr-115), [FR-116](03-functional-and-non-functional-requirements.md#fr-116), [FR-119](03-functional-and-non-functional-requirements.md#fr-119), [FR-120](03-functional-and-non-functional-requirements.md#fr-120), [FR-184](03-functional-and-non-functional-requirements.md#fr-184), [FR-362](03-functional-and-non-functional-requirements.md#fr-362), [NFR-013](03-functional-and-non-functional-requirements.md#nfr-013), [NFR-014](03-functional-and-non-functional-requirements.md#nfr-014), [NFR-015](03-functional-and-non-functional-requirements.md#nfr-015) |

**Acceptance criteria**

1. GIVEN a camera with saved statistical settings,\
   WHEN the operator selects a sensitivity level for statistical direction or statistical Long dwell and saves,\
   THEN that detector's threshold is stored as a new configuration version, the other detector's threshold is unchanged, and subsequent observations are evaluated with the saved settings as specified by the detector requirements.

2. GIVEN the advanced settings,\
   WHEN the operator enters a valid custom value for one detector and saves,\
   THEN that value is used and that detector's level is shown as "Custom".

3. GIVEN a value outside its allowed range,\
   WHEN the operator saves,\
   THEN the save is rejected without changing the saved settings and the invalid input is identified.

### US-017 Unavailable camera notification {#us-017 .unlisted .unnumbered}

As an operator,
I want to see a notification box in the event view with the currently unavailable cameras,
so that I can determine whether the absence of event flagging is caused by a lack of anomalies or missing data input.

| Field | Value |
|---|---|
| Priority | 1 |
| Status | Verified |
| Linked requirements | [FR-049](03-functional-and-non-functional-requirements.md#fr-049), [FR-141](03-functional-and-non-functional-requirements.md#fr-141) |

**Acceptance criteria**

1. GIVEN a configured camera, WHEN its camera connection is lost or its video stream stops, THEN the event UI identifies that camera as not delivering data (FR-049).

2. GIVEN a configured camera's frame-by-frame metadata stream stops, WHEN its delivery status is shown in the event UI, THEN the UI identifies the affected camera's frame delivery as unavailable (FR-141).

3. GIVEN a camera whose input delivery is healthy, WHEN no events are detected or healthy frame messages contain no objects, THEN that absence alone does not cause the camera to be shown as unavailable.

### US-018 Man down detection {#us-018 .unlisted .unnumbered}

As an operator,
I want to be notified when a tracked person changes from a confirmed upright state to a confirmed lying state,
so that I can review a possible man-down incident.

| Field | Value |
|---|---|
| Priority | 1 |
| Status | Verified |
| Linked requirements | [FR-138](03-functional-and-non-functional-requirements.md#fr-138), [FR-139](03-functional-and-non-functional-requirements.md#fr-139), [FR-140](03-functional-and-non-functional-requirements.md#fr-140), [FR-142](03-functional-and-non-functional-requirements.md#fr-142), [FR-143](03-functional-and-non-functional-requirements.md#fr-143), [FR-162](03-functional-and-non-functional-requirements.md#fr-162), [FR-163](03-functional-and-non-functional-requirements.md#fr-163), [FR-164](03-functional-and-non-functional-requirements.md#fr-164), [FR-165](03-functional-and-non-functional-requirements.md#fr-165), [FR-166](03-functional-and-non-functional-requirements.md#fr-166), [FR-167](03-functional-and-non-functional-requirements.md#fr-167), [FR-168](03-functional-and-non-functional-requirements.md#fr-168), [FR-169](03-functional-and-non-functional-requirements.md#fr-169), [FR-170](03-functional-and-non-functional-requirements.md#fr-170), [FR-171](03-functional-and-non-functional-requirements.md#fr-171), [FR-172](03-functional-and-non-functional-requirements.md#fr-172), [FR-173](03-functional-and-non-functional-requirements.md#fr-173), [FR-174](03-functional-and-non-functional-requirements.md#fr-174) |

**Acceptance criteria**

1. GIVEN Man down detection is enabled for a camera and a person track has a confirmed upright state,\
   WHEN the same track subsequently reaches a confirmed lying state,\
   THEN one Man down event is generated without waiting for the track to end.

2. GIVEN no preceding confirmed upright state,\
   THEN no Man down event is generated.

### US-019 Tailgating configuration {#us-019 .unlisted .unnumbered}

As an operator,
I want to configure source cells (A), destination cells (B) and minimum and maximum passage intervals for Tailgating per camera,
so that I can define which passage and following interval should be monitored.

| Field | Value |
|---|---|
| Priority | 2 |
| Status | Verified |
| Linked requirements | [FR-122](03-functional-and-non-functional-requirements.md#fr-122), [FR-123](03-functional-and-non-functional-requirements.md#fr-123), [FR-132](03-functional-and-non-functional-requirements.md#fr-132), [FR-133](03-functional-and-non-functional-requirements.md#fr-133), [FR-134](03-functional-and-non-functional-requirements.md#fr-134), [FR-285](03-functional-and-non-functional-requirements.md#fr-285) |

**Acceptance criteria**

1. GIVEN a selected camera, WHEN the operator saves a valid Tailgating configuration, THEN its grid resolution, source cells A, destination cells B, minimum and maximum passage intervals in seconds, and enabled status are stored for that camera and restored when reopened or after restart.

2. GIVEN a missing, non-numeric or out-of-range passage interval, or min_delta greater than max_delta, WHEN the operator attempts to save, THEN the invalid fields are identified and the previous saved configuration remains unchanged. Valid passage intervals satisfy 0 <= min_delta <= max_delta <= 60 seconds, as defined in config/defaults/tailgating.json.

### US-020 Tailgating detection {#us-020 .unlisted .unnumbered}

As an operator,
I want to be notified when one person follows another through a configured A-to-B passage within the configured time interval,
so that I can identify and review potential tailgating incidents.

| Field | Value |
|---|---|
| Priority | 1 |
| Status | Verified |
| Linked requirements | [FR-124](03-functional-and-non-functional-requirements.md#fr-124), [FR-125](03-functional-and-non-functional-requirements.md#fr-125), [FR-126](03-functional-and-non-functional-requirements.md#fr-126), [FR-136](03-functional-and-non-functional-requirements.md#fr-136), [FR-143](03-functional-and-non-functional-requirements.md#fr-143) |

**Acceptance criteria**

1. GIVEN Tailgating is enabled and two different person tracks have passed through the same configured A-to-B passage on the same camera, WHEN the follower's passage occurs after the leader's by a positive time difference within the inclusive minimum and maximum passage interval, THEN exactly one potential Tailgating event is generated for the follower passage, even if multiple leaders qualify or the tracks do not overlap in time.

2. GIVEN a Tailgating event, WHEN it is published, THEN it identifies the follower, qualifying leader and passage interval, using the follower's passage time and bounding box as specified by FR-126.

### US-022 Technical-term explanations {#us-022 .unlisted .unnumbered}

As an operator,
I want to open explanations of technical terms in the UI,
so that I can understand the available settings and make informed configuration choices.

| Field | Value |
|---|---|
| Priority | 3 |
| Status | Verified |
| Linked requirements | [FR-195](03-functional-and-non-functional-requirements.md#fr-195), [FR-207](03-functional-and-non-functional-requirements.md#fr-207) |

**Acceptance criteria**

1. GIVEN a technical term with an information icon,\
   WHEN the operator activates the icon,\
   THEN an explanation of the term is displayed. WHEN the operator closes the explanation,\
   THEN the current configuration inputs remain unchanged.

### US-023 Man down configuration {#us-023 .unlisted .unnumbered}

As an operator,
I want to configure Man down detection separately for each camera,
so that I can adapt detection to the camera view.

| Field | Value |
|---|---|
| Priority | 2 |
| Status | Verified |
| Linked requirements | [FR-142](03-functional-and-non-functional-requirements.md#fr-142), [FR-144](03-functional-and-non-functional-requirements.md#fr-144), [FR-145](03-functional-and-non-functional-requirements.md#fr-145), [FR-146](03-functional-and-non-functional-requirements.md#fr-146), [FR-147](03-functional-and-non-functional-requirements.md#fr-147), [FR-148](03-functional-and-non-functional-requirements.md#fr-148), [FR-149](03-functional-and-non-functional-requirements.md#fr-149), [FR-150](03-functional-and-non-functional-requirements.md#fr-150), [FR-151](03-functional-and-non-functional-requirements.md#fr-151), [FR-152](03-functional-and-non-functional-requirements.md#fr-152), [FR-153](03-functional-and-non-functional-requirements.md#fr-153), [FR-176](03-functional-and-non-functional-requirements.md#fr-176), [FR-177](03-functional-and-non-functional-requirements.md#fr-177), [FR-178](03-functional-and-non-functional-requirements.md#fr-178), [FR-179](03-functional-and-non-functional-requirements.md#fr-179), [FR-180](03-functional-and-non-functional-requirements.md#fr-180), [FR-181](03-functional-and-non-functional-requirements.md#fr-181) |

**Acceptance criteria**

1. GIVEN a selected camera,\
   WHEN I open Man down configuration,\
   THEN its saved settings are displayed. WHEN I save valid changes,\
   THEN they are stored for that camera. WHEN I submit invalid values,\
   THEN the save is rejected and the invalid fields are identified.

### US-024 Man down event review {#us-024 .unlisted .unnumbered}

As an operator,
I want to find and review Man down events in the event UI,
so that I can assess the incident and record that it has been reviewed.

| Field | Value |
|---|---|
| Priority | 2 |
| Status | Verified |
| Linked requirements | [FR-143](03-functional-and-non-functional-requirements.md#fr-143), [FR-154](03-functional-and-non-functional-requirements.md#fr-154), [FR-155](03-functional-and-non-functional-requirements.md#fr-155), [FR-156](03-functional-and-non-functional-requirements.md#fr-156), [FR-157](03-functional-and-non-functional-requirements.md#fr-157), [FR-158](03-functional-and-non-functional-requirements.md#fr-158), [FR-159](03-functional-and-non-functional-requirements.md#fr-159), [FR-160](03-functional-and-non-functional-requirements.md#fr-160), [FR-161](03-functional-and-non-functional-requirements.md#fr-161), [FR-174](03-functional-and-non-functional-requirements.md#fr-174), [FR-175](03-functional-and-non-functional-requirements.md#fr-175) |

**Acceptance criteria**

1. GIVEN a generated Man down event, WHEN it becomes available to the UI, THEN its notification identifies the camera, track, event type and event time, including when another event type has been reported for the same track.

2. GIVEN a stored Man down event, WHEN the operator opens it using US-003, THEN its camera identifier, track identifier, event time and available snapshot are shown. Filtering, playback and marking reviewed use US-002, US-007 and US-008.

### US-025 High speed — rule-based {#us-025 .unlisted .unnumbered}

As an operator,
I want to be notified when a tracked object exceeds a configured speed limit,
so that I can review potentially unsafe fast movement.

| Field | Value |
|---|---|
| Priority | 1 |
| Status | Verified |
| Linked requirements | [FR-185](03-functional-and-non-functional-requirements.md#fr-185), [FR-186](03-functional-and-non-functional-requirements.md#fr-186), [FR-190](03-functional-and-non-functional-requirements.md#fr-190), [FR-191](03-functional-and-non-functional-requirements.md#fr-191), [FR-192](03-functional-and-non-functional-requirements.md#fr-192), [FR-213](03-functional-and-non-functional-requirements.md#fr-213), [FR-250](03-functional-and-non-functional-requirements.md#fr-250), [FR-251](03-functional-and-non-functional-requirements.md#fr-251) |

**Acceptance criteria**

1. GIVEN enabled rule-based High speed for a camera and retained object class,\
   WHEN valid frame speeds in box heights per second remain strictly above the saved per-camera/class limit for T_speed,\
   THEN one live rule-based high_speed event is generated without waiting for track completion. Equality does not trigger.

2. GIVEN a rule limit saved in the previous image-units-per-second unit, WHEN the new speed metric is used, THEN that limit is cleared without conversion and rule detection remains inactive until a new valid limit is saved and enabled. Existing published events remain unchanged.

### US-026 High speed — statistical {#us-026 .unlisted .unnumbered}

As an operator,
I want to be notified when an object moves unusually fast for its camera, class and hour,
so that I can review movement that differs from the normal pattern.

| Field | Value |
|---|---|
| Priority | 1 |
| Status | Verified |
| Linked requirements | [FR-185](03-functional-and-non-functional-requirements.md#fr-185), [FR-187](03-functional-and-non-functional-requirements.md#fr-187), [FR-188](03-functional-and-non-functional-requirements.md#fr-188), [FR-189](03-functional-and-non-functional-requirements.md#fr-189), [FR-191](03-functional-and-non-functional-requirements.md#fr-191), [FR-192](03-functional-and-non-functional-requirements.md#fr-192), [FR-213](03-functional-and-non-functional-requirements.md#fr-213), [FR-250](03-functional-and-non-functional-requirements.md#fr-250), [FR-251](03-functional-and-non-functional-requirements.md#fr-251) |

**Acceptance criteria**

1. GIVEN a sufficient compatible baseline for a camera, retained object class and applicable local hour,\
   WHEN the statistical run evaluates a completed track whose highest speed held for T_speed strictly exceeds its configured percentile threshold,\
   THEN one statistical high_speed event linked to that completed track records the qualifying speed, threshold and baseline identifier. Insufficient baseline suppresses statistical detection only.

2. GIVEN a baseline built with the previous image-units-per-second metric, WHEN the new box-heights-per-second metric is activated, THEN statistical High speed does not score against that incompatible baseline and generates no statistical High speed event for an affected group until a sufficient compatible baseline is available. Previously published events remain unchanged.

3. GIVEN retained completed-track records that provide enough valid samples for a camera, retained class and local hour under the current metric and settings, WHEN a replacement High speed baseline is built from those records, THEN the samples and thresholds are recomputed under FR-187 and subsequent eligible tracks can be scored against that compatible baseline without waiting for newly captured source tracks.

4. GIVEN the retained records do not provide enough valid samples for a group, WHEN its replacement baseline is built, THEN statistical event generation for that group remains suppressed until a sufficient compatible baseline is available, without disabling independently enabled frame-based rule detection.

5. GIVEN no sufficient compatible baseline exists for a camera, retained class and local hour, WHEN the Admin High speed baseline view shows that class and hour, THEN it shows Not active because the baseline is insufficient or incompatible (FR-189).

### US-027 High speed configuration {#us-027 .unlisted .unnumbered}

As an operator,
I want to configure High speed detection per camera and object class,
so that I can adapt its rules and statistical settings to the monitored area.

| Field | Value |
|---|---|
| Priority | 2 |
| Status | Verified |
| Linked requirements | [FR-193](03-functional-and-non-functional-requirements.md#fr-193), [FR-194](03-functional-and-non-functional-requirements.md#fr-194), [FR-195](03-functional-and-non-functional-requirements.md#fr-195), [FR-208](03-functional-and-non-functional-requirements.md#fr-208), [FR-209](03-functional-and-non-functional-requirements.md#fr-209), [FR-210](03-functional-and-non-functional-requirements.md#fr-210), [FR-211](03-functional-and-non-functional-requirements.md#fr-211), [NFR-013](03-functional-and-non-functional-requirements.md#nfr-013) |

**Acceptance criteria**

1. GIVEN a selected camera and class,\
   WHEN High speed configuration is opened,\
   THEN saved rule and statistical settings and the box-heights-per-second unit are displayed. Valid versioned saves persist both methods and per-class settings in that camera's high_speed.json. Invalid or stale saves preserve existing settings; a version conflict offers reload.

2. GIVEN a cleared legacy rule limit, WHEN High speed configuration is opened, THEN the UI explains that a new limit must be saved before rule detection can be enabled. Statistical detection waits for a sufficient baseline compatible with the new speed metric, independently of rule detection.

### US-028 Suspected camera obstruction {#us-028 .unlisted .unnumbered}

As an operator,
I want to be notified of a statistically unusual loss of expected camera activity,
so that I can investigate possible camera obstruction.

| Field | Value |
|---|---|
| Priority | 1 |
| Status | Verified |
| Linked requirements | [FR-196](03-functional-and-non-functional-requirements.md#fr-196), [FR-197](03-functional-and-non-functional-requirements.md#fr-197), [FR-198](03-functional-and-non-functional-requirements.md#fr-198), [FR-199](03-functional-and-non-functional-requirements.md#fr-199), [FR-200](03-functional-and-non-functional-requirements.md#fr-200), [FR-201](03-functional-and-non-functional-requirements.md#fr-201), [FR-202](03-functional-and-non-functional-requirements.md#fr-202), [FR-203](03-functional-and-non-functional-requirements.md#fr-203), [FR-204](03-functional-and-non-functional-requirements.md#fr-204), [FR-213](03-functional-and-non-functional-requirements.md#fr-213) |

**Acceptance criteria**

1. GIVEN enabled monitoring, healthy frame delivery and a sufficient baseline expecting activity,\
   WHEN K complete frame_time-anchored windows contain zero observed tracks,\
   THEN one camera_obstruction event with null object_track_id is stored. A gap over 5 seconds, a reader-reported gap, insufficient baseline or normally low expected activity does not by itself trigger obstruction.

### US-029 Camera obstruction configuration {#us-029 .unlisted .unnumbered}

As an operator,
I want to configure statistical obstruction monitoring per camera,
so that I can tune its observation period and expected-activity threshold.

| Field | Value |
|---|---|
| Priority | 2 |
| Status | Verified |
| Linked requirements | [FR-205](03-functional-and-non-functional-requirements.md#fr-205), [FR-206](03-functional-and-non-functional-requirements.md#fr-206), [FR-207](03-functional-and-non-functional-requirements.md#fr-207), [FR-208](03-functional-and-non-functional-requirements.md#fr-208), [FR-209](03-functional-and-non-functional-requirements.md#fr-209), [FR-210](03-functional-and-non-functional-requirements.md#fr-210), [FR-211](03-functional-and-non-functional-requirements.md#fr-211), [NFR-013](03-functional-and-non-functional-requirements.md#nfr-013) |

**Acceptance criteria**

1. GIVEN a selected camera,\
   WHEN obstruction settings are opened,\
   THEN saved settings and readiness are shown. Valid versioned saves persist only camera_obstruction.json for that camera. Invalid or stale saves preserve previous settings and explain errors. Changing W starts a new baseline; changing percentile or minimum count reuses compatible samples.

### US-031 Statistical gathering detection {#us-031 .unlisted .unnumbered}

As an operator,
I want to be notified when an unusually large group of people gathers and stays at one spot compared with historical patterns,
so that I can identify and review a possible crowd forming.

| Field | Value |
|---|---|
| Priority | 1 |
| Status | Verified |
| Linked requirements | [FR-218](03-functional-and-non-functional-requirements.md#fr-218), [FR-219](03-functional-and-non-functional-requirements.md#fr-219), [FR-220](03-functional-and-non-functional-requirements.md#fr-220), [FR-221](03-functional-and-non-functional-requirements.md#fr-221), [FR-222](03-functional-and-non-functional-requirements.md#fr-222), [FR-230](03-functional-and-non-functional-requirements.md#fr-230), [FR-231](03-functional-and-non-functional-requirements.md#fr-231), [FR-232](03-functional-and-non-functional-requirements.md#fr-232), [FR-233](03-functional-and-non-functional-requirements.md#fr-233), [FR-234](03-functional-and-non-functional-requirements.md#fr-234), [FR-235](03-functional-and-non-functional-requirements.md#fr-235), [FR-236](03-functional-and-non-functional-requirements.md#fr-236), [FR-238](03-functional-and-non-functional-requirements.md#fr-238), [FR-287](03-functional-and-non-functional-requirements.md#fr-287), [FR-370](03-functional-and-non-functional-requirements.md#fr-370), [FR-371](03-functional-and-non-functional-requirements.md#fr-371), [FR-377](03-functional-and-non-functional-requirements.md#fr-377), [FR-378](03-functional-and-non-functional-requirements.md#fr-378) |

**Acceptance criteria**

1. GIVEN detection is enabled and a sufficient statistical baseline exists for the camera and applicable hour, WHEN a group meets the configured grouping and confirmation conditions and its size is statistically unusual, THEN one Gathering event is generated for that gathering. Insufficient baseline or disabled detection generates no event.

2. GIVEN valid person detections arrive in frames, WHEN an identified group of at least n_min_group people remains within r_gather for t_confirm and meets the statistical event conditions, THEN the detector evaluates it while the group is present. Detection does not wait for completed tracks. Groups smaller than n_min_group produce no event (FR-219, FR-220 and FR-370).

3. GIVEN Gathering learning is disabled for a camera, WHEN a group otherwise qualifies as a baseline sample, THEN that group is not added to the camera's Gathering baseline (FR-222).

### US-032 Gathering configuration {#us-032 .unlisted .unnumbered}

As an operator,
I want to configure statistical gathering detection per camera,
so that I can tune its sensitivity and minimum group size.

| Field | Value |
|---|---|
| Priority | 2 |
| Status | Verified |
| Linked requirements | [FR-239](03-functional-and-non-functional-requirements.md#fr-239), [FR-240](03-functional-and-non-functional-requirements.md#fr-240), [FR-241](03-functional-and-non-functional-requirements.md#fr-241), [FR-242](03-functional-and-non-functional-requirements.md#fr-242), [FR-243](03-functional-and-non-functional-requirements.md#fr-243), [FR-244](03-functional-and-non-functional-requirements.md#fr-244), [FR-245](03-functional-and-non-functional-requirements.md#fr-245), [FR-282](03-functional-and-non-functional-requirements.md#fr-282), [FR-284](03-functional-and-non-functional-requirements.md#fr-284), [FR-372](03-functional-and-non-functional-requirements.md#fr-372), [FR-373](03-functional-and-non-functional-requirements.md#fr-373), [FR-374](03-functional-and-non-functional-requirements.md#fr-374), [FR-375](03-functional-and-non-functional-requirements.md#fr-375), [FR-376](03-functional-and-non-functional-requirements.md#fr-376), [NFR-013](03-functional-and-non-functional-requirements.md#nfr-013) |

**Acceptance criteria**

1. GIVEN a camera,\
   WHEN I save valid gathering settings,\
   THEN they persist separately from other event settings. Invalid values are rejected and previous settings are kept. The UI indicates when the baseline is insufficient.

2. GIVEN Gathering settings for a selected camera, WHEN the operator opens Advanced settings, THEN Enable learning and minimum baseline samples are shown together with the other advanced parameters defined in FR-244.

### US-033 Gathering event review {#us-033 .unlisted .unnumbered}

As an operator,
I want to find and review Gathering events,
so that I can understand the evidence and record my review.

| Field | Value |
|---|---|
| Priority | 2 |
| Status | Verified |
| Linked requirements | [FR-246](03-functional-and-non-functional-requirements.md#fr-246), [FR-247](03-functional-and-non-functional-requirements.md#fr-247), [FR-248](03-functional-and-non-functional-requirements.md#fr-248) |

**Acceptance criteria**

1. GIVEN a stored Gathering event, WHEN the operator opens it using US-003, THEN its location, group size, percentile rank, baseline, member track IDs and available media are shown. The event is not represented as the track of a single person. Filtering, playback and marking reviewed use US-002, US-007 and US-008.

### US-034 Overcrowding {#us-034 .unlisted .unnumbered}

As an operator,
I want to be notified when the number of people detected in the full camera view is unusually high for that camera and time of day,
so that I can review the overcrowding event.

| Field | Value |
|---|---|
| Priority | 1 |
| Status | Verified |
| Linked requirements | [FR-252](03-functional-and-non-functional-requirements.md#fr-252), [FR-253](03-functional-and-non-functional-requirements.md#fr-253), [FR-254](03-functional-and-non-functional-requirements.md#fr-254), [FR-255](03-functional-and-non-functional-requirements.md#fr-255), [FR-256](03-functional-and-non-functional-requirements.md#fr-256), [FR-257](03-functional-and-non-functional-requirements.md#fr-257), [FR-258](03-functional-and-non-functional-requirements.md#fr-258), [FR-259](03-functional-and-non-functional-requirements.md#fr-259), [FR-260](03-functional-and-non-functional-requirements.md#fr-260), [FR-286](03-functional-and-non-functional-requirements.md#fr-286) |

**Acceptance criteria**

1. GIVEN no active Overcrowding event, at least 30 historical samples for the relevant camera and local hour, and Overcrowding event publication enabled for that camera when the event is decided,\
   WHEN the person count in each of two consecutive 10-second intervals exceeds its applicable 95th-percentile threshold,\
   THEN the operator receives one Overcrowding notification with the time of the first high observation. Further high counts produce no additional notification until a valid count returns to or below its threshold.

### US-035 Vehicle exit and entry {#us-035 .unlisted .unnumbered}

As an operator,
I want to be notified when a person gets out of or into a stopped vehicle,
so that I can review who arrives or leaves by vehicle.

| Field | Value |
|---|---|
| Priority | 1 |
| Status | Verified |
| Linked requirements | [FR-261](03-functional-and-non-functional-requirements.md#fr-261), [FR-262](03-functional-and-non-functional-requirements.md#fr-262), [FR-263](03-functional-and-non-functional-requirements.md#fr-263), [FR-264](03-functional-and-non-functional-requirements.md#fr-264), [FR-265](03-functional-and-non-functional-requirements.md#fr-265), [FR-266](03-functional-and-non-functional-requirements.md#fr-266), [FR-267](03-functional-and-non-functional-requirements.md#fr-267), [FR-268](03-functional-and-non-functional-requirements.md#fr-268), [FR-269](03-functional-and-non-functional-requirements.md#fr-269), [FR-270](03-functional-and-non-functional-requirements.md#fr-270), [FR-271](03-functional-and-non-functional-requirements.md#fr-271), [FR-272](03-functional-and-non-functional-requirements.md#fr-272), [FR-273](03-functional-and-non-functional-requirements.md#fr-273), [FR-274](03-functional-and-non-functional-requirements.md#fr-274), [FR-275](03-functional-and-non-functional-requirements.md#fr-275), [FR-276](03-functional-and-non-functional-requirements.md#fr-276), [FR-277](03-functional-and-non-functional-requirements.md#fr-277), [FR-278](03-functional-and-non-functional-requirements.md#fr-278), [FR-279](03-functional-and-non-functional-requirements.md#fr-279), [FR-280](03-functional-and-non-functional-requirements.md#fr-280), [FR-281](03-functional-and-non-functional-requirements.md#fr-281), [FR-288](03-functional-and-non-functional-requirements.md#fr-288), [FR-363](03-functional-and-non-functional-requirements.md#fr-363) |

**Acceptance criteria**

1. GIVEN vehicle exit/entry detection is enabled for the camera, WHEN a qualifying person track starts next to a qualifying stopped vehicle, meets the configured minimum exit length and is outside the excluded image-edge margin, THEN one vehicle exit event is published for that person track as soon as the qualifying frame is processed, without waiting for track completion (FR-261, FR-263, FR-264, FR-269 and FR-273).

2. GIVEN vehicle exit/entry detection is enabled for the camera, WHEN a qualifying person track ends next to a qualifying stopped vehicle outside the excluded image-edge margin, THEN one vehicle entry event is published using the person's last observation as event_time (FR-262, FR-265, FR-269 and FR-271).

3. GIVEN enabled detection and a person track that ended before a vehicle was first observed, WHEN all late-entry conditions in FR-288 are satisfied, including the entry wait, next-to, initial movement and subsequent travel conditions, THEN one vehicle entry event is published for that person track.

4. GIVEN a vehicle that remains moving, or a person who passes a parked vehicle without satisfying either the exit or entry conditions, WHEN the observations are evaluated, THEN no vehicle exit or entry event is published.

5. GIVEN vehicle exit/entry detection is disabled for the camera, WHEN frames arrive, THEN no new vehicle exit or entry event is identified for that camera (FR-363). Repeated evaluation or restart does not duplicate an already identified event for the same camera, person track and event type (FR-270).

### US-036 Dead Zone notification {#us-036 .unlisted .unnumbered}

As an operator,
I want to be notified when a person first appears in the full camera view during a local hour when people are rarely seen,
so that I can review the unexpected presence once per visit.

| Field | Value |
|---|---|
| Priority | 1 |
| Status | Verified |
| Linked requirements | [FR-289](03-functional-and-non-functional-requirements.md#fr-289), [FR-290](03-functional-and-non-functional-requirements.md#fr-290), [FR-291](03-functional-and-non-functional-requirements.md#fr-291), [FR-292](03-functional-and-non-functional-requirements.md#fr-292), [FR-293](03-functional-and-non-functional-requirements.md#fr-293), [FR-294](03-functional-and-non-functional-requirements.md#fr-294), [FR-295](03-functional-and-non-functional-requirements.md#fr-295), [FR-296](03-functional-and-non-functional-requirements.md#fr-296) |

**Acceptance criteria**

1. GIVEN Dead Zone event publication is enabled for the camera when the event is decided, no active Dead Zone visit and a compatible baseline with at least seven observed prior dates for the camera and local hour, with Human presence on at most 5% of those dates, WHEN a valid frame first identifies an eligible Human track, THEN the operator receives one Dead Zone notification with the camera ID, the first eight characters of the track ID and the observation time (FR-295). Further sightings during the visit produce no additional notification. The visit ends when a healthy 10-second interval with an empty occupancy sample closes or the camera runtime resets. A delivery gap alone leaves the visit open. An insufficient baseline suppresses notifications.

2. GIVEN a camera without a saved Dead Zone publication setting, WHEN Admin displays that setting, THEN publication is disabled by default. A valid change to the Enabled setting is saved per camera and takes effect from the next processed frame (FR-294).

3. GIVEN Dead Zone publication is disabled, WHEN frames are processed, THEN processing and baseline learning continue, but events decided while publication is disabled are suppressed permanently and are not published later merely because publication is enabled (FR-294).

4. GIVEN a saved change to the Dead Zone publication setting, WHEN it takes effect, THEN the detector preserves its existing state (FR-294).

5. GIVEN a Dead Zone event was already queued while publication was enabled, WHEN publication is subsequently disabled, THEN the queued event is still published (FR-294).

### US-037 Sudden scatter detection {#us-037 .unlisted .unnumbered}

As an operator,
I want to be notified when many people suddenly move away from a common point at the same time, compared with historical patterns,
so that I can identify and review a possible panic or incident.

| Field | Value |
|---|---|
| Priority | 1 |
| Status | Verified |
| Linked requirements | [FR-297](03-functional-and-non-functional-requirements.md#fr-297), [FR-298](03-functional-and-non-functional-requirements.md#fr-298), [FR-299](03-functional-and-non-functional-requirements.md#fr-299), [FR-300](03-functional-and-non-functional-requirements.md#fr-300), [FR-301](03-functional-and-non-functional-requirements.md#fr-301), [FR-302](03-functional-and-non-functional-requirements.md#fr-302), [FR-304](03-functional-and-non-functional-requirements.md#fr-304), [FR-305](03-functional-and-non-functional-requirements.md#fr-305), [FR-306](03-functional-and-non-functional-requirements.md#fr-306), [FR-307](03-functional-and-non-functional-requirements.md#fr-307), [FR-308](03-functional-and-non-functional-requirements.md#fr-308), [FR-309](03-functional-and-non-functional-requirements.md#fr-309), [FR-310](03-functional-and-non-functional-requirements.md#fr-310), [FR-311](03-functional-and-non-functional-requirements.md#fr-311), [FR-312](03-functional-and-non-functional-requirements.md#fr-312), [FR-313](03-functional-and-non-functional-requirements.md#fr-313), [FR-314](03-functional-and-non-functional-requirements.md#fr-314), [FR-316](03-functional-and-non-functional-requirements.md#fr-316), [FR-333](03-functional-and-non-functional-requirements.md#fr-333), [FR-365](03-functional-and-non-functional-requirements.md#fr-365), [FR-366](03-functional-and-non-functional-requirements.md#fr-366), [FR-367](03-functional-and-non-functional-requirements.md#fr-367), [FR-368](03-functional-and-non-functional-requirements.md#fr-368), [FR-369](03-functional-and-non-functional-requirements.md#fr-369) |

**Acceptance criteria**

1. GIVEN enabled detection and sufficient size-value and speed-value baselines for a camera and local hour, WHEN at least n_min_scatter member tracks are counted as moving away and either value’s percentile rank is at or above scatter_percentile, THEN one Sudden scatter event is generated and identifies whether speed, group size or both triggered it.

2. GIVEN a Sudden scatter event has been generated for a scatter, WHEN the same tracks keep moving away, THEN no further event is generated for that scatter.

3. GIVEN an insufficient baseline or disabled detection for a camera, WHEN many person tracks move away from a common point at the same time, THEN no Sudden scatter event is generated.

4. GIVEN a group of people that has not stayed together for the whole time window before it breaks up, WHEN its members move apart, THEN no Sudden scatter event is generated for it.

### US-038 Sudden scatter configuration {#us-038 .unlisted .unnumbered}

As an operator,
I want to configure statistical sudden scatter detection per camera,
so that I can tune its sensitivity and minimum group size.

| Field | Value |
|---|---|
| Priority | 2 |
| Status | Verified |
| Linked requirements | [FR-317](03-functional-and-non-functional-requirements.md#fr-317), [FR-318](03-functional-and-non-functional-requirements.md#fr-318), [FR-319](03-functional-and-non-functional-requirements.md#fr-319), [FR-320](03-functional-and-non-functional-requirements.md#fr-320), [FR-321](03-functional-and-non-functional-requirements.md#fr-321), [FR-322](03-functional-and-non-functional-requirements.md#fr-322), [FR-323](03-functional-and-non-functional-requirements.md#fr-323), [FR-324](03-functional-and-non-functional-requirements.md#fr-324), [FR-325](03-functional-and-non-functional-requirements.md#fr-325), [FR-326](03-functional-and-non-functional-requirements.md#fr-326), [FR-379](03-functional-and-non-functional-requirements.md#fr-379), [FR-380](03-functional-and-non-functional-requirements.md#fr-380), [FR-381](03-functional-and-non-functional-requirements.md#fr-381), [FR-382](03-functional-and-non-functional-requirements.md#fr-382), [FR-383](03-functional-and-non-functional-requirements.md#fr-383) |

**Acceptance criteria**

1. GIVEN a camera, WHEN I save valid sudden scatter settings, THEN they are stored for that camera, separately from other event settings.

2. GIVEN an invalid value, WHEN I save, THEN the save is rejected, the previous settings are kept and the invalid fields are identified.

3. GIVEN a camera whose baseline is insufficient, WHEN I view the sudden scatter settings, THEN the UI indicates that detection is not yet active.

4. GIVEN valid new Sudden scatter settings have been saved, WHEN the detector has seen the saved file, THEN the new settings apply from the first subsequent frame it reads, without a restart (FR-323).

5. GIVEN Sudden scatter settings for a selected camera, WHEN the operator opens Advanced settings, THEN minimum baseline samples is shown together with the other advanced parameters defined in FR-325.

### US-039 Sudden scatter event review {#us-039 .unlisted .unnumbered}

As an operator,
I want to find and review Sudden scatter events,
so that I can understand the evidence and record my review.

| Field | Value |
|---|---|
| Priority | 2 |
| Status | Verified |
| Linked requirements | [FR-327](03-functional-and-non-functional-requirements.md#fr-327), [FR-328](03-functional-and-non-functional-requirements.md#fr-328), [FR-329](03-functional-and-non-functional-requirements.md#fr-329), [FR-330](03-functional-and-non-functional-requirements.md#fr-330), [FR-331](03-functional-and-non-functional-requirements.md#fr-331), [FR-332](03-functional-and-non-functional-requirements.md#fr-332) |

**Acceptance criteria**

1. GIVEN stored Sudden scatter events, WHEN I filter or open them, THEN matching events show whether speed, group size or both triggered them, the triggering value and unit, event time, location, number of tracks, percentile rank, baseline evidence and available media.

2. GIVEN a Sudden scatter event, WHEN I mark it as reviewed, THEN its reviewed state is shown, also after reload.

3. GIVEN a Sudden scatter event, WHEN it is shown in the UI, THEN it is not presented as the track of a single person.

### US-040 Bag handover notification {#us-040 .unlisted .unnumbered}

As an operator,
I want to be notified when a bag is handed from one person to another,
so that I can review the exchange.

| Field | Value |
|---|---|
| Priority | 1 |
| Status | Verified |
| Linked requirements | [FR-334](03-functional-and-non-functional-requirements.md#fr-334), [FR-335](03-functional-and-non-functional-requirements.md#fr-335), [FR-336](03-functional-and-non-functional-requirements.md#fr-336), [FR-337](03-functional-and-non-functional-requirements.md#fr-337), [FR-338](03-functional-and-non-functional-requirements.md#fr-338), [FR-339](03-functional-and-non-functional-requirements.md#fr-339), [FR-340](03-functional-and-non-functional-requirements.md#fr-340), [FR-341](03-functional-and-non-functional-requirements.md#fr-341), [FR-342](03-functional-and-non-functional-requirements.md#fr-342), [FR-343](03-functional-and-non-functional-requirements.md#fr-343), [FR-344](03-functional-and-non-functional-requirements.md#fr-344), [FR-345](03-functional-and-non-functional-requirements.md#fr-345), [FR-346](03-functional-and-non-functional-requirements.md#fr-346), [FR-347](03-functional-and-non-functional-requirements.md#fr-347), [FR-364](03-functional-and-non-functional-requirements.md#fr-364) |

**Acceptance criteria**

1. GIVEN a person carrying a bag and a person without one, WHEN they meet and the bag is seen on the second person and no longer on the first, THEN one bag handover event is published about the person who received the bag.

2. GIVEN two people who meet and both keep their bags, or neither has one, THEN no event is published.

3. GIVEN a camera, WHEN the operator enables or disables Bag handover detection, THEN the choice is saved per camera; detection is disabled by default and identifies no events while disabled (FR-364).

### US-042 Filter events by detection method {#us-042 .unlisted .unnumbered}

As an operator,
I want to filter events by detection method,
so that I can investigate events identified by specific detection methods.

| Field | Value |
|---|---|
| Priority | 2 |
| Status | Verified |
| Linked requirements | [FR-067](03-functional-and-non-functional-requirements.md#fr-067), [FR-387](03-functional-and-non-functional-requirements.md#fr-387), [FR-389](03-functional-and-non-functional-requirements.md#fr-389) |

**Acceptance criteria**

1. GIVEN the Event List contains detections from different detector methods, WHEN the operator selects Statistical as a filter, THEN the system displays statistical detections matching the remaining active filters (FR-067).

2. GIVEN the Event List contains detections from different detector methods, WHEN the operator selects Rule-based as a filter, THEN the system displays rule-based detections matching the remaining active filters (FR-067).

3. GIVEN the Event List contains detections from both detector methods, WHEN no detection-method filter is applied, THEN detections from both methods are shown as separate rows, subject to the other active filters. There is no separate both-methods option (FR-387).

4. GIVEN the operator has applied a detection-method filter, WHEN the operator clears only that filter, THEN the system displays detections matching the remaining active filter criteria (FR-389).

### US-045 View detector baseline histograms {#us-045 .unlisted .unnumbered}

As an operator,
I want to view baseline distributions for Sudden scatter, Overcrowding and Camera obstruction together with the values satisfying their detection conditions,
so that I can understand the camera's normal behaviour and assess the detector settings.

| Field | Value |
|---|---|
| Priority | 3 |
| Status | Verified |
| Linked requirements | [FR-390](03-functional-and-non-functional-requirements.md#fr-390), [FR-391](03-functional-and-non-functional-requirements.md#fr-391), [FR-392](03-functional-and-non-functional-requirements.md#fr-392), [FR-393](03-functional-and-non-functional-requirements.md#fr-393), [FR-394](03-functional-and-non-functional-requirements.md#fr-394), [FR-395](03-functional-and-non-functional-requirements.md#fr-395), [FR-396](03-functional-and-non-functional-requirements.md#fr-396), [FR-397](03-functional-and-non-functional-requirements.md#fr-397), [FR-398](03-functional-and-non-functional-requirements.md#fr-398), [FR-399](03-functional-and-non-functional-requirements.md#fr-399) |

**Acceptance criteria**

1. GIVEN a selected camera, detector and local hour, WHEN I open its baseline view, THEN it displays the applicable baseline samples rather than counts of detected events.

2. GIVEN available samples, THEN Sudden scatter shows separate size-value and speed-value histograms using the applicable minimum candidate size; Overcrowding shows valid observation person counts; Camera obstruction shows distinct-track counts per healthy observation window and identifies its duration. Valid zero-valued samples are included.

3. GIVEN a histogram, THEN its axes identify the measured quantity, unit and number of baseline samples, with integer frequency ticks.

4. GIVEN a ready baseline, WHEN I view its detection conditions, THEN the marked values follow the detector's applicable settings and comparisons, and any additional conditions needed to generate an event are explained separately.

5. GIVEN insufficient baseline data, low expected activity or disabled detection, THEN available samples remain visible with the inactive reason and without highlighting values as currently eligible to generate an event. Loading, no data and retrieval errors are distinct states; missing data is not displayed as a zero-valued baseline.

6. GIVEN a displayed histogram, THEN text, markers or patterns supplement colour when identifying detection conditions.

### US-046 Visual blocked camera view {#us-046 .unlisted .unnumbered}

As an operator,
I want to be notified when a visual comparison indicates that a camera view has changed or become blocked,
so that I can inspect the camera independently of whether people are currently present.

| Field | Value |
|---|---|
| Priority | 1 |
| Status | Verified |
| Linked requirements | [FR-400](03-functional-and-non-functional-requirements.md#fr-400), [FR-401](03-functional-and-non-functional-requirements.md#fr-401), [FR-402](03-functional-and-non-functional-requirements.md#fr-402), [FR-403](03-functional-and-non-functional-requirements.md#fr-403), [FR-404](03-functional-and-non-functional-requirements.md#fr-404), [FR-405](03-functional-and-non-functional-requirements.md#fr-405), [FR-406](03-functional-and-non-functional-requirements.md#fr-406), [FR-407](03-functional-and-non-functional-requirements.md#fr-407), [FR-408](03-functional-and-non-functional-requirements.md#fr-408), [FR-409](03-functional-and-non-functional-requirements.md#fr-409), [FR-410](03-functional-and-non-functional-requirements.md#fr-410), [FR-411](03-functional-and-non-functional-requirements.md#fr-411), [FR-412](03-functional-and-non-functional-requirements.md#fr-412), [FR-413](03-functional-and-non-functional-requirements.md#fr-413), [FR-414](03-functional-and-non-functional-requirements.md#fr-414), [FR-415](03-functional-and-non-functional-requirements.md#fr-415), [FR-416](03-functional-and-non-functional-requirements.md#fr-416), [FR-417](03-functional-and-non-functional-requirements.md#fr-417), [FR-418](03-functional-and-non-functional-requirements.md#fr-418), [FR-419](03-functional-and-non-functional-requirements.md#fr-419) |

**Acceptance criteria**

1. GIVEN a ready reference and enabled visual monitoring, WHEN valid blocked observations span the saved confirmation duration, THEN one Blocked camera view rule event is published with the first blocked sample's indexed segment start as event_time and a separate confirmation time.

2. GIVEN an open visual episode, WHEN the process restarts or settings change, THEN no duplicate event is published for that episode. Outside calibration, three consecutive valid not-blocked observations end the episode and re-arm the detector. Successful manual calibration also ends an open episode; neither path modifies the original event.

3. GIVEN a covered view during an otherwise quiet hour, WHEN the visual conditions qualify, THEN a visual event may be published without a statistical Camera obstruction event. Conversely, unexpected inactivity with a visually unchanged view may produce only the statistical event. When both qualify, both notifications are available.

4. GIVEN a missing, unreadable, repeated or stale segment, WHEN the check samples the buffer, THEN it records no observation, interrupts pending confirmation and does not infer either blockage or recovery.

5. GIVEN Admin for a camera, WHEN I save valid Enabled and confirmation-duration settings, THEN they are saved for that camera independently of statistical Camera obstruction. Invalid or stale saves preserve the previous settings.

6. GIVEN a camera whose view has intentionally changed, WHEN I select Capture new reference and confirm that the view is clear, THEN 15 fresh distinct valid samples are collected using FR-401 criteria without changing detection settings. The action is available while detection is disabled or an episode is open (FR-410).

7. GIVEN manual calibration is in progress, THEN Admin shows Calibrating, video capture and statistical Camera obstruction continue, and visual event generation and ordinary recovery are paused while the existing reference and episode are preserved (FR-416).

8. GIVEN a candidate reference passes validation, WHEN calibration completes, THEN the new numeric reference atomically replaces the old one and any open visual episode ends; detection is re-armed according to its saved Enabled state and the original event remains unchanged (FR-417).

9. GIVEN a candidate reference fails validation, WHEN calibration completes, THEN Admin shows Insufficient reference and allows retry, keeps the previous reference when available, leaves an open episode open and resumes monitoring with fresh confirmation streaks. Without a valid reference, visual event generation remains unavailable (FR-418).

10. GIVEN no valid reference or a successful save that changes visual-check settings, WHEN a new reference is required, THEN a new numeric reference is required before detecting a new episode. If an episode is open, automatic capture waits until it ends and the previous reference remains available for ordinary recovery. References are not refreshed periodically or replaced solely because of restart (FR-415).

11. GIVEN Blocked camera view settings in Admin, WHEN the operator reads the reference-capture help, THEN it instructs the operator to capture a reference while the camera view is clear (FR-419).

## Retired user stories

These stories are retained for ID traceability and do not define current implementation or verification obligations. US-041, US-043 and US-044 follow the documented [QAT scope decision of 7 December 2026](https://gitlab.liu.se/tddc88-2026/company1/-/work_items/1016): detections are shown separately and are not grouped into incidents.

### US-021 Statistical proximity detection {#us-021 .unlisted .unnumbered}

As an operator,
I want to be notified when two people move unusually close to each other compared to historical patterns,
so that I can identify and investigate unusual proximity between people.

| Field | Value |
|---|---|
| Priority | N/A |
| Status | Retired |
| Linked requirements | [FR-127](03-functional-and-non-functional-requirements.md#fr-127), [FR-128](03-functional-and-non-functional-requirements.md#fr-128), [FR-129](03-functional-and-non-functional-requirements.md#fr-129), [FR-130](03-functional-and-non-functional-requirements.md#fr-130), [FR-131](03-functional-and-non-functional-requirements.md#fr-131), [FR-135](03-functional-and-non-functional-requirements.md#fr-135), [FR-137](03-functional-and-non-functional-requirements.md#fr-137), [FR-182](03-functional-and-non-functional-requirements.md#fr-182) |

Statistical proximity detection is no longer in scope. This story and its criteria are historical. Previously published Statistical proximity events remain visible in the event list under [FR-035](03-functional-and-non-functional-requirements.md#fr-035); no new Statistical proximity events are generated.

**Historical acceptance criteria**

1. GIVEN a sufficient statistical baseline for a camera and hour of day,\
   WHEN the proximity between two person tracks is statistically unusual compared with that baseline,\
   THEN a statistical proximity anomaly is generated and made available in the operator UI.

### US-041 Show detection methods {#us-041 .unlisted .unnumbered}

As an operator,
I want to see which detection methods identified an event,
so that I can understand whether an event was identified statistically, through configured rules or both.

| Field | Value |
|---|---|
| Priority | N/A |
| Status | Retired |
| Linked requirements | None (retired) |

### US-043 Distinguish detections and incidents {#us-043 .unlisted .unnumbered}

As an operator,
I want to distinguish individual detections from the incidents they belong to,
so that I can understand when statistical and rule-based detections refer to the same incident.

| Field | Value |
|---|---|
| Priority | N/A |
| Status | Retired |
| Linked requirements | None (retired) |

### US-044 Historical incident summary {#us-044 .unlisted .unnumbered}

As an operator,
I want to see a summary of information regarding historical detections and incidents,
so that I can understand the number and distribution of unique incidents without double-counting.

| Field | Value |
|---|---|
| Priority | N/A |
| Status | Retired |
| Linked requirements | None (retired) |
