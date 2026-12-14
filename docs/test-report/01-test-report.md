# Test results

Every automated test has one row here, identified by its W-T ID (week-test: 42-124 is week 42, test 124).
The Status column says whether the code the test checks is implemented and tested:

- **xpassed**: the code is implemented and tested. The `xfail` marker is removed and the test passes.
- **xfailed**: the test is written, but the code is not implemented yet. The test is marked `xfail` and fails as expected.
- **not implemented**: the test itself is not implemented (planned, removed or replaced), so it has no status.

`xpassed` is not pytest's XPASS outcome. A test that pytest reports as XPASS (still marked `xfail` but passing) is never written as `xpassed`.

Each week has one table. Verification details (commands, logs, pipeline links) belong in the merge request, not here.

<!-- Long table identifiers contain zero-width wrap points for Pandoc PDF layout. -->

## Week 41

| W-T ID | Test | Issue | Requirement | Status |
|---------|------------------------------------------|----------|---------------------|-----------------|
| 41-1 | `test_​41_​1_​camera_​config_​gives_​camera_​channel_​topics_​and_​host` | #51 | Enables FR-002, FR-007 | xpassed |
| 41-2 | `test_​41_​2_​camera_​config_​missing_​a_​field_​is_​rejected` | #51 | Enables FR-002, FR-007 | xpassed |
| 41-3 | `test_​41_​3_​camera_​id_​is_​found_​by_​host` | #51 | Enables FR-002, FR-007 | xpassed |
| 41-4 | `test_​41_​4_​runtime_​settings_​come_​from_​the_​environment` | #51 | Enables FR-002, FR-007 | xpassed |
| 41-5 | `test_​41_​5_​env_​example_​lists_​every_​setting_​and_​env_​is_​ignored` | #51 | Enables FR-002, FR-007 | xpassed |
| 41-6 | `test_​41_​6_​message_​is_​stored_​unchanged` | #46, #154 | FR-002, NFR-004 | xpassed |
| 41-7 | `test_​41_​7_​every_​message_​is_​kept_​in_​order_​per_​topic` | #46, #154 | FR-002, NFR-004 | xpassed |
| 41-8 | `test_​41_​8_​raw_​store_​is_​only_​appended_​to` | #46, #154 | FR-002, NFR-004 | xpassed |
| 41-9 | `test_​41_​9_​message_​without_​topic_​or_​timestamp_​is_​not_​dropped` | #46, #154 | FR-002, NFR-004 | xpassed |
| 41-10 | `test_​41_​10_​subscription_​uses_​channel_​and_​topics_​from_​camera_​config` | #46 | FR-002, NFR-004 | xpassed |
| 41-11 | `test_​41_​11_​detector_​parameters_​are_​read_​from_​config_​file` | #93 | FR-019 | xpassed |
| 41-12 | `test_​41_​12_​other_​config_​file_​gives_​other_​parameters` | #93 | FR-019 | xpassed |
| 41-13 | `test_​41_​13_​heading_​follows_​mvp_​angle_​convention` | #94 | FR-014 | xpassed |
| 41-14 | `test_​41_​14_​only_​first_​and_​last_​position_​count` | #94 | FR-014 | xpassed |
| 41-15 | `test_​41_​15_​position_​is_​bounding_​box_​centre` | #94 | FR-014 | xpassed |
| 41-16 | `test_​41_​16_​track_​below_​d_​min_​is_​not_​scored` | #95 | FR-015 | xpassed |
| 41-17 | `test_​41_​17_​track_​at_​or_​above_​d_​min_​is_​scored` | #95 | FR-015 | xpassed |
| 41-18 | `test_​41_​18_​net_​displacement_​is_​first_​to_​last_​not_​path_​length` | #95 | FR-015 | xpassed |
| 41-19 | `test_​41_​19_​single_​point_​track_​is_​not_​scored` | #95 | FR-015 | xpassed |
| 41-20 | `test_​41_​20_​smoke_​preserves_​track_​timing_​and_​unique_​track_​ids` | #118, #172 | FR-002, FR-003; supports NFR-004 | xpassed |
| 41-21 | `test_​41_​21_​live_​signoff_​is_​pending_​without_​camera_​result` | #118 | Verification utility | xpassed |
| 41-22 | `test_​41_​22_​live_​signoff_​matches_​commit_​and_​every_​run_​under_​limits` | #118 | Supports NFR-001–003 | xpassed |
| 41-23 | `41-23 notification type, track identifier and event time @issue-118 @issue-161 @issue-162` | #118, #161, #162; #670 | FR-004 | xpassed |
| 41-24 | `41-24 clip preparation displays Video pending @issue-118 @issue-60 @issue-162` | #118, #60, #162 | FR-008 | xpassed |
| 41-25 | `41-25 selected clip becomes playable without reload @issue-118 @issue-61 @issue-65 @issue-162` | #118, #61, #65, #162 | FR-009 | xpassed |
| 41-26 | `41-26 notifications and playable clips remain accessible for the session @issue-118 @issue-121 @issue-63 @issue-162` | [#121](https://gitlab.liu.se/tddc88-2026/company1/-/work_items/121), #63, #162 | FR-011 | xpassed |
| 41-27 | `41-27 a late event is announced despite its older event time @issue-118 @issue-64` | #118, #64 | FR-004 | xpassed |
| 41-28 | `test_​41_​28_​smoke_​replay_​processes_​every_​valid_​update` | #118 | FR-002; NFR-004 pending | xpassed |
| 41-29 | `test_​41_​29_​replay_​notification_​latency_​is_​at_​most_​one_​second` | #118, #64 | NFR-001 | xpassed |
| 41-30 | `test_​41_​30_​clip_​is_​playable_​within_​two_​seconds_​of_​required_​video` | [#122](https://gitlab.liu.se/tddc88-2026/company1/-/work_items/122), #65 | NFR-002 | xpassed |
| 41-31 | `test_​41_​31_​replay_​clips_​cover_​pre_​and_​post_​event_​video` | #118 | FR-006, FR-007 | xpassed |
| 41-32 | `41-32 running stack delivers hallway events, playable clips and session retention @issue-118 @issue-121 @issue-63` | [#121](https://gitlab.liu.se/tddc88-2026/company1/-/work_items/121), #63 | US-001; FR-003, FR-004, FR-009, FR-011 | xpassed |
| 41-33 | `test_​41_​33_​loads_​events_​with_​camera_​time_​and_​json` | #110 | Event-store contract (#110); supports FR-002 | xpassed |
| 41-34 | `test_​41_​34_​rerun_​only_​loads_​new_​lines` | #110 | Event-store contract (#110); supports FR-002 | xpassed |
| 41-35 | `test_​41_​35_​reloading_​everything_​duplicates_​nothing` | #110 | Event-store contract (#110); supports FR-002 | xpassed |
| 41-36 | `test_​41_​36_​half_​written_​line_​waits_​for_​the_​rest` | #110 | Event-store contract (#110); supports FR-002 | xpassed |
| 41-37 | `test_​41_​37_​reload_​keeps_​clip_​filled_​in_​later` | #110 | Event-store contract (#110); supports FR-002 | xpassed |
| 41-38 | `test_​41_​38_​regenerated_​shorter_​file_​is_​read_​again` | #110 | Event-store contract (#110); supports FR-002 | xpassed |
| 41-39 | `test_​41_​39_​regenerated_​same_​size_​file_​is_​read_​again` | #110 | Event-store contract (#110); supports FR-002 | xpassed |
| 41-40 | `test_​41_​40_​touched_​file_​is_​not_​read_​again` | #110 | Event-store contract (#110); supports FR-002 | xpassed |
| 41-41 | `test_​41_​41_​bad_​line_​is_​skipped_​and_​logged` | #110 | Event-store contract (#110); supports FR-002 | xpassed |
| 41-42 | `test_​41_​42_​only_​one_​loader_​can_​claim_​the_​store` | #110 | Event-store contract (#110); supports FR-002 | xpassed |
| 41-43 | `test_​41_​43_​health` | #110 | Query API contract (#110) | xpassed |
| 41-44 | `test_​41_​44_​video_​health_​needs_​fresh_​video` | #110 | Query API contract (#110) | xpassed |
| 41-45 | `test_​41_​45_​event_​has_​the_​data_​model_​shape` | #110 | Query API contract (#110) | xpassed |
| 41-46 | `test_​41_​46_​unknown_​event_​is_​404` | #110 | Query API contract (#110) | xpassed |
| 41-47 | `test_​41_​47_​timeline_​is_​newest_​first_​and_​filters` | #110 | Query API contract (#110) | xpassed |
| 41-48 | `test_​41_​48_​feed_​follows_​arrival_​not_​event_​time` | #110 | Supports FR-004 | xpassed |
| 41-49 | `test_​41_​49_​operator_​feed_​shows_​humans_​only_​when_​filtered` | #110 | Supports FR-003, FR-004 | xpassed |
| 41-50 | `test_​41_​50_​feed_​cursor_​starts_​from_​now` | #110 | Supports FR-004 | xpassed |
| 41-51 | `test_​41_​51_​clip_​is_​listed_​and_​served` | #110 | Supports FR-009 | xpassed |
| 41-52 | `test_​41_​52_​cors_​allows_​the_​ui` | #110 | Query API contract (#110) | xpassed |
| 41-53 | `test_​41_​53_​cors_​default_​is_​the_​ui_​dev_​server_​only` | #110 | Query API contract (#110) | xpassed |
| 41-54 | `test_​41_​54_​camera_​url_​quotes_​credentials_​and_​logs_​hide_​them` | #110 | Supports FR-006 | xpassed |
| 41-55 | `test_​41_​55_​rtsp_​options_​only_​for_​rtsp_​sources` | #110 | Supports FR-006 | xpassed |
| 41-56 | `test_​41_​56_​read_​skips_​unusable_​rows` | #110 | Supports FR-006, FR-007 | xpassed |
| 41-57 | `test_​41_​57_​plan_​waits_​until_​the_​window_​is_​recorded` | #110 | Supports FR-007 | xpassed |
| 41-58 | `test_​41_​58_​plan_​ready_​partial_​unavailable` | #110 | Clip planning (#110) | xpassed |
| 41-59 | `test_​41_​59_​five_​second_​pre_​event_​window_​determines_​incomplete_​label` | #110 | Current behavior; #62 unresolved | xpassed |
| 41-60 | `test_​41_​60_​five_​seconds_​of_​video_​survive_​buffer_​pruning` | #110 | FR-006 | xpassed |
| 41-61 | `test_​41_​61_​plan_​settles_​after_​grace_​when_​the_​buffer_​is_​down` | #110 | Clip planning (#110) | xpassed |
| 41-62 | `test_​41_​62_​prune_​by_​age` | #110 | Supports FR-006 | xpassed |
| 41-63 | `test_​41_​63_​camera_​time_​is_​sent_​as_​the_​next_​second_​begins` | #110 | Supports NFR-003 (utility) | xpassed |
| 41-64 | `test_​41_​64_​buffer_​records_​wall_​clock_​segments` | #110 | Supports FR-006 (synthetic) | xpassed |
| 41-65 | `test_​41_​65_​buffer_​restarts_​when_​the_​stream_​drops` | #110 | Supports FR-006 | xpassed |
| 41-66 | `test_​41_​66_​clip_​service_​settles_​every_​kind_​of_​event` | #110 | Supports FR-007 (clip service) | xpassed |
| 41-67 | `test_​41_​67_​scored_​tracks_​are_​counted_​per_​direction_​bin` | #96 | FR-016 | xpassed |
| 41-68 | `test_​41_​68_​tracks_​that_​are_​not_​scored_​are_​not_​counted` | #96 | FR-016, FR-015 | xpassed |
| 41-69 | `test_​41_​69_​baseline_​records_​camera_​k_​n_​build_​time_​and_​dataset` | #96 | FR-016, SC-002 | xpassed |
| 41-70 | `test_​41_​70_​number_​of_​bins_​comes_​from_​config` | #96 | FR-016, FR-019 | xpassed |
| 41-71 | `test_​41_​71_​same_​dataset_​gives_​same_​counts` | #96 | FR-016, SC-001 | xpassed |
| 41-72 | `test_​41_​72_​stored_​baseline_​loads_​back_​unchanged` | #96 | FR-016 | xpassed |
| 41-73 | `test_​41_​73_​baseline_​below_​n_​min_​gives_​no_​event` | #97 | FR-017 | xpassed |
| 41-74 | `test_​41_​74_​baseline_​below_​n_​min_​logs_​insufficient_​baseline` | #97 | FR-017, SC-002 | xpassed |
| 41-75 | `test_​41_​75_​baseline_​at_​n_​min_​is_​not_​insufficient` | #97 | FR-017, FR-019 | xpassed |
| 41-76 | `test_​41_​76_​rare_​direction_​gives_​wrong_​way_​event` | #98 | FR-004 | xpassed |
| 41-77 | `test_​41_​77_​common_​direction_​gives_​no_​event` | #98 | FR-004 | xpassed |
| 41-78 | `test_​41_​78_​alpha_​comes_​from_​config` | #98 | FR-004, FR-019 | xpassed |
| 41-79 | `test_​41_​79_​non_​person_​track_​gives_​no_​event` | #98 | FR-004 | xpassed |
| 41-80 | `test_​41_​80_​short_​track_​in_​rare_​direction_​gives_​no_​event` | #98 | FR-004, FR-015 | xpassed |
| 41-81 | `test_​41_​81_​event_​carries_​track_​id` | #99 | FR-018 | xpassed |
| 41-82 | `test_​41_​82_​event_​carries_​heading_​and_​direction_​bin` | #99 | FR-018, FR-014 | xpassed |
| 41-83 | `test_​41_​83_​event_​carries_​bin_​probability` | #99 | FR-018, FR-004 | xpassed |
| 41-84 | `test_​41_​84_​event_​carries_​alpha_​from_​config` | #99 | FR-018, FR-019 | xpassed |
| 41-85 | `test_​41_​85_​event_​carries_​id_​of_​baseline_​compared_​with` | #99 | FR-018, SC-002 | xpassed |
| 41-86 | `test_​41_​86_​box_​centre_​determines_​cell` | #100 | FR-003 (GitLab #15) | xpassed |
| 41-87 | `test_​41_​87_​positions_​map_​across_​rows_​and_​columns` | #100 | FR-003 (GitLab #15) | xpassed |
| 41-88 | `test_​41_​88_​mapping_​uses_​configured_​resolution` | #100 | FR-003 (GitLab #15) | xpassed |
| 41-89 | `test_​41_​89_​internal_​and_​outer_​borders_​map_​to_​right_​and_​bottom_​cells` | #100 | FR-003 (GitLab #15) | xpassed |
| 41-90 | `test_​41_​90_​mapping_​preserves_​timestamps_​and_​path_​order` | #100 | FR-003 (GitLab #15) | xpassed |
| 41-91 | `test_​41_​91_​source_​then_​destination_​identifies_​configured_​event`; `test_​41_​91_​separate_​passages_​emit_​destination_​entry_​events` | #101 | FR-003 (GitLab #15) | xpassed |
| 41-92 | `test_​41_​92_​match_​with_​start_​and_​end_​outside_​selected_​cells` | #101 | FR-003 (GitLab #15) | xpassed |
| 41-93 | `test_​41_​93_​any_​selected_​source_​and_​destination_​can_​match` | #101 | FR-003 (GitLab #15) | xpassed |
| 41-94 | `test_​41_​94_​track_​without_​ordered_​pair_​has_​no_​configured_​event` | #101 | FR-032 (GitLab #80) | xpassed |
| 41-95 | `test_​41_​95_​destination_​at_​equal_​timestamp_​is_​not_​later` | #101 | FR-003 (GitLab #15), FR-032 (GitLab #80) | xpassed |
| 41-96 | `test_​41_​96_​non_​person_​tracks_​do_​not_​produce_​person_​wrong_​way_​event` | #101 | FR-003 (GitLab #15) | xpassed |
| 41-97 | `test_​41_​97_​receipt_​uses_​saved_​rule_​for_​tracks_​camera` | #101 | FR-001 (GitLab #13), FR-003 (GitLab #15); stub store | xpassed |
| 41-98 | `test_​41_​98_​save_​and_​read_​complete_​camera_​rule` | #102 | FR-025 (GitLab #73) | xpassed |
| 41-99 | `test_​41_​99_​successful_​save_​replaces_​previous_​camera_​rule` | #102 | FR-025 (GitLab #73) | xpassed |
| 41-100 | `test_​41_​100_​updating_​one_​camera_​preserves_​another` | #102 | FR-025 (GitLab #73) | xpassed |
| 41-101 | `test_​41_​101_​empty_​cell_​set_​rejected_​without_​replacing_​rule` | #102 | FR-033 (GitLab #81), FR-025 (GitLab #73) | xpassed |
| 41-102 | `test_​41_​102_​restart_​restores_​every_​saved_​camera_​rule` | #103 | FR-026 (GitLab #74) | xpassed |
| 41-103 | `test_​41_​103_​restart_​restores_​latest_​rule_​and_​other_​camera` | #103 | FR-026 (GitLab #74), FR-025 (GitLab #73) | xpassed |
| 41-104 | `test_​41_​104_​delete_​removes_​selected_​camera_​rule` | #104 | FR-028 (GitLab #76) | xpassed |
| 41-105 | `test_​41_​105_​delete_​preserves_​other_​camera_​rule` | #104 | FR-028 (GitLab #76) | xpassed |
| 41-106 | `test_​41_​106_​deleted_​rule_​stays_​absent_​after_​restart` | #104 | FR-028 (GitLab #76), FR-026 (GitLab #74) | xpassed |
| 41-107 | `test_​41_​107_​new_​track_​after_​delete_​has_​no_​configured_​event` | #104 | FR-028 (GitLab #76), FR-032 (GitLab #80) | xpassed |
| 41-108 | `test_​41_​108_​unsaved_​edits_​leave_​saved_​rule_​active` | #105 | FR-034 (GitLab #82) | xpassed |
| 41-109 | `test_​41_​109_​draft_​only_​match_​does_​not_​change_​detection` | #105 | FR-034 (GitLab #82), FR-032 (GitLab #80) | xpassed |
| 41-110 | `test_​41_​110_​successful_​save_​changes_​subsequent_​track_​evaluation` | #105 | FR-034 (GitLab #82), FR-025 (GitLab #73) | xpassed |
| 41-111 | `test_​41_​111_​rejected_​save_​keeps_​previous_​rule_​active` | #105 | FR-034 (GitLab #82), FR-033 (GitLab #81) | xpassed |
| 41-112 | `test_​41_​112_​deletion_​during_​editing_​removes_​active_​rule` | #105 | FR-034 (GitLab #82), FR-028 (GitLab #76) | xpassed |
| 41-113 | `test_​41_​113_​buffer_​copies_​video_​without_​reencoding_​in_​configured_​segments` | #47 | FR-007 | xpassed |
| 41-114 | `test_​41_​114_​pruning_​never_​removes_​the_​last_​five_​seconds` | #47 | FR-007 | xpassed |
| 41-115 | `test_​41_​115_​buffered_​segments_​cover_​the_​last_​five_​seconds` | #47 | FR-007 | xpassed |
| 41-116 | `test_​41_​116_​no_​clip_​before_​video_​through_​event_​plus_​five_​seconds` | #48 | FR-008 | xpassed |
| 41-117 | `test_​41_​117_​clip_​covers_​five_​seconds_​before_​to_​five_​after_​event` | #48 | FR-008, NFR-003 | xpassed |
| 41-118 | `test_​41_​118_​settled_​clip_​is_​never_​cut_​twice` | #48 | FR-008 | xpassed |
| 41-119 | `test_​41_​119_​event_​near_​capture_​start_​gets_​partial_​clip` | #49 | FR-012 | xpassed |
| 41-120 | `test_​41_​120_​event_​near_​start_​does_​not_​wait_​for_​missing_​footage` | #49 | FR-012 | xpassed |
| 41-121 | `test_​41_​121_​clock_​check_​fails_​above_​half_​a_​second` | #50 | NFR-003 | xpassed |
| 41-122 | `test_​41_​122_​capture_​sets_​camera_​clock_​before_​subscribing` | #50 | NFR-003 | xpassed |
| 41-123 | `test_​41_​123_​failed_​clock_​setting_​warns_​and_​capture_​goes_​on` | #50 | NFR-003 | xpassed |
| 41-124 | `test_​41_​124_​example_​message_​gives_​the_​example_​record` | #114 | Enables FR-002 | xpassed |
| 41-125 | `test_​41_​125_​class_​type_​and_​empty_​lists_​follow_​the_​mapping` | #114 | Enables FR-002 | xpassed |
| 41-126 | `test_​41_​126_​every_​record_​has_​section_​3_​types_​and_​meets_​rules_​in_​5_​2` | #114 | Enables FR-002 | xpassed |
| 41-127 | `test_​41_​127_​invalid_​message_​gives_​one_​rejection_​and_​no_​record` | #114 | NFR-004 | xpassed |
| 41-128 | `test_​41_​128_​hallway_​recording_​gives_​exactly_​the_​expected_​records` | #114 | Enables FR-002 | xpassed |
| 41-129 | `test_​41_​129_​normalising_​is_​repeatable_​and_​replays_​the_​raw_​store` | #114 | NFR-004 | xpassed |
| 41-130 | `test_​41_​130_​records_​and_​rejections_​go_​to_​camera_​kind_​and_​hour_​files` | #125 | NFR-004 | xpassed |
| 41-131 | `test_​41_​131_​writer_​never_​reopens_​an_​earlier_​hour` | #125 | NFR-004 | xpassed |
| 41-132 | `test_​41_​132_​reader_​follows_​a_​cursor_​and_​waits_​for_​half_​written_​lines` | #125 | Enables FR-002 | xpassed |
| 41-133 | `test_​41_​133_​cursor_​behind_​gives_​repeats_​never_​gaps` | #125 | NFR-004 | xpassed |
| 41-134 | `test_​41_​134_​replay_​gives_​identical_​files_​in_​records_​dir` | #125 | NFR-004 | xpassed |
| 41-135 | `test_​41_​135_​closed_​connection_​gets_​a_​new_​token_​and_​resubscribes` | #115 | NFR-004, FR-002 | xpassed |
| 41-136 | `test_​41_​136_​unreachable_​camera_​times_​out_​logs_​and_​retries_​after_​delay` | #115 | NFR-004 | xpassed |
| 41-137 | `test_​41_​137_​messages_​before_​and_​after_​a_​reconnect_​are_​all_​appended` | #115 | NFR-004, FR-002 | xpassed |
| 41-138 | `test_​41_​138_​ctrl_​c_​stops_​capture_​cleanly_​while_​it_​waits_​to_​retry` | #115 | NFR-004 | xpassed |
| 41-139 | `test_​41_​139_​clip_​preserves_​indexed_​segment_​timing` | #118 | FR-007, NFR-003 | xpassed |
| 41-140 | `41-140 pending_​label_​disappears_​when_​clip_​becomes_​ready @issue-60 @issue-162` | #60, #162 | GitLab FR-009 (#20); local FR-008 | xpassed |
| 41-141 | `41-141 selecting_​each_​notification_​plays_​its_​corresponding_​clip @issue-61 @issue-162` | #61, #162 | GitLab FR-010 (#17); local FR-009 | xpassed |
| 41-142 | `41-142 partial_​clip_​displays_​incomplete_​coverage_​label @issue-62 @issue-162` | #62, #162 | GitLab FR-011 (#16); local FR-010 conflict documented | xpassed |
| 41-143 | `41-143 complete_​clip_​has_​no_​incomplete_​coverage_​label @issue-62 @issue-162` | #62, #162 | GitLab FR-011 (#16); local FR-010 conflict documented | xpassed |
| 41-144 | `41-144 new_​notifications_​preserve_​existing_​events_​and_​clips @issue-63 @issue-162` | #63, #162 | GitLab FR-013 (#14); local FR-011 | xpassed |
| 41-145 | `41-145 page_​reload_​preserves_​session_​events_​and_​clips @issue-63` | #63 | GitLab FR-013 (#14); local FR-011 | xpassed |
| 41-146 | `41-146 navbar_​links_​open_​expected_​pages @issue-142` | #142; #670 | #142 acceptance criteria; enables FR-020 | xpassed |
| 41-147 | `41-147 admin_​direct_​link_​survives_​reload @issue-142` | #142; #670 | #142 acceptance criteria; enables FR-020 | xpassed |
| 41-148 | `41-148 back_​and_​forward_​follow_​navigation @issue-142` | #142; #670 | #142 acceptance criteria | xpassed |
| 41-149 | `41-149 active_​page_​has_​visual_​indicator_​and_​aria_​current @issue-142` | #142 | #142 acceptance criteria | xpassed |
| 41-150 | `41-150 navigation_​works_​with_​keyboard_​at_​narrow_​width @issue-142` | #142; #670 | #142 acceptance criteria | xpassed |
| 41-151 | `41-151 admin_​heading_​and_​placeholder_​render_​without_​api @issue-142` | #142; #670 | #142 acceptance criteria; enables FR-020 | xpassed |
| 41-152 | `test_​41_​152_​single_​point_​track_​has_​no_​heading` | #94 | FR-014 | xpassed |
| 41-153 | `test_​41_​153_​same_​start_​and_​end_​has_​no_​heading` | #94 | FR-014 | xpassed |
| 41-154 | `test_​41_​154_​time_​api_​raises_​runtime_​error_​naming_​non_​200_​status` | #141 | NFR-004 | xpassed |
| 41-155 | `test_​41_​155_​clock_​exits_​with_​credentials_​message_​when_​unset` | #141 | Supports FR-002, NFR-004 | xpassed |
| 41-156 | `test_​41_​156_​buffer_​exits_​with_​credentials_​message_​and_​starts_​no_​ffmpeg` | #141 | Supports FR-007, NFR-004 | xpassed |
| 41-157 | `test_​41_​157_​buffer_​with_​video_​source_​needs_​no_​credentials` | #141 | Supports FR-007 | xpassed |
| 41-158 | `test_​41_​158_​unparseable_​line_​in_​the_​raw_​store_​gives_​a_​rejection` | #114 | NFR-004 | xpassed |
| 41-159 | `test_​41_​159_​writer_​never_​opens_​an_​hour_​far_​ahead_​of_​the_​clock` | #125 | NFR-004 | xpassed |
| 41-160 | `test_​41_​160_​hour_​is_​sealed_​by_​a_​later_​file_​or_​by_​caught_​up_​at` | #125 | NFR-004 | xpassed |
| 41-161 | `test_​41_​161_​file_​shorter_​than_​its_​cursor_​is_​an_​error` | #125 | NFR-004 | xpassed |
| 41-162 | `test_​41_​162_​second_​writer_​for_​a_​camera_​and_​version_​is_​refused` | #125 | NFR-004 | xpassed |
| 41-163 | `test_​41_​163_​follower_​catches_​up_​then_​follows_​the_​raw_​store` | #125 | Enables FR-002, NFR-004 | xpassed |
| 41-164 | `test_​41_​164_​restarted_​follower_​resumes_​from_​its_​saved_​position` | #125 | NFR-004 | xpassed |
| 41-165 | `test_​41_​165_​message_​goes_​to_​host_​topic_​and_​arrival_​hour` | #154 | NFR-004 | xpassed |
| 41-166 | `test_​41_​166_​clock_​stepping_​back_​keeps_​the_​current_​file` | #154 | NFR-004 | xpassed |
| 41-167 | `test_​41_​167_​line_​that_​is_​not_​json_​is_​stored_​as_​unparseable` | #154 | NFR-004 | xpassed |
| 41-168 | `test_​41_​168_​capture_​stores_​a_​line_​that_​is_​not_​json_​and_​keeps_​running` | #154 | NFR-004, FR-002 | xpassed |
| 41-169 | `test_​41_​169_​baseline_​id_​survives_​rebuild_​and_​reload` | #99 | FR-018, SC-002 | xpassed |
| 41-200 | `41-200 Admin direct link and reload work without the API @issue-142` | #142; #670 | US-005 / IF-005 foundation | xpassed |
| 41-201 | `41-201 Admin navigation follows browser history @issue-142` | #142; #670 | US-005 / IF-005 foundation | xpassed |
| 41-202 | `41-202 navigation is keyboard accessible on a narrow screen @issue-142` | #142; #670 | #142 navigation accessibility | xpassed |
| 41-203 | `41-203 notifications received in Admin open the matching event @issue-142` | #142; #670 | FR-004 regression; US-005 foundation | xpassed |
| 41-204 | `41-204 light theme keeps navigation and status text readable @issue-142` | #142; #670 | Approved design foundation; sampled text contrast | xpassed |
| 41-205 | `41-205 overlapping_​navigation_​preserves_​latest_​transition_​and_​history @issue-160` | #160; #670 | #160 cancellation handling; #142 navigation acceptance criteria | xpassed |
| 41-206 | `41-206 transition_​update_​errors_​remain_​observable @issue-160` | #160 | #160 genuine update error visibility and cleanup | xpassed |
| 41-207 | `41-207 home_​pending_​clip @issue-161` | #161 | FR-009 (#20) | xpassed |
| 41-208 | `41-208 home_​plays_​matching_​clip @issue-161` | #161 | FR-010 (#17) | xpassed |
| 41-209 | `41-209 home_​partial_​clip_​indication @issue-161` | #161 | FR-011 (#16) | xpassed |
| 41-210 | `41-210 home_​retains_​events_​after_​arrival_​and_​handoff @issue-161` | #161; #670 | FR-013 (#14) | xpassed |
| 41-211 | `41-211 events_​displays_​supplied_​history_​and_​arrivals @issue-162` | #162 | FR-035 (#83), US-001 | xpassed |
| 41-212 | `41-212 events_​selection_​shows_​matching_​metadata @issue-162` | #162; #670 | FR-042–044 (#90–92) | xpassed |
| 41-213 | `41-213 events_​handoffs_​select_​matching_​event @issue-162` | #162; #670 | FR-010 (#17), FR-042–044 (#90–92) | xpassed |
| 41-214 | `41-214 timeline_​filters_​by_​event_​time @issue-163` | #163 | FR-038–039 (#86–87), US-001 | xpassed |
| 41-215 | `41-215 timeline_​merges_​history_​and_​live_​by_​identity @issue-163` | #163 | #163 history/live identity merge; FR-009/010 | xpassed |
| 41-216 | `41-216 timeline_​opens_​matching_​event_​details @issue-163` | #163; #670 | FR-042–044 (#90–92) | xpassed |
| 41-217 | `41-217 timeline_​inline_​clip_​states_​and_​playback @issue-163` | #163 | FR-009–011 (#20, #17, #16) | xpassed |
| 41-218 | `41-218 timeline_​narrowing_​preserves_​retained_​events @issue-163` | #163; #670 | FR-013 (#14), FR-038–039 (#86–87) | xpassed |
| 41-219 | `41-219 fictional_​api_​still_​and_​rectangular_​grid_​cover_​the_​image @issue-106` | #106; #670 | FR-020 (#68); rectangular geometry and API image bytes | xpassed |
| 41-220 | `41-220 fixture_​grid_​resolutions_​can_​be_​selected @issue-106` | #106; #670 | FR-021 (#69); fixture-driven resolutions | xpassed |
| 41-221 | `41-221 source_​cells_​emit_​zero_​based_​indices_​and_​clear_​independently @issue-107` | #107; #670 | FR-022 (#70) | xpassed |
| 41-222 | `41-222 destination_​cells_​emit_​zero_​based_​indices_​and_​clear_​independently @issue-107` | #107; #670 | FR-023 (#71) | xpassed |
| 41-223 | `41-223 cell_​modes_​replace_​assignments_​and_​render_​green_​red @issue-107` | #107; #670 | FR-022–024 (#70–72); approved modes/colours | xpassed |
| 41-224 | `test_​41_​224_​replay_​guard_​allows_​only_​main_​and_​main_​mrs` | #171 | None (CI) | xpassed |
| 41-225 | `test_​41_​225_​every_​baseline_​argument_​is_​required` | #177 | FR-016 (#56); #177 AC | xpassed |
| 41-226 | `test_​41_​226_​baseline_​counts_​eligible_​tracks_​of_​selected_​hours` | #177 | FR-016 (#56); #177 AC | xpassed |
| 41-227 | `test_​41_​227_​hours_​are_​selected_​by_​storage_​file_​not_​track_​time` | #177 | FR-016 (#56); #177 AC | xpassed |
| 41-228 | `test_​41_​228_​quiet_​hour_​counts_​as_​zero_​and_​is_​listed` | #177 | FR-016 (#56); #177 AC | xpassed |
| 41-229 | `test_​41_​229_​each_​unsealed_​hour_​is_​rejected_​by_​name` | #177 | FR-016 (#56); #177 AC | xpassed |
| 41-230 | `test_​41_​230_​missing_​camera_​or_​schema_​folder_​is_​rejected` | #177 | FR-016 (#56); #177 AC | xpassed |
| 41-231 | `test_​41_​231_​selection_​without_​files_​is_​rejected` | #177 | FR-016 (#56); #177 AC | xpassed |
| 41-232 | `test_​41_​232_​duplicate_​record_​is_​counted_​and_​listed_​once` | #177 | FR-016 (#56); #177 AC | xpassed |
| 41-233 | `test_​41_​233_​ineligible_​training_​records_​are_​listed_​not_​counted` | #177 | FR-016 (#56); #177 AC | xpassed |
| 41-234 | `test_​41_​234_​manifest_​has_​checksum_​and_​config_​fingerprint` | #177 | FR-016 (#56); #177 AC | xpassed |
| 41-235 | `test_​41_​235_​rebuild_​gives_​same_​baseline_​id` | #177 | FR-016 (#56); #177 AC | xpassed |
| 41-236 | `test_​41_​236_​config_​version_​is_​fingerprint_​of_​detector_​parameters` | #176 | IF-006; #176 req 3 | xpassed |
| 41-237 | `test_​41_​237_​config_​version_​changes_​with_​detector_​parameters` | #176 | IF-006; #176 req 3 | xpassed |
| 41-238 | `test_​41_​238_​statistical_​event_​maps_​track_​end_​fields` | #176 | IF-006; #176 req 5 | xpassed |
| 41-239 | `test_​41_​239_​event_​time_​keeps_​six_​decimals_​and_​z` | #176 | IF-006; #176 req 5 | xpassed |
| 41-240 | `test_​41_​240_​heading_​is_​rounded_​then_​wrapped` | #176 | IF-006; FR-018 (#58) | xpassed |
| 41-241 | `test_​41_​241_​anomaly_​keeps_​exact_​unsmoothed_​decision_​values` | #176 | FR-004 (#53), FR-018 (#58); #176 req 1, 6 | xpassed |
| 41-242 | `test_​41_​242_​event_​id_​is_​stable_​and_​changes_​with_​baseline_​or_​config` | #176 | IF-006; #176 req 4 | xpassed |
| 41-243 | `test_​41_​243_​events_​follow_​input_​order_​not_​event_​time` | #176 | IF-006; FR-004 (#53); #176 req 6 | xpassed |
| 41-244 | `test_​41_​244_​watch_​reads_​records_​only` | #172 | FR-002; #172 | xpassed |
| 41-245 | `test_​41_​245_​watch_​selects_​camera_​and_​schema` | #172 | FR-002; #172 | xpassed |
| 41-246 | `test_​41_​246_​watch_​follows_​appends_​and_​hour_​rotation` | #172 | FR-002; supports NFR-004 | xpassed |
| 41-247 | `test_​41_​247_​watch_​resumes_​own_​cursor` | #172 | Supports NFR-004; #172 | xpassed |
| 41-248 | `test_​41_​248_​watch_​deduplicates_​record_​ids` | #172 | Data model §5.3; supports NFR-004 | xpassed |
| 41-249 | `test_​41_​249_​watch_​waits_​for_​complete_​record` | #172 | Supports NFR-004 | xpassed |
| 41-250 | `test_​41_​250_​follower_​and_​watch_​account_​for_​input` | #172 | FR-002; supports NFR-004; data model §5.1 | xpassed |
| 41-251 | `test_​41_​251_​watch_​runs_​configured_​detector` | #172 | FR-003; #172 | xpassed |
| 41-252 | `test_​41_​252_​watch_​refuses_​old_​checkpoint` | #172 | Developer decision for #172 | xpassed |
| 41-253 | `test_​41_​253_​watch_​replays_​into_​fresh_​output` | #172 | FR-002; developer decision for #172 | xpassed |
| 41-254 | `test_​41_​254_​every_​run_​argument_​is_​required` | #178 | FR-004 (#53); #178 AC | xpassed |
| 41-255 | `test_​41_​255_​run_​publishes_​flagged_​evaluation_​tracks_​with_​producer_​fields` | #178 | FR-004 (#53), FR-018 (#58), IF-006; #178 AC | xpassed |
| 41-256 | `test_​41_​256_​event_​id_​follows_​the_​agreed_​identity` | #178 | IF-006; data model 01 9.3; #178 AC | xpassed |
| 41-257 | `test_​41_​257_​training_​records_​are_​never_​detected` | #178 | FR-004 (#53); #178 AC | xpassed |
| 41-258 | `test_​41_​258_​late_​arrival_​follows_​arrival_​order_​not_​event_​time` | #178 | FR-004 (#53); #178 AC | xpassed |
| 41-259 | `test_​41_​259_​duplicate_​record_​gives_​one_​event` | #178 | FR-004 (#53); #178 AC | xpassed |
| 41-260 | `test_​41_​260_​incomplete_​last_​line_​is_​left_​for_​later` | #178 | FR-004 (#53); ADR 0009; #178 AC | xpassed |
| 41-261 | `test_​41_​261_​unusable_​baseline_​gives_​no_​events_​and_​the_​run_​goes_​on` | #322 | FR-048 (#215); ADR 0015 | xpassed |
| 41-262 | `test_​41_​262_​insufficient_​baseline_​publishes_​empty_​snapshot_​with_​warning` | #178 | FR-017 (#57); #178 AC | xpassed |
| 41-263 | `test_​41_​263_​output_​directory_​keeps_​one_​camera_​across_​restarts` (removed: #322 replaces the camera binding with one multi-camera run; see 42-223) | #178 | #178 AC | not implemented |
| 41-264 | `test_​41_​264_​second_​writer_​for_​an_​output_​file_​is_​refused` | #178 | #178 AC | xpassed |
| 41-265 | `test_​41_​265_​replacement_​baseline_​applies_​from_​the_​next_​record_​while_​following` | #322 | FR-048 (#215); ADR 0015 | xpassed |
| 41-266 | `test_​41_​266_​restart_​rebuilds_​identical_​snapshot` | #178 | FR-018 (#58), IF-006; #178 AC | xpassed |
| 41-267 | `test_​41_​267_​snapshot_​is_​replaced_​atomically` | #178 | IF-006; data model 01 9.4; #178 AC | xpassed |
| 41-268 | `test_​41_​268_​failure_​before_​replacement_​keeps_​old_​bytes` | #178 | IF-006; data model 01 9.4; #178 AC | xpassed |
| 41-269 | `test_​41_​269_​sync_​failure_​after_​replacement_​reports_​uncertain_​durability` | #178 | #178 AC | xpassed |
| 41-270 | `41-270 admin_​save_​request @issue-183` | #183; #670 | FR-025 (#73) | xpassed |
| 41-271 | `41-271 admin_​save_​feedback @issue-183` | #183; #670 | FR-034 (#82); #183 save feedback | xpassed |
| 41-272 | `test_​41_​272_​save_​response_​matches_​file` | #183, #387 | FR-025 (#73); ADR 0010 version | xpassed |
| 41-273 | `test_​41_​273_​save_​replaces_​only_​selected_​camera` | #183, #387 | FR-025 (#73); #183 atomic store | xpassed |
| 41-274 | `test_​41_​274_​invalid_​save_​preserves_​rule` | #183, #387 | FR-033 (#81); #183 malformed requests | xpassed |
| 41-275 | `test_​41_​275_​api_​saved_​rule_​survives_​restart` | #183, #387 | FR-026 (#74) | xpassed |
| 41-276 | `41-276 browser_​cross_​origin_​save @issue-183 @issue-387` | #183, #387 | #183 browser CORS request | xpassed |
| 41-277 | `test_​41_​277_​saved_​rule_​changes_​detection` | #183, #387 | FR-025 (#73), FR-034 (#82); #183 config_version | xpassed |
| 41-278 | `test_​41_​278_​api_​serves_​the_​ui_​after_​its_​routes` | #185 | #185 AC (no deployment requirement exists) | xpassed |
| 41-279 | `test_​41_​279_​without_​ui_​dir_​there_​is_​no_​ui` | #185 | #185 AC (no deployment requirement exists) | xpassed |
| 41-284 | `test_​41_​284_​api_​save_​changes_​live_​watch_​events` | #183, #387 | FR-025 (#73), FR-033 (#81), FR-034 (#82); #183 live config_version | xpassed |
| 41-285 | `test_​41_​285_​canonical_​id_​fixed_​vectors` | #158 | IF-006; approved helper contract; #158 | xpassed |
| 41-286 | `test_​41_​286_​canonical_​id_​changes_​with_​identity` | #158 | IF-006; approved helper contract; #158 | xpassed |
| 41-287 | `test_​41_​287_​grid_​detector_​uses_​shared_​id` | #158 | IF-006; #158 producer adoption | xpassed |
| 41-288 | `test_​41_​288_​migration_​adds_​detector_​fields` | #158 | IF-006; #158 schema | xpassed |
| 41-289 | `test_​41_​289_​detector_​payload_​round_​trip` | #158 | IF-006; #158 payload preservation | xpassed |
| 41-290 | `test_​41_​290_​both_​detectors_​for_​one_​track` | #158 | IF-006; ADR 0007; #158 | xpassed |
| 41-291 | `test_​41_​291_​identical_​reload_​preserves_​rows_​and_​clips` | #158 | IF-006; ADR 0007; #158 reload | xpassed |
| 41-292 | `test_​41_​292_​missing_​file_​changes_​nothing` | #158 | IF-006; #158 missing-file contract | xpassed |
| 41-293 | `test_​41_​293_​invalid_​snapshot_​changes_​nothing` | #158 | IF-006; #158 whole-file validation | xpassed |
| 41-294 | `test_​41_​294_​reload_​isolated_​by_​source_​file` | #158 | IF-006; #158 source isolation | xpassed |
| 41-295 | `test_​41_​295_​event_​and_​progress_​commit_​together` | #158 | IF-006; ADR 0007; #158 transaction | xpassed |
| 41-296 | `test_​41_​296_​api_​compatibility_​with_​detector_​fields` | #158 | IF-006; existing API/clip contract | xpassed |
| 41-297 | `test_​41_​297_​snapshot_​get_​stored_​or_​missing` | #173 | IF-005; #173 stored-image contract | xpassed |
| 41-298 | `test_​41_​298_​snapshot_​post_​replaces_​stored_​image` | #173 | IF-005; #173 newest-segment contract | xpassed |
| 41-299 | `test_​41_​299_​snapshot_​post_​rejects_​unavailable_​input` | #173 | IF-005; #173 error contract | xpassed |
| 41-300 | `test_​41_​300_​snapshot_​cache_​revalidation` | #173 | IF-005; #173 cache contract | xpassed |
| 41-301 | `test_​41_​301_​snapshot_​storage_​is_​atomic` | #173 | IF-005; #173 atomic storage/default | xpassed |
| 41-302 | `test_​41_​302_​snapshot_​cors_​allows_​post` | #173 | IF-005; #173 CORS | xpassed |
| 41-303 | `test_​41_​303_​snapshot_​survives_​clip_​cleanup` | #173 | IF-005; #173 storage separation | xpassed |
| 41-304 | `test_​41_​304_​snapshot_​extracts_​newest_​segment` | #173 | IF-005; supports FR-020 (#68); #173 | xpassed |
| 41-305 | `test_​41_​305_​migration_​adds_​nullable_​withdrawn_​at` | #190 | IF-006; #190 schema | xfailed |
| 41-306 | `test_​41_​306_​reload_​withdraws_​only_​missing_​file_​events` | #190 | IF-006; FR-011; #190 snapshot withdrawal | xfailed |
| 41-307 | `test_​41_​307_​withdrawn_​event_​and_​clip_​remain_​accessible` | #190 | IF-006; FR-011; #190 retained access | xfailed |
| 41-308 | Planned: `test_​41_​308_​polling_​client_​receives_​withdrawal` (not implemented) | #190 | IF-006; FR-011; ADR 0007; #190 feed design | not implemented |
| 41-309 | Planned: `test_​41_​309_​withdrawn_​id_​reappearance` (not implemented) | #190 | IF-006; #190 reappearance decision | not implemented |
| 41-310 | Planned: `test_​41_​310_​withdrawal_​transaction_​and_​retry` (not implemented) | #190 | IF-006; ADR 0007; #190 feed design | not implemented |
| 41-311 | `test_​41_​311_​replacement_​inherits_​matching_​clip` | #191 | IF-006; FR-008/FR-009 evidence; #191 | xfailed |
| 41-312 | `test_​41_​312_​different_​detection_​does_​not_​inherit_​clip` | #191 | IF-006; #191 six-field match | xpassed |
| 41-313 | `test_​41_​313_​ambiguous_​clip_​match_​stays_​pending` | #191 | IF-006; #191 ambiguity | xfailed |
| 41-314 | `test_​41_​314_​referenced_​clip_​is_​never_​overwritten` | #191 | FR-008/FR-009 evidence; #191 overwrite protection | xfailed |
| 41-315 | `test_​41_​315_​api_​preserves_​inherited_​clip_​path` | #191 | IF-006; #191 inherited path | xfailed |
| 41-316 | Planned: `test_​41_​316_​clip_​transfer_​concurrency_​and_​recovery` (not implemented) | #191 | IF-006; #191 concurrency/recovery design | not implemented |
| 41-317 | `test_​41_​317_​render_​passes_​with_​fictional_​values` | #186 | #186 AC (no deployment requirement exists) | xpassed |
| 41-318 | `test_​41_​318_​apply_​needs_​every_​variable` | #186 | #186 AC (secrets from CI variables) | xpassed |
| 41-319 | `test_​41_​319_​apply_​needs_​this_​projects_​image_​by_​digest` | #186 | #186 AC (deploys `IMAGE_REF`) | xpassed |
| 41-320 | `test_​41_​320_​staging_​never_​gets_​the_​camera` | #186 | #186 AC (staging never connects to the camera) | xpassed |
| 41-321 | `test_​41_​321_​a_​bad_​render_​stops_​the_​deploy` | #186 | #186 AC (pods restart when a Secret changes) | xpassed |
| 41-322 | `test_​41_​322_​access_​to_​the_​other_​environment_​stops_​the_​deploy` (removed: two-namespace contract superseded by #202) | #186 | #186 AC (environment-scoped agent access) | not implemented |
| 41-323 | `test_​41_​323_​a_​rejected_​dry_​run_​applies_​nothing` | #186, #371 | #186 AC; #371 cleanup | xpassed |
| 41-324 | `test_​41_​324_​a_​failed_​rollout_​shows_​tables_​and_​events_​not_​logs` | #186 | #186 AC (secrets never printed) | xpassed |
| 41-325 | `test_​41_​325_​apply_​checks_​then_​applies_​then_​waits` | #186, #371 | #186 AC (rollouts complete); #371 cleanup | xpassed |
| 41-326 | `test_​41_​326_​canonical_​id_​rejects_​invalid_​required_​values` | #158 | IF-006; #158 required-input contract | xpassed |
| 41-327 | `test_​41_​327_​canonical_​id_​rejects_​invalid_​event_​time` | #158 | IF-006; #158 exact timestamp contract | xpassed |
| 41-328 | `test_​41_​328_​render_​gives_​each_​environment_​its_​own_​names_​and_​label` | #202 | #202 AC (distinct names and labels, shared namespace) | xpassed |
| 41-329 | `test_​41_​329_​a_​render_​for_​another_​environment_​stops_​the_​deploy` | #202 | #202 AC (selectors and references for one environment) | xpassed |
| 41-330 | `test_​41_​330_​unprefixed_​objects_​in_​the_​namespace_​stop_​the_​deploy` | #202 | #202 AC (inspect existing resources before applying) | xpassed |
| 41-331 | `test_​41_​331_​apply_​targets_​only_​this_​environment` | #202 | #202 AC (rollout and diagnostic targets) | xpassed |

## Week 42

| W-T ID | Test | Issue | Requirement | Status |
|---------|------------------------------------------|----------|---------------------|-----------------|
| 42-1 | `test_​42_​1_​integral_​float_​counts_​load_​as_​integers` | #198 | FR-019; #198 req 1 | xpassed |
| 42-2 | `test_​42_​2_​integral_​float_​counts_​config_​runs_​detector` | #198 | FR-019; #198 req 1 | xpassed |
| 42-3 | `test_​42_​3_​integer_​thresholds_​load_​as_​floats` | #198 | FR-019; #198 req 2 | xpassed |
| 42-4 | `test_​42_​4_​invalid_​value_​is_​rejected_​at_​load_​naming_​parameter` | #198 | FR-019; #198 req 3 | xpassed |
| 42-5 | `test_​42_​5_​fingerprints_​of_​checked_​in_​configs_​are_​unchanged` | #198 | FR-019; #198 req 4 | xpassed |
| 42-6 | `test_​42_​6_​dwell_​fixture_​gives_​brief_​ranks` | #297 | FR-053, FR-054, FR-055, FR-058, FR-059, FR-060 | xpassed |
| 42-7 | `test_​42_​7_​statistics_​settings_​file_​loads_​all_​flat_​keys` | #291 | FR-096 | xpassed |
| 42-8 | `test_​42_​8_​direction_​version_​keeps_​adr_​0013_​recipe` | #291 | FR-090 | xpassed |
| 42-9 | `test_​42_​9_​dwell_​version_​matches_​pinned_​vectors` | #291 | FR-090 | xpassed |
| 42-10 | `test_​42_​10_​dwell_​version_​rejects_​invalid_​value_​naming_​parameter` | #291 | FR-090 | xpassed |
| 42-11 | `test_​42_​11_​each_​detector_​version_​changes_​only_​with_​its_​own_​keys` | #291 | FR-090 | xpassed |
| 42-12 | `test_​42_​12_​file_​version_​is_​hash_​of_​saved_​bytes` | #291 | FR-090 | xpassed |
| 42-13 | `test_​42_​13_​defaults_​file_​holds_​level_​table_​and_​decided_​ranges` | #291 | FR-096 | xpassed |
| 42-14 | `test_​42_​14_​save_​writes_​only_​the_​flat_​keys_​to_​the_​camera_​file` | #291 | FR-096 | xpassed |
| 42-15 | `test_​42_​15_​same_​settings_​give_​same_​bytes_​and_​version` | #291 | FR-090 | xpassed |
| 42-16 | `test_​42_​16_​save_​leaves_​other_​camera_​and_​ct2_​rules_​byte_​identical` | #291 | FR-096 | xpassed |
| 42-17 | `test_​42_​17_​invalid_​settings_​are_​rejected_​and_​nothing_​is_​written` | #291 | FR-096 | xpassed |
| 42-18 | `test_​42_​18_​temp_​file_​is_​synced_​before_​replace` | #291 | FR-093 | xpassed |
| 42-19 | `test_​42_​19_​failed_​replace_​keeps_​saved_​file` | #291 | FR-093 | xpassed |
| 42-20 | `test_​42_​20_​save_​killed_​before_​replace_​keeps_​old_​file_​20_​trials` | #291 | FR-093, NFR-013 | xpassed |
| 42-21 | `test_​42_​21_​reader_​sees_​complete_​old_​or_​new_​file_​while_​saves_​are_​killed` | #291 | FR-093, NFR-013 | xpassed |
| 42-22 | `test_​42_​22_​run_​starts_​with_​the_​cameras_​saved_​settings` | #291 | FR-095 | xpassed |
| 42-23 | `test_​42_​23_​run_​without_​saved_​settings_​exits_​naming_​the_​file` (removed: #322 uses defaults without a saved file; see 42-218) | #291 | FR-095 | not implemented |
| 42-24 | `test_​42_​24_​get_​returns_​settings_​levels_​versions_​and_​metadata` | #292 | FR-086, FR-090 | xpassed |
| 42-25 | `test_​42_​25_​get_​infers_​each_​level_​independently` | #292 | FR-086, FR-088 | xpassed |
| 42-26 | `test_​42_​26_​put_​saves_​complete_​settings_​and_​get_​agrees` | #292 | FR-087, FR-088, FR-090 | xpassed |
| 42-27 | `test_​42_​27_​named_​level_​sets_​only_​its_​own_​threshold` | #292 | FR-088 | xpassed |
| 42-28 | `test_​42_​28_​put_​keeps_​hidden_​fields_​and_​saves_​only_​flat_​keys` | #292 | FR-087, FR-096 | xpassed |
| 42-29 | `test_​42_​29_​put_​leaves_​ct2_​rules_​and_​other_​camera_​byte_​identical` | #292 | FR-087, FR-096 | xpassed |
| 42-30 | `test_​42_​30_​invalid_​put_​lists_​every_​field_​and_​saves_​nothing` | #292 | FR-089 | xpassed |
| 42-31 | `test_​42_​31_​each_​invalid_​field_​is_​rejected_​by_​name` | #292 | FR-089 | xpassed |
| 42-32 | `test_​42_​32_​stale_​file_​version_​gives_​409_​and_​saves_​nothing` | #292 | FR-091 | xpassed |
| 42-33 | `test_​42_​33_​second_​save_​from_​same_​version_​cannot_​overwrite_​first` | #292 | FR-091 | xpassed |
| 42-34 | `test_​42_​34_​unknown_​camera_​gives_​404_​without_​creating_​a_​file` | #292 | FR-091 | xpassed |
| 42-35 | `test_​42_​35_​threshold_​outside_​recommended_​range_​saves_​with_​warning` | #292 | FR-092, FR-089 | xpassed |
| 42-36 | `test_​42_​36_​publishes_​complete_​rule_​snapshot` | #278 | datamodell 9.4 | xpassed |
| 42-37 | `test_​42_​37_​snapshot_​replacement_​is_​atomic` | #278 | 9.4 | xpassed |
| 42-38 | `test_​42_​38_​failed_​publication_​preserves_​snapshot` | #278 | 9.4 | xpassed |
| 42-39 | `test_​42_​39_​snapshot_​writer_​does_​not_​write_​hourly_​files` | #278 | 9.8 | xpassed |
| 42-40 | `test_​42_​40_​saving_​one_​rule_​preserves_​other_​rules` | #279 | FR-105 | xpassed |
| 42-41 | `test_​42_​41_​grids_​are_​independent_​and_​may_​overlap` | #279 | FR-105 | xpassed |
| 42-42 | `test_​42_​42_​empty_​grid_​selections_​are_​saved_​disabled` | #279 | FR-105 | xpassed |
| 42-43 | `test_​42_​43_​invalid_​rule_​save_​preserves_​previous` | #279 | FR-106 | xpassed |
| 42-44 | `test_​42_​44_​dwell_​max_​seconds_​boundaries_​are_​validated` | #279 | FR-105–106 | xpassed |
| 42-45 | `test_​42_​45_​saved_​rules_​survive_​process_​restart` | #280 | FR-107 | xpassed |
| 42-46 | `test_​42_​46_​disabled_​rules_​remain_​disabled_​after_​restart` | #280 | FR-107 | xpassed |
| 42-47 | `test_​42_​47_​absent_​or_​deleted_​rule_​does_​not_​get_​default` | #280 | FR-107 | xpassed |
| 42-48 | `test_​42_​48_​delete_​only_​removes_​selected_​rule` | #281 | FR-108 | xpassed |
| 42-49 | `test_​42_​49_​deleted_​rule_​stops_​future_​detection` | #281 | FR-108 | xpassed |
| 42-50 | `test_​42_​50_​deleting_​rule_​keeps_​published_​events` | #281 | FR-108 + issuesvar | xpassed |
| 42-51 | `test_​42_​51_​every_​violation_​exposes_​camera_​track_​and_​type` | #282 | FR-113 | xpassed |
| 42-52 | `test_​42_​52_​manual_​dwell_​exposes_​duration_​and_​applied_​limit` (removed: #640 moves the rule to frames; see 46-442) | #282 | FR-113 | not implemented |
| 42-53 | `test_​42_​53_​one_​track_​can_​publish_​all_​rule_​violations` (removed: #640 moves the rule to frames; see 46-446) | #282 | FR-113 | not implemented |
| 42-54 | `test_​42_​54_​changing_​one_​rule_​preserves_​other_​event_​identity` (removed: #640 moves the rule to frames; see 46-446) | #282 | FR-113, #277 | not implemented |
| 42-55 | `test_​42_​55_​completed_​person_​track_​reaches_​each_​enabled_​rule` | #283 | FR-109 | xpassed |
| 42-56 | `test_​42_​56_​incomplete_​or_​non_​person_​tracks_​are_​not_​evaluated` | #283 | FR-109 | xpassed |
| 42-57 | `test_​42_​57_​receipt_​uses_​saved_​configuration` | #283 | FR-109 | xpassed |
| 42-58 | `test_​42_​58_​disabled_​and_​other_​camera_​rules_​are_​not_​evaluated` | #283 | FR-109 | xpassed |
| 42-59 | `test_​42_​59_​wrong_​way_​requires_​enabled_​rule` | #284 | FR-110 | xpassed |
| 42-62 | `test_​42_​62_​forbidden_​zone_​detects_​entry_​and_​start_​inside` (removed: #640 moves the rule to frames; see 46-440) | #285 | FR-111 | not implemented |
| 42-63 | `test_​42_​63_​forbidden_​zone_​uses_​its_​own_​grid` (removed: #640 moves the rule to frames; see 46-440) | #285 | FR-111 | not implemented |
| 42-64 | `test_​42_​64_​forbidden_​zone_​emits_​once_​per_​track` (removed: #640 moves the rule to frames; see 46-440) | #285 | FR-111 + issuesvar | not implemented |
| 42-65 | `test_​42_​65_​forbidden_​zone_​event_​uses_​first_​entry_​sample` (removed: #640 moves the rule to frames; see 46-440) | #285 | FR-111 + issuesvar | not implemented |
| 42-66 | `test_​42_​66_​dwell_​requires_​strict_​limit_​exceedance` (removed: #640 moves the rule to frames; see 46-442) | #286 | FR-112 | not implemented |
| 42-67 | `test_​42_​67_​dwell_​uses_​timestamps_​not_​rounded_​duration` (removed: #640 moves the rule to frames; see 46-442) | #286 | FR-112 | not implemented |
| 42-68 | `test_​42_​68_​dwell_​event_​time_​is_​start_​plus_​limit` (removed: #640 moves the rule to frames; see 46-442) | #286 | FR-112 + issuesvar | not implemented |
| 42-69 | `test_​42_​69_​dwell_​uses_​camera_​specific_​limit` (removed: #640 moves the rule to frames; see 46-444) | #286 | FR-112 | not implemented |
| 42-70 | `test_​42_​70_​below_​maximum_​saves_​without_​split_​warning` | #287 | FR-068 | xpassed |
| 42-71 | `test_​42_​71_​maximum_​saves_​with_​split_​warning` | #287 | FR-068 | xpassed |
| 42-72 | `test_​42_​72_​above_​maximum_​rejected_​without_​change` | #287 | FR-068, FR-106 | xpassed |
| 42-73 | `test_​42_​73_​invalid_​save_​names_​the_​invalid_​input` | #279 | FR-106 | xpassed |
| 42-74 | — (specified: `restarted_​watcher_​uses_​restored_​configuration`; no test function) | #280 | FR-107 | not implemented |
| 42-75 | `test_​42_​75_​published_​rule_​events_​are_​loadable` | #282 | FR-113, IF-006 | xpassed |
| 42-76 | `test_​42_​76_​snapshot_​publication_​flushes_​and_​syncs_​in_​order` | #278 | datamodell 9.4 | xpassed |
| 42-77 | `test_​42_​77_​restart_​after_​publish_​before_​checkpoint_​does_​not_​duplicate` | #278 | 9.4, omleverans | xpassed |
| 42-78 | `test_​42_​78_​only_​staging_​is_​deployed` | #316 | #316 req 1 (no deployment requirement exists) | xpassed |
| 42-79 | `test_​42_​79_​the_​deploy_​checks_​the_​public_​address` | #332 | #332 req 3 (post-deploy check) | xpassed |
| 42-80 | `test_​42_​80_​the_​check_​fails_​unless_​https_​asks_​for_​the_​password` | #332 | #332 req 3 | xpassed |
| 42-81 | `test_​42_​81_​the_​check_​fails_​unless_​http_​redirects_​to_​https` | #332 | #332 req 3; no password over HTTP | xpassed |
| 42-82 | `test_​42_​82_​the_​check_​fails_​unless_​health_​answers_​behind_​the_​password` | #332 | #332 req 3 | xpassed |
| 42-83 | `test_​42_​83_​the_​password_​file_​needs_​salted_​hashes` | #332 | #332 req 4 (salted hashes) | xpassed |
| 42-84 | `test_​42_​84_​a_​short_​postgres_​password_​is_​refused` | #332 | #332 req 2 (PostgreSQL password) | xpassed |
| 42-85 | `test_​42_​85_​records_​follower_​writes_​every_​listed_​camera` | #317 | FR-048 | xpassed |
| 42-86 | `test_​42_​86_​duplicate_​camera_​id_​or_​host_​names_​both_​files` | #317 | FR-048 | xpassed |
| 42-87 | `test_​42_​87_​capture_​connects_​to_​every_​listed_​camera` | #317 | FR-048 | xpassed |
| 42-88 | `test_​42_​88_​one_​failing_​camera_​is_​retried_​while_​the_​other_​keeps_​writing` | #317 | FR-048 | xpassed |
| 42-89 | `test_​42_​89_​capture_​sets_​every_​camera_​clock_​and_​goes_​on_​when_​one_​fails` | #317 | FR-048 | xpassed |
| 42-90 | `test_​42_​90_​clock_​reports_​the_​offset_​of_​every_​listed_​camera` | #317 | FR-048 | xpassed |
| 42-91 | `test_​42_​91_​watcher_​refuses_​several_​cameras` (removed: #321 makes the watcher follow every camera; replaced by 42-168 to 42-173) | #317 | FR-048 | not implemented |
| 42-92 | `test_​42_​92_​query_​api_​serves_​events_​with_​several_​cameras_​listed` | #317 | FR-048 | xpassed |
| 42-93 | `test_​42_​93_​buffer_​records_​every_​camera_​into_​its_​own_​folder` | #320 | FR-048, FR-007 | xpassed |
| 42-94 | `test_​42_​94_​one_​failing_​stream_​is_​retried_​while_​the_​other_​records` | #320 | FR-048, FR-007 | xpassed |
| 42-95 | `test_​42_​95_​clip_​is_​cut_​from_​the_​event_​cameras_​folder` | #320 | FR-048, FR-008 | xpassed |
| 42-96 | `test_​42_​96_​video_​health_​names_​every_​camera_​without_​fresh_​video` | #320 | FR-048 | xpassed |
| 42-97 | `test_​42_​97_​still_​is_​taken_​and_​served_​for_​every_​listed_​camera` | #320 | FR-048 | xpassed |
| 42-98 | `test_​42_​98_​migration_​adds_​nullable_​reviewed_​at` | #264 | FR-051 | xpassed |
| 42-99 | `test_​42_​99_​every_​event_​has_​reviewed_​at_​null_​until_​marked` | #264 | FR-051 | xpassed |
| 42-100 | `test_​42_​100_​put_​reviewed_​marks_​the_​event_​once` | #264 | FR-051 | xpassed |
| 42-101 | `test_​42_​101_​marking_​an_​unknown_​event_​is_​404` | #264 | FR-051 | xpassed |
| 42-102 | `test_​42_​102_​mark_​survives_​restart_​and_​reload` | #264 | FR-051 | xpassed |
| 42-103 | `test_​42_​103_​no_​route_​clears_​the_​mark` | #264 | FR-051 | xpassed |
| 42-104 | `test_​42_​104_​migration_​adds_​nullable_​image_​path` | #328 | FR-052 | xpassed |
| 42-105 | `test_​42_​105_​image_​is_​the_​frame_​at_​the_​event_​moment` | #328 | FR-052 | xpassed |
| 42-106 | `test_​42_​106_​no_​image_​without_​video_​at_​the_​event` | #328 | FR-052 | xpassed |
| 42-107 | `test_​42_​107_​clip_​without_​image_​gets_​it_​on_​a_​later_​pass` | #328 | FR-052, NFR-002 | xpassed |
| 42-108 | `test_​42_​108_​api_​returns_​and_​serves_​the_​image` | #328 | FR-052 | xpassed |
| 42-109 | `test_​42_​109_​detector_​filter_​returns_​only_​that_​detector` | #327 | FR-065 | xpassed |
| 42-110 | `test_​42_​110_​detector_​combines_​with_​every_​filter` | #327 | FR-065 | xpassed |
| 42-111 | `test_​42_​111_​without_​detector_​every_​event_​is_​returned` | #327 | FR-065 | xpassed |
| 42-112 | `test_​42_​112_​other_​detector_​value_​is_​422` | #327 | FR-065 | xpassed |
| 42-113 | `test_​42_​113_​sprint_​2_​events_​are_​served_​as_​written` | #326 | FR-050, FR-064 | xpassed |
| 42-114 | `test_​42_​114_​sprint_​2_​events_​survive_​restart_​and_​reload` | #326 | FR-050, FR-064 | xpassed |
| 42-115 | `test_​42_​115_​raw_​store_​ends_​an_​unfinished_​last_​line` | #205 | Bug #205 (ADR 0009) | xpassed |
| 42-116 | `test_​42_​116_​record_​writer_​ends_​an_​unfinished_​last_​line` | #205 | Bug #205 (ADR 0009) | xpassed |
| 42-117 | `test_​42_​117_​watcher_​keeps_​a_​snapshot_​with_​an_​unfinished_​last_​line` | #205 | Bug #205 (ADR 0009) | xpassed |
| 42-118 | `test_​42_​118_​read_​records_​logs_​an_​invalid_​line_​and_​goes_​on` | #205 | Bug #205 (ADR 0009) | xpassed |
| 42-119 | `test_​42_​119_​capture_​writes_​a_​status_​file_​per_​camera` | #324 | FR-049 | xpassed |
| 42-120 | `test_​42_​120_​status_​gives_​the_​reason_​a_​camera_​stopped` | #324 | FR-049 | xpassed |
| 42-121 | `test_​42_​121_​clean_​stop_​writes_​stopped` | #324 | FR-049 | xpassed |
| 42-122 | `test_​42_​122_​status_​is_​refreshed_​by_​rename_​at_​least_​every_​5_​s` | #324 | FR-049 | xpassed |
| 42-123 | `test_​42_​123_​health_​cameras_​reports_​every_​camera` | #324 | FR-049 | xpassed |
| 42-124 | `test_​42_​124_​metadata_​not_​delivering_​and_​why` (case `stopped-old` added in #368) | #324, #368 | FR-049 | xpassed |
| 42-125 | `test_​42_​125_​video_​not_​delivering` | #324 | FR-049 | xpassed |
| 42-126 | `test_​42_​126_​status_​dir_​is_​in_​env_​example` | #324 | FR-049 | xpassed |
| 42-127 | `test_​42_​127_​second_​camera_​config_​file` | #323 | FR-048 | xpassed |
| 42-128 | `test_​42_​128_​both_​cameras_​are_​listed` | #323 | FR-048 | xpassed |
| 42-129 | Manual, Level 4: live check of both cameras on the lab computer | #323 | FR-048 | xpassed |
| 42-130 | `test_​42_​130_​get_​returns_​each_​saved_​type` | #315 | FR-105, FR-027 | xpassed |
| 42-131 | `test_​42_​131_​saved_​types_​are_​returned_​after_​restart` | #315 | FR-107 | xpassed |
| 42-132 | `test_​42_​132_​get_​without_​saved_​configuration_​is_​404` | #315 | FR-108 | xpassed |
| 42-133 | `test_​42_​133_​delete_​is_​204_​also_​when_​nothing_​is_​saved` | #315 | FR-108 | xpassed |
| 42-134 | `test_​42_​134_​unknown_​type_​is_​404_​on_​every_​route` | #315 | IF-005 | xpassed |
| 42-135 | `test_​42_​135_​unknown_​camera_​is_​404_​on_​every_​route` | #315 | IF-005 | xpassed |
| 42-136 | `test_​42_​136_​old_​rule_​route_​keeps_​detail_​errors` (removed: #387 removes the old route; replaced by 45-9) | #315 | IF-005 | not implemented |
| 42-137 | `test_​42_​137_​invalid_​save_​lists_​errors` | #315 | FR-106 | xpassed |
| 42-138 | `test_​42_​138_​cors_​allows_​delete_​from_​the_​ui` | #315 | FR-108 | xpassed |
| 42-139 | `42-139 admin_​shows_​the_​saved_​still_​from_​the_​query_​api @issue-106` | #106; #670 | FR-020 (#68); IF-005 | xpassed |
| 42-140 | `42-140 take_​new_​still_​shows_​the_​returned_​image @issue-106` | #106; #670 | FR-020 (#68); IF-005 | xpassed |
| 42-141 | `42-141 failed_​still_​shows_​the_​api_​message @issue-106` | #106; #670 | FR-020 (#68); IF-005 | xpassed |
| 42-142 | `42-142 admin_​offers_​the_​agreed_​grid_​resolutions @issue-106` | #106; #670 | FR-021 (#69) | xpassed |
| 42-143 | `42-143 admin_​shows_​the_​placeholder_​with_​grid_​without_​a_​still @issue-106` (no still taken; API offline) | #106; #670 | FR-020 (#68) | xpassed |
| 42-144 | `42-144 camera_​filter_​shows_​only_​that_​camera @issue-294` | #294 | FR-036 (#84) | xpassed |
| 42-145 | `42-145 event_​type_​filter_​shows_​only_​that_​type @issue-294` | #294 | FR-037 (#85) | xpassed |
| 42-146 | `42-146 time_​interval_​filter_​sends_​start_​and_​end @issue-294` | #294 | FR-038 (#86) | xpassed |
| 42-147 | `42-147 combined_​filters_​show_​only_​events_​matching_​all @issue-294` | #294 | FR-039 (#87) | xpassed |
| 42-148 | `42-148 clear_​filters_​shows_​every_​event_​and_​notifications_​continue @issue-294` | #294 | FR-040 (#88) | xpassed |
| 42-149 | `42-149 arrivals_​while_​filtered_​follow_​the_​filters @issue-294` | #294 | FR-039 (#87) | xpassed |
| 42-150 | `42-150 detector_​choice_​is_​shown_​for_​every_​event_​type @issue-268 @issue-905` | #268; #670; #905 | FR-067 (#233) | xpassed |
| 42-151 | `42-151 statistical_​and_​manual_​send_​the_​detector @issue-268` | #268; #670 | FR-067 (#233) | xpassed |
| 42-152 | `42-152 a_​type_​change_​keeps_​the_​detector_​and_​clear_​drops_​it @issue-268 @issue-905` | #268; #670; #905 | FR-067 (#233) | xpassed |
| 42-153 | `42-153 mark_​as_​reviewed_​sends_​one_​put_​and_​shows_​the_​answer @issue-265` | #265 | FR-045 (#212) | xpassed |
| 42-154 | `42-154 a_​failed_​mark_​keeps_​the_​event_​unreviewed_​and_​can_​be_​retried @issue-265` | #265 | FR-045 (#212) | xpassed |
| 42-155 | `42-155 a_​reviewed_​event_​offers_​no_​mark @issue-265` | #265 | FR-045 (#212) | xpassed |
| 42-156 | `42-156 every_​row_​shows_​its_​reviewed_​state_​as_​text @issue-266` | #266 | FR-046 (#213), FR-047 (#214) | xpassed |
| 42-157 | `42-157 marking_​updates_​the_​row_​without_​a_​reload @issue-266` | #266 | FR-046 (#213) | xpassed |
| 42-158 | `42-158 statistical_​long_​dwell_​shows_​reason_​duration_​and_​detector @issue-267` | #267 | FR-066 (#232) | xpassed |
| 42-159 | `42-159 manual_​long_​dwell_​shows_​duration_​and_​detector @issue-267` | #267; #670 | FR-066 (#232) | xpassed |
| 42-160 | `42-160 event_​image_​loads_​from_​image_​path @issue-329` | #329 | FR-052 (#219), FR-041 | xpassed |
| 42-161 | `42-161 event_​without_​video_​says_​no_​image @issue-329` | #329 | FR-052 (#219) | xpassed |
| 42-162 | `42-162 image_​appears_​without_​a_​reload_​once_​it_​exists @issue-329` | #329 | FR-052 (#219) | xpassed |
| 42-163 | `42-163 all_​cameras_​delivering_​shows_​no_​camera_​warning @issue-325 @issue-837` | #325; #837 | FR-049 (#216) | xpassed |
| 42-164 | `42-164 stopped_​metadata_​names_​the_​camera_​part_​and_​time @issue-325 @issue-837` | #325; #837 | FR-049 (#216) | xpassed |
| 42-165 | `42-165 stopped_​video_​names_​the_​camera_​part_​and_​time @issue-325 @issue-837` | #325; #837 | FR-049 (#216) | xpassed |
| 42-166 | `42-166 api_​offline_​shows_​no_​camera_​warning @issue-325 @issue-837` | #325; #837 | FR-049 (#216) | xpassed |
| 42-167 | `42-167 the_​warning_​goes_​once_​the_​camera_​delivers @issue-325 @issue-837` | #325; #837 | FR-049 (#216) | xpassed |
| 42-168 | `test_​42_​168_​watch_​evaluates_​every_​camera_​with_​its_​own_​rule` | #321 | FR-048 (#215); AD-19 | xpassed |
| 42-169 | `test_​42_​169_​watch_​keeps_​a_​cursor_​per_​camera` | #321 | FR-048 (#215); AD-19 | xpassed |
| 42-170 | `test_​42_​170_​camera_​without_​rule_​gets_​no_​default_​and_​no_​events` | #321 | FR-048 (#215); AD-19 | xpassed |
| 42-171 | `test_​42_​171_​error_​in_​one_​camera_​is_​logged_​and_​others_​go_​on` | #321 | FR-048 (#215); AD-19 | xpassed |
| 42-172 | `test_​42_​172_​old_​single_​cursor_​state` | #321 | FR-048 (#215); AD-19 | xpassed |
| 42-173 | `test_​42_​173_​record_​that_​fails_​evaluation_​is_​skipped_​once` | #321 | FR-048 (#215); AD-19 (review of !190) | xpassed |
| 42-174 | `42-174 admin_​opens_​the_​saved_​wrong_​way_​rule @issue-295` | #295; #670 | FR-027 (#75) | xpassed |
| 42-175 | `42-175 saved_​cells_​can_​be_​edited_​and_​saved @issue-295` | #295; #670 | FR-027 (#75) | xpassed |
| 42-176 | `42-176 reopening_​after_​a_​save_​shows_​the_​saved_​replacement @issue-295` | #295; #670 | FR-027 (#75), FR-103 (#252) | xpassed |
| 42-177 | `42-177 nothing_​saved_​opens_​an_​empty_​editor @issue-295` | #295; #670 | FR-027 (#75) | xpassed |
| 42-178 | `42-178 a_​failed_​read_​is_​not_​shown_​as_​the_​saved_​rule @issue-295` (error; offline) | #295; #670 | FR-027 (#75) | xpassed |
| 42-179 | `42-179 forbidden_​zone_​editor_​has_​the_​still_​and_​its_​own_​grid @issue-272` | #272; #670 | FR-103 (#252) | xpassed |
| 42-180 | `42-180 cells_​toggle_​with_​a_​mark_​besides_​colour @issue-272` | #272; #670 | FR-103 (#252) | xpassed |
| 42-181 | `42-181 forbidden_​zone_​resolution_​is_​independent @issue-272` | #272; #670 | FR-103 (#252) | xpassed |
| 42-182 | `42-182 save_​sends_​only_​the_​forbidden_​zone @issue-272` | #272; #670 | FR-103 (#252), FR-105 (#254) | xpassed |
| 42-183 | `42-183 reopening_​shows_​the_​saved_​forbidden_​zone @issue-272` | #272; #670 | FR-103 (#252) | xpassed |
| 42-184 | `42-184 a_​rejected_​save_​shows_​the_​api_​message @issue-272` | #272; #670 | FR-106 (#255) | xpassed |
| 42-185 | `42-185 long_​dwell_​rule_​based_​and_​statistical_​open_​their_​editors @issue-273` | #273; #670 | FR-103 (#252) | xpassed |
| 42-186 | `42-186 save_​sends_​max_​seconds_​only @issue-273` | #273; #670 | FR-103 (#252), FR-105 (#254) | xpassed |
| 42-187 | `42-187 reopening_​converts_​max_​seconds_​to_​minutes_​and_​seconds @issue-273`, `42-187 nothing_​saved_​leaves_​the_​fields_​empty @issue-273` | #273; #670 | FR-103 (#252) | xpassed |
| 42-188 | `42-188 invalid_​time_​is_​shown_​at_​the_​field_​and_​not_​saved @issue-273` (5 inputs) | #273; #670 | FR-106 (#255) | xpassed |
| 42-189 | `42-189 ten_​minutes_​is_​saved_​with_​its_​warning @issue-273` | #273; #670 | FR-068 (#287) | xpassed |
| 42-190 | `42-190 a_​rejected_​save_​shows_​the_​api_​message_​at_​the_​field @issue-273` | #273; #670 | FR-106 (#255) | xpassed |
| 42-191 | `42-191 confirming_​applies_​the_​resolution_​and_​clears_​the_​cells @issue-274` | #274; #670 | FR-104 (#253) | xpassed |
| 42-192 | `42-192 cancelling_​keeps_​the_​resolution_​and_​the_​cells @issue-274` | #274; #670 | FR-104 (#253) | xpassed |
| 42-193 | `42-193 without_​selected_​cells_​the_​resolution_​applies_​directly @issue-274` | #274; #670 | FR-104 (#253) | xpassed |
| 42-194 | `42-194 forbidden_​zone_​asks_​too_​and_​leaves_​wrong_​way_​unchanged @issue-274 @issue-673` | #274; #670; #673 | FR-104 (#253); FR-115 | xpassed |
| 42-195 | `42-195 statistical_​settings_​show_​the_​saved_​levels_​and_​values @issue-269` | #269; #670 | FR-097 (#246) | xpassed |
| 42-196 | `42-196 labels_​come_​from_​the_​api_​and_​fixed_​values_​are_​not_​editable @issue-269` | #269; #670 | FR-097 (#246) | xpassed |
| 42-197 | `42-197 unknown_​camera_​is_​said @issue-269` | #269; #670 | FR-097 (#246) | xpassed |
| 42-198 | `42-198 each_​detector_​offers_​the_​levels_​with_​their_​rates @issue-270` | #270; #670 | FR-098 (#247) | xpassed |
| 42-199 | `42-199 a_​level_​fills_​only_​its_​own_​threshold @issue-270` | #270; #670 | FR-098 (#247) | xpassed |
| 42-200 | `42-200 a_​typed_​threshold_​without_​a_​level_​is_​custom @issue-270` | #270; #670 | FR-099 (#248) | xpassed |
| 42-201 | `42-201 advanced_​settings_​have_​a_​field_​and_​ranges_​per_​editable_​parameter @issue-270` | #270; #670 | FR-099 (#248) | xpassed |
| 42-202 | `42-202 save_​sends_​the_​settings_​the_​levels_​and_​the_​loaded_​version @issue-271` | #271; #670 | FR-100 (#249) | xpassed |
| 42-203 | `42-203 a_​saved_​answer_​shows_​the_​versions_​and_​warnings @issue-271` | #271; #670 | FR-101 (#250) | xpassed |
| 42-204 | `42-204 a_​rejected_​value_​is_​shown_​at_​its_​field_​and_​kept @issue-271` | #271; #670 | FR-101 (#250) | xpassed |
| 42-205 | `42-205 a_​version_​conflict_​offers_​to_​reload @issue-271` | #271; #670 | FR-101 (#250) | xpassed |
| 42-206 | `42-206 a_​save_​for_​an_​unknown_​camera_​is_​said @issue-271` | #271; #670 | FR-101 (#250) | xpassed |
| 42-207 | `42-207 events_​of_​one_​track_​arriving_​together_​each_​notify @issue-275` | #275; #670 | FR-114 (#263) | xpassed |
| 42-208 | `42-208 a_​later_​event_​of_​the_​track_​adds_​a_​notification @issue-275` | #275; #670 | FR-114 (#263) | xpassed |
| 42-209 | `42-209 manual_​long_​dwell_​notifies_​with_​camera_​track_​time_​and_​type @issue-275` | #275 | FR-114 (#263) | xpassed |
| 42-210 | `42-210 each_​notification_​opens_​its_​own_​event @issue-275` | #275; #670 | FR-114 (#263) | xpassed |
| 42-211 | `42-211 admin_​lists_​every_​camera_​and_​selects_​the_​first @issue-347` | #347; #670 | FR-115 (#346) | xpassed |
| 42-212 | `42-212 choosing_​a_​camera_​shows_​its_​still_​and_​saved_​rule @issue-347` | #347; #670 | FR-115 (#346) | xpassed |
| 42-213 | `42-213 a_​save_​after_​the_​switch_​goes_​to_​that_​camera_​only @issue-347` | #347; #670 | FR-115 (#346) | xpassed |
| 42-214 | `42-214 statistical_​settings_​are_​read_​for_​the_​chosen_​camera @issue-347` | #347; #670 | FR-115 (#346) | xpassed |
| 42-215 | `42-215 unsaved_​edits_​ask_​before_​switching_​camera @issue-347` | #347; #670 | FR-115 (#346) | xpassed |
| 42-216 | `test_​42_​216_​every_​listed_​camera_​is_​scored_​with_​its_​own_​settings_​and_​baseline` | #322 | FR-048 (#215); AD-19; ADR 0015 | xpassed |
| 42-217 | `test_​42_​217_​run_​takes_​no_​camera_​or_​baseline_​option` | #322 | FR-048 (#215); AD-19; ADR 0015 | xpassed |
| 42-218 | `test_​42_​218_​camera_​without_​settings_​file_​is_​scored_​with_​defaults` | #322 | FR-048 (#215); AD-19; ADR 0014 | xpassed |
| 42-219 | `test_​42_​219_​camera_​without_​usable_​baseline_​gets_​no_​events_​and_​others_​are_​scored` | #322 | FR-048 (#215); FR-017; FR-058; AD-19 | xpassed |
| 42-220 | `test_​42_​220_​tracks_​read_​without_​a_​baseline_​are_​not_​scored_​later` | #322 | FR-048 (#215); AD-19; ADR 0015 | xpassed |
| 42-221 | `test_​42_​221_​hand_​built_​baseline_​applies_​from_​the_​next_​record_​and_​replays_​the_​same` | #322 | FR-048 (#215); AD-19; ADR 0015 | xpassed |
| 42-222 | `test_​42_​222_​each_​camera_​keeps_​its_​own_​cursor_​and_​every_​publish_​holds_​all_​cameras` | #322 | FR-048 (#215); AD-19; ADR 0015 | xpassed |
| 42-223 | `test_​42_​223_​folder_​is_​not_​bound_​to_​a_​camera_​and_​one_​run_​per_​folder` | #322 | FR-048 (#215); AD-19; ADR 0015 | xpassed |
| 42-224 | `test_​42_​224_​one_​listed_​camera_​publishes_​the_​same_​bytes_​as_​before` | #322 | FR-048 (#215); AD-19; ADR 0015 | xpassed |
| 42-225 | `test_​42_​225_​statistics_​routes_​know_​every_​listed_​camera` | #292 | FR-048 (#215); FR-091; ADR 0014 | xpassed |
| 42-226 | `test_​42_​226_​long_​dwell_​snapshot_​holds_​every_​listed_​camera` | #322 | FR-048 (#215); AD-19; needs #297 | xpassed |
| 42-227 | `test_​42_​227_​saved_​settings_​apply_​from_​the_​next_​record_​without_​restart` | #293 | FR-094 (#243); ADR 0014; ADR 0015; needs #322 | xpassed |
| 42-228 | `test_​42_​228_​late_​record_​uses_​the_​settings_​at_​reading_​and_​earlier_​lines_​are_​not_​rescored` | #293 | FR-094 (#243); ADR 0014; ADR 0015; needs #322 | xpassed |
| 42-229 | `test_​42_​229_​change_​without_​k_​or_​d_​min_​keeps_​the_​direction_​baseline` | #293 | FR-094 (#243); ADR 0014; needs #322 | xpassed |
| 42-230 | `test_​42_​230_​rebuild_​after_​k_​or_​d_​min_​does_​not_​hold_​up_​scoring` | #293 | FR-094 (#243); ADR 0014; ADR 0015; needs #322 | xpassed |
| 42-231 | `test_​42_​231_​new_​settings_​and_​baseline_​apply_​after_​the_​rebuild_​finishes` | #293 | FR-094 (#243); ADR 0014; ADR 0015; needs #322 | xpassed |
| 42-232 | `test_​42_​232_​a_​save_​for_​one_​camera_​leaves_​the_​other_​cameras_​settings` | #293 | FR-094 (#243); ADR 0014; needs #322 | xpassed |
| 42-233 | `test_​42_​233_​replay_​changes_​settings_​at_​the_​same_​records` | #293 | FR-094 (#243); ADR 0015; needs #322 | xpassed |
| 42-234 | `test_​42_​234_​image_​is_​the_​frame_​where_​the_​person_​is_​seen_​best` | #328 | FR-052 | xpassed |
| 42-235 | `test_​42_​235_​restart_​with_​new_​records_​adds_​only_​their_​events_​after_​the_​published_​lines` | #348 | FR-076 (#299); ADR 0015 | xpassed |
| 42-236 | `test_​42_​236_​alpha_​changed_​while_​stopped_​applies_​after_​the_​cursor` | #348 | FR-076 (#299); ADR 0014; ADR 0015 | xpassed |
| 42-237 | `test_​42_​237_​baseline_​put_​in_​place_​while_​stopped_​applies_​after_​the_​cursor` | #348 | FR-076 (#299); ADR 0015 | xpassed |
| 42-238 | `test_​42_​238_​no_​record_​before_​the_​cursor_​is_​scored_​again` | #348 | FR-076 (#299); ADR 0015 | xpassed |
| 42-239 | `test_​42_​239_​replay_​writes_​the_​same_​wrong_​direction_​bytes_​from_​the_​stored_​history` | #348 | FR-076 (#299); ADR 0015 | xpassed |
| 42-240 | `test_​42_​240_​replay_​writes_​the_​same_​long_​dwell_​bytes_​from_​the_​stored_​history` | #348 | FR-076 (#299); ADR 0015; needs #322; needs #297 | xfailed |
| 42-241 | `test_​42_​241_​restart_​from_​an_​older_​cursor_​leaves_​each_​event_​id_​once` | #348 | FR-076 (#299); ADR 0015 | xpassed |
| 42-242 | `test_​42_​242_​no_​publish_​has_​fewer_​lines_​than_​the_​one_​before` | #348 | FR-076 (#299); ADR 0015 | xpassed |
| 42-243 | `test_​42_​243_​one_​camera_​without_​changes_​keeps_​events_​ids_​and_​files` | #348 | FR-076 (#299); ADR 0015 | xpassed |
| 42-244 | `test_​42_​244_​brief_​track_​gives_​the_​brief_​event` | #297 | FR-054, FR-056, FR-057, FR-062, FR-063 | xpassed |
| 42-245 | `test_​42_​245_​each_​probe_​is_​scored_​as_​expected` | #297 | FR-054, FR-055, FR-056, FR-061 | xpassed |
| 42-246 | `test_​42_​246_​local_​start_​hour_​follows_​daylight_​saving_​time` | #297 | FR-059 | xpassed |
| 42-247 | `test_​42_​247_​insufficient_​all_​day_​baseline_​gives_​no_​event_​and_​a_​warning` | #297 | FR-058 | xpassed |
| 42-248 | `test_​42_​248_​skipped_​tracks_​are_​not_​scored_​and_​counted_​per_​reason` | #297 | FR-060 | xpassed |
| 42-249 | `test_​42_​249_​every_​event_​reason_​states_​duration_​hours_​and_​typical_​stay` | #297 | FR-062 | xpassed |
| 42-250 | `test_​42_​250_​baseline_​command_​writes_​the_​dwell_​baseline_​with_​a_​manifest` | #297 | FR-053; ADR 0015 | xpassed |
| 42-251 | `test_​42_​251_​run_​publishes_​long_​dwell_​beside_​wrong_​direction_​with_​the_​dwell_​config_​version` | #297 | FR-056, FR-057, FR-063; ADR 0014; ADR 0015 | xpassed |
| 42-252 | `test_​42_​252_​same_​records_​and_​settings_​give_​byte_​identical_​baseline_​and_​events` | #297 | NFR-010; FR-053 | xpassed |
| 42-253 | `test_​42_​253_​dwell_​setting_​never_​changes_​direction_​event_​ids` | #297 | ADR 0014 | xpassed |
| 42-254 | `test_​42_​254_​dwell_​build_​and_​run_​load_​no_​ai_​model` | #297 | NFR-007 | xpassed |
| 42-255 | `test_​42_​255_​failed_​history_​save_​leaves_​event_​file_​and_​cursor_​unchanged` | #348 | FR-076 (#299); ADR 0015 | xpassed |
| 42-256 | `test_​42_​256_​older_​manifest_​uses_​original_​settings_​history` | #348 | FR-076 (#299); ADR 0014; ADR 0015 | xpassed |
| 42-257 | `test_​42_​257_​multicamera_​replay_​preserves_​publication_​order` | #322 | FR-048 (#215); AD-19; ADR 0015 | xpassed |
| 42-258 | `test_​42_​258_​hand_​built_​baseline_​is_​seen_​without_​restart` | #322 | FR-048 (#215); AD-19; ADR 0015 | xpassed |
| 42-259 | `test_​42_​259_​legacy_​cursor_​migrates_​before_​adding_​a_​second_​camera` | #322 | FR-048 (#215); AD-19; ADR 0015 | xpassed |

## Week 43

| W-T ID | Test | Issue | Requirement | Status |
|---------|------------------------------------------|----------|---------------------|-----------------|
| 43-1 | `test_​43_​1_​replay_​matches_​after_​failed_​publish_​and_​camera_​reconfiguration` | #322 | FR-048 (#215); ADR 0015 | xpassed |
| 43-2 | `test_​43_​2_​invalid_​baseline_​counts_​are_​isolated` | #322 | FR-048 (#215); AD-19; ADR 0015 | xpassed |
| 43-3 | `43-3 an_​empty_​field_​counts_​as_​zero @issue-273` (2 inputs) | #273; #670 | FR-103 (#252), FR-106 (#255) | xpassed |

## Week 44

| W-T ID | Test | Issue | Requirement | Status |
|---------|------------------------------------------|----------|---------------------|-----------------|
| 44-1 | `44-1 wrong_​way_​save_​uses_​the_​new_​route @issue-386` | #386; #670 | FR-103 (#252), FR-105 (#254) | xpassed |
| 44-2 | `44-2 empty_​a_​and_​b_​save_​a_​disabled_​wrong_​way_​rule @issue-386` | #386; #670 | FR-105 (#254), FR-106 (#255) | xpassed |
| 44-3 | `44-3 an_​invalid_​selection_​shows_​the_​api_​message_​and_​keeps_​the_​saved_​rule @issue-386` | #386; #670 | FR-106 (#255) | xpassed |
| 44-4 | `test_​44_​4_​full_​quota_​cleanup_​protects_​live_​pods_​and_​statefulsets` | #371 | #371 acceptance criteria; ADR 0012 | xpassed |
| 44-5 | `test_​44_​5_​failed_​deploy_​only_​removes_​preexisting_​unused_​secrets` | #371 | #371 failure handling | xpassed |
| 44-6 | `test_​44_​6_​failed_​inventory_​read_​stops_​before_​deletion` | #371 | #371 reference protection | xpassed |
| 44-7 | `test_​44_​7_​incomplete_​render_​never_​reaches_​cleanup` | #371 | #371 reference protection | xpassed |
| 44-8 | `test_​44_​8_​failed_​deletion_​fails_​the_​job` | #371 | #371 cleanup | xpassed |
| 44-9 | `test_​44_​9_​no_​stale_​secrets_​means_​no_​delete_​command` | #371 | #371 labelled scope | xpassed |
| 44-10 | `test_​44_​10_​repeated_​deploys_​keep_​the_​secret_​count_​stable` | #371 | #371 repeated-deploy criterion (mock only) | xpassed |
| 44-11 | `test_​44_​11_​http_​probe_​failure_​still_​cleans_​up_​after_​ready_​rollouts` | #371 | #371 cleanup ordering | xpassed |
| 44-12 | `test_​44_​12_​existing_​checkpoint_​resumes_​without_​replay` | #278 | Data model 9.8 | xpassed |

## Week 45

| W-T ID | Test | Issue | Requirement | Status |
|---------|------------------------------------------|----------|---------------------|-----------------|
| 45-1 | `test_​45_​1_​long_​stays_​are_​flagged_​by_​dwell_​and_​direction_​tracks_​by_​direction` | #349 | FR-102 (#251); FR-056; FR-004 | xpassed |
| 45-2 | `test_​45_​2_​a_​detector_​switched_​off_​adds_​no_​events_​and_​the_​other_​keeps_​scoring` (2 inputs) | #349 | FR-102 (#251); ADR 0014 | xpassed |
| 45-3 | `test_​45_​3_​both_​switched_​off_​add_​no_​events_​and_​the_​cursor_​moves_​on` | #349 | FR-102 (#251); FR-076; ADR 0015 | xpassed |
| 45-4 | `test_​45_​4_​switch_​saved_​while_​running_​applies_​from_​the_​next_​record` (2 inputs) | #349 | FR-102 (#251); FR-094; FR-076; ADR 0014; needs #293 | xpassed |
| 45-5 | `test_​45_​5_​track_​read_​while_​off_​gets_​no_​event_​after_​switching_​on` (2 inputs) | #349 | FR-102 (#251); FR-094; needs #293 | xpassed |
| 45-6 | `test_​45_​6_​switching_​off_​and_​on_​keeps_​the_​config_​version` (2 inputs) | #349 | FR-102 (#251); FR-090 | xpassed |
| 45-7 | `test_​45_​7_​a_​detector_​switched_​off_​needs_​no_​baseline_​and_​logs_​no_​warning` (6 inputs) | #349 | FR-102 (#251); FR-017; FR-058 | xpassed |
| 45-8 | `test_​45_​8_​a_​switch_​for_​one_​camera_​leaves_​the_​other_​cameras_​events` | #349 | FR-102 (#251); FR-048 | xpassed |
| 45-9 | `test_​45_​9_​old_​rule_​route_​saves_​nothing` | #387 | FR-103; FR-105 (#254); ADR 0016 | xpassed |
| 45-17 | `test_​45_​17_​pass_​over_​unchanged_​files_​reads_​progress_​once` | #390 | NFR-001 (AD-13) | xpassed |
| 45-18 | `test_​45_​18_​changed_​files_​load_​as_​before_​with_​one_​progress_​read` | #390 | NFR-001 (AD-13) | xpassed |
| 45-19 | `test_​45_​19_​progress_​is_​read_​from_​the_​database_​every_​pass` | #390 | NFR-001 (AD-13) | xpassed |
| 45-20 | `test_​45_​20_​files_​load_​in_​name_​order` | #390 | NFR-001 (AD-13); ADR 0007 | xpassed |
| 45-21 | `test_​45_​21_​right_​to_​left_​demo_​data_​is_​reproducible` | #200 | FR-016 (#56); FR-019 (#59) | xpassed |
| 45-22 | `test_​45_​22_​demo_​flags_​left_​to_​right_​only_​and_​keeps_​training_​out` | #200 | FR-004 (#53); FR-016 (#56); FR-017 (#57); ADR 0015 | xpassed |
| 45-23 | `45-23 delete_​button_​is_​next_​to_​save_​in_​each_​rule_​editor @issue-410` (4 inputs) | #410; #670 | FR-108 (#257) | xpassed |
| 45-24 | `45-24 delete_​is_​disabled_​when_​nothing_​is_​saved @issue-410` (3 inputs) | #410; #670 | FR-108 (#257) | xpassed |
| 45-25 | `45-25 delete_​is_​disabled_​while_​loading_​or_​after_​a_​failed_​read @issue-410` (6 inputs) | #410; #670 | FR-108 (#257) | xpassed |
| 45-26 | `45-26 delete_​is_​disabled_​while_​a_​save_​or_​delete_​runs @issue-410` (4 inputs) | #410; #670 | FR-108 (#257) | xpassed |
| 45-27 | `45-27 cancel_​or_​escape_​sends_​no_​request_​and_​keeps_​the_​editor @issue-410` (4 inputs) | #410; #670 | FR-108 (#257) | xpassed |
| 45-28 | `45-28 confirming_​deletes_​only_​the_​shown_​type @issue-410` (3 inputs) | #410; #670 | FR-108 (#257); ADR 0016 | xpassed |
| 45-29 | `45-29 deleted_​type_​reopens_​empty_​and_​the_​others_​keep_​their_​rules @issue-410` (3 inputs) | #410; #670 | FR-108 (#257); ADR 0016 | xpassed |
| 45-30 | `45-30 a_​failed_​delete_​keeps_​the_​editor_​and_​the_​saved_​rule @issue-410` (6 inputs) | #410; #670 | FR-108 (#257) | xpassed |
| 45-31 | `45-31 published_​events_​stay_​after_​a_​delete @issue-410` | #410; #670 | FR-108 (#257); ADR 0016 | xpassed |
| 45-32 | `45-32 delete_​on_​camera_​2_​leaves_​camera_​1 @issue-410` | #410; #670 | FR-108 (#257); FR-115 (#346) | xpassed |
| 45-33 | `test_​45_​33_​long_​dwell_​demo_​data_​is_​reproducible` | #418 | FR-053 (#220); NFR-010 | xpassed |
| 45-34 | `test_​45_​34_​long_​dwell_​demo_​training_​has_​100_​stays_​per_​local_​hour` | #418 | FR-053 (#220); FR-058; FR-059; FR-060 | xpassed |
| 45-35 | `test_​45_​35_​long_​dwell_​demo_​probes_​give_​the_​expected_​ranks` | #418 | FR-054; FR-056; FR-058; FR-059 | xpassed |
| 45-36 | `test_​45_​36_​long_​dwell_​demo_​settings_​are_​the_​defaults_​with_​direction_​off` | #418 | FR-063; FR-102; ADR 0014 | xpassed |
| 45-37 | `test_​45_​37_​demo_​baseline_​and_​manifest_​hold_​the_​2400_​training_​stays` | #418 | FR-053 (#220); ADR 0015 | xpassed |
| 45-38 | `test_​45_​38_​demo_​run_​flags_​only_​the_​10_​s_​stays_​and_​explains_​them` | #418 | FR-054; FR-056; FR-057; FR-060; FR-062; FR-102 | xpassed |
| 45-39 | `test_​45_​39_​demo_​rerun_​and_​rebuild_​give_​the_​same_​bytes` | #418 | NFR-010; FR-053; FR-076 | xpassed |
| 45-40 | `test_​45_​40_​lower_​demo_​threshold_​flags_​only_​a_​later_​5_​85_​s_​stay` | #418 | FR-094 (#243); FR-056; FR-076 | xpassed |
| 45-41 | `test_​45_​41_​demo_​stay_​read_​while_​dwell_​is_​off_​stays_​unflagged` | #418 | FR-102 (#251); FR-094 | xpassed |
| 45-42 | `test_​45_​42_​combined_​demo_​keeps_​the_​direction_​baseline_​and_​config_​version` | #418 | FR-102 (#251); ADR 0014 | xpassed |
| 45-43 | `test_​45_​43_​nightly_​pipeline_​records_​a_​measurement` | #420 | Test plan: testing on main (nightly smoke) | xpassed |
| 45-44 | `test_​45_​44_​demo_​generator_​writes_​each_​camera_​and_​keeps_​the_​other` (2 inputs) | #421 | FR-053 (#220); FR-016 (#56) | xpassed |
| 45-45 | `test_​45_​45_​camera_​2_​demo_​repeats_​camera_​1_​with_​its_​own_​record_​ids` (2 inputs) | #421 | FR-053 (#220); FR-016 (#56) | xpassed |
| 45-46 | `test_​45_​46_​each_​camera_​builds_​and_​validates_​its_​own_​demo_​pairs` | #421 | FR-053 (#220); FR-016 (#56); FR-017 | xpassed |
| 45-47 | `test_​45_​47_​camera_​1_​demo_​pair_​is_​rejected_​for_​camera_​2` (2 inputs) | #421 | FR-053 (#220); FR-016 (#56) | xpassed |
| 45-48 | `test_​45_​48_​isolated_​demo_​flags_​the_​same_​probes_​for_​both_​cameras` (2 inputs) | #421 | FR-016 (#56); FR-054; FR-056; FR-060 | xpassed |
| 45-49 | `test_​45_​49_​combined_​demo_​scores_​both_​cameras_​with_​their_​own_​baselines` | #421 | FR-054; FR-056; FR-060; FR-102 (#251); ADR 0014 | xpassed |
| 45-50 | `test_​45_​50_​lower_​camera_​2_​threshold_​flags_​only_​its_​new_​5_​85_​s_​stay` | #421 | FR-094 (#243); FR-056; FR-076; ADR 0015 | xpassed |
| 45-51 | `45-51 clear_​grid_​is_​shown_​only_​for_​rule_​based_​grid_​editors @issue-425` | #425; #670 | FR-105; ADR 0016 | xpassed |
| 45-52 | `45-52 clear_​grid_​is_​disabled_​without_​marked_​cells_​and_​enabled_​after_​marking @issue-425` | #425; #670 | FR-105; ADR 0016 | xpassed |
| 45-53 | `45-53 clear_​grid_​confirmation_​has_​the_​required_​text_​and_​focus @issue-425` | #425; #670 | FR-105; ADR 0016 | xpassed |
| 45-54 | `45-54 cancelling_​or_​escaping_​clear_​grid_​keeps_​the_​editor_​and_​sends_​no_​request @issue-425` | #425; #670 | FR-105; ADR 0016 | xpassed |
| 45-55 | `45-55 confirming_​clear_​grid_​clears_​only_​the_​shown_​grid @issue-425 @issue-673` | #425; #670; #673 | FR-105; ADR 0016; FR-115 | xpassed |
| 45-56 | `45-56 clearing_​marks_​unsaved_​changes_​and_​save_​sends_​the_​empty_​rule @issue-425` | #425; #670 | FR-105; ADR 0016 | xpassed |
| 45-57 | `test_​45_​57_​each_​admin_​heading_​has_​one_​accessible_​info_​button` | #424; #670 | Customer request; ADR 0016; ADR 0014 | xpassed |
| 45-58 | `test_​45_​58_​info_​buttons_​open_​and_​close_​by_​keyboard_​or_​pointer` | #424; #670 | Customer request; Usability | xpassed |
| 45-59 | `test_​45_​59_​opening_​an_​explanation_​keeps_​admin_​state_​unchanged` | #424; #670 | Customer request; ADR 0016; ADR 0014 | xpassed |
| 45-60 | `test_​45_​60_​explanations_​cover_​each_​admin_​setting_​concept` | #424; #670 | Customer request; ADR 0016; ADR 0014 | xpassed |
| 45-61 | `test_​45_​61_​explanations_​fit_​a_​phone_​viewport_​without_​horizontal_​scroll` | #424; #670 | Customer request; Usability | xpassed |

## Week 46

| W-T ID | Test | Issue | Requirement | Status |
|---------|------------------------------------------|----------|---------------------|-----------------|
| 46-243 | `46-243_​learning_​on_​and_​off_​are_​displayed @issue-512` | #512; #670 | FR-084; US-014 | xpassed |
| 46-244 | `46-244_​each_​baseline_​shows_​its_​feature_​sample_​count_​and_​build_​time @issue-512` | #512; #670; #674 | FR-084; US-014 | xpassed |
| 46-245 | `46-245_​camera_​change_​replaces_​previous_​baseline_​summaries @issue-512` | #512; #670 | FR-084; US-014 | xpassed |
| 46-246 | `46-246_​loading_​error_​and_​empty_​baseline_​states_​are_​distinct @issue-512` | #512; #670 | FR-084; US-014 | xpassed |
| 46-247 | `46-247_​baselines_​are_​not_​combined_​across_​features_​or_​cameras @issue-512` | #512; #670 | FR-084; US-014 | xpassed |
| 46-1 | `test_​46_​1_​run_​without_​records_​logs_​a_​missing_​baseline_​at_​start` | #201 | #201 visible failures; FR-102 (#251) | xpassed |
| 46-2 | `test_​46_​2_​valid_​configuration_​is_​stored_​for_​the_​camera` | #536 | FR-122 (#447); US-019 | xpassed |
| 46-3 | `test_​46_​3_​version_​is_​hashed_​from_​the_​contents` | #536 | FR-122 (#447); US-019 | xpassed |
| 46-4 | `test_​46_​4_​invalid_​configuration_​answers_​422_​and_​keeps_​the_​saved_​one` | #536 | FR-122 (#447); US-019 | xpassed |
| 46-5 | `test_​46_​5_​boundary_​values_​are_​accepted` | #536 | FR-122 (#447); US-019 | xpassed |
| 46-6 | `test_​46_​6_​invalid_​first_​save_​creates_​no_​file` | #536 | FR-122 (#447); US-019 | xpassed |
| 46-7 | `test_​46_​7_​camera_​not_​in_​camera_​config_​answers_​404_​and_​stores_​nothing` | #536 | FR-122 (#447); US-019 | xpassed |
| 46-8 | `test_​46_​8_​saving_​tailgating_​leaves_​the_​other_​configurations_​unchanged` | #536 | FR-122 (#447); US-019 | xpassed |
| 46-9 | `test_​46_​9_​a_​second_​save_​replaces_​the_​first` | #536 | FR-122 (#447); US-019 | xpassed |
| 46-10 | `test_​46_​10_​interrupted_​save_​leaves_​the_​previous_​file_​valid` | #536 | FR-122 (#447); US-019 | xpassed |
| 46-11 | `test_​46_​11_​a_​reader_​never_​sees_​a_​partly_​written_​configuration` | #536 | FR-122 (#447); US-019 | xpassed |
| 46-12 | `test_​46_​12_​restart_​restores_​the_​saved_​tailgating_​configuration` | #537 | FR-123 (#448); US-019 | xpassed |
| 46-13 | `test_​46_​13_​restart_​restores_​each_​camera_​its_​own_​configuration` | #537 | FR-123 (#448); US-019 | xpassed |
| 46-248 | `test_​46_​248_​man_​down_​form_​renders_​supplied_​state_​and_​rule_​based_​method @issue-511` | #511; #670 | FR-146; FR-148 | xpassed |
| 46-249 | `test_​46_​249_​man_​down_​numeric_​edits_​preserve_​the_​other_​values @issue-511` | #511; #670 | FR-146; FR-147 | xpassed |
| 46-250 | `test_​46_​250_​man_​down_​advanced_​section_​preserves_​values_​when_​collapsed @issue-511` | #511; #670 | FR-147 | xpassed |
| 46-150 | `test_​46_​150_​man_​down_​controls_​have_​accessible_​labels_​and_​keyboard_​operation @issue-511` | #511; #670 | FR-146; FR-147 | xpassed |
| 46-151 | `test_​46_​151_​man_​down_​values_​are_​isolated_​between_​cameras @issue-511` | #511; #670 | FR-146; FR-147 | xpassed |
| 46-14 | `test_​46_​14_​camera_​without_​saved_​configuration_​has_​none_​after_​restart` | #537 | FR-123 (#448); US-019 | xpassed |
| 46-15 | `test_​46_​15_​restart_​keeps_​the_​saved_​version` | #537 | FR-123 (#448); US-019 | xpassed |
| 46-16 | `test_​46_​16_​only_​matched_​timestamps_​are_​used` (removed: #852 replaces the zone distance with passages; see 47-CT2-49 to 47-CT2-54) | #538 | FR-124 (#449); US-020 | not implemented |
| 46-17 | `test_​46_​17_​result_​is_​the_​minimum_​distance_​and_​its_​timestamp` (removed: #852 replaces the zone distance with passages; see 47-CT2-49 to 47-CT2-54) | #538 | FR-124 (#449); US-020 | not implemented |
| 46-18 | `test_​46_​18_​equal_​minimum_​distances_​use_​the_​earliest_​timestamp` (removed: #852 replaces the zone distance with passages; see 47-CT2-49 to 47-CT2-54) | #538 | FR-124 (#449); US-020 | not implemented |
| 46-19 | `test_​46_​19_​point_​with_​one_​centre_​outside_​the_​zone_​is_​not_​used` (removed: #852 replaces the zone distance with passages; see 47-CT2-49 to 47-CT2-54) | #538 | FR-124 (#449); US-020 | not implemented |
| 46-20 | `test_​46_​20_​no_​qualifying_​timestamp_​gives_​no_​result` (removed: #852 replaces the zone distance with passages; see 47-CT2-49 to 47-CT2-54) | #538 | FR-124 (#449); US-020 | not implemented |
| 46-21 | `test_​46_​21_​disabled_​configuration_​gives_​no_​result` (removed: #852 replaces the zone distance with passages; see 47-CT2-49 to 47-CT2-54) | #538 | FR-124 (#449); US-020 | not implemented |
| 46-22 | `test_​46_​22_​same_​track_​id_​or_​different_​cameras_​give_​no_​result` (removed: #852 replaces the zone distance with passages; see 47-CT2-49 to 47-CT2-54) | #538 | FR-124 (#449); US-020 | not implemented |
| 46-23 | `test_​46_​23_​only_​human_​tracks_​are_​used` (removed: #852 replaces the zone distance with passages; see 47-CT2-49 to 47-CT2-54) | #538 | FR-124 (#449); US-020 | not implemented |
| 46-24 | `test_​46_​24_​result_​does_​not_​depend_​on_​argument_​order` (removed: #852 replaces the zone distance with passages; see 47-CT2-49 to 47-CT2-54) | #538 | FR-124 (#449); US-020 | not implemented |
| 46-25 | `test_​46_​25_​zone_​membership_​uses_​the_​grid_​mapping` (removed: #852 replaces the zone distance with passages; see 47-CT2-49 to 47-CT2-54) | #538 | FR-124 (#449); US-020 | not implemented |
| 46-30 | `test_​46_​30_​distance_​below_​threshold_​identifies_​an_​event` (removed: #852 replaces the zone distance with passages; see 47-CT2-49 to 47-CT2-54) | #539 | FR-125 (#450); US-020 | not implemented |
| 46-31 | `test_​46_​31_​distance_​equal_​to_​threshold_​identifies_​an_​event` (removed: #852 replaces the zone distance with passages; see 47-CT2-49 to 47-CT2-54) | #539 | FR-125 (#450); US-020 | not implemented |
| 46-53 | `test_​46_​53_​statistics_​and_​baseline_​folders_​are_​on_​the_​data_​volume` | #526 | FR-095 (#244); Cleanup Tasks Test 18 | xpassed |
| 46-32 | `test_​46_​32_​distance_​above_​threshold_​identifies_​no_​event` (removed: #852 replaces the zone distance with passages; see 47-CT2-49 to 47-CT2-54) | #539 | FR-125 (#450); US-020 | not implemented |
| 46-33 | `test_​46_​33_​no_​minimum_​distance_​gives_​no_​event` (removed: #852 replaces the zone distance with passages; see 47-CT2-49 to 47-CT2-54) | #539 | FR-125 (#450); US-020 | not implemented |
| 46-34 | `test_​46_​34_​one_​event_​whichever_​track_​is_​passed_​first` (removed: #852 replaces the zone distance with passages; see 47-CT2-49 to 47-CT2-54) | #539 | FR-125 (#450); US-020 | not implemented |
| 46-35 | `test_​46_​35_​each_​configuration_​version_​gives_​its_​own_​event` (removed: #852 replaces the zone distance with passages; see 47-CT2-49 to 47-CT2-54) | #539 | FR-125 (#450); US-020 | not implemented |
| 46-106 | `test_​46_​106_​valid_​configuration` | #550 | FR-177 | xpassed |
| 46-107 | `test_​46_​107_​invalid_​numeric_​fields` | #550 | FR-177 | xpassed |
| 46-108 | `test_​46_​108_​threshold_​ordering` | #550 | FR-177 | xpassed |
| 46-109 | `test_​46_​109_​validation_​identifies_​fields` | #550 | FR-177; supports FR-179 | xpassed |
| 46-110 | `test_​46_​110_​validation_​has_​no_​side_​effects` | #550 | #550 AC; supports FR-179 | xpassed |
| 46-40 | `test_​46_​40_​rule_​save_​syncs_​a_​temp_​file_​and_​replaces_​the_​saved_​file` | #523 | FR-093 (#242); Cleanup Tasks Test 2 | xpassed |
| 46-41 | `test_​46_​41_​interrupted_​save_​keeps_​the_​previous_​file_​and_​no_​temp_​file` | #523 | FR-093 (#242); NFR-013; Cleanup Tasks Test 3 | xpassed |
| 46-42 | `test_​46_​42_​long_​dwell_​limit_​is_​read_​from_​its_​defaults_​file` | #523 | FR-118 (#443); Cleanup Tasks Test 6 | xpassed |
| 46-43 | `test_​46_​43_​missing_​defaults_​file_​stops_​the_​api_​at_​start` | #523 | FR-118 (#443); Cleanup Tasks Test 14 | xpassed |
| 46-422 | `test_​46_​422_​api_​answers_​one_​error_​per_​wrong_​field` | #577 | FR-106; FR-118 (#443); ADR 0016 | xpassed |
| 46-423 | `test_​46_​423_​store_​reports_​every_​wrong_​field_​and_​writes_​nothing` | #577 | FR-106; FR-118 (#443); ADR 0016 | xpassed |
| 46-424 | `test_​46_​424_​api_​and_​store_​report_​the_​same_​errors` | #577 | FR-106; FR-118 (#443); ADR 0016 | xpassed |
| 46-44 | `test_​46_​44_​camera_​without_​statistics_​file_​gets_​the_​defaults` | #524 | FR-116 (#441); Cleanup Tasks Test 1 | xpassed |
| 46-45 | `test_​46_​45_​statistics_​save_​syncs_​a_​temp_​file_​and_​replaces_​statistics_​json` | #524 | FR-093 (#242); FR-096 (#245); Cleanup Tasks Test 2 | xpassed |
| 46-46 | `test_​46_​46_​statistics_​json_​sits_​beside_​the_​three_​rule_​files` | #524 | FR-096 (#245); Cleanup Tasks Test 7 | xpassed |
| 46-47 | `test_​46_​47_​old_​statistics_​file_​is_​read_​and_​the_​next_​save_​writes_​statistics_​json` | #524 | FR-096 (#245); Cleanup Tasks Test 11 | xpassed |
| 46-48 | `test_​46_​48_​rule_​save_​with_​an_​outdated_​version_​gets_​409_​and_​changes_​nothing` | #524 | FR-117 (#442); Cleanup Tasks Test 4 | xpassed |
| 46-49 | `test_​46_​49_​rule_​save_​without_​a_​version_​is_​saved_​as_​today` | #524 | FR-117 (#442); Cleanup Tasks Test 5 | xpassed |
| 46-50 | `test_​46_​50_​two_​new_​forbidden_​zone_​saves_​with_​version_​null_​give_​200_​then_​409` | #524 | FR-117 (#442); Cleanup Tasks Test 12 | xpassed |
| 46-51 | `test_​46_​51_​save_​with_​the_​version_​of_​a_​deleted_​rule_​gets_​409_​with_​null` | #524 | FR-117 (#442); Cleanup Tasks Test 13 | xpassed |
| 46-52 | `test_​46_​52_​run_​scores_​with_​statistics_​json_​in_​the_​cameras_​folder` | #524 | FR-096 (#245); Cleanup Tasks Tests 7 and 11 | xpassed |
| 46-100 | `test_​46_​100_​valid_​box_​ratio` | #548 | FR-162 | xpassed |
| 46-101 | `test_​46_​101_​ratio_​translation_​and_​scaling` | #548 | FR-162 | xpassed |
| 46-102 | `test_​46_​102_​ratio_​uses_​image_​aspect` | #548 | FR-162 | xpassed |
| 46-103 | `test_​46_​103_​invalid_​geometry_​is_​excluded` | #548 | FR-168 | xpassed |
| 46-104 | `test_​46_​104_​non_​person_​is_​excluded` | #548 | #548 AC; FR-162 | xpassed |
| 46-105 | `test_​46_​105_​invalid_​box_​does_​not_​refresh_​observation` | #548 | FR-168 | xpassed |
| 46-62 | `test_​46_​62_​event_​is_​written_​to_​the_​tailgating_​rule_​file` (removed: #852 replaces the zone distance with passages; see 47-CT2-49 to 47-CT2-54) | #540 | FR-126 (#451); US-020 | not implemented |
| 46-63 | `test_​46_​63_​track_​ids_​are_​sorted_​whichever_​track_​is_​passed_​first` (removed: #852 replaces the zone distance with passages; see 47-CT2-49 to 47-CT2-54) | #540 | FR-126 (#451); US-020 | not implemented |
| 46-64 | `test_​46_​64_​event_​time_​is_​the_​time_​of_​the_​minimum_​distance` (removed: #852 replaces the zone distance with passages; see 47-CT2-49 to 47-CT2-54) | #540 | FR-126 (#451); US-020 | not implemented |
| 46-65 | `test_​46_​65_​attributes_​hold_​the_​minimum_​distance_​and_​config_​version_​the_​version` (removed: #852 replaces the zone distance with passages; see 47-CT2-49 to 47-CT2-54) | #540 | FR-126 (#451); US-020 | not implemented |
| 46-66 | `test_​46_​66_​event_​id_​comes_​from_​the_​shared_​helper` (removed: #852 replaces the zone distance with passages; see 47-CT2-49 to 47-CT2-54) | #540 | FR-126 (#451); US-020 | not implemented |
| 46-67 | `test_​46_​67_​publishing_​keeps_​earlier_​lines_​and_​never_​adds_​an_​event_​twice` (removed: #852 replaces the zone distance with passages; see 47-CT2-49 to 47-CT2-54) | #540 | FR-126 (#451); US-020 | not implemented |
| 46-68 | `test_​46_​68_​pair_​that_​is_​not_​tailgating_​writes_​nothing` (removed: #852 replaces the zone distance with passages; see 47-CT2-49 to 47-CT2-54) | #540 | FR-126 (#451); US-020 | not implemented |
| 46-69 | `test_​46_​69_​published_​line_​is_​accepted_​by_​the_​loader` (removed: #852 replaces the zone distance with passages; see 47-CT2-49 to 47-CT2-54) | #540 | FR-126 (#451); US-020 | not implemented |
| 46-70 | `test_​46_​70_​tailgating_​editor_​renders_​supplied_​state @issue-513` | #513; #670 | FR-132 (#457); FR-134 (#459); US-019 | xpassed |
| 46-71 | `test_​46_​71_​selecting_​and_​deselecting_​tailgating_​cells_​updates_​the_​zone @issue-513` | #513; #670 | FR-132 (#457); US-019 | xpassed |
| 46-72 | `test_​46_​72_​enabled_​toggle_​preserves_​tailgating_​cells_​and_​cell_​edits_​preserve_​enabled @issue-513` | #513; #670 | FR-132 (#457); FR-134 (#459); US-019 | xpassed |
| 46-73 | `test_​46_​73_​tailgating_​state_​is_​isolated_​between_​cameras @issue-513` | #513; #670 | FR-132 (#457); FR-134 (#459); US-019 | xpassed |
| 46-74 | `test_​46_​74_​resolution_​change_​confirmation_​clears_​or_​preserves_​tailgating_​cells @issue-513` | #513; #670 | FR-132 (#457); FR-134 (#459); US-019 | xpassed |
| 46-75 | `test_​46_​75_​centres_​anywhere_​in_​the_​view_​are_​used` (removed: #1292 removes Statistical Tailgating) | #541 | FR-127 (#452, archived); US-021 | not implemented |
| 46-76 | `test_​46_​76_​only_​matched_​timestamps_​are_​used` (removed: #1292 removes Statistical Tailgating) | #541 | FR-127 (#452, archived); US-021 | not implemented |
| 46-58 | `test_​46_​58_​direction_​baseline_​uses_​the_​cameras_​saved_​k_​and_​d_​min` | #525 | C2 (#525); Cleanup Tasks Test 15 | xpassed |
| 46-59 | `test_​46_​59_​camera_​without_​saved_​settings_​builds_​with_​the_​defaults` | #525 | C2 (#525); FR-116 (#441); Cleanup Tasks Test 16 | xpassed |
| 46-60 | `test_​46_​60_​baseline_​command_​with_​config_​stops_​and_​writes_​nothing` | #525 | C2 (#525); Cleanup Tasks Test 17 | xpassed |
| 46-61 | `test_​46_​61_​settings_​file_​with_​the_​removed_​settling_​key_​loads_​and_​saves_​without_​it` | #525 | FR-078 (#435); US-014 Brief Test 15 | xpassed |
| 46-420 | `test_​46_​420_​every_​parameter_​has_​a_​label_​and_​a_​help_​text` | #532 | FR-119 (#444); Cleanup Tasks Test 8 | xpassed |
| 46-421 | `test_​46_​421_​learning_​window_​of_​8_​days_​is_​rejected_​and_​7_​is_​saved` | #532 | FR-078 (#435); US-014 Brief Test 17; Cleanup Tasks Test 8 | xpassed |
| 46-77 | `test_​46_​77_​result_​is_​the_​same_​with_​any_​or_​no_​configuration` (removed: #1292 removes Statistical Tailgating) | #541 | FR-127 (#452, archived); US-021 | not implemented |
| 46-78 | `test_​46_​78_​observation_​holds_​camera_​sorted_​track_​ids_​distance_​and_​timestamp` (removed: #1292 removes Statistical Tailgating) | #541 | FR-127 (#452, archived); US-021 | not implemented |
| 46-79 | `test_​46_​79_​equal_​minimum_​distances_​use_​the_​earliest_​timestamp` (removed: #1292 removes Statistical Tailgating) | #541 | FR-127 (#452, archived); US-021 | not implemented |
| 46-80 | `test_​46_​80_​no_​matched_​timestamp_​gives_​no_​observation` (removed: #1292 removes Statistical Tailgating) | #541 | FR-127 (#452, archived); US-021 | not implemented |
| 46-81 | `test_​46_​81_​same_​track_​id_​or_​different_​cameras_​give_​no_​observation` (removed: #1292 removes Statistical Tailgating) | #541 | FR-127 (#452, archived); US-021 | not implemented |
| 46-82 | `test_​46_​82_​only_​human_​tracks_​are_​used` (removed: #1292 removes Statistical Tailgating) | #541 | FR-127 (#452, archived); US-021 | not implemented |
| 46-129 | `test_​46_​129_​tailgating_​distance_​renders_​supplied_​value_​and_​keeps_​absent_​value_​empty @issue-519` (removed: #855 replaces the distance with A and B cells, and #856 adds the passage intervals; see 47-CT2-67 to 47-CT2-72) | #519; #670 | FR-133; US-019 | not implemented |
| 46-130 | `test_​46_​130_​tailgating_​distance_​accepts_​a_​valid_​decimal_​edit @issue-519` (removed: #855 replaces the distance with A and B cells, and #856 adds the passage intervals; see 47-CT2-67 to 47-CT2-72) | #519; #670 | FR-133 | not implemented |
| 46-131 | `test_​46_​131_​tailgating_​distance_​rejects_​invalid_​input_​and_​keeps_​text @issue-519` (removed: #855 replaces the distance with A and B cells, and #856 adds the passage intervals; see 47-CT2-67 to 47-CT2-72) | #519; #670 | FR-133 | not implemented |
| 46-132 | `test_​46_​132_​tailgating_​distance_​is_​independent_​from_​cells_​resolution_​and_​enabled @issue-519` (removed: #855 replaces the distance with A and B cells, and #856 adds the passage intervals; see 47-CT2-67 to 47-CT2-72) | #519; #670 | FR-133; US-019 | not implemented |
| 46-133 | `test_​46_​133_​tailgating_​distance_​is_​isolated_​between_​cameras @issue-519` (removed: #855 replaces the distance with A and B cells, and #856 adds the passage intervals; see 47-CT2-67 to 47-CT2-72) | #519; #670 | FR-133; US-019 | not implemented |
| 46-134 | `test_​46_​134_​tailgating_​distance_​has_​an_​accessible_​label_​and_​keyboard_​operation @issue-519` (removed: #855 replaces the distance with A and B cells, and #856 adds the passage intervals; see 47-CT2-67 to 47-CT2-72) | #519; #670 | FR-133; usability/testability | not implemented |
| 46-83 | `test_​46_​83_​statistical_​tailgating_​threshold_​renders_​supplied_​and_​absent_​values` (removed: #1292 removes Statistical Tailgating) | #580; #670 | FR-135 (archived); US-021 | not implemented |
| 46-84 | `test_​46_​84_​statistical_​tailgating_​threshold_​accepts_​a_​valid_​edit` (removed: #1292 removes Statistical Tailgating) | #580; #670 | FR-135 (archived) | not implemented |
| 46-85 | `test_​46_​85_​statistical_​tailgating_​threshold_​rejects_​invalid_​inputs_​including_​bounds` (removed: #1292 removes Statistical Tailgating) | #580; #670 | FR-135 (archived) | not implemented |
| 46-86 | `test_​46_​86_​statistical_​tailgating_​view_​explains_​whole_​camera_​scope_​without_​a_​zone_​grid` (removed: #1292 removes Statistical Tailgating) | #580; #670 | FR-135 (archived); FR-127 (#452, archived); US-021 | not implemented |
| 46-87 | `test_​46_​87_​statistical_​tailgating_​threshold_​is_​isolated_​between_​cameras` (removed: #1292 removes Statistical Tailgating) | #580; #670 | FR-135 (archived); US-021 | not implemented |
| 46-88 | `test_​46_​88_​statistical_​tailgating_​threshold_​has_​an_​accessible_​label_​and_​keyboard_​operation` (removed: #1292 removes Statistical Tailgating) | #580; #670 | FR-135 (archived); usability/testability | not implemented |
| 46-91 | `test_​46_​91_​observations_​are_​grouped_​by_​the_​local_​hour_​of_​their_​timestamp` (removed: #1292 removes Statistical Tailgating) | #542 | FR-182 (#507, archived); US-021 | not implemented |
| 46-92 | `test_​46_​92_​observations_​from_​another_​camera_​are_​left_​out` (removed: #1292 removes Statistical Tailgating) | #542 | FR-182 (#507, archived); US-021 | not implemented |
| 46-93 | `test_​46_​93_​hour_​with_​fewer_​than_​n_​min_​observations_​has_​no_​usable_​baseline` (removed: #1292 removes Statistical Tailgating) | #542 | FR-182 (#507, archived); US-021 | not implemented |
| 46-94 | `test_​46_​94_​saved_​baseline_​holds_​camera_​id_​and_​distances_​per_​hour_​under_​the_​camera_​folder` (removed: #1292 removes Statistical Tailgating) | #542 | FR-182 (#507, archived); US-021 | not implemented |
| 46-235 | `test_​46_​235_​rebuild_​learns_​every_​scored_​track_​of_​the_​window` | #528 | FR-069; FR-073; US-014 Brief Test 1 | xpassed |
| 46-236 | `test_​46_​236_​tracks_​with_​events_​or_​rule_​violations_​are_​learned` | #528 | FR-070; US-014 Brief Test 2 | xpassed |
| 46-237 | `test_​46_​237_​window_​keeps_​the_​6_​day_​old_​track_​and_​drops_​the_​8_​day_​old_​one` | #528 | FR-070; US-014 Brief Test 4 | xpassed |
| 46-238 | `test_​46_​238_​dwell_​rebuild_​adds_​a_​track_​to_​its_​local_​start_​hour_​only` | #528 | FR-072; US-014 Brief Test 5 | xpassed |
| 46-239 | `test_​46_​239_​thin_​rebuild_​keeps_​the_​working_​baseline_​and_​logs_​it` | #530 | FR-074; US-014 Brief Test 6 | xpassed |
| 46-135 | `test_​46_​135_​learning_​off_​leaves_​the_​baselines_​unchanged` | #530 | FR-075; US-014 Brief Test 7 | xpassed |
| 46-136 | `test_​46_​136_​events_​published_​before_​a_​rebuild_​stay_​unchanged` | #528 | FR-076; US-014 Brief Test 8 | xpassed |
| 46-137 | `test_​46_​137_​flagged_​tracks_​of_​a_​rare_​bin_​are_​counted_​like_​any_​other` | #528 | FR-070; US-014 Brief Test 3 | xpassed |
| 46-425 | `test_​46_​425_​evaluation_​scores_​only_​against_​its_​frozen_​snapshot` | #531 | FR-077 (#434); US-014 Brief Test 9 | xpassed |
| 46-240 | `test_​46_​240_​two_​replays_​give_​byte_​identical_​baselines_​and_​events` | #529 | NFR-010; US-014 Brief Test 10 | xpassed |
| 46-241 | `test_​46_​241_​failed_​rebuild_​keeps_​scoring_​with_​the_​previous_​baseline` | #529 | NFR-012; US-014 Brief Test 11 | xpassed |
| 46-242 | `test_​46_​242_​rebuilt_​baseline_​applies_​from_​the_​next_​record_​and_​is_​recorded` | #529 | FR-073; US-014 Brief Test 14 | xpassed |
| 46-95 | `test_​46_​95_​baseline_​id_​is_​16_​hex_​characters_​and_​changes_​with_​its_​inputs` (removed: #1292 removes Statistical Tailgating) | #542 | FR-182 (#507, archived); US-021 | not implemented |
| 46-96 | `test_​46_​96_​same_​observations_​and_​settings_​give_​an_​identical_​baseline` (removed: #1292 removes Statistical Tailgating) | #542 | FR-182 (#507, archived); US-021 | not implemented |
| 46-97 | `test_​46_​97_​rebuilt_​baseline_​never_​replaces_​an_​earlier_​one` (removed: #1292 removes Statistical Tailgating) | #542 | FR-182 (#507, archived); US-021 | not implemented |
| 46-111 | `test_​46_​111_​baseline_​of_​the_​observations_​camera_​and_​local_​hour_​is_​selected` (removed: #1292 removes Statistical Tailgating) | #543 | FR-128 (#453, archived); US-021 | not implemented |
| 46-112 | `test_​46_​112_​baseline_​of_​another_​camera_​is_​never_​selected` (removed: #1292 removes Statistical Tailgating) | #543 | FR-128 (#453, archived); US-021 | not implemented |
| 46-113 | `test_​46_​113_​another_​hour_​is_​never_​selected` (removed: #1292 removes Statistical Tailgating) | #543 | FR-128 (#453, archived); US-021 | not implemented |
| 46-114 | `test_​46_​114_​no_​usable_​baseline_​selects_​nothing` (removed: #1292 removes Statistical Tailgating) | #543 | FR-128 (#453, archived); US-021 | not implemented |
| 46-115 | `test_​46_​115_​hour_​boundary_​selects_​different_​hours` (removed: #1292 removes Statistical Tailgating) | #543 | FR-128 (#453, archived); US-021 | not implemented |
| 46-121 | `test_​46_​121_​api_​labels_​and_​help_​are_​shown_​for_​every_​statistical_​setting` | #510; #670 | FR-120; US-015 | xpassed |
| 46-122 | `test_​46_​122_​read_​only_​and_​learning_​settings_​follow_​api_​metadata` | #510; #670 | FR-120; US-015 | xpassed |
| 46-123 | `test_​46_​123_​learning_​help_​is_​complete_​and_​save_​preserves_​the_​statistics_​payload` | #510; #670 | FR-120; US-015 | xpassed |
| 46-124 | `test_​46_​124_​man_​down_​save_​sends_​current_​camera_​values_​and_​prevents_​duplicate_​submits` | #514; #670 | FR-149; FR-150 | xpassed |
| 46-125 | `test_​46_​125_​man_​down_​save_​shows_​success_​only_​after_​the_​handler_​succeeds` | #514; #670 | FR-150 | xpassed |
| 46-126 | `test_​46_​126_​man_​down_​save_​shows_​each_​field_​error_​accessibly_​and_​keeps_​the_​draft` | #514; #670 | FR-151 | xpassed |
| 46-127 | `test_​46_​127_​man_​down_​save_​preserves_​the_​draft_​and_​allows_​retry_​after_​general_​failure` | #514; #670 | FR-152 | xpassed |
| 46-128 | `test_​46_​128_​late_​man_​down_​response_​does_​not_​update_​the_​new_​camera_​or_​saved_​state` | #514; #670 | FR-150; FR-152 | xpassed |
| 46-54 | `test_​46_​54_​camera_​lists_​its_​learned_​direction_​and_​built_​dwell_​baseline` | #527 | FR-083 (#438); US-014 Brief Test 16 | xpassed |
| 46-55 | `test_​46_​55_​unknown_​camera_​gets_​404` | #527 | FR-083 (#438); US-014 Brief Test 16 | xpassed |
| 46-56 | `test_​46_​56_​camera_​without_​baselines_​gets_​an_​empty_​list` | #527 | FR-083 (#438) | xpassed |
| 46-57 | `test_​46_​57_​unreadable_​baseline_​is_​left_​out_​and_​logged` | #527 | FR-083 (#438) | xpassed |
| 46-116 | `test_​46_​116_​rank_​is_​the_​share_​of_​baseline_​values_​at_​or_​below_​the_​distance` (removed: #1292 removes Statistical Tailgating) | #544 | FR-129 (#454, archived); US-021 | not implemented |
| 46-117 | `test_​46_​117_​distance_​below_​every_​baseline_​value_​gives_​0` (removed: #1292 removes Statistical Tailgating) | #544 | FR-129 (#454, archived); US-021 | not implemented |
| 46-118 | `test_​46_​118_​distance_​at_​or_​above_​every_​baseline_​value_​gives_​1` (removed: #1292 removes Statistical Tailgating) | #544 | FR-129 (#454, archived); US-021 | not implemented |
| 46-119 | `test_​46_​119_​values_​equal_​to_​the_​distance_​are_​counted` (removed: #1292 removes Statistical Tailgating) | #544 | FR-129 (#454, archived); US-021 | not implemented |
| 46-120 | `test_​46_​120_​same_​observation_​and_​baseline_​always_​give_​the_​same_​rank` (removed: #1292 removes Statistical Tailgating) | #544 | FR-129 (#454, archived); US-021 | not implemented |
| 46-138 | `test_​46_​138_​rank_​below_​the_​threshold_​identifies_​an_​anomaly` (removed: #1292 removes Statistical Tailgating) | #545 | FR-130 (#455, archived); US-021 | not implemented |
| 46-139 | `test_​46_​139_​rank_​equal_​to_​the_​threshold_​identifies_​an_​anomaly` (removed: #1292 removes Statistical Tailgating) | #545 | FR-130 (#455, archived); US-021 | not implemented |
| 46-140 | `test_​46_​140_​rank_​above_​the_​threshold_​identifies_​no_​anomaly` (removed: #1292 removes Statistical Tailgating) | #545 | FR-130 (#455, archived); US-021 | not implemented |
| 46-141 | `test_​46_​141_​anomaly_​names_​both_​tracks` (removed: #1292 removes Statistical Tailgating) | #545 | FR-130 (#455, archived); US-021 | not implemented |
| 46-142 | `test_​46_​142_​event_​is_​written_​to_​the_​proximity_​statistical_​file` (removed: #1292 removes Statistical Tailgating) | #546 | FR-131 (#456, archived); US-021 | not implemented |
| 46-143 | `test_​46_​143_​track_​ids_​are_​sorted_​whichever_​track_​is_​passed_​first` (removed: #1292 removes Statistical Tailgating) | #546 | FR-131 (#456, archived); US-021 | not implemented |
| 46-144 | `test_​46_​144_​event_​time_​is_​the_​time_​of_​the_​minimum_​distance` (removed: #1292 removes Statistical Tailgating) | #546 | FR-131 (#456, archived); US-021 | not implemented |
| 46-145 | `test_​46_​145_​event_​holds_​the_​minimum_​distance_​percentile_​rank_​and_​baseline_​id` (removed: #1292 removes Statistical Tailgating) | #546 | FR-131 (#456, archived); US-021 | not implemented |
| 46-146 | `test_​46_​146_​event_​id_​comes_​from_​the_​shared_​helper` (removed: #1292 removes Statistical Tailgating) | #546 | FR-131 (#456, archived); US-021 | not implemented |
| 46-147 | `test_​46_​147_​publishing_​keeps_​earlier_​lines_​and_​never_​adds_​an_​event_​twice` (removed: #1292 removes Statistical Tailgating) | #546 | FR-131 (#456, archived); US-021 | not implemented |
| 46-148 | `test_​46_​148_​pair_​that_​is_​no_​anomaly_​writes_​nothing` (removed: #1292 removes Statistical Tailgating) | #546 | FR-131 (#456, archived); US-021 | not implemented |
| 46-149 | `test_​46_​149_​published_​line_​is_​accepted_​by_​the_​loader` (removed: #1292 removes Statistical Tailgating) | #546 | FR-131 (#456, archived); US-021 | not implemented |
| 46-355 | `test_​46_​355_​man_​down_​is_​an_​accessible_​event_​choice @issue-515` | #515; #670 | FR-144 | xpassed |
| 46-356 | `test_​46_​356_​man_​down_​renders_​the_​selected_​camera_​values @issue-515` | #515; #670 | FR-144; FR-146; FR-147 | xpassed |
| 46-357 | `test_​46_​357_​man_​down_​is_​rule_​based_​when_​selected_​from_​statistical_​mode @issue-515` | #515; #670 | FR-144; FR-148 | xpassed |
| 46-358 | `46-358_​switching_​editors_​asks_​and_​discard_​shows_​the_​saved_​man_​down_​settings @issue-515 @issue-673` | #515; #670; #673 | FR-144; FR-115 | xpassed |
| 46-359 | `test_​46_​359_​camera_​change_​confirmation_​keeps_​or_​replaces_​man_​down_​draft @issue-515` | #515; #670 | FR-144; supports FR-146–FR-152 | xpassed |
| 46-360 | `test_​46_​360_​missing_​man_​down_​values_​show_​unavailable_​state_​without_​defaults @issue-515` | #515; #670 | FR-144; FR-145 boundary | xpassed |
| 46-361 | `test_​46_​361_​man_​down_​notification_​shows_​type_​camera_​track_​and_​time @issue-516` | #516; #670 | FR-154 (#479) | xpassed |
| 46-362 | `test_​46_​362_​man_​down_​notification_​opens_​its_​event @issue-516` | #516 | FR-154 (#479) | xpassed |
| 46-363 | `test_​46_​363_​man_​down_​detail_​shows_​fields_​image_​and_​playable_​clip @issue-516` | #516 | FR-155 (#480); FR-156 (#481); FR-157 (#482) | xpassed |
| 46-364 | `test_​46_​364_​pending_​man_​down_​clip_​shows_​video_​pending_​until_​refreshed @issue-516` | #516 | FR-158 (#483) | xpassed |
| 46-365 | `test_​46_​365_​man_​down_​filter_​choice_​exists_​with_​an_​empty_​collection @issue-516` | #516 | FR-159 (#484) | xpassed |
| 46-366 | `test_​46_​366_​man_​down_​camera_​and_​time_​filters_​intersect_​history_​and_​arrivals @issue-516` | #516 | FR-160 (#485) | xpassed |
| 46-367 | `test_​46_​367_​existing_​event_​type_​choices_​remain_​with_​man_​down @issue-516 @issue-905` | #516; #905 | FR-159 (#484); FR-160 (#485) | xpassed |
| 46-368 | `test_​46_​368_​marking_​man_​down_​reviewed_​uses_​the_​existing_​route @issue-516` | #516 | FR-161 (#486) | xpassed |
| 46-369 | `test_​46_​369_​failed_​man_​down_​review_​can_​be_​retried_​and_​reviewed_​shows_​no_​mark @issue-516` | #516 | FR-161 (#486) | xpassed |
| 46-370 | Manual, Level 4: real service, a Man down event from retrieval/feed is opened, filtered and marked reviewed | #516 | FR-154–FR-161 (#479–#486) | not implemented |
| 46-371 | `46-371_​below_​n_​min_​warns_​each_​detector_​with_​the_​tracks_​needed @issue-518` | #518; #670 | FR-085; US-014 | xpassed |
| 46-372 | `46-372_​equal_​to_​or_​above_​n_​min_​shows_​no_​warning @issue-518` | #518; #670 | FR-085; US-014 | xpassed |
| 46-373 | `46-373_​one_​detector_​is_​warned_​and_​the_​other_​is_​not @issue-518` | #518; #670 | FR-085; US-014 | xpassed |
| 46-374 | `46-374_​detector_​without_​baseline_​needs_​n_​min_​tracks @issue-518` | #518; #670 | FR-085; US-014 | xpassed |
| 46-375 | `46-375_​switched_​off_​detector_​shows_​no_​warning @issue-518` | #518; #670 | FR-085; US-014 | xpassed |
| 46-376 | `46-376_​loading_​and_​failed_​loading_​show_​no_​warning_​or_​count @issue-518` | #518; #670 | FR-085; US-014 | xpassed |
| 46-377 | `46-377_​camera_​change_​recalculates_​from_​the_​new_​camera_​only @issue-518` | #518; #670 | FR-085; US-014 | xpassed |
| 46-185 | `test_​46_​185_​defaults_​file_​holds_​percentile_​n_​min_​and_​timezone` (removed: #1292 removes Statistical Tailgating) | #588 | FR-130 (#455, archived); FR-118; US-021 | not implemented |
| 46-186 | `test_​46_​186_​camera_​without_​file_​gets_​the_​defaults_​with_​saved_​false` (removed: #1292 removes Statistical Tailgating) | #588 | FR-130 (#455, archived); US-021 | not implemented |
| 46-187 | `test_​46_​187_​defaults_​answer_​follows_​the_​defaults_​file` (removed: #1292 removes Statistical Tailgating) | #588 | FR-118; FR-130 (#455, archived); US-021 | not implemented |
| 46-188 | `test_​46_​188_​valid_​configuration_​is_​stored_​for_​the_​camera` (removed: #1292 removes Statistical Tailgating) | #588 | FR-130 (#455, archived); US-021 | not implemented |
| 46-189 | `test_​46_​189_​boundary_​values_​are_​accepted` (removed: #1292 removes Statistical Tailgating) | #588 | FR-130 (#455, archived); US-021 | not implemented |
| 46-190 | `test_​46_​190_​invalid_​configuration_​answers_​422_​and_​changes_​nothing` (removed: #1292 removes Statistical Tailgating) | #588 | FR-130 (#455, archived); US-021 | not implemented |
| 46-191 | `test_​46_​191_​store_​and_​checked_​rule_​apply_​the_​same_​checks` (removed: #1292 removes Statistical Tailgating) | #588 | FR-130 (#455, archived); US-021 | not implemented |
| 46-192 | `test_​46_​192_​save_​uses_​the_​rule_​version_​check` (removed: #1292 removes Statistical Tailgating) | #588 | FR-117; FR-130 (#455, archived); US-021 | not implemented |
| 46-193 | `test_​46_​193_​delete_​returns_​to_​the_​defaults` (removed: #1292 removes Statistical Tailgating) | #588 | FR-130 (#455, archived); US-021 | not implemented |
| 46-194 | `test_​46_​194_​proximity_​and_​other_​types_​never_​change_​each_​others_​files` (removed: #1292 removes Statistical Tailgating) | #588 | FR-130 (#455, archived); US-021 | not implemented |
| 46-195 | `test_​46_​195_​existing_​rule_​types_​still_​answer_​404_​without_​a_​file` (removed: #1292 removes Statistical Tailgating) | #588 | FR-130 (#455, archived); US-021 | not implemented |
| 46-196 | `test_​46_​196_​missing_​proximity_​defaults_​file_​stops_​the_​api_​at_​start` (removed: #1292 removes Statistical Tailgating) | #588 | FR-118; FR-130 (#455, archived); US-021 | not implemented |
| 46-197 | `test_​46_​197_​overlapping_​human_​tracks_​of_​a_​camera_​are_​paired` (removed: #1292 removes Statistical Tailgating) | #589 | FR-127 (#452, archived); FR-124 (#449); US-020; US-021 | not implemented |
| 46-198 | `test_​46_​198_​other_​classes_​are_​neither_​held_​nor_​paired` (removed: #1292 removes Statistical Tailgating) | #589 | FR-127 (#452, archived); FR-124 (#449); US-020; US-021 | not implemented |
| 46-199 | `test_​46_​199_​tracks_​of_​another_​camera_​are_​never_​paired` (removed: #1292 removes Statistical Tailgating) | #589 | FR-127 (#452, archived); FR-124 (#449); US-020; US-021 | not implemented |
| 46-200 | `test_​46_​200_​tracks_​without_​overlap_​are_​not_​paired` (removed: #1292 removes Statistical Tailgating) | #589 | FR-127 (#452, archived); FR-124 (#449); US-020; US-021 | not implemented |
| 46-201 | `test_​46_​201_​each_​pair_​is_​produced_​once_​by_​its_​later_​arriving_​track` (removed: #1292 removes Statistical Tailgating) | #589 | FR-127 (#452, archived); FR-124 (#449); US-020; US-021 | not implemented |
| 46-202 | `test_​46_​202_​held_​track_​that_​ended_​720_​s_​earlier_​is_​still_​paired` (removed: #1292 removes Statistical Tailgating) | #589 | FR-127 (#452, archived); FR-124 (#449); US-020; US-021 | not implemented |
| 46-203 | `test_​46_​203_​held_​track_​that_​ended_​more_​than_​720_​s_​earlier_​is_​dropped` (removed: #1292 removes Statistical Tailgating) | #589 | FR-127 (#452, archived); FR-124 (#449); US-020; US-021 | not implemented |
| 46-204 | `test_​46_​204_​dropping_​uses_​track_​times_​not_​the_​wall_​clock` (removed: #1292 removes Statistical Tailgating) | #589 | FR-127 (#452, archived); FR-124 (#449); US-020; US-021 | not implemented |
| 46-205 | `test_​46_​205_​split_​track_​pieces_​are_​paired_​separately` (removed: #1292 removes Statistical Tailgating) | #589 | FR-127 (#452, archived); FR-124 (#449); US-020; US-021 | not implemented |
| 46-206 | `test_​46_​206_​track_​more_​than_​120_​s_​late_​is_​logged_​and_​counted_​per_​camera` (removed: #1292 removes Statistical Tailgating) | #589 | FR-127 (#452, archived); FR-124 (#449); US-020; US-021 | not implemented |
| 46-207 | `test_​46_​207_​track_​exactly_​120_​s_​late_​is_​not_​late` (removed: #1292 removes Statistical Tailgating) | #589 | FR-127 (#452, archived); FR-124 (#449); US-020; US-021 | not implemented |
| 46-305 | `test_​46_​305_​real_​cameras_​capture_​frames_​and_​tracks` | #595 | FR-138 (#463); SC-005; SC-011; IF-001 | xpassed |
| 46-306 | `test_​46_​306_​static_​frame_​topic_​is_​refused` | #595 | FR-138 (#463); SC-005; SC-011; IF-001 | xpassed |
| 46-307 | `test_​46_​307_​frames_​dir_​setting_​defaults_​to_​the_​live_​folder` | #595 | FR-138 (#463); SC-005; SC-011; IF-001 | xpassed |
| 46-308 | `test_​46_​308_​append_​writes_​the_​line_​unchanged_​to_​a_​file_​named_​now` | #595 | FR-138 (#463); SC-005; SC-011; IF-001 | xpassed |
| 46-309 | `test_​46_​309_​new_​file_​once_​the_​newest_​is_​10_​s_​old` | #595 | FR-138 (#463); SC-005; SC-011; IF-001 | xpassed |
| 46-310 | `test_​46_​310_​clock_​behind_​the_​newest_​name_​keeps_​the_​newest_​file` | #595 | FR-138 (#463); SC-005; SC-011; IF-001 | xpassed |
| 46-311 | `test_​46_​311_​frames_​have_​their_​own_​connection` | #595 | FR-138 (#463); SC-005; SC-011; IF-001 | xpassed |
| 46-312 | `test_​46_​312_​frame_​connection_​reconnects_​alone` | #595 | FR-138 (#463); SC-005; SC-011; IF-001 | xpassed |
| 46-313 | `test_​46_​313_​track_​connection_​reconnects_​alone` | #595 | FR-138 (#463); SC-005; SC-011; IF-001 | xpassed |
| 46-314 | `test_​46_​314_​frame_​connection_​does_​not_​write_​the_​camera_​status` | #595 | FR-138 (#463); SC-005; SC-011; IF-001 | xpassed |
| 46-315 | `test_​46_​315_​frame_​messages_​go_​to_​the_​buffer_​from_​either_​connection` | #595 | FR-138 (#463); SC-005; SC-011; IF-001 | xpassed |
| 46-316 | `test_​46_​316_​tracks_​reach_​the_​raw_​store_​and_​frames_​only_​the_​buffer` | #595 | FR-138 (#463); SC-005; SC-011; IF-001 | xpassed |
| 46-317 | `test_​46_​317_​files_​named_​more_​than_​590_​s_​ago_​are_​deleted` | #596 | FR-140 (#465); SC-011 | xpassed |
| 46-318 | `test_​46_​318_​files_​that_​are_​not_​frame_​files_​are_​kept` | #596 | FR-140 (#465); SC-011 | xpassed |
| 46-319 | `test_​46_​319_​prune_​does_​not_​wait_​for_​a_​reader` | #596 | FR-140 (#465); SC-011 | xpassed |
| 46-320 | `test_​46_​320_​capture_​prunes_​at_​start_​before_​the_​first_​frame` | #596 | FR-140 (#465); SC-011 | xpassed |
| 46-321 | `test_​46_​321_​capture_​prunes_​every_​10_​s` | #596 | FR-140 (#465); SC-011 | xpassed |
| 46-322 | `test_​46_​322_​camera_​image_​is_​optional_​and_​checked` | #597 | FR-139 (#464) | xpassed |
| 46-323 | `test_​46_​323_​every_​valid_​line_​gives_​exactly_​the_​frame_​record` | #597 | FR-139 (#464) | xpassed |
| 46-324 | `test_​46_​324_​record_​id_​comes_​from_​the_​place_​in_​the_​buffer` | #597 | FR-139 (#464) | xpassed |
| 46-325 | `test_​46_​325_​detections_​keep_​track_​class_​and_​box_​only` | #597 | FR-139 (#464) | xpassed |
| 46-326 | `test_​46_​326_​ended_​track_​ids_​list_​the_​track_​ended_​events` | #597 | FR-139 (#464) | xpassed |
| 46-327 | `test_​46_​327_​invalid_​lines_​give_​a_​rejection_​with_​its_​reason` | #597 | FR-139 (#464) | xpassed |
| 46-328 | `test_​46_​328_​frame_​time_​stepping_​back_​is_​not_​rejected` | #597 | FR-139 (#464) | xpassed |
| 46-329 | `test_​46_​329_​camera_​without_​image_​raises` | #597 | FR-139 (#464) | xpassed |
| 46-330 | `test_​46_​330_​a_​frame_​is_​on_​disk_​within_​1_​s_​and_​normalises` | #597 | FR-139 (#464) | xpassed |
| 46-331 | `test_​46_​331_​frames_​come_​in_​file_​and_​line_​order_​with_​cursors` | #598 | FR-139 (#464) | xpassed |
| 46-332 | `test_​46_​332_​last_​cursor_​resumes_​without_​repeats_​or_​skips` | #598 | FR-139 (#464) | xpassed |
| 46-333 | `test_​46_​333_​only_​frame_​files_​are_​read` | #598 | FR-139 (#464) | xpassed |
| 46-334 | `test_​46_​334_​half_​written_​last_​line_​waits_​until_​it_​is_​complete` | #598 | FR-139 (#464) | xpassed |
| 46-335 | `test_​46_​335_​missing_​cursor_​file_​gives_​one_​gap_​then_​the_​oldest_​file` | #598 | FR-139 (#464) | xpassed |
| 46-336 | `test_​46_​336_​file_​deleted_​while_​reading_​gives_​a_​gap_​and_​goes_​on` | #598 | FR-139 (#464) | xpassed |
| 46-337 | `test_​46_​337_​cursor_​beyond_​its_​file_​raises` | #598 | FR-139 (#464) | xpassed |
| 46-338 | `test_​46_​338_​frame_​time_​stepping_​back_​or_​jumping_​is_​no_​gap` | #598 | FR-139 (#464) | xpassed |
| 46-339 | `test_​46_​339_​invalid_​line_​comes_​as_​a_​rejection_​with_​its_​cursor` | #598 | FR-139 (#464) | xpassed |
| 46-340 | `test_​46_​340_​replayed_​frames_​read_​back_​as_​the_​expected_​records` | #599 | FR-142 (#467) | xpassed |
| 46-341 | `test_​46_​341_​replay_​appends_​every_​line_​unchanged_​and_​in_​order` | #599 | FR-142 (#467) | xpassed |
| 46-342 | `test_​46_​342_​replay_​refuses_​and_​writes_​nothing` | #599 | FR-142 (#467) | xpassed |
| 46-343 | `test_​46_​343_​command_​replays_​into_​frames_​dir_​at_​the_​real_​time` | #599 | FR-142 (#467) | xpassed |
| 46-344 | `test_​46_​344_​replayed_​files_​are_​pruned_​like_​any_​other` | #599 | FR-142 (#467) | xpassed |
| 46-345 | `test_​46_​345_​silent_​frame_​stream_​reconnects_​only_​the_​frame_​connection` | #600 | FR-141 (#466); FR-049; NFR-004 | xpassed |
| 46-346 | `test_​46_​346_​frame_​status_​file_​is_​refreshed_​and_​stopped` | #600 | FR-141 (#466); FR-049; NFR-004 | xpassed |
| 46-347 | `test_​46_​347_​quiet_​track_​connection_​is_​not_​timed_​out` | #600 | FR-141 (#466); FR-049; NFR-004 | xpassed |
| 46-348 | `test_​46_​348_​running_​frame_​stream_​never_​times_​out` | #600 | FR-141 (#466); FR-049; NFR-004 | xpassed |
| 46-349 | `test_​46_​349_​stopped_​frames_​show_​in_​health_​within_​7_​s` | #600 | FR-141 (#466); FR-049; NFR-004 | xpassed |
| 46-350 | `test_​46_​350_​frames_​are_​ok_​again_​after_​the_​reconnect` | #600 | FR-141 (#466); FR-049; NFR-004 | xpassed |
| 46-351 | `test_​46_​351_​frames_​entry_​reads_​the_​frame_​status` | #600 | FR-141 (#466); FR-049; NFR-004 | xpassed |
| 46-352 | `46-352 stopped_​frames_​show_​their_​own_​line @issue-600 @issue-837` | #600; #837 | FR-141 (#466); FR-049; NFR-004 | xpassed |
| 46-353 | `test_​46_​353_​real_​camera_​image_​is_​the_​checked_​size_​or_​absent` | #605 | FR-139 (#464) | xpassed |
| 46-354 | Manual, Level 4: lab check of each camera's box edges against a snapshot | #605 | FR-139 (#464) | not implemented |
| 46-208 | `test_​46_​208_​late_​track_​is_​added_​and_​paired_​like_​any_​other` (removed: #1292 removes Statistical Tailgating) | #589 | FR-127 (#452, archived); FR-124 (#449); US-020; US-021 | not implemented |
| 46-209 | `test_​46_​209_​oldest_​position_​is_​the_​earliest_​records_​position_​held` (removed: #1292 removes Statistical Tailgating) | #589 | FR-127 (#452, archived); FR-124 (#449); US-020; US-021 | not implemented |
| 46-210 | `test_​46_​210_​refill_​produces_​no_​pairs` (removed: #1292 removes Statistical Tailgating) | #589 | FR-127 (#452, archived); FR-124 (#449); US-020; US-021 | not implemented |
| 46-211 | `test_​46_​211_​refilled_​window_​gives_​the_​same_​pairs_​as_​an_​unbroken_​one` (removed: #1292 removes Statistical Tailgating) | #589 | FR-127 (#452, archived); FR-124 (#449); US-020; US-021 | not implemented |
| 46-212 | `test_​46_​212_​same_​records_​in_​same_​order_​give_​the_​same_​pairs_​in_​the_​same_​order` (removed: #1292 removes Statistical Tailgating) | #589 | FR-127 (#452, archived); FR-124 (#449); US-020; US-021 | not implemented |
| 46-251 | `test_​46_​251_​posture_​thresholds_​are_​inclusive` | #549 | FR-162, FR-164, FR-165; US-018 | xpassed |
| 46-252 | `test_​46_​252_​upright_​then_​lying_​fires_​at_​lying_​confirmation` | #549 | FR-164, FR-165, FR-171; US-018 | xpassed |
| 46-253 | `test_​46_​253_​no_​event_​without_​confirmed_​upright` | #549 | FR-166; US-018 | xpassed |
| 46-254 | `test_​46_​254_​failing_​observation_​discards_​pending_​interval` | #549 | FR-167; US-018 | xpassed |
| 46-255 | `test_​46_​255_​durations_​use_​frame_​time` | #549 | FR-170; US-018 | xpassed |
| 46-256 | `test_​46_​256_​state_​is_​per_​camera_​and_​track` | #549 | FR-163; US-018 | xpassed |
| 46-257 | `test_​46_​257_​gap_​above_​g_​max_​resets_​continuity` | #549 | FR-169; US-018 | xpassed |
| 46-258 | `test_​46_​258_​excluded_​boxes_​do_​not_​refresh_​continuity` | #549 | FR-168, FR-169; US-018 | xpassed |
| 46-259 | `test_​46_​259_​step_​back_​breaks_​continuity_​and_​repeats_​are_​ignored` | #549 | FR-169; US-018 | xpassed |
| 46-260 | `test_​46_​260_​ended_​and_​stale_​tracks_​are_​removed` | #549 | FR-163, FR-169; US-018 | xpassed |
| 46-261 | `test_​46_​261_​repeats_​suppressed_​until_​upright_​again` | #549 | FR-172, FR-173; US-018 | xpassed |
| 46-262 | `test_​46_​262_​disabled_​camera_​gives_​no_​events` | #549 | FR-176; US-018 | xpassed |
| 46-263 | `test_​46_​263_​new_​version_​clears_​the_​cameras_​state` | #549 | FR-180; US-018 | xpassed |
| 46-213 | `test_​46_​213_​detection_​carries_​camera_​track_​time_​box_​and_​version` | #549 | FR-171, FR-174; US-018 | xpassed |
| 46-214 | `test_​46_​214_​camera_​without_​saved_​configuration_​gets_​the_​defaults` | #551 | FR-181; US-023 | xpassed |
| 46-215 | `test_​46_​215_​valid_​save_​is_​kept_​with_​its_​version` | #551 | FR-178, FR-181; US-023 | xpassed |
| 46-216 | `test_​46_​216_​save_​changes_​only_​that_​cameras_​man_​down_​file` | #551 | FR-178; US-023 | xpassed |
| 46-217 | `test_​46_​217_​invalid_​value_​is_​rejected_​for_​its_​field` | #551 | FR-177, FR-179; US-023 | xpassed |
| 46-218 | `test_​46_​218_​lying_​threshold_​not_​below_​upright_​names_​both` | #551 | FR-177, FR-179; US-023 | xpassed |
| 46-219 | `test_​46_​219_​rejected_​first_​save_​creates_​nothing` | #551 | FR-179; US-023 | xpassed |
| 46-220 | `test_​46_​220_​saves_​follow_​the_​rule_​version_​check` | #551 | FR-178, FR-117; US-023 | xpassed |
| 46-221 | `test_​46_​221_​watcher_​ignores_​a_​saved_​man_​down_​file` | #551 | FR-178; US-023 | xpassed |
| 46-222 | `test_​46_​222_​detection_​maps_​to_​the_​man_​down_​event` | #552 | FR-174; US-018, US-024 | xpassed |
| 46-223 | `test_​46_​223_​each_​transition_​is_​one_​event_​and_​publishing_​keeps_​both` | #552 | FR-174; US-018, US-024 | xpassed |
| 46-224 | `test_​46_​224_​new_​version_​never_​rewrites_​published_​events` | #552 | FR-174, FR-180; US-018, US-024 | xpassed |
| 46-225 | `test_​46_​225_​published_​event_​is_​stored_​and_​served` | #552, #1265 | FR-174, FR-175; US-018, US-024 | xpassed |
| 46-226 | `test_​46_​226_​qualifying_​sequence_​is_​published_​stored_​and_​served` | #553, #1265 | FR-165, FR-171, FR-175; US-018, US-023, US-024 | xpassed |
| 46-227 | `test_​46_​227_​only_​confirmed_​transitions_​publish` | #553, #1265 | FR-166, FR-172, FR-173; US-018, US-023, US-024 | xpassed |
| 46-228 | `test_​46_​228_​cameras_​keep_​their_​own_​state_​and_​switch` | #553, #1265 | FR-163, FR-176; US-018, US-023, US-024 | xpassed |
| 46-229 | `test_​46_​229_​only_​a_​successful_​save_​resets_​the_​camera` | #553, #1265 | FR-180, FR-179; US-018, US-023, US-024 | xpassed |
| 46-230 | `test_​46_​230_​g_​max_​comes_​from_​the_​backend_​setting` | #553, #1265 | FR-169; US-018, US-023, US-024 | xpassed |
| 46-231 | `test_​46_​231_​pruned_​file_​at_​the_​cursor_​clears_​the_​camera` | #553, #1265 | FR-169; US-018, US-023, US-024 | xpassed |
| 46-232 | `test_​46_​232_​pace_​of_​reading_​does_​not_​change_​events` | #553, #1265 | FR-170; US-018, US-023, US-024 | xpassed |
| 46-233 | `test_​46_​233_​restart_​rebuilds_​state_​and_​publishes_​once` | #553, #1265 | FR-165, FR-172; US-018, US-023, US-024 | xpassed |
| 46-234 | `test_​46_​234_​no_​saved_​configuration_​behaves_​as_​the_​saved_​defaults` | #553, #1265 | FR-181; US-018, US-023, US-024 | xpassed |
| 46-264 | `test_​46_​264_​proximity_​baseline_​command_​builds_​the_​cameras_​baseline` (removed: #1292 removes Statistical Tailgating) | #590 | FR-182 (#507, archived); US-021 | not implemented |
| 46-265 | `test_​46_​265_​baseline_​has_​the_​pairs_​of_​the_​pairing_​window` (removed: #1292 removes Statistical Tailgating) | #590 | FR-182 (#507, archived); US-021 | not implemented |
| 46-266 | `test_​46_​266_​only_​tracks_​of_​the_​selected_​hours_​are_​paired` (removed: #1292 removes Statistical Tailgating) | #590 | FR-182 (#507, archived); US-021 | not implemented |
| 46-267 | `test_​46_​267_​n_​min_​and_​timezone_​come_​from_​the_​cameras_​proximity_​json` (removed: #1292 removes Statistical Tailgating) | #590 | FR-182 (#507, archived); US-021 | not implemented |
| 46-268 | `test_​46_​268_​camera_​without_​proximity_​json_​uses_​the_​defaults` (removed: #1292 removes Statistical Tailgating) | #590 | FR-182 (#507, archived); US-021 | not implemented |
| 46-269 | `test_​46_​269_​statistics_​json_​is_​never_​read_​for_​proximity` (removed: #1292 removes Statistical Tailgating) | #590 | FR-182 (#507, archived); US-021 | not implemented |
| 46-270 | `test_​46_​270_​manifest_​holds_​hours_​record_​ids_​parameters_​and_​checksum` (removed: #1292 removes Statistical Tailgating) | #590 | FR-182 (#507, archived); US-021 | not implemented |
| 46-271 | `test_​46_​271_​same_​records_​and_​configuration_​give_​identical_​files` (removed: #1292 removes Statistical Tailgating) | #590 | FR-182 (#507, archived); US-021 | not implemented |
| 46-272 | `test_​46_​272_​failed_​check_​writes_​nothing` (removed: #1292 removes Statistical Tailgating) | #590 | FR-182 (#507, archived); US-021 | not implemented |
| 46-273 | `test_​46_​273_​overlapping_​human_​tracks_​give_​their_​tailgating_​events` (removed: #852 removes the zone distance events; passage events in the watcher come with #853 and #854) | #591 | FR-124 (#449); US-020 | not implemented |
| 46-274 | `test_​46_​274_​each_​pair_​gives_​one_​event_​whatever_​the_​arrival_​order_​and_​check` (removed: #852 removes the zone distance events; passage events in the watcher come with #853 and #854) | #591 | FR-124 (#449); US-020 | not implemented |
| 46-275 | `test_​46_​275_​pair_​uses_​the_​configuration_​saved_​when_​its_​later_​track_​arrives` (removed: #852 removes the zone distance events; passage events in the watcher come with #853 and #854) | #591 | FR-124 (#449); US-020 | not implemented |
| 46-276 | `test_​46_​276_​camera_​without_​enabled_​configuration_​gets_​no_​events_​but_​fills_​its_​window` (removed: #852 removes the zone distance events; passage events in the watcher come with #853 and #854) | #591 | FR-124 (#449); US-020 | not implemented |
| 46-277 | `test_​46_​277_​existing_​rules_​give_​the_​same_​events_​as_​before` (removed: #852 removes the zone distance events; passage events in the watcher come with #853 and #854) | #591 | FR-124 (#449); US-020 | not implemented |
| 46-278 | `test_​46_​278_​state_​keeps_​the_​earliest_​records_​position_​of_​the_​window` (removed: #1239 moves Tailgating to frames; see 49-CT2-1 to 49-CT2-12) | #591 | FR-124 (#449); US-020 | not implemented |
| 46-279 | `test_​46_​279_​restart_​refills_​the_​window_​and_​pairs_​with_​earlier_​tracks` (removed: #852 removes the zone distance events; passage events in the watcher come with #853 and #854) | #591 | FR-124 (#449); US-020 | not implemented |
| 46-280 | `test_​46_​280_​refill_​evaluates_​nothing` (removed: #852 removes the zone distance events; passage events in the watcher come with #853 and #854) | #591 | FR-124 (#449); US-020 | not implemented |
| 46-281 | `test_​46_​281_​repeated_​event_​is_​dropped_​by_​its_​event_​id` (removed: #852 removes the zone distance events; passage events in the watcher come with #853 and #854) | #591 | FR-124 (#449); US-020 | not implemented |
| 46-282 | `test_​46_​282_​state_​without_​window_​position_​starts_​with_​an_​empty_​window` (removed: #852 removes the zone distance events; passage events in the watcher come with #853 and #854) | #591 | FR-124 (#449); US-020 | not implemented |
| 46-283 | `test_​46_​283_​overlapping_​human_​tracks_​give_​their_​proximity_​anomalies` (removed: #1292 removes Statistical Tailgating) (3 inputs) | #592 | FR-127 (#452, archived); FR-130 (#455, archived); FR-131 (#456, archived); US-021 | not implemented |
| 46-284 | `test_​46_​284_​each_​pair_​gives_​one_​event_​whatever_​the_​arrival_​order_​and_​run` (removed: #1292 removes Statistical Tailgating) | #592 | FR-127 (#452, archived); US-021; ADR 0019 | not implemented |
| 46-285 | `test_​46_​285_​pair_​uses_​the_​proximity_​json_​saved_​when_​its_​later_​track_​arrives` (removed: #1292 removes Statistical Tailgating) | #592 | FR-130 (#455, archived); US-021; ADR 0019 | not implemented |
| 46-286 | `test_​46_​286_​statistics_​json_​is_​never_​read_​for_​proximity` (removed: #1292 removes Statistical Tailgating) | #592 | FR-130 (#455, archived); FR-128 (#453, archived); US-021 | not implemented |
| 46-287 | `test_​46_​287_​camera_​without_​usable_​baseline_​gets_​no_​events_​and_​is_​logged` (removed: #1292 removes Statistical Tailgating) (2 inputs) | #592 | FR-128 (#453, archived); US-021 | not implemented |
| 46-288 | `test_​46_​288_​state_​keeps_​the_​earliest_​records_​position_​of_​the_​window` (removed: #1292 removes Statistical Tailgating) | #592 | FR-127 (#452, archived); US-021; ADR 0019 | not implemented |
| 46-289 | `test_​46_​289_​restart_​refills_​the_​window_​and_​pairs_​with_​earlier_​tracks` (removed: #1292 removes Statistical Tailgating) | #592 | FR-127 (#452, archived); US-021; ADR 0019 | not implemented |
| 46-290 | `test_​46_​290_​refill_​evaluates_​nothing` (removed: #1292 removes Statistical Tailgating) | #592 | FR-127 (#452, archived); US-021; ADR 0019 | not implemented |
| 46-291 | `test_​46_​291_​repeated_​event_​is_​dropped_​by_​its_​event_​id` (removed: #1292 removes Statistical Tailgating) | #592 | FR-131 (#456, archived); US-021; AD-18 | not implemented |
| 46-292 | `test_​46_​292_​replay_​gives_​identical_​bytes_​from_​the_​stored_​history` (removed: #1292 removes Statistical Tailgating) | #592 | FR-127 (#452, archived); US-021; AD-18; ADR 0019 | not implemented |
| 46-293 | `test_​46_​293_​wrong_​way_​and_​long_​dwell_​give_​the_​same_​bytes_​as_​before` (removed: #1292 removes Statistical Tailgating) | #592 | FR-127 (#452, archived); US-021; AD-18 | not implemented |
| 46-300 | `test_​46_​300_​no_​related_​track_​keeps_​every_​id` | #593 | FR-143 (#468) | xpassed |
| 46-301 | `test_​46_​301_​related_​track_​is_​appended_​and_​gives_​its_​own_​id` | #593 | FR-143 (#468) | xpassed |
| 46-302 | `test_​46_​302_​related_​track_​not_​larger_​raises` | #593 | FR-143 (#468) | xpassed |
| 46-303 | `test_​46_​303_​two_​track_​and_​man_​down_​events_​are_​loaded_​and_​served` | #593 | FR-143 (#468) | xpassed |
| 46-304 | `test_​46_​304_​records_​older_​than_​the_​learning_​window_​are_​kept` | #594 | FR-081 (#437) | xpassed |
| 46-380 | `test_​46_​380_​each_​man_​down_​setting_​has_​one_​accessible_​info_​button @issue-517` | #517; #670 | FR-153 (#478) | xpassed |
| 46-381 | `test_​46_​381_​man_​down_​info_​buttons_​open_​by_​click_​and_​keyboard_​not_​hover @issue-517` | #517; #670 | FR-153 (#478); Usability | xpassed |
| 46-382 | `test_​46_​382_​man_​down_​explanations_​close_​by_​escape_​outside_​click_​and_​second_​press @issue-517` | #517; #670 | FR-153 (#478); Usability | xpassed |
| 46-383 | `test_​46_​383_​only_​one_​explanation_​is_​open_​including_​admin_​headings @issue-517` | #517; #670 | FR-153 (#478) | xpassed |
| 46-384 | `test_​46_​384_​opening_​a_​man_​down_​explanation_​keeps_​values_​advanced_​state_​and_​saves_​nothing @issue-517` | #517; #670 | FR-153 (#478) | xpassed |
| 46-385 | `test_​46_​385_​man_​down_​explanations_​state_​unit_​and_​effect_​of_​higher_​and_​lower_​values @issue-517` | #517; #670 | FR-153 (#478); US-023 | xpassed |
| 46-386 | `test_​46_​386_​man_​down_​explanations_​open_​by_​tap_​and_​fit_​a_​phone_​viewport @issue-517` | #517; #670 | FR-153 (#478); Usability | xpassed |
| 46-387 | `test_​46_​387_​tailgating_​is_​an_​event_​choice_​by_​mouse_​and_​keyboard @issue-521` | #521; #670 | FR-132 (#457); US-019 | xpassed |
| 46-388 | `test_​46_​388_​tailgating_​rule_​based_​shows_​zone_​editor_​for_​selected_​camera @issue-521` | #521; #670 | FR-132 (#457); FR-133; FR-134 | xpassed |
| 46-389 | `test_​46_​389_​tailgating_​statistical_​shows_​threshold_​editor_​for_​selected_​camera @issue-521` (removed: #1292 removes Statistical Tailgating) | #521; #670 | FR-132 (#457); FR-135 (archived) | not implemented |
| 46-390 | `test_​46_​390_​selecting_​events_​and_​detectors_​sends_​no_​save_​or_​delete_​and_​toggles_​nothing @issue-521` | #521; #670 | FR-132 (#457) | xpassed |
| 46-391 | `46-391_​the_​tailgating_​editor_​asks_​before_​discarding_​across_​event_​switches @issue-521 @issue-673` | #521; #670; #673 | FR-132 (#457); FR-103; FR-115 | xpassed |
| 46-392 | `test_​46_​392_​camera_​change_​confirmation_​keeps_​or_​replaces_​rule_​based_​tailgating_​draft @issue-521 @issue-673` | #521; #670; #673 | FR-132 (#457); FR-134; FR-115 | xpassed |
| 46-393 | `test_​46_​393_​camera_​change_​confirmation_​keeps_​or_​replaces_​statistical_​tailgating_​draft @issue-521` (removed: #1292 removes Statistical Tailgating) | #521; #670 | FR-132 (#457); FR-135 (archived) | not implemented |
| 46-394 | `test_​46_​394_​absent_​tailgating_​values_​show_​loading_​or_​unavailable_​state_​without_​defaults @issue-521` | #521; #670 | FR-132 (#457); FR-135 (archived) | xpassed |
| 46-395 | `test_​46_​395_​event_​info_​explains_​tailgating @issue-521` | #521; #670 | FR-132 (#457); US-019 | xpassed |
| 46-396 | `test_​46_​396_​existing_​event_​choices_​still_​open_​their_​editors @issue-521` | #521; #670 | FR-132 (#457) | xpassed |
| 46-397 | `test_​46_​397_​rule_​image_​uses_​event_​time_​and_​saved_​box` | #635 | FR-052 | xpassed |
| 46-398 | `test_​46_​398_​rule_​image_​never_​looks_​up_​the_​track` | #635 | FR-052 | xpassed |
| 46-399 | `test_​46_​399_​imageless_​selects_​the_​detector_​column` | #635 | FR-052 | xpassed |
| 46-400 | `test_​46_​400_​statistical_​and_​legacy_​images_​use_​seen_​best` | #635 | FR-052 | xpassed |
| 46-401 | `test_​46_​401_​statistical_​and_​legacy_​images_​fall_​back_​to_​the_​event` | #635 | FR-052 | xpassed |
| 46-402 | `test_​46_​402_​stored_​rule_​image_​is_​preserved` | #635 | FR-052 | xpassed |
| 46-403 | `test_​46_​403_​save_​rule_​sends_​the_​tailgating_​configuration @issue-638` | #638; #670 | FR-122; US-019 | xpassed |
| 46-404 | `test_​46_​404_​save_​rule_​shows_​the_​api_​messages_​when_​the_​save_​is_​rejected @issue-638` | #638; #670 | FR-122 | xpassed |
| 46-405 | `test_​46_​405_​save_​rule_​is_​off_​while_​saving @issue-638` | #638; #670 | FR-122 | xpassed |
| 46-406 | `test_​46_​406_​a_​saved_​tailgating_​rule_​changes_​camera_​without_​asking @issue-638` | #638; #670 | FR-122 | xpassed |
| 46-426 | `test_​46_​426_​tailgating_​notification_​shows_​type_​camera_​time_​tracks_​and_​min_​distance @issue-644` (removed: #857 shows the passage interval instead of the min distance and second track; replaced by 47-CT2-114) | #644 | FR-136 (#461); US-020 | not implemented |
| 46-427 | `test_​46_​427_​tailgating_​min_​distance_​above_​one_​shows_​two_​decimals @issue-644` (removed: #857 shows the passage interval instead of the min distance and second track; replaced by 47-CT2-115) | #644 | FR-136 (#461); US-020 | not implemented |
| 46-428 | `test_​46_​428_​tailgating_​without_​min_​distance_​shows_​no_​distance_​line @issue-644` (removed: #857 shows the passage interval instead of the min distance and second track; replaced by 47-CT2-117) | #644 | FR-136 (#461); US-020 | not implemented |
| 46-429 | `test_​46_​429_​tailgating_​without_​related_​track_​shows_​only_​its_​own_​track @issue-644` (removed: #857 shows the passage interval instead of the min distance and second track; replaced by 47-CT2-116) | #644 | FR-136 (#461); US-020 | not implemented |
| 46-430 | `test_​46_​430_​tailgating_​notification_​opens_​its_​event @issue-644` | #644 | FR-136 (#461); US-020 | xpassed |
| 46-431 | `test_​46_​431_​wrong_​direction_​notification_​is_​unchanged_​beside_​tailgating @issue-644` (removed: #857 shows the passage interval instead of the min distance and second track; replaced by 47-CT2-118) | #644; #670 | FR-136 (#461); US-020 | not implemented |
| 46-432 | `test_​46_​432_​proximity_​notification_​shows_​type_​camera_​time_​tracks_​distance_​and_​percentile_​rank @issue-645` | #645 | FR-137 (#462, archived); US-021 | xpassed |
| 46-433 | `test_​46_​433_​percentile_​rank_​shows_​one_​decimal @issue-645` | #645 | FR-137 (#462, archived); US-021 | xpassed |
| 46-434 | `test_​46_​434_​proximity_​without_​min_​distance_​shows_​no_​distance_​line @issue-645` | #645 | FR-137 (#462, archived); US-021 | xpassed |
| 46-435 | `test_​46_​435_​proximity_​without_​percentile_​rank_​shows_​no_​rank_​line @issue-645` | #645 | FR-137 (#462, archived); US-021 | xpassed |
| 46-436 | `test_​46_​436_​percentile_​rank_​only_​for_​statistical_​proximity @issue-645` (removed: #857 shows the passage interval instead of the min distance and second track; replaced by 47-CT2-118) | #645; #670 | FR-137 (#462, archived); US-021 | not implemented |
| 46-440 | `test_​46_​440_​first_​person_​observation_​in_​a_​forbidden_​cell_​gives_​one_​event` | #640 | FR-111 (#260) | xpassed |
| 46-441 | `test_​46_​441_​a_​track_​counts_​from_​its_​first_​human_​observation` | #640 | FR-109 (#258) | xpassed |
| 46-442 | `test_​46_​442_​long_​dwell_​fires_​at_​the_​first_​observation_​past_​the_​limit` | #640 | FR-112 (#261) | xpassed |
| 46-443 | `test_​46_​443_​long_​dwell_​restarts` | #640 | FR-112 (#261) | xpassed |
| 46-444 | `test_​46_​444_​each_​camera_​uses_​its_​saved_​rules` | #640 | FR-109 (#258), FR-111, FR-112 | xpassed |
| 46-445 | `test_​46_​445_​restart_​publishes_​no_​second_​event` | #640 | FR-111 (#260), FR-112 (#261) | xpassed |
| 46-446 | `test_​46_​446_​both_​rules_​fire_​for_​the_​same_​frame_​track` | #640 | FR-113 (#262) | xpassed |
| 46-447 | `test_​46_​447_​events_​have_​the_​common_​event_​fields` | #640 | FR-113 (#262) | xpassed |
| 46-448 | `test_​46_​448_​cli_​flags_​and_​environment_​and_​camera_​without_​image` | #640 | #640 AC (decision 1) | xpassed |
| 46-449 | `test_​46_​449_​watcher_​gives_​no_​forbidden_​zone_​or_​long_​dwell` | #640 | FR-111, FR-112; #640 AC | xpassed |
| 46-450 | `test_​46_​450_​events_​are_​loaded_​and_​served_​without_​a_​track_​record` | #640 | FR-113 (#262); #640 AC | xpassed |
| 46-451 | `test_​46_​451_​qualified_​tracks_​keep_​posture_​evidence` | #659 | FR-162, FR-164, FR-165, FR-169 | xpassed |
| 46-452 | `test_​46_​452_​qualification_​requires_​own_​valid_​human_​observation` | #659 | FR-162, FR-163, FR-168, FR-169 | xpassed |
| 46-453 | `test_​46_​453_​reused_​track_​must_​qualify_​after_​a_​reset` | #659 | FR-169 to FR-173, FR-180 | xpassed |
| 46-454 | `test_​46_​454_​two_​people_​publish_​once_​when_​one_​loses_​human` | #659, #1265 | FR-162, FR-165, FR-174, FR-175; US-018 | xpassed |
| 46-455 | `test_​46_​455_​missing_​class_​is_​preserved_​for_​other_​frame_​consumers` | #659 | #659 AC (classification isolation) | xpassed |
| 46-456 | `test_​46_​456_​frame_​buffer_​gap_​forgets_​human_​qualification` | #659, #1265 | #659 AC (missing-frame reset); ADR 0018 | xpassed |
| 46-457 | `test_​46_​457_​replay_​starts_​after_​the_​configuration_​boundary` | #659, #1265 | FR-180; #659 AC (replay) | xpassed |
| 46-458 | `test_​46_​458_​ten_​minute_​stream_​is_​deterministic_​and_​complete` | #661 | NFR-004 (#27): nightly test stream | xpassed |
| 46-459 | `test_​46_​459_​ten_​minute_​stream_​replays_​at_​its_​recorded_​rate_​with_​the_​rule` | #661 | NFR-004 (#27): nightly test stream | xpassed |
| 46-460 | `test_​46_​460_​ten_​minute_​replay_​processes_​every_​track_​update` | #661 | NFR-004 (#27), nightly | xpassed |
| 46-461 | `test_​46_​461_​ten_​minute_​replay_​notifies_​and_​clips_​every_​event` | #661 | NFR-004 (#27), nightly | xpassed |
| 46-474 | `46-474 one_​action_​row_​is_​the_​last_​row_​of_​the_​settings_​panel @issue-668` (wide; narrow) | #668; #670 | FR-103; FR-115 | xpassed |
| 46-475 | `46-475 take_​new_​still_​is_​the_​only_​button_​under_​the_​image @issue-668` (wide; narrow) | #668; #670 | FR-103; FR-115 | xpassed |
| 46-476 | `46-476 save_​has_​the_​same_​left_​edge_​in_​all_​views @issue-668` (wide; narrow) | #668; #670 | FR-103; FR-115 | xpassed |
| 46-477 | `46-477 take_​new_​still_​and_​camera_​image_​keep_​position_​and_​size @issue-668` (wide) | #668; #670 | FR-103; FR-115 | xpassed |
| 46-478 | `46-478 event_​row_​detector_​row_​and_​settings_​heading_​keep_​position @issue-668` (wide) | #668; #670 | FR-103; FR-115 | xpassed |
| 46-479 | `46-479 statistical_​advanced_​settings_​is_​a_​closed_​toggle_​button @issue-669` | #669; #670 | FR-103 | xpassed |
| 46-480 | `46-480 admin_​inputs_​have_​the_​line_​border_​and_​6px_​radius @issue-669` | #669; #670; #672 | FR-103 | xpassed |
| 46-481 | `46-481 text_​like_​inputs_​are_​36px_​high @issue-669` | #669; #670; #672 | FR-103 | xpassed |
| 46-482 | `46-482 admin_​inputs_​show_​the_​pill_​focus_​ring @issue-669` | #669; #670; #672 | FR-103 | xpassed |
| 46-483 | `46-483 admin_​button_​names_​are_​unchanged @issue-669` | #669; #670 | FR-103 | xpassed |
| 46-484 | `46-484 wrong_​way_​is_​shown_​on_​home_​events_​timeline_​and_​admin @issue-670` | #670 | FR-103; FR-035 | xpassed |
| 46-485 | `46-485 no_​old_​names_​on_​any_​page @issue-670` | #670 | FR-103; FR-035 | xpassed |
| 46-486 | `test_​46_​486_​deleted_​tailgating_​is_​204_​and_​then_​rule_​not_​found` | #671 | FR-108; FR-103 | xpassed |
| 46-487 | `test_​46_​487_​deleted_​man_​down_​answers_​its_​defaults_​unsaved` | #671 | FR-108; FR-103 | xpassed |
| 46-488 | `test_​46_​488_​delete_​leaves_​the_​other_​rule_​files` | #671 | FR-108; FR-103 | xpassed |
| 46-489 | `46-489 clear_​all_​rules_​asks_​first_​and_​cancel_​or_​escape_​sends_​nothing @issue-671` | #671; #1110 | FR-108; FR-103 | xfailed |
| 46-490 | `46-490 confirming_​deletes_​the_​rule_​types_​of_​the_​camera @issue-671` | #671; #1110 | FR-108; FR-103 | xfailed |
| 46-491 | `46-491 a_​failed_​delete_​is_​named_​and_​the_​others_​are_​still_​cleared @issue-671` | #671; #1110 | FR-108; FR-103 | xfailed |
| 46-492 | `46-492 every_​editor_​shows_​nothing_​saved_​after_​clearing @issue-671` | #671; #1110 | FR-108; FR-103 | xfailed |
| 46-493 | `46-493 statistical_​settings_​are_​left_​alone @issue-671` | #671; #1110 | FR-108; FR-103 | xfailed |
| 46-494 | `46-494 clear_​all_​rules_​is_​off_​while_​a_​rule_​loads_​saves_​or_​deletes @issue-671` | #671 | FR-108; FR-103 | xpassed |
| 46-495 | `46-495 wrong_​way_​statistical_​shows_​only_​the_​direction_​settings @issue-672` | #672 | FR-098; FR-097 | xpassed |
| 46-496 | `46-496 long_​dwell_​statistical_​shows_​only_​the_​dwell_​settings @issue-672` | #672 | FR-098; FR-097 | xpassed |
| 46-497 | `46-497 shared_​and_​unknown_​settings_​show_​in_​both_​views @issue-672` | #672 | FR-098; FR-097 | xpassed |
| 46-498 | `46-498 save_​sends_​the_​hidden_​and_​unknown_​settings_​as_​loaded @issue-672` | #672 | FR-100; FR-098 | xpassed |
| 46-499 | `46-499 saved_​message_​names_​only_​the_​shown_​detectors_​version @issue-672` | #672 | FR-101; FR-098 | xpassed |
| 46-500 | `46-500 baseline_​status_​and_​warning_​cover_​only_​the_​shown_​detector @issue-672` | #672 | FR-084; FR-085; FR-098 | xpassed |
| 46-501 | `46-501 statistics_​and_​baselines_​are_​each_​read_​once_​per_​camera @issue-672` | #672 | FR-098; FR-085 | xpassed |
| 46-502 | `46-502 switching_​event_​with_​unsaved_​rule_​edits_​asks_​before_​discarding @issue-673` | #673 | FR-115; FR-103; FR-109 | xpassed |
| 46-503 | `46-503 switching_​detector_​with_​unsaved_​statistical_​settings_​asks_​before_​discarding @issue-673` | #673 | FR-115; FR-103; FR-109 | xpassed |
| 46-504 | `46-504 an_​unsaved_​proximity_​threshold_​shows_​the_​line_​and_​asks_​before_​discarding @issue-673` (removed: #1292 removes Statistical Tailgating) | #673 | FR-115; FR-103; FR-109 | not implemented |
| 46-505 | `46-505 a_​successful_​save_​removes_​the_​unsaved_​line_​and_​the_​question @issue-673` | #673 | FR-115; FR-103; FR-109 | xpassed |
| 46-506 | `46-506 a_​delete_​removes_​the_​unsaved_​line_​and_​the_​question @issue-673` | #673 | FR-115; FR-103; FR-109 | xpassed |
| 46-507 | `46-507 reloading_​the_​saved_​settings_​removes_​the_​unsaved_​line_​and_​the_​question @issue-673` | #673 | FR-115; FR-103; FR-109 | xpassed |
| 46-508 | `46-508 unsaved_​statistical_​settings_​ask_​before_​switching_​camera @issue-673` | #673 | FR-115; FR-109 | xpassed |
| 46-509 | `46-509 leaving_​admin_​with_​unsaved_​edits_​warns @issue-673` | #673 | FR-115; FR-109 | xpassed |
| 46-510 | `46-510 status_​names_​the_​detector_​as_​the_​ui_​does @issue-674` | #674 | FR-084 | xpassed |
| 46-511 | `46-511 status_​shows_​the_​state_​count_​and_​source @issue-674` | #674 | FR-084 | xpassed |
| 46-512 | `46-512 times_​use_​one_​format_​in_​the_​browser_​time_​zone_​in_​every_​locale @issue-674` | #674 | FR-084 | xpassed |
| 46-513 | `46-513 a_​missing_​data_​period_​is_​left_​out @issue-674` | #674 | FR-084 | xpassed |
| 46-514 | `test_​46_​514_​dwell_​answers_​the_​pool_​score_​dwell_​uses` | #675 | FR-097 | xpassed |
| 46-515 | `test_​46_​515_​dwell_​cutoff_​is_​where_​score_​dwell_​starts_​to_​flag` | #675 | FR-097 | xpassed |
| 46-516 | `test_​46_​516_​dwell_​bins_​cover_​the_​pool` | #675 | FR-097 | xpassed |
| 46-517 | `test_​46_​517_​direction_​bins_​flag_​what_​detect_​wrong_​way_​flags` | #675 | FR-097 | xpassed |
| 46-518 | `test_​46_​518_​previews_​default_​to_​the_​saved_​setting_​and_​are_​checked` | #675 | FR-097 | xpassed |
| 46-519 | `test_​46_​519_​a_​baseline_​below_​n_​min_​flags_​nothing` | #675 | FR-097 | xpassed |
| 46-520 | `test_​46_​520_​unknown_​camera_​feature_​or_​baseline_​answers_​404` | #675 | FR-097 | xpassed |
| 46-521 | `46-521 the_​hour_​selector_​starts_​at_​the_​cameras_​current_​hour @issue-676` | #676 | FR-097 | xpassed |
| 46-522 | `46-522 the_​chart_​and_​its_​sentence_​explain_​the_​cut_​off @issue-676` | #676 | FR-097 | xpassed |
| 46-523 | `46-523 a_​whole_​day_​fallback_​is_​said @issue-676` | #676 | FR-097 | xpassed |
| 46-524 | `46-524 a_​draft_​sensitivity_​is_​previewed_​and_​labelled @issue-676` | #676 | FR-097 | xpassed |
| 46-525 | `46-525 a_​level_​change_​is_​previewed_​too @issue-676` | #676 | FR-097 | xpassed |
| 46-526 | `46-526 typing_​quickly_​asks_​at_​most_​once_​per_​300_​ms @issue-676` | #676 | FR-097 | xpassed |
| 46-527 | `46-527 an_​inactive_​or_​empty_​baseline_​says_​how_​many_​tracks_​are_​needed @issue-676` | #676 | FR-097 | xpassed |
| 46-528 | `46-528 loading_​and_​errors_​are_​text_​not_​an_​empty_​chart @issue-676` | #676 | FR-097 | xpassed |
| 46-529 | `46-529 the_​rose_​names_​each_​bin_​by_​degrees_​and_​image_​directions @issue-677` | #677 | FR-097 | xpassed |
| 46-530 | `46-530 other_​bin_​counts_​are_​named_​by_​degrees_​only @issue-677` | #677 | FR-097 | xpassed |
| 46-531 | `46-531 flagged_​bins_​are_​listed_​in_​a_​sentence_​that_​names_​the_​chart @issue-677` | #677 | FR-097 | xpassed |
| 46-532 | `46-532 a_​draft_​alpha_​is_​previewed_​and_​labelled @issue-677` | #677 | FR-097 | xpassed |
| 46-533 | `46-533 typing_​alpha_​quickly_​asks_​at_​most_​once_​per_​300_​ms @issue-677` | #677 | FR-097 | xpassed |
| 46-534 | `46-534 an_​inactive_​baseline_​shows_​the_​sectors_​without_​flags @issue-677` | #677 | FR-097 | xpassed |
| 46-535 | `46-535 loading_​and_​errors_​are_​text_​not_​an_​empty_​rose @issue-677` | #677 | FR-097 | xpassed |
| 46-536 | `46-536 the_​header_​is_​one_​row_​on_​wide_​screens @issue-698` | #698 | FR-020; FR-103 | xpassed |
| 46-537 | `46-537 the_​header_​has_​two_​rows_​at_​900_​px_​and_​below @issue-698` | #698 | FR-020; FR-103 | xpassed |
| 46-538 | `46-538 each_​page_​starts_​directly_​under_​the_​header_​with_​one_​line @issue-698` | #698 | FR-020; FR-103 | xpassed |
| 46-539 | `46-539 pages_​have_​no_​tracklens_​labels_​and_​keep_​their_​titles @issue-698` | #698 | FR-020; FR-103 | xpassed |
| 46-540 | `46-540 list_​and_​card_​are_​side_​by_​side_​from_​1061_​px @issue-678` | #678 | FR-035 | xpassed |
| 46-541 | `46-541 the_​whole_​clip_​is_​in_​view_​at_​1440_​x_​900 @issue-678` | #678 | FR-035 | xpassed |
| 46-542 | `46-542 the_​card_​stays_​in_​view_​while_​the_​list_​scrolls @issue-678` | #678 | FR-035 | xpassed |
| 46-543 | `46-543 the_​card_​stacks_​under_​the_​list_​up_​to_​1060_​px @issue-678` | #678 | FR-035 | xpassed |
| 46-544 | `46-544 home_​rows_​show_​the_​review_​state_​as_​on_​events @issue-679` | #679 | FR-047; FR-046 | xpassed |
| 46-545 | `46-545 home_​row_​names_​end_​with_​the_​review_​state @issue-679` | #679 | FR-047; FR-046 | xpassed |
| 46-546 | `46-546 the_​evidence_​card_​shows_​its_​events_​review_​state @issue-679` | #679 | FR-047; FR-046 | xpassed |
| 46-547 | `46-547 a_​review_​on_​events_​reaches_​home_​without_​a_​reload @issue-679` | #679 | FR-047; FR-046 | xpassed |
| 46-548 | `46-548 a_​row_​is_​selected_​by_​click_​enter_​or_​space_​on_​home @issue-683` | #683 | FR-035 | xpassed |
| 46-549 | `46-549 the_​card_​shows_​the_​selected_​event @issue-683` | #683 | FR-035 | xpassed |
| 46-550 | `46-550 the_​newest_​event_​is_​selected_​until_​the_​operator_​chooses @issue-683` | #683 | FR-035 | xpassed |
| 46-551 | `46-551 the_​operators_​choice_​is_​kept_​when_​events_​arrive @issue-683` | #683 | FR-035 | xpassed |
| 46-552 | `46-552 the_​card_​keeps_​a_​selection_​that_​leaves_​the_​five_​rows @issue-683` | #683 | FR-035 | xpassed |
| 46-553 | `46-553 open_​in_​events_​opens_​the_​selected_​event @issue-683` | #683 | FR-035 | xpassed |
| 46-554 | `46-554 the_​card_​is_​titled_​event_​evidence @issue-683` | #683 | FR-035 | xpassed |
| 46-555 | `46-555 home_​shows_​one_​line_​with_​today_​yesterday_​and_​not_​reviewed @issue-680` | #680 | FR-035 | xpassed |
| 46-556 | `46-556 not_​reviewed_​counts_​every_​loaded_​event_​whatever_​its_​date @issue-680` | #680 | FR-035 | xpassed |
| 46-557 | `46-557 today_​and_​yesterday_​count_​by_​local_​date @issue-680` | #680 | FR-035 | xpassed |
| 46-558 | `46-558 with_​no_​event_​today_​the_​line_​names_​the_​last_​event @issue-680` | #680 | FR-035 | xpassed |
| 46-559 | `46-559 home_​has_​no_​available_​line @issue-680` | #680 | FR-035 | xpassed |
| 46-560 | `46-560 timeline_​keeps_​its_​available_​line @issue-680` | #680 | FR-035 | xpassed |
| 46-561 | `46-561 home_​shows_​each_​delivering_​camera_​above_​the_​list @issue-681` (removed: #681 was closed for #837, which shows the camera status in the header; see 47-CT1-81) | #681 | FR-049 | not implemented |
| 46-562 | `46-562 a_​stopped_​camera_​shows_​the_​status_​panels_​reasons @issue-681` (removed: #681 was closed for #837, which shows the camera status in the header; see 47-CT1-88) | #681 | FR-049 | not implemented |
| 46-563 | `46-563 home_​makes_​no_​status_​request_​of_​its_​own @issue-681` (removed: #681 was closed for #837, which shows the camera status in the header; see 47-CT1-90) | #681 | FR-049 | not implemented |
| 46-564 | `46-564 an_​unreachable_​api_​gives_​one_​unknown_​entry @issue-681` (removed: #681 was closed for #837, which shows the camera status in the header; see 47-CT1-86) | #681 | FR-049 | not implemented |
| 46-565 | `46-565 without_​events_​home_​shows_​heading_​strip_​and_​no_​events_​yet @issue-681` (removed: #681 was closed for #837, which shows the camera status in the header; see 47-CT1-90) | #681 | FR-049 | not implemented |
| 46-566 | `46-566 each_​home_​row_​names_​its_​detector @issue-682` | #682 | FR-035 | xpassed |
| 46-567 | `46-567 home_​rows_​show_​short_​track_​ids_​with_​the_​full_​id_​in_​a_​title @issue-682` | #682 | FR-035 | xpassed |
| 46-568 | `46-568 the_​evidence_​card_​shows_​the_​short_​track_​id @issue-682` | #682 | FR-035 | xpassed |
| 46-569 | `46-569 a_​pair_​event_​row_​shows_​both_​tracks @issue-682` | #682 | FR-035 | xpassed |
| 46-570 | `46-570 home_​rows_​show_​the_​short_​time_​with_​the_​full_​time_​in_​a_​title @issue-682` | #682 | FR-035 | xpassed |
| 46-571 | `46-571 home_​and_​events_​show_​the_​same_​short_​track_​id @issue-682` | #682 | FR-035 | xpassed |
| 46-572 | `46-572 home_​row_​names_​stay_​type_​time_​and_​camera @issue-682` | #682 | FR-035 | xpassed |
| 46-573 | `test_​46_​573_​receiver_​listens_​on_​loopback_​at_​receiver_​port` | #710 | FR-183; IF-008; SC-011; SC-012 | xpassed |
| 46-574 | `test_​46_​574_​receiver_​port_​defaults_​to_​8001` | #710 | FR-183; IF-008; SC-011; SC-012 | xpassed |
| 46-575 | `test_​46_​575_​unknown_​paths_​answer_​404_​and_​write_​nothing` | #710 | FR-183; IF-008; SC-011; SC-012 | xpassed |
| 46-576 | `test_​46_​576_​the_​frame_​topic_​under_​raw_​is_​refused` | #710 | FR-183; IF-008; SC-011; SC-012 | xpassed |
| 46-577 | `test_​46_​577_​size_​is_​the_​stored_​files_​size_​or_​0` | #710 | FR-183; IF-008; SC-011; SC-012 | xpassed |
| 46-578 | `test_​46_​578_​an_​append_​at_​the_​files_​size_​is_​stored` | #710 | FR-183; IF-008; SC-011; SC-012 | xpassed |
| 46-579 | `test_​46_​579_​a_​wrong_​offset_​answers_​409_​and_​writes_​nothing` | #710 | FR-183; IF-008; SC-011; SC-012 | xpassed |
| 46-580 | `test_​46_​580_​a_​retry_​after_​a_​lost_​response_​does_​not_​double` | #710 | FR-183; IF-008; SC-011; SC-012 | xpassed |
| 46-581 | `test_​46_​581_​a_​repeated_​whole_​file_​request_​is_​stored_​once` | #710 | FR-183; IF-008; SC-011; SC-012 | xpassed |
| 46-582 | `test_​46_​582_​an_​incomplete_​line_​answers_​422_​and_​writes_​nothing` | #710 | FR-183; IF-008; SC-011; SC-012 | xpassed |
| 46-583 | `test_​46_​583_​a_​restart_​between_​requests_​keeps_​the_​stored_​bytes` | #710 | FR-183; IF-008; SC-011; SC-012 | xpassed |
| 46-584 | `test_​46_​584_​a_​request_​cut_​off_​mid_​body_​writes_​nothing` | #710 | FR-183; IF-008; SC-011; SC-012 | xpassed |
| 46-585 | `test_​46_​585_​whole_​files_​are_​replaced_​and_​an_​existing_​segment_​is_​kept` | #710 | FR-183; IF-008; SC-011; SC-012 | xpassed |
| 46-586 | `test_​46_​586_​a_​whole_​file_​gets_​the_​lab_​modification_​time` | #710 | FR-183; IF-008; SC-011; SC-012 | xpassed |
| 46-587 | `test_​46_​587_​every_​200_​follows_​fsync_​of_​the_​file_​and_​its_​folder` | #710 | FR-183; IF-008; SC-011; SC-012 | xpassed |
| 46-588 | `test_​46_​588_​old_​frame_​files_​and_​video_​are_​pruned_​every_​second` | #710 | FR-183; IF-008; SC-011; SC-012 | xpassed |
| 46-589 | `test_​46_​589_​uploads_​to_​expired_​frame_​files_​and_​segments_​answer_​422` | #710 | FR-183; IF-008; SC-011; SC-012 | xpassed |
| 46-590 | `test_​46_​590_​a_​full_​volume_​answers_​507_​and_​keeps_​what_​was_​there` | #710 | FR-183; IF-008; SC-011; SC-012 | xpassed |
| 46-591 | `test_​46_​591_​refused_​requests_​are_​logged_​once_​without_​body_​or_​password` | #710 | FR-183; IF-008; SC-011; SC-012 | xpassed |
| 46-592 | `46-592 every_​event_​row_​shows_​its_​rule_​state_​as_​its_​description @issue-697` | #697 | FR-115; FR-103; FR-105; FR-108 | xpassed |
| 46-593 | `46-593 loading_​and_​not_​loaded_​are_​shown_​for_​every_​event @issue-697` | #697 | FR-115; FR-103; FR-105; FR-108 | xpassed |
| 46-594 | `46-594 the_​rule_​based_​state_​stays_​while_​statistical_​is_​selected @issue-697` | #697 | FR-115; FR-103; FR-105; FR-108 | xpassed |
| 46-595 | `46-595 the_​states_​follow_​the_​selected_​camera @issue-697` | #697 | FR-115; FR-103; FR-105; FR-108 | xpassed |
| 46-596 | `46-596 the_​heading_​has_​no_​selected_​rule_​status_​or_​open_​editor @issue-697` | #697 | FR-115; FR-103; FR-105; FR-108 | xpassed |
| 46-597 | `46-597 the_​list_​has_​three_​columns_​and_​one_​at_​600_​px_​or_​less @issue-697` | #697 | FR-115; FR-103; FR-105; FR-108 | xpassed |
| 46-598 | `46-598 only_​the_​selected_​marker_​changes_​between_​events @issue-697` | #697 | FR-115; FR-103; FR-105; FR-108 | xpassed |

## Week 47

| W-T ID | Test | Issue | Requirement | Status |
|---------|------------------------------------------|----------|---------------------|-----------------|
| 47-CT4-103 | `test_​47_​ct4_​103_​configuration_​reads_​only_​enabled_​saved_​camera_​settings` | #874 | FR-219 | xpassed |
| 47-CT4-104 | `test_​47_​ct4_​104_​missing_​or_​rejected_​data_​cannot_​bridge_​confirmation` | #874 | FR-220 | xpassed |
| 47-CT4-105 | `test_​47_​ct4_​105_​checkpoint_​snapshots_​do_​not_​share_​mutable_​state` | #874 | FR-219; FR-220; FR-221 | xpassed |
| 47-CT4-106 | `test_​47_​ct4_​106_​real_​runtime_​restart_​keeps_​pending_​and_​judged_​groups` | #874 | FR-219; FR-220; FR-221 | xpassed |
| 47-CT1-1 | `test_​47_​ct1_​1_​cutoff_​without_​a_​tie_​matches_​score_​dwell` | #675 | FR-097 | xpassed |
| 47-CT4-2 | `test_​47_​ct4_​2_​gathering_​defaults_​match_​approved_​parameters` | #882 | FR-240 | xpassed |
| 47-CT4-93 | `test_​47_​ct4_​93_​gathering_​accepts_​allowed_​boundaries_​and_​tuning_​values` | #882 | FR-240 | xpassed |
| 47-CT4-94 | `test_​47_​ct4_​94_​gathering_​invalid_​fields_​rejected_​by_​store_​and_​validator` | #882 | FR-240 | xpassed |
| 47-CT4-95 | `test_​47_​ct4_​95_​gathering_​rejects_​nonfinite_​numbers_​and_​invalid_​shapes` | #882 | FR-240 | xpassed |
| 47-CT4-96 | `test_​47_​ct4_​96_​gathering_​content_​versions_​reject_​stale_​saves` | #882 | FR-240 | xpassed |
| 47-CT4-97 | `test_​47_​ct4_​97_​gathering_​syncs_​before_​replace_​and_​cleans_​failed_​writes` | #882 | FR-240 | xpassed |
| 47-CT4-98 | `test_​47_​ct4_​98_​gathering_​camera_​type_​and_​namespace_​files_​are_​independent` | #882 | FR-240 | xpassed |
| 47-CT4-99 | `test_​47_​ct4_​99_​gathering_​defaults_​and_​limits_​follow_​defaults_​dir` | #882 | FR-240 | xpassed |
| 47-CT4-100 | `test_​47_​ct4_​100_​gathering_​api_​reads_​defaults_​without_​writing` | #882, #883 | FR-239; FR-240; FR-241 | xpassed |
| 47-CT4-101 | `test_​47_​ct4_​101_​gathering_​api_​and_​store_​report_​the_​same_​validation` | #882, #883 | FR-240; FR-241 | xpassed |
| 47-CT4-102 | `test_​47_​ct4_​102_​missing_​gathering_​defaults_​stops_​api_​startup` | #882 | FR-240 | xpassed |
| 47-CT4-126 | `test_​47_​ct4_​126_​saved_​settings_​activation` | #885 | FR-243 | xpassed |
| 47-CT4-127 | `test_​47_​ct4_​127_​group_​definition_​rebuild` | #885 | FR-284 | xpassed |
| 47-CT4-128 | `test_​47_​ct4_​128_​compatible_​settings_​reuse_​samples` | #885 | FR-243 | xpassed |
| 47-CT4-129 | `test_​47_​ct4_​129_​incompatible_​baseline_​replacement` | #885 | FR-243 | xpassed |
| 47-CT4-130 | `test_​47_​ct4_​130_​learning_​window_​resize` | #885 | FR-243 | xpassed |
| 47-CT4-131 | `test_​47_​ct4_​131_​rebuild_​readiness_​boundaries` (removed: #1214) | #885 | FR-284 | not implemented |
| 47-CT4-132 | `test_​47_​ct4_​132_​failed_​rebuild_​retry` (removed: #1214) | #885 | FR-243; FR-284 | not implemented |
| 47-CT4-133 | `test_​47_​ct4_​133_​restart_​preserves_​history` | #885 | FR-243 | xpassed |
| 47-CT4-134 | `test_​47_​ct4_​134_​enable_​disable_​path_​switch` (removed: #1214) | #885 | FR-243; FR-284 | not implemented |
| 47-CT4-135 | `test_​47_​ct4_​135_​rebuild_​isolation` | #885 | FR-243; FR-284 | xpassed |
| 47-CT4-18 | `test_​47_​ct4_​18_​frame_​adapter_​reuses_​shared_​geometry_​and_​retains_​human_​class` | #874 | FR-219 | xpassed |
| 47-CT4-19 | `test_​47_​ct4_​19_​never_​human_​and_​other_​cameras_​do_​not_​inherit_​eligibility` | #874 | FR-219 | xpassed |
| 47-CT4-20 | `test_​47_​ct4_​20_​duplicate_​frame_​ids_​are_​counted_​once` | #874 | FR-219 | xpassed |
| 47-CT4-21 | `test_​47_​ct4_​21_​ended_​tracks_​and_​camera_​resets_​require_​human_​requalification` | #874 | FR-219 | xpassed |
| 47-CT4-22 | `test_​47_​ct4_​22_​restart_​preserves_​human_​latch_​and_​first_​observation_​evidence` | #874 | FR-219; FR-221 | xpassed |
| 47-CT4-23 | `test_​47_​ct4_​23_​absent_​human_​tracks_​are_​held_​at_​their_​last_​position` | #874 | FR-219; FR-377 | xpassed |
| 47-CT4-24 | `test_​47_​ct4_​24_​resetting_​one_​camera_​preserves_​the_​other_​camera_​latch` | #874 | FR-219 | xpassed |
| 47-CT4-25 | `test_​47_​ct4_​25_​first_​position_​starts_​at_​first_​valid_​human_​qualification` | #874 | FR-219; FR-221 | xpassed |
| 47-CT4-26 | `test_​47_​ct4_​26_​confirmation_​uses_​first_​delivered_​frame_​at_​or_​after_​interval` | #874 | FR-220 | xpassed |
| 47-CT4-27 | `test_​47_​ct4_​27_​confirmed_​group_​uses_​members_​size_​and_​box_​at_​its_​moment` | #874 | FR-220 | xpassed |
| 47-CT4-28 | `test_​47_​ct4_​28_​moving_​group_​cannot_​confirm_​by_​following_​a_​moving_​centre` | #874 | FR-220 | xpassed |
| 47-CT4-29 | `test_​47_​ct4_​29_​member_​join_​just_​before_​confirmation_​starts_​a_​new_​interval` | #874 | FR-220 | xpassed |
| 47-CT4-30 | `test_​47_​ct4_​30_​absent_​or_​missing_​members_​are_​held_​through_​confirmation` | #874 | FR-220; FR-377 | xpassed |
| 47-CT4-31 | `test_​47_​ct4_​31_​class_​dropouts_​match_​an_​otherwise_​identical_​all_​human_​sequence` | #874 | FR-220 | xpassed |
| 47-CT4-32 | `test_​47_​ct4_​32_​repeated_​frames_​and_​unchanged_​group_​are_​judged_​once` | #874 | FR-220 | xpassed |
| 47-CT4-33 | `test_​47_​ct4_​33_​restart_​restores_​pending_​interval_​first_​positions_​and_​human_​latch` | #874 | FR-220; FR-221 | xpassed |
| 47-CT4-34 | `test_​47_​ct4_​34_​continuity_​reset_​does_​not_​preserve_​pending_​confirmation` | #874 | FR-220 | xpassed |
| 47-CT4-35 | `test_​47_​ct4_​35_​invalid_​frame_​cannot_​confirm_​a_​group_​at_​its_​timestamp` | #874 | FR-220 | xpassed |
| 47-CT4-36 | `test_​47_​ct4_​36_​groups_​already_​together_​at_​first_​human_​observation_​are_​not_​judged` | #874 | FR-220; FR-221 | xpassed |
| 47-CT4-37 | `test_​47_​ct4_​37_​confirmation_​progress_​is_​independent_​between_​cameras` | #874 | FR-220 | xpassed |
| 47-CT4-38 | `test_​47_​ct4_​38_​adapter_​declares_​documented_​registration_​and_​state_​methods` | #874 | FR-219 | xpassed |
| 47-CT4-39 | `test_​47_​ct4_​39_​shared_​runtime_​reads_​normalized_​frames_​in_​capture_​order` | #874 | FR-219 | xpassed |
| 47-CT4-40 | `test_​47_​ct4_​40_​disable_​and_​reenable_​clear_​qualification_​and_​pending_​interval` | #874 | FR-219; FR-221 | xpassed |
| 47-CT4-4 | `test_​47_​ct4_​4_​gathering_​midrank_​boundary_​is_​inclusive` | #878 | FR-230; FR-231 | xpassed |
| 47-CT4-163 | `test_​47_​ct4_​163_​gathering_​ranks_​ties_​and_​integer_​thresholds` | #878 | FR-230; FR-231 | xpassed |
| 47-CT4-164 | `test_​47_​ct4_​164_​gathering_​readiness_​needs_​exactly_​n_​min_​baseline` | #878 | FR-232 | xpassed |
| 47-CT4-165 | `test_​47_​ct4_​165_​disabled_​gathering_​gives_​no_​score` | #878 | FR-233 | xpassed |
| 47-CT4-166 | `test_​47_​ct4_​166_​frame_​path_​scores_​own_​hour_​before_​learning` | #878 | FR-230; FR-232 | xpassed |
| 47-CT4-167 | `test_​47_​ct4_​167_​track_​path_​scores_​active_​baseline_​before_​learning` (removed: #1214) | #878 | FR-230; FR-231; FR-233 | not implemented |
| 47-CT4-41 | `test_​47_​ct4_​41_​sparse_​paths_​hold_​positions_​and_​confirm_​between_​recorded_​points` (removed: #1214) | #875 | FR-226 (archived); FR-227 (archived); FR-228 (archived) | not implemented |
| 47-CT4-42 | `test_​47_​ct4_​42_​finalisation_​has_​inclusive_​720_​second_​record_​time_​boundary` (removed: #1214) | #875 | FR-228 (archived) | not implemented |
| 47-CT4-43 | `test_​47_​ct4_​43_​duplicate_​record_​ids_​and_​later_​anchors_​do_​not_​judge_​twice` (removed: #1214) | #875 | FR-225 (archived); FR-228 (archived) | not implemented |
| 47-CT4-44 | `test_​47_​ct4_​44_​all_​valid_​arrival_​permutations_​preserve_​final_​group` (removed: #1214) | #875 | FR-225 (archived); FR-227 (archived); FR-228 (archived) | not implemented |
| 47-CT4-45 | `test_​47_​ct4_​45_​presence_​stops_​at_​last_​path_​point_​without_​extrapolation` (removed: #1214) | #875 | FR-226 (archived); FR-227 (archived) | not implemented |
| 47-CT4-46 | `test_​47_​ct4_​46_​tracks_​are_​not_​extrapolated_​before_​first_​path_​point` (removed: #1214) | #875 | FR-226 (archived); FR-227 (archived) | not implemented |
| 47-CT4-47 | `test_​47_​ct4_​47_​already_​together_​at_​first_​positions_​are_​excluded` (removed: #1214) | #875 | FR-221 | not implemented |
| 47-CT4-48 | `test_​47_​ct4_​48_​never_​human_​tracks_​do_​not_​supply_​group_​members` (removed: #1214) | #875 | FR-225 (archived) | not implemented |
| 47-CT4-49 | `test_​47_​ct4_​49_​other_​camera_​anchor_​cannot_​finalise_​original_​camera` (removed: #1214) | #875 | FR-225 (archived); FR-228 (archived) | not implemented |
| 47-CT4-50 | `test_​47_​ct4_​50_​later_​arriving_​overlapping_​member_​is_​included_​before_​finalisation` (removed: #1214) | #875 | FR-225 (archived); FR-228 (archived) | not implemented |
| 47-CT4-51 | `test_​47_​ct4_​51_​non_​human_​track_​end_​does_​not_​advance_​record_​time_​anchor` (removed: #1214) | #875 | FR-225 (archived); FR-228 (archived) | not implemented |
| 47-CT4-52 | `test_​47_​ct4_​52_​fixed_​candidate_​centre_​does_​not_​follow_​drifting_​tracks` (removed: #1214) | #875 | FR-227 (archived) | not implemented |
| 47-CT4-53 | `test_​47_​ct4_​53_​quiet_​input_​and_​later_​published_​at_​do_​not_​advance_​anchor` (removed: #1214) | #875 | FR-228 (archived) | not implemented |
| 47-CT4-54 | `test_​47_​ct4_​54_​adapter_​reuses_​shared_​pairing_​and_​group_​evidence` (removed: #1214) | #875 | FR-225 (archived); FR-227 (archived); FR-221 | not implemented |
| 47-CT4-55 | `test_​47_​ct4_​55_​existing_​statistical_​run_​reads_​records_​and_​reaches_​track_​handoff` (removed: #1214) | #875 | FR-225 (archived); FR-228 (archived) | not implemented |
| 47-CT4-56 | `test_​47_​ct4_​56_​same_​positions_​from_​different_​cameras_​cannot_​form_​one_​group` (removed: #1214) | #875 | FR-225 (archived) | not implemented |
| 47-CT4-57 | `test_​47_​ct4_​57_​joining_​member_​restarts_​the_​fixed_​member_​confirmation_​interval` (removed: #1214) | #875 | FR-227 (archived) | not implemented |
| 47-CT4-58 | `test_​47_​ct4_​58_​nonoverlapping_​tracks_​cannot_​supply_​held_​positions` (removed: #1214) | #875 | FR-225 (archived); FR-226 (archived) | not implemented |
| 47-CT4-59 | `test_​47_​ct4_​59_​path_​gaps_​hold_​last_​position_​instead_​of_​interpolating` (removed: #1214) | #875 | FR-226 (archived); FR-227 (archived) | not implemented |
| 47-CT1-2 | `test_​47_​ct1_​2_​cutoff_​on_​a_​tie_​is_​not_​inclusive` | #675 | FR-097 | xpassed |
| 47-CT1-3 | `test_​47_​ct1_​3_​pool_​falls_​back_​to_​the_​whole_​day_​like_​score_​dwell` | #675 | FR-097 | xpassed |
| 47-CT1-4 | `test_​47_​ct1_​4_​equal_​stays_​and_​an_​empty_​pool` | #675 | FR-097 | xpassed |
| 47-CT1-5 | `test_​47_​ct1_​5_​flagged_​bin_​matches_​detect_​wrong_​way_​at_​share_​equal_​alpha` | #675 | FR-097 | xpassed |
| 47-CT1-6 | `47-CT1-6 every_​pill_​in_​a_​group_​has_​the_​same_​height @issue-669` | #669 | FR-103 | xpassed |
| 47-CT3-5 | `47-CT3-5 vehicle_​exit_​and_​entry_​have_​distinct_​event_​list_​labels @issue-869` | #869 | FR-276 | xpassed |
| 47-CT3-6 | `47-CT3-6 vehicle_​exit_​and_​entry_​each_​filter_​event_​history @issue-869` | #869 | FR-276 | xpassed |
| 47-CT3-7 | `47-CT3-7 missing_​frame_​topic_​shows_​vehicle_​detection_​unavailable @issue-869` | #869 | FR-279 | xpassed |
| 47-CT3-8 | `47-CT3-8 stopped_​frame_​stream_​shows_​vehicle_​detection_​unavailable @issue-869` | #869 | FR-279 | xpassed |
| 47-CT1-56 | `test_​47_​ct1_​56_​only_​the_​receivers_​paths_​are_​sent_​and_​stored_​unchanged` | #724 | FR-183; IF-008; SC-011; SC-012 | xpassed |
| 47-CT1-57 | `test_​47_​ct1_​57_​the_​receivers_​size_​is_​the_​only_​cursor` | #724 | FR-183; IF-008; SC-011; SC-012 | xpassed |
| 47-CT1-58 | `test_​47_​ct1_​58_​a_​restart_​of_​the_​sender_​mid_​file_​resumes_​at_​the_​stored_​size` | #724 | FR-183; IF-008; SC-011; SC-012 | xpassed |
| 47-CT1-59 | `test_​47_​ct1_​59_​a_​retry_​after_​a_​lost_​response_​does_​not_​double` | #724 | FR-183; IF-008; SC-011; SC-012 | xpassed |
| 47-CT1-60 | `test_​47_​ct1_​60_​a_​409_​after_​another_​writer_​continues_​from_​its_​size` | #724 | FR-183; IF-008; SC-011; SC-012 | xpassed |
| 47-CT1-61 | `test_​47_​ct1_​61_​a_​half_​written_​last_​line_​waits_​for_​the_​next_​pass` | #724 | FR-183; IF-008; SC-011; SC-012 | xpassed |
| 47-CT1-62 | `test_​47_​ct1_​62_​an_​append_​over_​8_​mb_​is_​split_​at_​line_​ends` | #724 | FR-183; IF-008; SC-011; SC-012 | xpassed |
| 47-CT1-63 | `test_​47_​ct1_​63_​a_​segment_​is_​sent_​once_​after_​the_​index_​lists_​it_​and_​before_​it` | #724 | FR-183; IF-008; SC-011; SC-012 | xpassed |
| 47-CT1-64 | `test_​47_​ct1_​64_​whole_​files_​carry_​x_​mtime_​and_​are_​sent_​again_​when_​changed` | #724 | FR-183; IF-008; SC-011; SC-012 | xpassed |
| 47-CT1-65 | `test_​47_​ct1_​65_​expired_​frame_​files_​and_​segments_​are_​skipped_​after_​an_​outage` | #724 | FR-183; IF-008; SC-011; SC-012 | xpassed |
| 47-CT1-66 | `test_​47_​ct1_​66_​the_​missed_​raw_​is_​sent_​in_​file_​order_​after_​an_​outage` | #724 | FR-183; IF-008; SC-011; SC-012 | xpassed |
| 47-CT1-67 | `test_​47_​ct1_​67_​a_​507_​is_​retried_​with_​a_​growing_​pause_​of_​at_​most_​30_​s` | #724 | FR-183; IF-008; SC-011; SC-012 | xpassed |
| 47-CT1-68 | `test_​47_​ct1_​68_​404_​and_​422_​are_​logged_​with_​code_​and_​path_​not_​body_​or_​password` | #724 | FR-183; IF-008; SC-011; SC-012 | xpassed |
| 47-CT1-69 | `test_​47_​ct1_​69_​an_​untrusted_​certificate_​is_​refused` | #724 | FR-183; IF-008; SC-011; SC-012 | xpassed |
| 47-CT1-70 | `test_​47_​ct1_​70_​new_​lines_​arrive_​within_​1_​s_​and_​video_​within_​3_​s` | #724 | FR-183; IF-008; SC-011; SC-012 | xpassed |
| 47-CT1-8 | `test_​47_​ct1_​8_​adapters_​in_​the_​package_​are_​found_​without_​a_​list` | #832 | FR-139; FR-143 | xpassed |
| 47-CT1-9 | `test_​47_​ct1_​9_​a_​duplicate_​name_​is_​refused_​and_​the_​first_​one_​runs` | #832 | FR-139; FR-143 | xpassed |
| 47-CT1-10 | `test_​47_​ct1_​10_​a_​taken_​event_​file_​is_​refused` | #832 | FR-139; FR-143 | xpassed |
| 47-CT1-11 | `test_​47_​ct1_​11_​an_​import_​or_​create_​failure_​disables_​only_​that_​adapter` | #832 | FR-139; FR-143 | xpassed |
| 47-CT1-12 | `test_​47_​ct1_​12_​a_​restore_​failure_​disables_​only_​that_​adapter` | #832 | FR-139; FR-143 | xpassed |
| 47-CT1-13 | `test_​47_​ct1_​13_​a_​processing_​error_​stops_​no_​other_​camera_​or_​adapter` | #832 | FR-139; FR-143 | xpassed |
| 47-CT1-14 | `test_​47_​ct1_​14_​complete_​frames_​arrive_​unchanged_​in_​capture_​order` | #832 | FR-139; FR-143 | xpassed |
| 47-CT1-15 | `test_​47_​ct1_​15_​a_​defaults_​only_​adapter_​runs_​without_​a_​saved_​rule` | #832 | FR-139; FR-143 | xpassed |
| 47-CT1-16 | `test_​47_​ct1_​16_​a_​new_​configuration_​version_​resets_​the_​camera` | #832 | FR-139; FR-143 | xpassed |
| 47-CT1-17 | `test_​47_​ct1_​17_​a_​step_​back_​in_​frame_​time_​resets_​and_​delivers_​the_​frame` | #832 | FR-139; FR-143 | xpassed |
| 47-CT1-18 | `test_​47_​ct1_​18_​missing_​frames_​reset_​without_​invented_​frames` | #832 | FR-139; FR-143 | xpassed |
| 47-CT1-19 | `test_​47_​ct1_​19_​rejected_​lines_​reach_​the_​adapter` | #832 | FR-139; FR-143 | xpassed |
| 47-CT1-20 | `test_​47_​ct1_​20_​legacy_​forbidden_​zone_​and_​long_​dwell_​states_​load_​unchanged` | #832 | FR-139; FR-143 | xpassed |
| 47-CT1-7 | `test_​47_​ct1_​7_​uploads_​ahead_​of_​the_​receivers_​clock_​answer_​422_​clock` | #710 | FR-183; IF-008; SC-011; SC-012 | xpassed |
| 47-1 | `test_​47_​1_​ten_​minute_​replay_​notification_​latency` | #662 | NFR-001 (#23), nightly | xpassed |
| 47-CT1-21 | `test_​47_​ct1_​21_​legacy_​publish_​keeps_​the_​rule_​file` | #833 | FR-139; FR-143 | xpassed |
| 47-CT1-22 | `test_​47_​ct1_​22_​a_​rule_​adapters_​events_​go_​to_​its_​rule_​file` | #833 | FR-139; FR-143 | xpassed |
| 47-CT1-23 | `test_​47_​ct1_​23_​a_​statistical_​adapters_​events_​go_​to_​its_​statistical_​file` | #833 | FR-139; FR-143 | xpassed |
| 47-CT1-24 | `test_​47_​ct1_​24_​frame_​gathering_​owns_​its_​file_​and_​keeps_​its_​event_​type` | #833 | FR-139; FR-143 | xpassed |
| 47-CT1-25 | `test_​47_​ct1_​25_​an_​event_​for_​a_​file_​it_​does_​not_​own_​is_​refused` | #833 | FR-139; FR-143 | xpassed |
| 47-CT1-26 | `test_​47_​ct1_​26_​every_​line_​already_​published_​is_​kept` | #833 | FR-139; FR-143 | xpassed |
| 47-CT1-27 | `test_​47_​ct1_​27_​a_​published_​event_​id_​is_​not_​published_​again` | #833 | FR-139; FR-143 | xpassed |
| 47-CT1-28 | `test_​47_​ct1_​28_​the_​publisher_​adds_​no_​camera_​or_​track_​suppression` | #833 | FR-139; FR-143 | xpassed |
| 47-CT1-29 | `test_​47_​ct1_​29_​snapshots_​are_​replaced_​atomically` | #833 | FR-139; FR-143 | xpassed |
| 47-CT1-30 | `test_​47_​ct1_​30_​one_​adapter_​publishes_​exit_​and_​entry_​for_​one_​person` | #833 | FR-139; FR-143; FR-270; FR-272; FR-277 | xpassed |
| 47-CT1-31 | `test_​47_​ct1_​31_​exit_​and_​entry_​published_​again_​add_​no_​duplicate` | #833 | FR-139; FR-143; FR-270; FR-272; FR-277 | xpassed |
| 47-CT1-32 | `test_​47_​ct1_​32_​detector_​files_​from_​the_​frame_​runtime_​are_​stored_​once` | #833 | FR-139; FR-143 | xpassed |
| 47-CT1-33 | `test_​47_​ct1_​33_​vehicle_​exit_​and_​entry_​are_​both_​stored_​once` | #833 | FR-139; FR-143; FR-270; FR-272; FR-277 | xpassed |
| 47-CT1-34 | `test_​47_​ct1_​34_​both_​gathering_​files_​are_​loaded` | #833 | FR-139; FR-143 | xpassed |
| 47-CT3-9 | `test_​47_​ct3_​9_​vehicle_​events_​survive_​loader_​and_​query_​api` | #865 | FR-143; FR-272; FR-277 | xpassed |
| 47-CT1-71 | `47-CT1-71 each_​editor_​shows_​its_​saved_​settings_​after_​a_​discard @issue-673` (8 editors) | #673 | FR-115; FR-103; FR-109 | xpassed |
| 47-CT1-72 | `47-CT1-72 each_​editor_​shows_​its_​unsaved_​line_​only_​after_​an_​edit @issue-673` (8 editors) | #673 | FR-115; FR-103; FR-109 | xpassed |
| 47-CT1-73 | `47-CT1-73 cancel_​keeps_​the_​editor_​its_​edits_​and_​both_​choices @issue-673` | #673 | FR-115; FR-103; FR-109 | xpassed |
| 47-CT1-74 | `47-CT1-74 statistical_​wrong_​way_​and_​long_​dwell_​are_​separate_​editors @issue-673` | #673 | FR-115; FR-103; FR-109 | xpassed |
| 47-CT1-75 | `47-CT1-75 switching_​without_​unsaved_​edits_​never_​asks @issue-673` | #673 | FR-115; FR-103; FR-109 | xpassed |
| 47-CT1-76 | `47-CT1-76 no_​event_​or_​detector_​pill_​gets_​an_​unsaved_​marker @issue-673` (3 editors) | #673 | FR-115; FR-103; FR-109 | xpassed |
| 47-CT1-77 | `47-CT1-77 a_​failed_​save_​keeps_​the_​unsaved_​line_​and_​the_​question @issue-673` | #673 | FR-115; FR-103; FR-109 | xpassed |
| 47-CT3-1 | `test_​47_​ct3_​1_​defaults_​file_​has_​all_​ten_​values` | #1178 | FR-274 | xpassed |
| 47-CT3-2 | `test_​47_​ct3_​2_​configuration_​accepts_​vehicle_​defaults` | #861; #937; #1110 | FR-280 | xpassed |
| 47-CT3-3 | `test_​47_​ct3_​3_​configuration_​enforces_​vehicle_​limits` | #861; #1110 | FR-274; FR-280 | xpassed |
| 47-CT3-4 | `test_​47_​ct3_​4_​saved_​camera_​file_​holds_​only_​enabled` | #861; #1110 | FR-274; FR-363 (#1108) | xpassed |
| 47-CT3-10 | `test_​47_​ct3_​10_​configuration_​returns_​the_​ten_​values` | #1178 | FR-274 | xpassed |
| 47-CT3-11 | `test_​47_​ct3_​11_​missing_​defaults_​file_​stops_​the_​rule` | #861 | FR-280 | xpassed |
| 47-CT3-12 | `test_​47_​ct3_​12_​invalid_​default_​stops_​the_​rule` | #861; #937 | FR-280 | xpassed |
| 47-CT3-13 | `test_​47_​ct3_​13_​unreadable_​defaults_​file_​stops_​the_​rule` | #861 | FR-280 | xpassed |
| 47-CT3-141 | `test_​47_​ct3_​141_​person_​starts_​at_​first_​qualifying_​human_​detection` | #862 | FR-264 | xpassed |
| 47-CT3-142 | `test_​47_​ct3_​142_​missing_​person_​class_​and_​return_​do_​not_​split_​the_​track` | #862 | FR-264, FR-265 | xpassed |
| 47-CT3-143 | `test_​47_​ct3_​143_​person_​and_​vehicle_​confidence_​have_​an_​inclusive_​minimum` | #862 | FR-263, FR-264 | xpassed |
| 47-CT3-144 | `test_​47_​ct3_​144_​each_​vehicle_​class_​latches_​through_​classless_​detections` | #862 | FR-263 | xpassed |
| 47-CT3-145 | `test_​47_​ct3_​145_​both_​latches_​use_​the_​configured_​confidence_​threshold` | #862 | FR-263, FR-264 | xpassed |
| 47-CT3-146 | `test_​47_​ct3_​146_​vehicle_​latch_​uses_​the_​configured_​vehicle_​classes` | #862 | FR-263 | xpassed |
| 47-CT3-147 | `test_​47_​ct3_​147_​track_​ended_​finishes_​person_​before_​the_​absence_​timeout` | #862 | FR-265 | xpassed |
| 47-CT3-148 | `test_​47_​ct3_​148_​person_​timeout_​requires_​longer_​than_​the_​gap_​tolerance` | #862 | FR-265 | xpassed |
| 47-CT3-149 | `test_​47_​ct3_​149_​person_​timeout_​uses_​the_​configured_​gap_​tolerance` | #862 | FR-265 | xpassed |
| 47-CT3-150 | `test_​47_​ct3_​150_​classless_​person_​detections_​refresh_​the_​last_​observation` | #862 | FR-264, FR-265 | xpassed |
| 47-CT3-151 | `test_​47_​ct3_​151_​latches_​and_​person_​ends_​are_​independent_​per_​camera` | #862 | FR-263, FR-264, FR-265 | xpassed |
| 47-CT3-29 | `test_​47_​ct3_​29_​person_​starts_​at_​first_​qualifying_​human_​detection` | #864 | FR-264 | xpassed |
| 47-CT3-30 | `test_​47_​ct3_​30_​missing_​person_​class_​and_​return_​do_​not_​split_​the_​track` | #864 | FR-264, FR-265 | xpassed |
| 47-CT3-31 | `test_​47_​ct3_​31_​person_​and_​vehicle_​confidence_​have_​an_​inclusive_​minimum` | #864 | FR-263, FR-264 | xpassed |
| 47-CT3-32 | `test_​47_​ct3_​32_​each_​vehicle_​class_​latches_​through_​classless_​detections` | #864 | FR-263 | xpassed |
| 47-CT3-33 | `test_​47_​ct3_​33_​both_​latches_​use_​the_​configured_​confidence_​threshold` | #864 | FR-263, FR-264 | xpassed |
| 47-CT3-34 | `test_​47_​ct3_​34_​vehicle_​latch_​uses_​the_​configured_​vehicle_​classes` | #864 | FR-263 | xpassed |
| 47-CT3-35 | `test_​47_​ct3_​35_​track_​ended_​finishes_​person_​before_​the_​absence_​timeout` | #864 | FR-265 | xpassed |
| 47-CT3-36 | `test_​47_​ct3_​36_​person_​timeout_​requires_​longer_​than_​the_​gap_​tolerance` | #864 | FR-265 | xpassed |
| 47-CT3-37 | `test_​47_​ct3_​37_​person_​timeout_​uses_​the_​configured_​gap_​tolerance` | #864 | FR-265 | xpassed |
| 47-CT3-38 | `test_​47_​ct3_​38_​classless_​person_​detections_​refresh_​the_​last_​observation` | #864 | FR-264, FR-265 | xpassed |
| 47-CT3-39 | `test_​47_​ct3_​39_​latches_​and_​person_​ends_​are_​independent_​per_​camera` | #864 | FR-263, FR-264, FR-265 | xpassed |
| 47-CT3-55 | `test_​47_​ct3_​55_​exit_​uses_​first_​person_​observation_​time_​and_​box` | #864 | FR-261, FR-271 | xpassed |
| 47-CT3-56 | `test_​47_​ct3_​56_​explicit_​entry_​uses_​last_​person_​observation_​time_​and_​box` | #864 | FR-262, FR-271 | xpassed |
| 47-CT3-57 | `test_​47_​ct3_​57_​timeout_​entry_​uses_​last_​person_​observation_​time_​and_​box` | #864 | FR-262, FR-271 | xpassed |
| 47-CT3-58 | `test_​47_​ct3_​58_​moving_​vehicle_​without_​person_​produces_​no_​event` | #864 | FR-261, FR-262 | xpassed |
| 47-CT3-59 | `test_​47_​ct3_​59_​person_​walking_​past_​parked_​car_​produces_​no_​event` | #864 | FR-261, FR-262 | xpassed |
| 47-CT3-60 | `test_​47_​ct3_​60_​exit_​minimum_​length_​includes_​exactly_​one_​second` | #864 | FR-261 | xpassed |
| 47-CT3-61 | `test_​47_​ct3_​61_​exit_​uses_​configured_​minimum_​observed_​length` | #864 | FR-261 | xpassed |
| 47-CT3-62 | `test_​47_​ct3_​62_​visit_​after_​person_​track_​start_​is_​not_​an_​exit` | #864 | FR-261 | xpassed |
| 47-CT3-63 | `test_​47_​ct3_​63_​exit_​uses_​vehicle_​stopped_​state_​at_​first_​observation` | #864 | FR-261 | xpassed |
| 47-CT3-64 | `test_​47_​ct3_​64_​visit_​before_​person_​track_​end_​is_​not_​an_​entry` | #864 | FR-262 | xpassed |
| 47-CT3-65 | `test_​47_​ct3_​65_​entry_​uses_​vehicle_​stopped_​state_​at_​last_​observation` | #864 | FR-262 | xpassed |
| 47-CT3-66 | `test_​47_​ct3_​66_​exit_​chooses_​nearest_​vehicle_​at_​first_​observation` | #864 | FR-261, FR-271 | xpassed |
| 47-CT3-67 | `test_​47_​ct3_​67_​entry_​chooses_​nearest_​vehicle_​at_​last_​observation` | #864 | FR-262, FR-271 | xpassed |
| 47-CT3-68 | `test_​47_​ct3_​68_​nearest_​vehicle_​must_​be_​stopped_​and_​next_​to_​person` | #864 | FR-261, FR-262, FR-271 | xpassed |
| 47-CT3-69 | `test_​47_​ct3_​69_​nearest_​distance_​is_​euclidean_​between_​box_​centres` | #864 | FR-261, FR-262, FR-271 | xpassed |
| 47-CT4-3 | `test_​47_​ct4_​3_​unsaved_​gathering_​returns_​defaults_​without_​creating_​files` | #883 | FR-239 | xpassed |
| 47-CT4-5 | `test_​47_​ct4_​5_​gathering_​editor_​displays_​saved_​api_​values` | #886 | FR-244 | xpassed |
| 47-CT4-149 | `test_​47_​ct4_​149_​unique_​event_​notifications` | #889 | FR-247 | xpassed |
| 47-CT4-150 | `test_​47_​ct4_​150_​group_​event_​details` | #889 | FR-246; FR-248 | xpassed |
| 47-CT4-151 | `test_​47_​ct4_​151_​details_​without_​media` | #889 | FR-248 | xpassed |
| 47-CT4-152 | `test_​47_​ct4_​152_​combined_​event_​filters` | #889 | FR-248 | xpassed |
| 47-CT4-153 | `test_​47_​ct4_​153_​independent_​event_​types` | #889 | FR-247; FR-248 | xpassed |
| 47-CT4-154 | `test_​47_​ct4_​154_​notification_​opens_​own_​event` | #889 | FR-247; FR-248 | xpassed |
| 47-CT4-155 | `test_​47_​ct4_​155_​real_​delivery_​reaches_​ui` | #889 | FR-246; FR-247; FR-248 | xpassed |
| 47-CT4-60 | `test_​47_​ct4_​60_​track_​sizes_​and_​counts_​use_​camera_​and_​local_​moment_​hour` (removed: #1214) | #876 | FR-229 (archived) | not implemented |
| 47-CT4-61 | `test_​47_​ct4_​61_​empty_​insufficient_​and_​exact_​minimum_​readiness` (removed: #1214) | #876 | FR-229 (archived) | not implemented |
| 47-CT4-62 | `test_​47_​ct4_​62_​every_​judged_​group_​counts_​including_​anomalous_​and_​suppressed` (removed: #1214) | #876 | FR-229 (archived) | not implemented |
| 47-CT4-63 | `test_​47_​ct4_​63_​presence_​only_​refresh_​does_​not_​create_​a_​sample` (removed: #1214) | #876 | FR-229 (archived) | not implemented |
| 47-CT4-64 | `test_​47_​ct4_​64_​duplicate_​judgement_​id_​is_​a_​noop_​but_​distinct_​equal_​sizes_​count` (removed: #1214) | #876 | FR-229 (archived) | not implemented |
| 47-CT4-65 | `test_​47_​ct4_​65_​same_​judgements_​and_​settings_​reproduce_​identity_​in_​any_​order` (removed: #1214) | #876 | FR-229 (archived) | not implemented |
| 47-CT4-66 | `test_​47_​ct4_​66_​save_​keeps_​track_​baseline_​manifest_​and_​frame_​artifacts_​distinct` (removed: #1214) | #876 | FR-229 (archived) | not implemented |
| 47-CT4-67 | `test_​47_​ct4_​67_​rebuild_​uses_​group_​reconstruction_​and_​pre_​window_​first_​positions` (removed: #1214) | #876 | FR-229 (archived) | not implemented |
| 47-CT4-68 | `test_​47_​ct4_​68_​duplicate_​completed_​records_​do_​not_​duplicate_​rebuilt_​groups` (removed: #1214) | #876 | FR-229 (archived) | not implemented |
| 47-CT4-69 | `test_​47_​ct4_​69_​successful_​thin_​rebuild_​replaces_​old_​sufficient_​baseline` (removed: #1214) | #876 | FR-229 (archived) | not implemented |
| 47-CT4-70 | `test_​47_​ct4_​70_​empty_​successful_​rebuild_​replaces_​old_​data_​for_​all_​hours` (removed: #1214) | #876 | FR-229 (archived) | not implemented |
| 47-CT4-71 | `test_​47_​ct4_​71_​activation_​history_​and_​old_​artifacts_​survive_​restart` (removed: #1214) | #876 | FR-229 (archived) | not implemented |
| 47-CT4-72 | `test_​47_​ct4_​72_​rebuild_​failure_​keeps_​active_​baseline_​logs_​and_​retry_​replaces` (removed: #1214) | #876 | FR-229 (archived) | not implemented |
| 47-CT4-73 | `test_​47_​ct4_​73_​replacement_​and_​recovery_​preserve_​published_​event_​bytes` (removed: #1214) | #876 | FR-229 (archived) | not implemented |
| 47-CT4-74 | `test_​47_​ct4_​74_​track_​learning_​does_​not_​depend_​on_​statistics_​learning_​switch` (removed: #1214) | #876 | FR-229 (archived) | not implemented |
| 47-CT4-75 | `test_​47_​ct4_​75_​existing_​baseline_​command_​rebuilds_​sparse_​track_​groups` (removed: #1214) | #876 | FR-229 (archived) | not implemented |
| 47-CT4-76 | `test_​47_​ct4_​76_​records_​follower_​keeps_​gathering_​window_​plus_​one_​day` (removed: #1214) | #876 | FR-237 (archived) | not implemented |
| 47-CT4-77 | `test_​47_​ct4_​77_​statistical_​run_​learns_​groups_​with_​statistics_​learning_​disabled` (removed: #1214) | #876 | FR-229 (archived) | not implemented |
| 47-CT4-78 | `test_​47_​ct4_​78_​repeated_​dst_​hour_​is_​one_​local_​hour_​of_​day_​bucket` (removed: #1214) | #876 | FR-229 (archived) | not implemented |
| 47-2 | `test_​47_​2_​ten_​minute_​replay_​clip_​latency` | #663 | NFR-002 (#25), nightly | xpassed |
| 47-CT2-1 | `test_​47_​ct2_​1_​first_​frame_​of_​an_​interval_​is_​the_​observation` | #838 | FR-252 | xpassed |
| 47-CT2-2 | `test_​47_​ct2_​2_​frame_​on_​the_​boundary_​belongs_​to_​the_​next_​interval` | #838 | FR-252 | xpassed |
| 47-CT2-3 | `test_​47_​ct2_​3_​empty_​frame_​is_​the_​observation` | #838 | FR-252 | xpassed |
| 47-CT2-4 | `test_​47_​ct2_​4_​two_​cameras_​have_​independent_​intervals` | #838 | FR-252 | xpassed |
| 47-CT2-5 | `test_​47_​ct2_​5_​the_​evaluated_​count_​is_​the_​learned_​sample` | #841 | FR-252, FR-255 | xpassed |
| 47-CT2-6 | `test_​47_​ct2_​6_​count_​distinct_​human_​tracks` | #839 | FR-253 | xpassed |
| 47-CT2-7 | `test_​47_​ct2_​7_​human_​memory_​learns_​from_​frames_​between_​observations` | #839 | FR-253 | xpassed |
| 47-CT2-8 | `test_​47_​ct2_​8_​an_​ended_​track_​is_​forgotten` | #839 | FR-253 | xpassed |
| 47-CT2-9 | `test_​47_​ct2_​9_​human_​memory_​is_​per_​camera_​and_​cleared_​by_​a_​reset` | #839 | FR-253 | xpassed |
| 47-CT2-10 | `test_​47_​ct2_​10_​observation_​returns_​counted_​ids_​and_​boxes` | #839 | FR-253 | xpassed |
| 47-CT4-6 | `test_​47_​ct4_​6_​delayed_​group_​keeps_​its_​moments_​publishing_​path` (removed: #1214) | #879 | FR-223 (archived); FR-224 (archived); FR-283 (archived) | not implemented |
| 47-CT4-168 | `test_​47_​ct4_​168_​compare_​uses_​shared_​integer_​thresholds` (removed: #1214) | #879 | FR-223 (archived) | not implemented |
| 47-CT4-169 | `test_​47_​ct4_​169_​both_​sources_​need_​the_​exact_​minimum` (removed: #1214) | #879 | FR-223 (archived) | not implemented |
| 47-CT4-170 | `test_​47_​ct4_​170_​hourly_​checks_​append_​without_​rewriting_​saved_​results` (removed: #1214) | #879 | FR-223 (archived) | not implemented |
| 47-CT4-171 | `test_​47_​ct4_​171_​next_​local_​hour_​handles_​midnight_​and_​dst` (removed: #1214) | #879 | FR-223 (archived); FR-224 (archived); FR-283 (archived) | not implemented |
| 47-CT4-172 | `test_​47_​ct4_​172_​lookup_​uses_​camera_​hour_​moment_​and_​latest_​result` (removed: #1214) | #879 | FR-223 (archived); FR-224 (archived); FR-283 (archived) | not implemented |
| 47-CT4-173 | `test_​47_​ct4_​173_​repeated_​hour_​is_​resolved_​by_​instant` (removed: #1214) | #879 | FR-223 (archived); FR-224 (archived); FR-283 (archived) | not implemented |
| 47-CT4-174 | `test_​47_​ct4_​174_​manifest_​survives_​restart_​and_​track_​replacement` (removed: #1214) | #879 | FR-223 (archived) | not implemented |
| 47-CT4-175 | `test_​47_​ct4_​175_​torn_​frame_​copy_​is_​deferred_​and_​retried` (removed: #1214) | #879 | FR-223 (archived) | not implemented |
| 47-CT4-176 | `test_​47_​ct4_​176_​both_​gates_​share_​history_​and_​keep_​learning` (removed: #1214) | #879 | FR-223 (archived); FR-224 (archived); FR-283 (archived) | not implemented |
| 47-CT4-177 | `test_​47_​ct4_​177_​delayed_​track_​and_​restarted_​frames_​use_​original_​check` (removed: #1214) | #879 | FR-223 (archived); FR-224 (archived); FR-283 (archived) | not implemented |
| 47-CT4-178 | `test_​47_​ct4_​178_​failed_​manifest_​write_​preserves_​history_​and_​retries` (removed: #1214) | #879 | FR-223 (archived) | not implemented |
| 47-CT4-179 | `test_​47_​ct4_​179_​unreadable_​history_​never_​becomes_​a_​new_​track_​decision` (removed: #1214) | #879 | FR-223 (archived); FR-224 (archived); FR-283 (archived) | not implemented |
| 47-CT4-180 | `test_​47_​ct4_​180_​live_​track_​run_​compares_​without_​backdating_​input` (removed: #1214) | #879 | FR-223 (archived) | not implemented |
| 47-CT4-181 | `test_​47_​ct4_​181_​comparison_​rejects_​other_​camera_​or_​timezone` (removed: #1214) | #879 | FR-223 (archived) | not implemented |
| 47-CT4-143 | `test_​47_​ct4_​143_​producer_​to_​api_​feed` | #888 | FR-236; FR-246 | xpassed |
| 47-CT4-144 | `test_​47_​ct4_​144_​repeated_​load_​deduplication` | #888 | FR-246 | xpassed |
| 47-CT4-145 | `test_​47_​ct4_​145_​frame_​members_​resolve_​later` | #888 | FR-236; FR-246 | xpassed |
| 47-CT4-146 | `test_​47_​ct4_​146_​group_​media_​moment_​and_​box` | #888 | FR-236; FR-248 | xpassed |
| 47-CT4-147 | `test_​47_​ct4_​147_​media_​states_​preserve_​metadata` | #888 | FR-246; FR-248 | xpassed |
| 47-CT4-148 | `test_​47_​ct4_​148_​expired_​footage_​delivery` | #888 | FR-246; FR-248 | xpassed |
| 47-CT4-79 | `test_​47_​ct4_​79_​confirmed_​group_​is_​learned_​once_​by_​camera_​and_​local_​moment_​hour` | #877 | FR-222 | xpassed |
| 47-CT4-80 | `test_​47_​ct4_​80_​unconfirmed_​group_​does_​not_​add_​a_​baseline_​sample` | #877 | FR-222 | xpassed |
| 47-CT4-81 | `test_​47_​ct4_​81_​restart_​resumes_​after_​committed_​cursor_​without_​double_​learning` | #877 | FR-222 | xpassed |
| 47-CT4-82 | `test_​47_​ct4_​82_​external_​copy_​is_​never_​restart_​authority` | #877 | FR-222 | xpassed |
| 47-CT4-83 | `test_​47_​ct4_​83_​lost_​checkpoint_​starts_​new_​empty_​baseline_​without_​raw_​rebuild` | #877 | FR-222 | xpassed |
| 47-CT4-84 | `test_​47_​ct4_​84_​timezone_​change_​starts_​empty_​with_​new_​baseline_​identity` | #877 | FR-222 | xpassed |
| 47-CT4-85 | `test_​47_​ct4_​85_​percentile_​and_​minimum_​count_​change_​reuse_​frame_​baseline` | #877 | FR-222 | xpassed |
| 47-CT4-86 | `test_​47_​ct4_​86_​two_​cameras_​keep_​independent_​counts_​and_​local_​hours` | #877 | FR-222 | xpassed |
| 47-CT4-87 | `test_​47_​ct4_​87_​checkpoint_​failure_​keeps_​learning_​and_​cursor_​consistent` | #877 | FR-222 | xpassed |
| 47-CT4-88 | `test_​47_​ct4_​88_​interrupted_​copy_​update_​retries_​from_​authoritative_​state` | #877 | FR-222 | xpassed |
| 47-CT4-89 | `test_​47_​ct4_​89_​checkpoint_​and_​copies_​live_​on_​persistent_​storage` | #877 | FR-222 | xpassed |
| 47-CT4-90 | `test_​47_​ct4_​90_​pruned_​frame_​buffer_​does_​not_​erase_​committed_​baseline` | #877 | FR-222 | xpassed |
| 47-CT4-91 | `test_​47_​ct4_​91_​continuity_​reset_​preserves_​compatible_​learned_​aggregates` | #877 | FR-222 | xpassed |
| 47-CT4-92 | `test_​47_​ct4_​92_​pending_​event_​baseline_​and_​cursor_​share_​real_​durable_​checkpoint` | #877 | FR-222 | xpassed |
| 47-CT4-136 | `test_​47_​ct4_​136_​baseline_​status_​contract` | #887 | FR-084; FR-245 | xpassed |
| 47-CT4-137 | `test_​47_​ct4_​137_​readiness_​minimum_​boundary` | #887 | FR-245 | xpassed |
| 47-CT4-138 | `test_​47_​ct4_​138_​camera_​hour_​input_​selection` | #887 | FR-245 | xpassed |
| 47-CT4-139 | `test_​47_​ct4_​139_​distribution_​matches_​detector` | #887 | FR-184 | xpassed |
| 47-CT4-140 | `test_​47_​ct4_​140_​distribution_​error_​contract` | #887 | FR-184 | xpassed |
| 47-CT4-141 | `test_​47_​ct4_​141_​ui_​readiness_​states` | #887 | FR-084; FR-245 | xpassed |
| 47-CT4-142 | `test_​47_​ct4_​142_​ui_​distribution_​preview` | #887 | FR-184 | xpassed |
| 47-CT2-11 | `test_​47_​ct2_​11_​a_​missing_​interval_​adds_​no_​sample` | #841 | FR-254, FR-255 | xpassed |
| 47-CT2-12 | `test_​47_​ct2_​12_​an_​interval_​with_​only_​rejected_​lines_​is_​missing` | #841 | FR-254, FR-255 | xpassed |
| 47-CT2-13 | `test_​47_​ct2_​13_​a_​valid_​frame_​next_​to_​a_​six_​second_​gap_​is_​used` | #839 | FR-254, FR-253 | xpassed |
| 47-CT2-14 | `test_​47_​ct2_​14_​a_​zero_​count_​is_​learned_​as_​counts_​per_​value` | #841 | FR-255 | xpassed |
| 47-CT2-15 | `test_​47_​ct2_​15_​local_​hour_​across_​midnight` | #841 | FR-255 | xpassed |
| 47-CT2-16 | `test_​47_​ct2_​16_​local_​hour_​across_​daylight_​saving_​changes` | #841 | FR-255 | xpassed |
| 47-CT2-17 | `test_​47_​ct2_​17_​new_​interval_​or_​timezone_​starts_​a_​new_​baseline` | #841 | FR-255 | xpassed |
| 47-CT2-18 | `test_​47_​ct2_​18_​new_​percentile_​or_​min_​samples_​keeps_​the_​baseline` | #841 | FR-255 | xpassed |
| 47-CT2-19 | `test_​47_​ct2_​19_​below_​30_​samples_​gives_​no_​event_​but_​is_​learned` | #843 | FR-256, FR-257 | xpassed |
| 47-CT2-20 | `test_​47_​ct2_​20_​thirty_​samples_​are_​evaluated` | #843 | FR-256, FR-257 | xpassed |
| 47-CT2-21 | `test_​47_​ct2_​21_​a_​not_​ready_​hour_​breaks_​high_​intervals_​in_​a_​row` | #844 | FR-256, FR-258 | xpassed |
| 47-CT2-22 | `test_​47_​ct2_​22_​threshold_​is_​the_​nearest_​rank_​percentile` | #843 | FR-257 | xpassed |
| 47-CT2-23 | `test_​47_​ct2_​23_​count_​equal_​to_​threshold_​is_​not_​high` | #843 | FR-257 | xpassed |
| 47-CT2-24 | `test_​47_​ct2_​24_​threshold_​is_​taken_​before_​the_​observation_​is_​added` | #843 | FR-257 | xpassed |
| 47-CT2-25 | `test_​47_​ct2_​25_​two_​high_​intervals_​give_​one_​event_​of_​the_​first` | #844 | FR-258 | xpassed |
| 47-CT2-26 | `test_​47_​ct2_​26_​high_​low_​high_​gives_​no_​event` | #844 | FR-258 | xpassed |
| 47-CT2-27 | `test_​47_​ct2_​27_​high_​missing_​high_​gives_​no_​event` | #844 | FR-258, FR-254 | xpassed |
| 47-CT2-28 | `test_​47_​ct2_​28_​three_​high_​intervals_​give_​one_​event` | #844 | FR-258 | xpassed |
| 47-CT2-29 | `test_​47_​ct2_​29_​five_​high_​intervals_​give_​one_​event` | #845 | FR-259 | xpassed |
| 47-CT2-30 | `test_​47_​ct2_​30_​a_​low_​interval_​ends_​the_​event` | #845 | FR-259 | xpassed |
| 47-CT4-7 | `test_​47_​ct4_​7_​gathering_​episode_​continuation_​has_​inclusive_​limits` | #880 | FR-234 | xpassed |
| 47-CT4-182 | `test_​47_​ct4_​182_​nearest_​episode_​wins_​with_​stable_​ties` | #880 | FR-234 | xpassed |
| 47-CT4-183 | `test_​47_​ct4_​183_​anchor_​stays_​fixed_​and_​radius_​limit_​is_​inclusive` | #880 | FR-234 | xpassed |
| 47-CT4-184 | `test_​47_​ct4_​184_​presence_​refresh_​only_​updates_​last_​group_​moment` | #880 | FR-234 | xpassed |
| 47-CT4-185 | `test_​47_​ct4_​185_​gap_​limit_​uses_​moments_​and_​cameras_​are_​independent` | #880 | FR-234 | xpassed |
| 47-CT4-186 | `test_​47_​ct4_​186_​ordinary_​group_​growing_​into_​anomaly_​publishes_​once` | #880 | FR-234 | xpassed |
| 47-CT4-187 | `test_​47_​ct4_​187_​path_​publishes_​only_​for_​its_​own_​reported_​episodes` (removed: #1214) | #880 | FR-234 | not implemented |
| 47-CT4-188 | `test_​47_​ct4_​188_​episodes_​survive_​export_​and_​restore` | #880 | FR-238 | xpassed |
| 47-CT4-189 | `test_​47_​ct4_​189_​frame_​path_​publishes_​once_​across_​membership_​changes` | #880 | FR-234 | xpassed |
| 47-CT4-190 | `test_​47_​ct4_​190_​frame_​restart_​restores_​episodes_​without_​deciding_​again` | #880 | FR-238 | xpassed |
| 47-CT4-191 | `test_​47_​ct4_​191_​frame_​path_​logs_​episode_​started_​in_​track_​path_​hour` (removed: #1214) | #880 | FR-234 | not implemented |
| 47-CT4-192 | `test_​47_​ct4_​192_​track_​gathering_​across_​track_​split` (removed: #1214) | #880 | FR-234 | not implemented |
| 47-CT4-193 | `test_​47_​ct4_​193_​statistical_​run_​saves_​and_​restores_​episodes_​with_​cursor` (removed: #1214) | #880 | FR-238 | not implemented |
| 47-CT2-31 | `test_​47_​ct2_​31_​a_​missing_​interval_​does_​not_​end_​the_​event` | #845 | FR-259, FR-254 | xpassed |
| 47-CT2-32 | `test_​47_​ct2_​32_​a_​not_​ready_​observation_​does_​not_​end_​the_​event` | #845 | FR-259, FR-256 | xpassed |
| 47-CT2-33 | `test_​47_​ct2_​33_​a_​camera_​reset_​ends_​the_​event_​and_​keeps_​the_​baseline` | #845 | FR-259 | xpassed |
| 47-CT2-34 | `test_​47_​ct2_​34_​defaults_​file_​defines_​the_​six_​keys` | #850 | FR-122 | xpassed |
| 47-CT2-35 | `test_​47_​ct2_​35_​defaults_​file_​has_​label_​and_​help_​for_​both_​deltas` | #850 | FR-122, FR-133 | xpassed |
| 47-CT2-36 | `test_​47_​ct2_​36_​valid_​configuration_​returns_​the_​six_​values` | #850 | FR-122 | xpassed |
| 47-CT2-37 | `test_​47_​ct2_​37_​invalid_​delta_​or_​enabled_​names_​the_​key` | #850 | FR-122 | xpassed |
| 47-CT2-38 | `test_​47_​ct2_​38_​invalid_​cells_​name_​the_​key` | #850 | FR-122 | xpassed |
| 47-CT2-39 | `test_​47_​ct2_​39_​put_​stores_​the_​six_​values_​and_​get_​returns_​them` | #850 | FR-122 | xpassed |
| 47-CT2-40 | `test_​47_​ct2_​40_​stale_​save_​answers_​409_​and_​keeps_​the_​file` | #850 | FR-122 | xpassed |
| 47-CT2-41 | `test_​47_​ct2_​41_​invalid_​save_​answers_​422_​with_​the_​key_​in_​errors` | #850 | FR-122 | xpassed |
| 47-CT2-42 | `test_​47_​ct2_​42_​restart_​restores_​each_​cameras_​configuration` | #850 | FR-123 | xpassed |
| 47-CT1-36 | `test_​47_​ct1_​36_​cursor_​state_​and_​pending_​events_​are_​committed_​together` | #834 | FR-139; FR-143 | xpassed |
| 47-CT1-37 | `test_​47_​ct1_​37_​a_​restart_​publishes_​pending_​events_​first_​then_​resumes` | #834 | FR-139; FR-143 | xpassed |
| 47-CT1-38 | `test_​47_​ct1_​38_​a_​restart_​does_​not_​read_​again_​from_​the_​last_​reset` | #832 | FR-139; FR-143 | xpassed |
| 47-CT1-39 | `test_​47_​ct1_​39_​a_​crash_​loses_​repeats_​and_​relearns_​nothing` | #834 | FR-139; FR-143 | xpassed |
| 47-CT1-40 | `test_​47_​ct1_​40_​a_​failed_​step_​is_​retried_​without_​a_​restart` | #834 | FR-139; FR-143 | xpassed |
| 47-CT1-41 | `test_​47_​ct1_​41_​an_​adapter_​failure_​is_​retried_​without_​learning_​twice` | #834 | FR-139; FR-143 | xpassed |
| 47-CT1-42 | `test_​47_​ct1_​42_​a_​reset_​clears_​detection_​state_​only` | #834 | FR-139; FR-143 | xpassed |
| 47-CT1-43 | `test_​47_​ct1_​43_​only_​the_​state_​under_​derived_​dir_​is_​restored` | #834 | FR-139; FR-143 | xpassed |
| 47-CT1-44 | `test_​47_​ct1_​44_​starts_​and_​resets_​are_​logged_​with_​detector_​camera_​and_​cause` | #834 | FR-139; FR-143 | xpassed |
| 47-CT1-45 | `test_​47_​ct1_​45_​a_​restore_​failure_​keeps_​the_​detector_​files_​for_​a_​later_​start` | #834 | FR-139; FR-143 | xpassed |
| 47-CT1-46 | `test_​47_​ct1_​46_​frames_​kept_​while_​stopped_​are_​processed_​once_​in_​order` | #834 | FR-139; FR-143 | xpassed |
| 47-CT1-47 | `test_​47_​ct1_​47_​expired_​frames_​reset_​once_​and_​keep_​learned_​and_​pending` | #834 | FR-139; FR-143 | xpassed |
| 47-CT1-48 | `test_​47_​ct1_​48_​exit_​and_​entry_​history_​survives_​restarts_​and_​resets` | #833 | FR-139; FR-143; FR-270; FR-275 | xpassed |
| 47-CT1-49 | `test_​47_​ct1_​49_​forbidden_​zone_​and_​long_​dwell_​are_​unchanged_​next_​to_​recovery` | #834 | FR-139; FR-143 | xfailed |
| 47-CT1-50 | `test_​47_​ct1_​50_​a_​retried_​camera_​keeps_​the_​other_​cameras_​committed_​progress` | #834 | FR-139; FR-143 | xfailed |
| 47-CT2-49 | `test_​47_​ct2_​49_​earliest_​destination_​after_​source` (removed: #1239 moves Tailgating to frames; see 49-CT2-1 to 49-CT2-12) | #852 | FR-124 | not implemented |
| 47-CT2-50 | `test_​47_​ct2_​50_​box_​centre_​decides_​the_​cell` (removed: #1239 moves Tailgating to frames; see 49-CT2-1 to 49-CT2-12) | #852 | FR-124 | not implemented |
| 47-CT2-51 | `test_​47_​ct2_​51_​disabled_​gives_​no_​passage` (removed: #1239 moves Tailgating to frames; see 49-CT2-1 to 49-CT2-12) | #852 | FR-124 | not implemented |
| 47-CT2-52 | `test_​47_​ct2_​52_​destination_​source_​destination_​gives_​later_​destination` (removed: #1239 moves Tailgating to frames; see 49-CT2-1 to 49-CT2-12) | #852 | FR-124 | not implemented |
| 47-CT2-53 | `test_​47_​ct2_​53_​same_​timestamp_​in_​source_​and_​destination_​gives_​no_​passage` (removed: #1239 moves Tailgating to frames; see 49-CT2-1 to 49-CT2-12) | #852 | FR-124 | not implemented |
| 47-CT2-54 | `test_​47_​ct2_​54_​minimum_​distance_​is_​removed` (removed: #1239 moves Tailgating to frames; see 49-CT2-1 to 49-CT2-12) | #852 | FR-124 | not implemented |
| 47-CT1-78 | `test_​47_​ct1_​78_​raw_​hours_​before_​uplink_​raw_​since_​are_​never_​sent` | #724 | FR-183; IF-008 | xpassed |
| 47-CT1-79 | `test_​47_​ct1_​79_​without_​uplink_​raw_​since_​the_​sender_​exits_​at_​start` | #724 | FR-183; IF-008 | xpassed |
| 47-CT1-81 | `47-CT1-81 the_​header_​shows_​one_​entry_​per_​camera_​on_​every_​page @issue-837` | #837 | FR-049; FR-020 | xpassed |
| 47-CT1-82 | `47-CT1-82 a_​stopped_​camera_​reads_​not_​delivering_​and_​the_​others_​delivering @issue-837` | #837 | FR-049; FR-020 | xpassed |
| 47-CT1-83 | `47-CT1-83 entries_​are_​small_​muted_​text_​with_​no_​border_​or_​fill @issue-837` | #837 | FR-049; FR-020 | xpassed |
| 47-CT1-84 | `47-CT1-84 only_​the_​dot_​is_​coloured_​and_​nothing_​pulses @issue-837` | #837 | FR-049; FR-020 | xpassed |
| 47-CT1-85 | `47-CT1-85 database_​and_​camera_​status_​problems_​come_​before_​the_​cameras @issue-837` | #837 | FR-049; FR-020 | xpassed |
| 47-CT1-86 | `47-CT1-86 an_​unreachable_​api_​gives_​one_​unknown_​entry_​and_​no_​cameras @issue-837` | #837 | FR-049; FR-020 | xpassed |
| 47-CT1-87 | `47-CT1-87 pressing_​any_​entry_​opens_​the_​system_​status_​panel @issue-837` | #837 | FR-049; FR-020 | xpassed |
| 47-CT1-88 | `47-CT1-88 the_​panel_​shows_​each_​cameras_​stopped_​and_​delivering_​parts @issue-837` | #837 | FR-049; FR-020 | xpassed |
| 47-CT1-89 | `47-CT1-89 no_​pill_​text_​or_​live_​styles_​are_​left @issue-837` | #837 | FR-049; FR-020 | xpassed |
| 47-CT1-90 | `47-CT1-90 home_​shows_​no_​camera_​status_​of_​its_​own @issue-837` | #837 | FR-049; FR-020 | xpassed |
| 47-CT1-91 | `47-CT1-91 pages_​have_​no_​monitored_​areas_​description_​and_​keep_​their_​titles @issue-837` | #837 | FR-049; FR-020 | xpassed |
| 47-CT1-92 | `47-CT1-92 live_​and_​no_​update_​are_​unchanged @issue-837` | #837 | FR-049; FR-020 | xpassed |
| 47-CT1-93 | `47-CT1-93 the_​health_​polling_​interval_​is_​unchanged @issue-837` | #837 | FR-049; FR-020 | xpassed |
| 47-CT1-94 | `47-CT1-94 the_​unseen_​events_​badge_​is_​unchanged @issue-837` | #837 | FR-049; FR-020 | xpassed |
| 47-CT1-95 | `47-CT1-95 at_​375_​px_​the_​entries_​wrap_​without_​sideways_​scroll @issue-837` | #837 | FR-049; FR-020 | xpassed |
| 47-CT1-96 | `47-CT1-96 a_​detector_​with_​wrong_​way_​sends_​detector_​and_​filters @issue-905` | #905 | FR-067 | xpassed |
| 47-CT1-97 | `47-CT1-97 a_​detector_​with_​all_​event_​types_​filters_​every_​type @issue-905` | #905 | FR-067 | xpassed |
| 47-CT1-98 | `47-CT1-98 the_​row_​line_​shows_​camera_​zone_​and_​detector @issue-905` | #905 | FR-067 | xpassed |
| 47-CT1-99 | `47-CT1-99 the_​row_​name_​has_​the_​detector_​before_​the_​review_​state @issue-905` | #905 | FR-067 | xpassed |
| 47-CT1-100 | `47-CT1-100 the_​detail_​shows_​the_​detector_​for_​every_​event_​type @issue-905` | #905 | FR-067 | xpassed |
| 47-CT4-1 | `test_​47_​ct4_​1_​returns_​both_​overlapping_​maximal_​groups` | #873 | FR-218 | xpassed |
| 47-CT4-8 | `test_​47_​ct4_​8_​initial_​positions_​exclude_​only_​groups_​with_​every_​member_​inside` | #873 | FR-218; FR-221 | xpassed |
| 47-CT4-10 | `test_​47_​ct4_​10_​minimum_​group_​size_​counts_​distinct_​people` | #873 | FR-218 | xpassed |
| 47-CT4-11 | `test_​47_​ct4_​11_​enclosing_​radius_​has_​an_​inclusive_​boundary` | #873 | FR-218 | xpassed |
| 47-CT4-12 | `test_​47_​ct4_​12_​contained_​subgroups_​are_​not_​returned` | #873 | FR-218 | xpassed |
| 47-CT4-13 | `test_​47_​ct4_​13_​separate_​groups_​are_​both_​returned` | #873 | FR-218 | xpassed |
| 47-CT4-14 | `test_​47_​ct4_​14_​grouping_​uses_​smallest_​enclosing_​circle_​centre` | #873 | FR-218 | xpassed |
| 47-CT4-15 | `test_​47_​ct4_​15_​all_​input_​permutations_​produce_​sorted_​identical_​groups` | #873 | FR-218 | xpassed |
| 47-CT4-16 | `test_​47_​ct4_​16_​distinct_​ids_​at_​one_​position_​are_​counted_​separately` | #873 | FR-218 | xpassed |
| 47-CT4-17 | `test_​47_​ct4_​17_​grouping_​does_​not_​modify_​input_​positions` | #873 | FR-218 | xpassed |
| 47-CT1-101 | `test_​47_​ct1_​101_​a_​half_​written_​last_​line_​waits_​for_​its_​end` | #724 | FR-183 | xpassed |
| 47-CT1-102 | `test_​47_​ct1_​102_​a_​restart_​resumes_​at_​the_​receivers_​size_​and_​leaves_​the_​lab_​unchanged` | #724 | FR-183 | xpassed |
| 47-CT1-103 | `test_​47_​ct1_​103_​a_​lost_​response_​is_​resolved_​by_​the_​receivers_​size` | #724 | FR-183 | xpassed |
| 47-CT1-104 | `test_​47_​ct1_​104_​after_​another_​writer_​it_​continues_​from_​the_​answered_​size` | #724 | FR-183 | xpassed |
| 47-CT1-105 | `test_​47_​ct1_​105_​an_​append_​over_​8_​mb_​is_​split_​at_​line_​ends` | #724 | FR-183 | xpassed |
| 47-CT1-106 | `test_​47_​ct1_​106_​listed_​segments_​go_​before_​their_​index_​with_​the_​lab_​mtime` | #724 | FR-183 | xpassed |
| 47-CT1-107 | `test_​47_​ct1_​107_​expired_​frames_​and_​video_​are_​not_​sent_​and_​a_​refusal_​is_​logged_​once` | #724 | FR-183; SC-011; SC-012 | xpassed |
| 47-CT1-108 | `test_​47_​ct1_​108_​missed_​raw_​goes_​in_​file_​order_​from_​the_​start_​hour` | #724 | FR-183 | xpassed |
| 47-CT1-109 | `test_​47_​ct1_​109_​full_​and_​network_​errors_​back_​off_​to_​30_​s_​and_​keep_​running` | #724 | FR-183 | xpassed |
| 47-CT1-110 | `test_​47_​ct1_​110_​the_​client_​sends_​http_​with_​the_​upload_​password` | #724 | FR-183; IF-008 | xpassed |
| 47-CT1-111 | `test_​47_​ct1_​111_​the_​log_​names_​path_​and_​code_​but_​never_​password_​or_​body` | #724 | FR-183; IF-008 | xpassed |
| 47-CT1-112 | `test_​47_​ct1_​112_​it_​does_​not_​start_​without_​its_​variables` | #724 | FR-183; IF-008 | xpassed |
| 47-CT2-55 | `test_​47_​ct2_​55_​one_​leader_​gives_​one_​potential` (removed: #1239 moves Tailgating to frames; see 49-CT2-1 to 49-CT2-12) | #853 | FR-125 | not implemented |
| 47-CT2-56 | `test_​47_​ct2_​56_​two_​leaders_​name_​the_​latest_​earlier_​passage` (removed: #1239 moves Tailgating to frames; see 49-CT2-1 to 49-CT2-12) | #853 | FR-125 | not implemented |
| 47-CT2-57 | `test_​47_​ct2_​57_​follower_​first_​gives_​one_​potential` (removed: #1239 moves Tailgating to frames; see 49-CT2-1 to 49-CT2-12) | #853 | FR-125 | not implemented |
| 47-CT2-58 | `test_​47_​ct2_​58_​difference_​outside_​min_​and_​max_​delta_​is_​not_​paired` (removed: #1239 moves Tailgating to frames; see 49-CT2-1 to 49-CT2-12) | #853 | FR-125 | not implemented |
| 47-CT2-59 | `test_​47_​ct2_​59_​min_​delta_​0_​pairs_​but_​equal_​times_​never` (removed: #1239 moves Tailgating to frames; see 49-CT2-1 to 49-CT2-12) | #853 | FR-125 | not implemented |
| 47-CT2-60 | `test_​47_​ct2_​60_​only_​different_​tracks_​of_​the_​same_​camera_​pair` (removed: #1239 moves Tailgating to frames; see 49-CT2-1 to 49-CT2-12) | #853 | FR-125 | not implemented |
| 47-CT2-61 | `test_​47_​ct2_​61_​track_​is_​held_​720_​s_​plus_​max_​delta` (removed: #1239 moves Tailgating to frames; see 49-CT2-1 to 49-CT2-12) | #853 | FR-125 | not implemented |
| 47-CT2-62 | `test_​47_​ct2_​62_​each_​track_​uses_​the_​configuration_​saved_​when_​it_​arrived` (removed: #1239 moves Tailgating to frames; see 49-CT2-1 to 49-CT2-12) | #853 | FR-125; FR-001 | not implemented |
| 47-CT2-63 | `test_​47_​ct2_​63_​camera_​with_​sprint_​3_​configuration_​is_​skipped` (removed: #1239 moves Tailgating to frames; see 49-CT2-1 to 49-CT2-12) | #853 | FR-125; FR-285 | not implemented |
| 47-CT2-64 | `test_​47_​ct2_​64_​event_​has_​every_​field_​and_​no_​distance` (removed: #1239 moves Tailgating to frames; see 49-CT2-1 to 49-CT2-12) | #854 | FR-126 | not implemented |
| 47-CT2-65 | `test_​47_​ct2_​65_​two_​leaders_​give_​the_​same_​event_​id` (removed: #1239 moves Tailgating to frames; see 49-CT2-1 to 49-CT2-12) | #854 | FR-126 | not implemented |
| 47-CT2-66 | `test_​47_​ct2_​66_​two_​leaders_​give_​one_​line` (removed: #1239 moves Tailgating to frames; see 49-CT2-1 to 49-CT2-12) | #854 | FR-126 | not implemented |
| 47-CT2-67 | `47-CT2-67 a_​and_​b_​are_​selected_​separately_​with_​a_​legend @issue-855` | #855 | FR-132 | xpassed |
| 47-CT2-68 | `47-CT2-68 the_​enabled_​control_​is_​kept @issue-855` | #855 | FR-132; FR-134 | xpassed |
| 47-CT2-69 | `47-CT2-69 save_​sends_​the_​six_​values_​and_​the_​version_​and_​shows_​a_​409 @issue-855` | #855 | FR-132 | xpassed |
| 47-CT2-70 | `47-CT2-70 save_​is_​off_​until_​a_​and_​b_​each_​have_​a_​cell @issue-855` | #855 | FR-132 | xpassed |
| 47-CT2-71 | `47-CT2-71 a_​404_​opens_​with_​no_​cells @issue-855` | #855 | FR-132; FR-285 | xpassed |
| 47-CT2-72 | `47-CT2-72 a_​and_​b_​changes_​are_​listed_​as_​unsaved @issue-855` | #855 | FR-132 | xpassed |
| 47-CT2-73 | `47-CT2-73 two_​interval_​fields_​with_​the_​default_​labels_​and_​help_​and_​no_​distance @issue-856` | #856 | FR-133 | xpassed |
| 47-CT2-74 | `47-CT2-74 a_​valid_​interval_​is_​saved @issue-856` | #856 | FR-133 | xpassed |
| 47-CT2-75 | `47-CT2-75 minimum_​above_​maximum_​shows_​an_​error_​and_​blocks_​save @issue-856` | #856 | FR-133 | xpassed |
| 47-CT2-76 | `47-CT2-76 a_​value_​outside_​0_​to_​60_​shows_​an_​error_​and_​blocks_​save @issue-856` | #856 | FR-133 | xpassed |
| 47-CT2-77 | `47-CT2-77 saved_​intervals_​are_​shown_​and_​changes_​are_​listed_​as_​unsaved @issue-856` | #856 | FR-133 | xpassed |
| 47-CT2-83 | `test_​47_​ct2_​83_​an_​event_​has_​every_​field_​of_​fr_​260` | #846 | FR-260 | xpassed |
| 47-CT2-84 | `test_​47_​ct2_​84_​event_​id_​comes_​from_​the_​shared_​helper_​with_​config_​version` | #846 | FR-260 | xpassed |
| 47-CT2-85 | `test_​47_​ct2_​85_​an_​event_​is_​published_​to_​overcrowding_​statistical_​jsonl` | #846 | FR-260 | xpassed |
| 47-CT2-86 | `test_​47_​ct2_​86_​an_​active_​event_​is_​not_​reported_​again_​after_​a_​restart` | #847 | FR-286; FR-259 | xpassed |
| 47-CT2-87 | `test_​47_​ct2_​87_​a_​high_​interval_​pending_​at_​a_​restart_​starts_​the_​event` | #847 | FR-286 | xpassed |
| 47-CT2-88 | `test_​47_​ct2_​88_​human_​memory_​and_​the_​baseline_​survive_​a_​restart` | #847 | FR-286; FR-253; FR-255 | xpassed |
| 47-CT2-89 | `test_​47_​ct2_​89_​the_​state_​is_​json_​and_​round_​trips` | #847 | FR-286 | xpassed |
| 47-CT2-90 | `test_​47_​ct2_​90_​a_​crash_​between_​the_​writes_​loses_​and_​repeats_​no_​event` | #847 | FR-286 | xpassed |
| 47-CT2-91 | `test_​47_​ct2_​91_​defaults_​file_​holds_​the_​four_​values` | #848 | FR-252; FR-256; FR-257 | xpassed |
| 47-CT2-92 | `test_​47_​ct2_​92_​checked_​rule_​accepts_​the_​defaults` | #848 | FR-252; FR-256; FR-257 | xpassed |
| 47-CT2-93 | `test_​47_​ct2_​93_​checked_​rule_​rejects_​an_​invalid_​value` | #848 | FR-252; FR-256; FR-257 | xpassed |
| 47-CT2-94 | `test_​47_​ct2_​94_​adapter_​declares_​name_​event_​file_​and_​methods` | #848 | FR-252; FR-256; FR-257 | xpassed |
| 47-CT2-95 | `test_​47_​ct2_​95_​configuration_​has_​the_​defaults_​with_​or_​without_​a_​saved_​setting` | #848; #1146 | FR-252; FR-256; FR-257; FR-260 (#801) | xpassed |
| 47-CT2-96 | `test_​47_​ct2_​96_​missing_​defaults_​file_​disables_​overcrowding` | #848 | FR-252; FR-256; FR-257 | xpassed |
| 47-CT2-97 | `test_​47_​ct2_​97_​invalid_​default_​disables_​overcrowding_​and_​logs_​it` | #848 | FR-252; FR-256; FR-257 | xpassed |
| 47-CT2-98 | `test_​47_​ct2_​98_​unreadable_​defaults_​file_​disables_​overcrowding` | #848 | FR-252; FR-256; FR-257 | xpassed |
| 47-CT2-99 | `test_​47_​ct2_​99_​the_​saved_​setting_​holds_​only_​enabled` | #848; #1146 | FR-252; FR-256; FR-257; FR-260 (#801) | xpassed |
| 47-CT2-100 | `test_​47_​ct2_​100_​the_​runtime_​discovers_​overcrowding` | #848 | FR-252; FR-256; FR-257 | xpassed |
| 47-CT2-101 | `test_​47_​ct2_​101_​overcrowding_​runs_​on_​every_​configured_​camera` | #848 | FR-252; FR-256; FR-257; FR-048 | xpassed |
| 47-CT2-102 | `test_​47_​ct2_​102_​invalid_​defaults_​disable_​only_​overcrowding` | #848 | FR-252; FR-256; FR-257 | xpassed |
| 47-CT2-103 | `test_​47_​ct2_​103_​the_​baseline_​copy_​has_​samples_​and_​ready_​per_​hour` | #841 | FR-255; FR-256 | xpassed |
| 47-CT3-40 | `test_​47_​ct3_​40_​next_​to_​area_​includes_​expanded_​rectangle_​corners` | #864 | FR-266 | xpassed |
| 47-CT3-41 | `test_​47_​ct3_​41_​person_​centre_​outside_​each_​side_​rejects_​overlapping_​box` | #864 | FR-266 | xpassed |
| 47-CT3-42 | `test_​47_​ct3_​42_​next_​to_​margin_​scales_​with_​vehicle_​width_​and_​height` | #864 | FR-266 | xpassed |
| 47-CT3-43 | `test_​47_​ct3_​43_​next_​to_​margin_​uses_​the_​configured_​fraction` | #864 | FR-266 | xpassed |
| 47-CT3-44 | `test_​47_​ct3_​44_​person_​appearing_​next_​to_​observed_​moving_​car_​gives_​no_​exit` | #864 | FR-266; FR-267 | xpassed |
| 47-CT3-45 | `test_​47_​ct3_​45_​vertical_​movement_​is_​measured_​in_​image_​width_​units` | #864 | FR-267 | xpassed |
| 47-CT3-46 | `test_​47_​ct3_​46_​default_​stopped_​limit_​accepts_​below_​and_​rejects_​above` | #864 | FR-267 | xpassed |
| 47-CT3-47 | `test_​47_​ct3_​47_​configured_​movement_​limit_​is_​strict_​and_​not_​hard_​coded` | #864 | FR-267 | xpassed |
| 47-CT3-48 | `test_​47_​ct3_​48_​stopped_​state_​checks_​recent_​window_​beyond_​latest_​two_​frames` | #864 | FR-267 | xpassed |
| 47-CT3-49 | `test_​47_​ct3_​49_​motion_​older_​than_​the_​two_​second_​window_​no_​longer_​prevents_​stop` | #864 | FR-267 | xpassed |
| 47-CT3-50 | `test_​47_​ct3_​50_​stopped_​state_​uses_​the_​configured_​movement_​window` | #864 | FR-267 | xpassed |
| 47-CT3-51 | `test_​47_​ct3_​51_​vehicle_​moving_​when_​last_​seen_​is_​not_​remembered_​as_​stopped` | #864 | FR-267 | xpassed |
| 47-CT3-52 | `test_​47_​ct3_​52_​missing_​stopped_​vehicle_​is_​kept_​at_​latest_​box` | #864 | FR-267; FR-268 | xpassed |
| 47-CT3-53 | `test_​47_​ct3_​53_​stopped_​vehicle_​is_​remembered_​before_​and_​forgotten_​after_​sixty` | #864 | FR-267; FR-268 | xpassed |
| 47-CT3-54 | `test_​47_​ct3_​54_​memory_​uses_​configured_​duration_​since_​latest_​observation` | #864 | FR-268 | xpassed |
| 47-CT3-123 | `test_​47_​ct3_​123_​next_​to_​includes_​expanded_​rectangle_​corners` | #863 | FR-266 | xpassed |
| 47-CT3-124 | `test_​47_​ct3_​124_​next_​to_​uses_​person_​centre_​instead_​of_​box_​overlap` | #863 | FR-266 | xpassed |
| 47-CT3-125 | `test_​47_​ct3_​125_​next_​to_​scales_​margin_​by_​vehicle_​width_​and_​height` | #863 | FR-266 | xpassed |
| 47-CT3-126 | `test_​47_​ct3_​126_​next_​to_​uses_​the_​configured_​margin` | #863 | FR-266 | xpassed |
| 47-CT3-127 | `test_​47_​ct3_​127_​observed_​moving_​vehicle_​is_​not_​stopped` | #863 | FR-267 | xpassed |
| 47-CT3-128 | `test_​47_​ct3_​128_​stopped_​movement_​uses_​image_​width_​units` | #863 | FR-267 | xpassed |
| 47-CT3-129 | `test_​47_​ct3_​129_​stopped_​limit_​accepts_​below_​and_​rejects_​above` | #863 | FR-267 | xpassed |
| 47-CT3-130 | `test_​47_​ct3_​130_​stopped_​limit_​is_​configurable_​and_​strict` | #863 | FR-267 | xpassed |
| 47-CT3-131 | `test_​47_​ct3_​131_​stopped_​window_​checks_​more_​than_​the_​latest_​two_​frames` | #863 | FR-267 | xpassed |
| 47-CT3-132 | `test_​47_​ct3_​132_​motion_​older_​than_​the_​window_​does_​not_​prevent_​stop` | #863 | FR-267 | xpassed |
| 47-CT3-133 | `test_​47_​ct3_​133_​stopped_​window_​uses_​the_​configured_​duration` | #863 | FR-267 | xpassed |
| 47-CT3-134 | `test_​47_​ct3_​134_​missing_​vehicle_​keeps_​its_​last_​observed_​stopped_​state` | #863 | FR-267 | xpassed |
| 47-CT3-135 | `test_​47_​ct3_​135_​remembered_​vehicle_​uses_​its_​latest_​box_​and_​time` | #863 | FR-266; FR-267; FR-268 | xpassed |
| 47-CT3-136 | `test_​47_​ct3_​136_​vehicle_​is_​retained_​before_​and_​forgotten_​after_​memory` | #863 | FR-267; FR-268 | xpassed |
| 47-CT3-137 | `test_​47_​ct3_​137_​memory_​uses_​configured_​duration_​since_​latest_​observation` | #863 | FR-268 | xpassed |
| 47-CT3-81 | `test_​47_​ct3_​81_​exit_​is_​suppressed_​at_​each_​image_​edge` | #866 | FR-269 | xpassed |
| 47-CT3-82 | `test_​47_​ct3_​82_​entry_​is_​suppressed_​at_​each_​image_​edge` | #866 | FR-269 | xpassed |
| 47-CT3-83 | `test_​47_​ct3_​83_​second_​entry_​path_​is_​suppressed_​at_​each_​image_​edge` | #867 | FR-269 | xpassed |
| 47-CT3-84 | `test_​47_​ct3_​84_​edge_​margin_​uses_​configured_​fraction_​and_​person_​box_​centre` | #866, #867 | FR-269 | 8 xpassed (#866); 4 xpassed (#867) |
| 47-CT3-85 | `test_​47_​ct3_​85_​exit_​checks_​the_​first_​person_​centre` | #866 | FR-269 | xpassed |
| 47-CT3-86 | `test_​47_​ct3_​86_​entry_​checks_​the_​last_​person_​centre` | #866 | FR-269 | xpassed |
| 47-CT3-87 | `test_​47_​ct3_​87_​repeated_​qualifying_​frames_​emit_​at_​most_​one_​exit` | #866 | FR-270 | xpassed |
| 47-CT3-88 | `test_​47_​ct3_​88_​repeated_​end_​signals_​and_​both_​paths_​emit_​at_​most_​one_​entry` | #867 | FR-270 | xpassed |
| 47-CT3-89 | `test_​47_​ct3_​89_​exit_​and_​entry_​for_​one_​person_​are_​each_​emitted_​once` | #866 | FR-270 | xpassed |
| 47-CT3-90 | `test_​47_​ct3_​90_​another_​person_​has_​independent_​event_​history` | #866 | FR-270 | xpassed |
| 47-CT3-91 | `test_​47_​ct3_​91_​person_​never_​matches_​a_​vehicle_​on_​another_​camera` | #866, #867 | FR-281 | 2 xpassed (#866); 1 xpassed (#867) |
| 47-CT3-92 | `test_​47_​ct3_​92_​same_​person_​and_​vehicle_​ids_​emit_​independently_​per_​camera` | #866 | FR-270; FR-281 | xpassed |
| 47-CT3-93 | `test_​47_​ct3_​93_​reset_​keeps_​both_​histories_​without_​disabling_​new_​events` | #866 | FR-270 | xpassed |
| 47-CT3-94 | `test_​47_​ct3_​94_​json_​checkpoint_​restores_​both_​histories_​and_​camera_​scope` | #866 | FR-270; FR-281 | xpassed |
| 47-CT3-95 | `test_​47_​ct3_​95_​reset_​after_​restore_​keeps_​both_​emitted_​histories` | #866 | FR-270 | xpassed |
| 47-CT3-96 | `test_​47_​ct3_​96_​restored_​exit_​history_​still_​allows_​the_​first_​entry` | #866 | FR-270 | xpassed |
| 47-CT3-70 | `test_​47_​ct3_​70_​vehicle_​exit_​has_​every_​field_​and_​the_​defaults_​version` | #1178 | FR-272 | xpassed |
| 47-CT3-71 | `test_​47_​ct3_​71_​vehicle_​entry_​has_​every_​field_​and_​the_​defaults_​version` | #1178 | FR-272 | xpassed |
| 47-CT3-72 | `test_​47_​ct3_​72_​event_​ids_​follow_​the_​shared_​recipe_​and_​are_​stable_​on_​replay` | #865 | FR-272 | xpassed |
| 47-CT3-73 | `test_​47_​ct3_​73_​configuration_​hash_​is_​stable_​for_​reordered_​defaults` | #1178 | FR-272 | xpassed |
| 47-CT3-74 | `test_​47_​ct3_​74_​configuration_​hash_​includes_​defaults_​values_​and_​allowed_​metadata` | #1178 | FR-272 | xpassed |
| 47-CT3-75 | `test_​47_​ct3_​75_​reset_​clears_​remembered_​stopped_​vehicles` | #865 | FR-275 | xpassed |
| 47-CT3-76 | `test_​47_​ct3_​76_​reset_​clears_​the_​person_​pending_​an_​exit` | #865 | FR-275 | xpassed |
| 47-CT3-77 | `test_​47_​ct3_​77_​reset_​clears_​the_​person_​pending_​an_​entry` | #865 | FR-275 | xpassed |
| 47-CT3-78 | `test_​47_​ct3_​78_​reset_​preserves_​the_​other_​cameras_​active_​tracks` | #865 | FR-275 | xpassed |
| 47-CT3-79 | `test_​47_​ct3_​79_​reset_​keeps_​emitted_​exit_​history_​for_​the_​same_​person` | #865 | FR-275 | xpassed |
| 47-CT3-80 | `test_​47_​ct3_​80_​reset_​keeps_​emitted_​entry_​history_​for_​the_​same_​person` | #865 | FR-275 | xpassed |
| 47-CT1-113 | `test_​47_​ct1_​113_​concurrent_​appends_​accept_​only_​one_​at_​the_​same_​offset` | #710 | FR-183; IF-008; SC-011; SC-012 | xpassed |
| 47-CT1-114 | `test_​47_​ct1_​114_​a_​partial_​append_​on_​a_​full_​volume_​is_​rolled_​back` | #710 | FR-183; IF-008; SC-011; SC-012 | xpassed |
| 47-CT1-115 | `test_​47_​ct1_​115_​a_​partial_​whole_​file_​on_​a_​full_​volume_​keeps_​the_​previous_​file` | #710 | FR-183; IF-008; SC-011; SC-012 | xpassed |
| 47-CT1-116 | `test_​47_​ct1_​116_​a_​failed_​directory_​sync_​after_​rename_​restores_​the_​previous_​file` | #710 | FR-183; IF-008; SC-011; SC-012 | xpassed |
| 47-CT1-117 | `test_​47_​ct1_​117_​a_​full_​volume_​reported_​by_​fsync_​rolls_​back_​the_​append` | #710 | FR-183; IF-008; SC-011; SC-012 | xpassed |
| 47-CT1-118 | `test_​47_​ct1_​118_​expiry_​is_​strictly_​older_​than_​590_​seconds` | #710 | FR-183; IF-008; SC-011; SC-012 | xpassed |
| 47-CT1-119 | `test_​47_​ct1_​119_​clock_​refusal_​starts_​above_​five_​seconds_​and_​logs_​the_​difference` | #710 | FR-183; IF-008; SC-011; SC-012 | xpassed |
| 47-CT1-120 | `test_​47_​ct1_​120_​a_​symlink_​cannot_​escape_​the_​destination_​folder` | #710 | FR-183; IF-008; SC-011; SC-012 | xpassed |
| 47-CT1-121 | `test_​47_​ct1_​121_​request_​bodies_​are_​limited_​to_​eight_​mib` | #710 | FR-183; IF-008; SC-011; SC-012 | xpassed |
| 47-CT1-122 | `test_​47_​ct1_​122_​startup_​removes_​abandoned_​whole_​file_​temporaries` | #710 | FR-183; IF-008; SC-011; SC-012 | xpassed |
| 47-CT1-123 | `test_​47_​ct1_​123_​raw_​hour_​names_​are_​not_​subject_​to_​the_​clock_​check` | #710 | FR-183; IF-008; SC-011; SC-012 | xpassed |
| 47-CT1-124 | `test_​47_​ct1_​124_​malformed_​offsets_​are_​refused_​without_​writing` | #710 | FR-183; IF-008 | xpassed |
| 47-CT5-1 | `test_​47_​ct5_​1_​high_​speed_​defaults_​match_​issue` | #917 | FR-209 | xpassed |
| 47-CT5-2 | `test_​47_​ct5_​2_​high_​speed_​accepts_​allowed_​boundaries` | #917 | FR-208 | xpassed |
| 47-CT5-3 | `test_​47_​ct5_​3_​high_​speed_​invalid_​fields_​rejected_​with_​field_​errors` | #917 | FR-208 | xpassed |
| 47-CT5-4 | `test_​47_​ct5_​4_​high_​speed_​stale_​version_​conflicts` | #917 | FR-208 | xpassed |
| 47-CT5-5 | `test_​47_​ct5_​5_​high_​speed_​save_​is_​atomic` | #917 | FR-209 | xpassed |
| 47-CT5-6 | `test_​47_​ct5_​6_​high_​speed_​classes_​and_​methods_​are_​independent` | #917 | FR-209 | xpassed |
| 47-CT5-7 | `test_​47_​ct5_​7_​high_​speed_​camera_​and_​type_​files_​are_​independent` | #917 | FR-209 | xpassed |
| 47-CT5-8 | `test_​47_​ct5_​8_​high_​speed_​settings_​restored_​after_​restart` | #917 | FR-209 | xpassed |
| 47-CT5-9 | `test_​47_​ct5_​9_​high_​speed_​api_​answers_​404_​without_​saved_​file` | #917 | FR-209 | xpassed |
| 47-CT5-10 | `test_​47_​ct5_​10_​high_​speed_​api_​validates_​like_​store` | #917 | FR-208 | xpassed |
| 47-CT5-11 | `test_​47_​ct5_​11_​high_​speed_​defaults_​follow_​defaults_​dir` | #917 | FR-209 | xpassed |
| 47-CT5-12 | `test_​47_​ct5_​12_​speed_​metric_​is_​versioned` | #916 | FR-250 | xpassed |
| 47-CT5-13 | `test_​47_​ct5_​13_​segment_​speed_​corrects_​aspect_​ratio` | #916 | FR-250 | xpassed |
| 47-CT5-14 | `test_​47_​ct5_​14_​segment_​speed_​uses_​box_​centres` | #916 | FR-250 | xpassed |
| 47-CT5-15 | `test_​47_​ct5_​15_​uneven_​intervals_​use_​each_​observation_​interval` | #916 | FR-250 | xpassed |
| 47-CT5-16 | `test_​47_​ct5_​16_​window_​of_​exactly_​t_​speed_​counts` | #916 | FR-250 | xpassed |
| 47-CT5-17 | `test_​47_​ct5_​17_​highest_​sustained_​window_​wins_​earliest_​on_​ties` | #916 | FR-250 | xpassed |
| 47-CT5-18 | `test_​47_​ct5_​18_​missing_​or_​non_​finite_​values_​are_​excluded` | #916 | FR-185 | xpassed |
| 47-CT5-19 | `test_​47_​ct5_​19_​non_​increasing_​timestamps_​interrupt` | #916 | FR-185 | xpassed |
| 47-CT5-20 | `test_​47_​ct5_​20_​gap_​over_​five_​seconds_​interrupts` | #916 | FR-185 | xpassed |
| 47-CT5-21 | `test_​47_​ct5_​21_​invalid_​portions_​are_​never_​bridged` | #916 | FR-185 | xpassed |
| 47-CT5-22 | `test_​47_​ct5_​22_​first_​reported_​class_​is_​retained` | #916 | FR-251 | xpassed |
| 47-CT5-23 | `test_​47_​ct5_​23_​only_​vehicle_​and_​human_​are_​supported` | #916 | FR-251 | xpassed |
| 47-CT5-24 | `test_​47_​ct5_​24_​state_​is_​isolated_​by_​camera_​track_​and_​class` | #916 | FR-251 | xpassed |
| 47-CT5-25 | `test_​47_​ct5_​25_​sample_​hour_​uses_​winning_​window_​start_​local_​time` | #916 | FR-250 | xpassed |
| 47-CT5-26 | `test_​47_​ct5_​26_​track_​without_​full_​valid_​window_​gives_​no_​sample` | #916 | FR-185, FR-250 | xpassed |
| 47-CT5-27 | `test_​47_​ct5_​27_​frame_​and_​track_​histories_​are_​equivalent` | #916 | FR-250 | xpassed |
| 47-CT5-28 | `test_​47_​ct5_​28_​rule_​event_​has_​the_​stored_​shape` | #901 | FR-192 | xpassed |
| 47-CT5-29 | `test_​47_​ct5_​29_​statistical_​event_​has_​baseline_​fields` | #901 | FR-192 | xpassed |
| 47-CT5-30 | `test_​47_​ct5_​30_​event_​id_​is_​canonical_​and_​deterministic` | #901 | FR-192 | xpassed |
| 47-CT5-31 | `test_​47_​ct5_​31_​event_​without_​track_​reference_​is_​refused` | #901 | FR-192 | xpassed |
| 47-CT5-32 | `test_​47_​ct5_​32_​unsupported_​or_​incomplete_​events_​are_​refused` | #901 | FR-192 | xpassed |
| 47-CT5-33 | `test_​47_​ct5_​33_​rule_​and_​statistical_​events_​go_​to_​their_​own_​files` | #901 | FR-192 | xpassed |
| 47-CT5-34 | `test_​47_​ct5_​34_​republishing_​a_​stored_​event_​id_​adds_​no_​line` | #901 | FR-192 | xpassed |
| 47-CT5-35 | `test_​47_​ct5_​35_​methods_​never_​suppress_​each_​other` | #901 | FR-192 | xpassed |
| 47-CT5-36 | `test_​47_​ct5_​36_​event_​files_​are_​replaced_​atomically` | #901 | FR-192 | xpassed |
| 47-CT5-37 | `test_​47_​ct5_​37_​unreadable_​event_​file_​is_​never_​replaced` | #901 | FR-192 | xpassed |
| 47-CT3-97 | `test_​47_​ct3_​97_​new_​car_​after_​forty_​seconds_​uses_​last_​person_​observation` | #867 | FR-288; FR-271 | xpassed |
| 47-CT3-98 | `test_​47_​ct3_​98_​timeout_​ended_​person_​can_​match_​a_​new_​moving_​car` | #867 | FR-288; FR-267; FR-271 | xpassed |
| 47-CT3-99 | `test_​47_​ct3_​99_​default_​wait_​includes_​three_​hundred_​seconds` | #867 | FR-288 | xpassed |
| 47-CT3-100 | `test_​47_​ct3_​100_​entry_​wait_​uses_​configured_​value_​up_​to_​six_​hundred` | #867 | FR-288; FR-274 | xpassed |
| 47-CT3-101 | `test_​47_​ct3_​101_​wait_​checks_​vehicle_​start_​not_​later_​movement_​confirmation` | #867 | FR-288 | xpassed |
| 47-CT3-102 | `test_​47_​ct3_​102_​passing_​car_​cannot_​match_​at_​a_​later_​observation` | #867 | FR-288 | xpassed |
| 47-CT3-103 | `test_​47_​ct3_​103_​last_​person_​centre_​must_​be_​in_​expanded_​first_​vehicle_​box` | #867 | FR-288; FR-266 | xpassed |
| 47-CT3-104 | `test_​47_​ct3_​104_​first_​vehicle_​next_​to_​area_​uses_​configured_​margin` | #867 | FR-288; FR-266; FR-274 | xpassed |
| 47-CT3-105 | `test_​47_​ct3_​105_​entry_​needs_​movement_​beyond_​default_​limit` | #867 | FR-288; FR-264 | xpassed |
| 47-CT3-106 | `test_​47_​ct3_​106_​configured_​movement_​limit_​is_​strict` | #867 | FR-288; FR-264; FR-274 | xpassed |
| 47-CT3-107 | `test_​47_​ct3_​107_​displacement_​is_​from_​first_​box_​not_​steps_​or_​total_​path` | #867 | FR-288; FR-264 | xpassed |
| 47-CT3-108 | `test_​47_​ct3_​108_​redetected_​parked_​car_​without_​movement_​gives_​no_​entry` | #867 | FR-288 | xpassed |
| 47-CT3-109 | `test_​47_​ct3_​109_​ordinary_​entry_​and_​later_​drive_​off_​give_​only_​one_​entry` | #867 | FR-288; FR-270 | xpassed |
| 47-CT3-110 | `test_​47_​ct3_​110_​two_​new_​moving_​cars_​and_​repeated_​end_​give_​one_​entry` | #867 | FR-288; FR-270 | xpassed |
| 47-CT3-111 | `test_​47_​ct3_​111_​ended_​person_​and_​new_​vehicle_​must_​share_​camera` | #867 | FR-288; FR-281 | xpassed |
| 47-CT3-112 | `test_​47_​ct3_​112_​live_​person_​or_​person_​ending_​at_​edge_​gives_​no_​entry` | #867 | FR-288; FR-269 | xpassed |
| 47-CT3-113 | `test_​47_​ct3_​113_​entry_​wait_​is_​loaded_​and_​validated_​from_​defaults` | #867 | FR-288; FR-280 | xpassed |
| 47-CT5-38 | `test_​47_​ct5_​38_​recovery_​does_​not_​rearm_​a_​confirmed_​track` | #900, #1015 | FR-190, FR-191 | xpassed |
| 47-CT5-39 | `test_​47_​ct5_​39_​active_​episode_​suppresses_​further_​rule_​events` | #900 | FR-191 | xpassed |
| 47-CT5-40 | `test_​47_​ct5_​40_​recovery_​or_​invalid_​input_​resets_​pending_​confirmation` | #900 | FR-190 | xpassed |
| 47-CT5-41 | `test_​47_​ct5_​41_​confirmation_​needs_​at_​least_​t_​speed` | #900 | FR-190 | xpassed |
| 47-CT5-42 | `test_​47_​ct5_​42_​statistical_​event_​at_​most_​once_​per_​track_​and_​version` | #900 | FR-190, FR-191 | xpassed |
| 47-CT5-43 | `test_​47_​ct5_​43_​rule_​and_​statistical_​never_​suppress_​each_​other` | #900 | FR-191 | xpassed |
| 47-CT5-44 | `test_​47_​ct5_​44_​state_​is_​separate_​per_​camera_​and_​track` | #900 | FR-190, FR-191 | xpassed |
| 47-CT5-45 | `test_​47_​ct5_​45_​retry_​from_​saved_​state_​repeats_​the_​same_​decisions` | #900 | FR-191 | xpassed |
| 47-CT5-46 | `test_​47_​ct5_​46_​state_​survives_​restart` | #900 | FR-191 | xpassed |
| 47-CT5-47 | `test_​47_​ct5_​47_​reset_​clears_​pending_​but_​keeps_​episode_​and_​history` | #900 | FR-191 | xpassed |
| 47-CT3-114 | `test_​47_​ct3_​114_​synthetic_​cases_​through_​dispatcher` | #868 | FR-273; FR-261–FR-271; FR-281; FR-288 | 25 xpassed |
| 47-CT3-115 | `test_​47_​ct3_​115_​events_​are_​written_​on_​the_​completing_​frame` | #868, #1178 | FR-273 | 3 xpassed (#868); 1 xpassed (#1178) |
| 47-CT3-116 | `test_​47_​ct3_​116_​defaults_​run_​with_​a_​saved_​enabled_​camera_​rule` | #868; #1110 | FR-273; FR-274 | xpassed |
| 47-CT3-117 | `test_​47_​ct3_​117_​invalid_​defaults_​disable_​the_​adapter_​and_​log` | #868 | FR-273; FR-280 | xpassed |
| 47-CT3-118 | `test_​47_​ct3_​118_​published_​events_​keep_​fields_​and_​identity` | #868 | FR-273; FR-272 | xpassed |
| 47-CT3-119 | `test_​47_​ct3_​119_​runtime_​resets_​keep_​emitted_​history` | #868 | FR-270; FR-273; FR-275 | xpassed |
| 47-CT3-120 | `test_​47_​ct3_​120_​restart_​restores_​active_​person_​and_​stopped_​car` | #868, #1178 | FR-270; FR-273; FR-288 | 3 xpassed (#868); 1 xpassed (#1178) |
| 47-CT3-121 | `test_​47_​ct3_​121_​restart_​preserves_​both_​emitted_​histories` | #868 | FR-270; FR-273 | xpassed |
| 47-CT3-122 | `test_​47_​ct3_​122_​pending_​events_​survive_​interrupted_​publication` | #868 | FR-273; ADR 0021 | xpassed |
| 47-CT4-107 | `test_​47_​ct4_​107_​rebuild_​includes_​exact_​hour_​expiry_​boundary` (removed: #1214) | #876 | FR-229 (archived) | not implemented |
| 47-CT4-108 | `test_​47_​ct4_​108_​both_​dst_​folds_​expire_​at_​the_​same_​local_​hour_​end` (removed: #1214) | #876 | FR-229 (archived) | not implemented |
| 47-CT4-109 | `test_​47_​ct4_​109_​restart_​after_​activation_​before_​cursor_​does_​not_​relearn` (removed: #1214) | #876 | FR-229 (archived) | not implemented |
| 47-CT4-110 | `test_​47_​ct4_​110_​saved_​window_​resize_​rebuilds_​without_​touching_​frame_​artifacts` (removed: #1214) | #876 | FR-229 (archived) | not implemented |
| 47-CT4-111 | `test_​47_​ct4_​111_​missing_​records_​source_​is_​a_​failure_​not_​an_​empty_​rebuild` (removed: #1214) | #876 | FR-229 (archived) | not implemented |
| 47-CT4-112 | `test_​47_​ct4_​112_​recovery_​rejects_​modified_​baseline_​bytes` (removed: #1214) | #876 | FR-229 (archived) | not implemented |
| 47-CT4-113 | `test_​47_​ct4_​113_​queued_​empty_​rebuild_​activates_​once_​at_​next_​record` (removed: #1214) | #876 | FR-229 (archived) | not implemented |
| 47-CT5-48 | `test_​47_​ct5_​48_​baseline_​samples_​come_​from_​the_​shared_​track_​sample` | #928 | FR-187 | xpassed |
| 47-CT5-49 | `test_​47_​ct5_​49_​classes_​are_​kept_​apart_​with_​their_​own_​t_​speed` | #928 | FR-187 | xpassed |
| 47-CT5-50 | `test_​47_​ct5_​50_​samples_​are_​grouped_​by_​local_​hour_​of_​the_​winning_​window` | #928 | FR-187 | xpassed |
| 47-CT5-51 | `test_​47_​ct5_​51_​track_​without_​a_​full_​valid_​window_​gives_​no_​sample` | #928 | FR-187, FR-185 | xpassed |
| 47-CT5-52 | `test_​47_​ct5_​52_​threshold_​is_​the_​nearest_​rank_​percentile` | #928 | FR-187 | xpassed |
| 47-CT5-53 | `test_​47_​ct5_​53_​duplicate_​record_​gives_​one_​sample` | #928 | FR-187 | xpassed |
| 47-CT5-54 | `test_​47_​ct5_​54_​baseline_​id_​is_​deterministic_​and_​follows_​sample_​meaning` | #928 | FR-187 | xpassed |
| 47-CT5-55 | `test_​47_​ct5_​55_​baseline_​stores_​its_​metadata` | #928 | FR-187 | xpassed |
| 47-CT5-56 | `test_​47_​ct5_​56_​save_​writes_​the_​baseline_​under_​high_​speed_​once` | #928 | FR-187 | xpassed |
| 47-CT5-57 | `test_​47_​ct5_​57_​baseline_​command_​builds_​and_​saves_​the_​cameras_​baseline` | #928 | FR-187 | xpassed |
| 47-CT5-58 | `test_​47_​ct5_​58_​baseline_​command_​uses_​high_​speed_​defaults_​without_​a_​saved_​file` | #928 | FR-187 | xpassed |
| 47-CT5-59 | `test_​47_​ct5_​59_​high_​speed_​events_​are_​served_​with_​evidence_​and_​load_​time` | #920 | FR-212, FR-214 | xpassed |
| 47-CT5-60 | `47-CT5-60 rule_​vehicle_​and_​statistical_​human_​events_​reach_​the_​event_​list @issue-920` | #920 | FR-212 | xpassed |
| 47-CT5-61 | `47-CT5-61 rule_​detail_​shows_​class_​detector_​reason_​speed_​threshold_​and_​confirmation_​time @issue-920` | #920 | FR-214 | xpassed |
| 47-CT5-62 | `47-CT5-62 statistical_​detail_​adds_​baseline_​and_​percentile_​evidence @issue-920` | #920 | FR-214 | xpassed |
| 47-CT5-63 | `47-CT5-63 detail_​separates_​event_​time_​from_​processing_​time @issue-920` | #920 | FR-214 | xpassed |
| 47-CT5-64 | `47-CT5-64 media_​status_​never_​hides_​high_​speed_​metadata @issue-920` | #920 | FR-216 | xpassed |
| 47-CT5-65 | `47-CT5-65 two_​episodes_​of_​one_​track_​stay_​separate_​rows @issue-920` | #920 | FR-212, FR-214 | xpassed |
| 47-CT5-66 | `47-CT5-66 reviewed_​state_​survives_​page_​reload @issue-920` | #920 | FR-217 | xpassed |
| 47-CT5-67 | `47-CT5-67 camera_​filter_​isolates_​high_​speed_​events_​including_​vehicles @issue-920` | #920 | FR-212 | xpassed |
| 47-CT5-68 | `test_​47_​ct5_​68_​live_​adapter_​declares_​name_​files_​and_​methods` | #918 | FR-186 | xpassed |
| 47-CT5-69 | `test_​47_​ct5_​69_​each_​class_​uses_​its_​own_​limit_​and_​t_​speed` | #918 | FR-186, FR-251 | xpassed |
| 47-CT5-70 | `test_​47_​ct5_​70_​speed_​equal_​to_​limit_​never_​confirms` | #918 | FR-186 | xpassed |
| 47-CT5-71 | `test_​47_​ct5_​71_​exceedance_​of_​exactly_​t_​speed_​confirms_​shorter_​does_​not` | #918 | FR-186 | xpassed |
| 47-CT5-72 | `test_​47_​ct5_​72_​confirmed_​event_​has_​frame_​track_​time_​box_​speed_​and_​version` | #918 | FR-186 | xpassed |
| 47-CT5-73 | `test_​47_​ct5_​73_​continued_​or_​renewed_​speeding_​does_​not_​repeat_​the_​event` | #918, #1015 | FR-186, FR-191 | xpassed |
| 47-CT5-74 | `test_​47_​ct5_​74_​gap_​over_​five_​seconds_​or_​step_​back_​interrupts_​confirmation` | #918 | FR-185 | xpassed |
| 47-CT5-75 | `test_​47_​ct5_​75_​rejected_​frame_​or_​reset_​interrupts_​pending_​but_​keeps_​episode` | #918 | FR-185 | xpassed |
| 47-CT5-76 | `test_​47_​ct5_​76_​first_​reported_​class_​is_​retained_​and_​other_​classes_​ignored` | #918 | FR-251 | xpassed |
| 47-CT5-77 | `test_​47_​ct5_​77_​disabled_​class_​rule_​gives_​no_​events_​for_​that_​class` | #918 | FR-186 | xpassed |
| 47-CT5-78 | `test_​47_​ct5_​78_​cameras_​and_​tracks_​keep_​separate_​state` | #918 | FR-251 | xpassed |
| 47-CT5-79 | `test_​47_​ct5_​79_​restored_​state_​continues_​without_​duplicate_​or_​lost_​confirmation` | #918 | FR-186, FR-185 | xpassed |
| 47-CT5-80 | `test_​47_​ct5_​80_​configuration_​reads_​saved_​high_​speed_​rules_​only` | #918 | FR-186 | xpassed |
| 47-CT5-81 | `test_​47_​ct5_​81_​runtime_​registers_​adapter_​and_​publishes_​to_​high_​speed_​rule_​file` | #918 | FR-186 | xpassed |
| 47-CT5-82 | `test_​47_​ct5_​82_​runtime_​without_​saved_​or_​enabled_​rule_​publishes_​nothing` | #918 | FR-186 | xpassed |
| 47-CT5-83 | `test_​47_​ct5_​83_​statistical_​event_​never_​suppresses_​rule_​event` | #918 | FR-251, FR-186 | xpassed |
| 47-CT5-84 | `test_​47_​ct5_​84_​restart_​keeps_​pending_​confirmation_​and_​publishes_​once` | #918 | FR-186, FR-185 | xpassed |
| 47-CT5-85 | `test_​47_​ct5_​85_​two_​cameras_​publish_​to_​one_​file_​with_​their_​own_​settings` | #918 | FR-186, FR-251 | xpassed |
| 47-CT5-86 | `test_​47_​ct5_​86_​track_​above_​the_​hour_​threshold_​gives_​one_​statistical_​event` | #929 | FR-188 | xpassed |
| 47-CT5-87 | `test_​47_​ct5_​87_​speed_​equal_​to_​or_​below_​the_​threshold_​gives_​no_​event` | #929 | FR-188 | xpassed |
| 47-CT5-88 | `test_​47_​ct5_​88_​event_​time_​and_​box_​are_​the_​winning_​windows_​start` | #929 | FR-188 | xpassed |
| 47-CT5-89 | `test_​47_​ct5_​89_​threshold_​is_​selected_​by_​the_​winning_​windows_​local_​hour` | #929 | FR-188, FR-187 | xpassed |
| 47-CT5-90 | `test_​47_​ct5_​90_​track_​without_​a_​sample_​or_​hour_​threshold_​gives_​no_​event` | #929 | FR-188 | xpassed |
| 47-CT5-91 | `test_​47_​ct5_​91_​disabled_​class_​scores_​nothing` | #929 | FR-188 | xpassed |
| 47-CT5-92 | `test_​47_​ct5_​92_​rule_​settings_​never_​change_​the_​statistical_​decision` | #929 | FR-188, FR-251 | xpassed |
| 47-CT5-93 | `test_​47_​ct5_​93_​anomaly_​block_​names_​baseline_​percentile_​and_​threshold` | #929 | FR-188 | xpassed |
| 47-CT5-94 | `test_​47_​ct5_​94_​run_​publishes_​statistical_​high_​speed_​events_​of_​both_​classes` | #929 | FR-188 | xpassed |
| 47-CT5-95 | `test_​47_​ct5_​95_​disabled_​settings_​consume_​records_​without_​scoring` | #929 | FR-188 | xpassed |
| 47-CT5-96 | `test_​47_​ct5_​96_​camera_​without_​baseline_​gets_​no_​events_​and_​is_​warned` | #929 | FR-188 | xpassed |
| 47-CT5-97 | `test_​47_​ct5_​97_​each_​completed_​track_​is_​published_​once_​also_​after_​restart` | #929 | FR-188 | xpassed |
| 47-CT5-98 | `test_​47_​ct5_​98_​rule_​events_​never_​suppress_​statistical_​events` | #929 | FR-188, FR-251 | xpassed |
| 47-CT5-152 | `47-CT5-152 vehicle_​high_​speed_​notification_​shows_​type_​camera_​time_​and_​track @issue-904` | #904 | FR-213 | xpassed |
| 47-CT5-153 | `47-CT5-153 high_​speed_​notification_​opens_​its_​event @issue-904` | #904 | FR-213 | xpassed |
| 47-CT5-154 | `47-CT5-154 a_​repeated_​high_​speed_​event_​id_​is_​retained_​and_​notified_​once @issue-904` | #904 | FR-213 | xpassed |
| 47-CT5-155 | `47-CT5-155 high_​speed_​filter_​choice_​exists_​with_​an_​empty_​collection @issue-904` | #904 | FR-215 | xpassed |
| 47-CT5-156 | `47-CT5-156 high_​speed_​and_​camera_​filters_​show_​only_​events_​matching_​both @issue-904` | #904 | FR-215 | xpassed |
| 47-CT5-157 | `47-CT5-157 high_​speed_​with_​detector_​and_​time_​filters_​show_​only_​events_​matching_​all @issue-904` | #904 | FR-215 | xpassed |
| 47-CT5-158 | `47-CT5-158 clearing_​the_​high_​speed_​choice_​restores_​the_​combined_​result @issue-904` | #904 | FR-215 | xpassed |
| 47-CT4-114 | `test_​47_​ct4_​114_​named_​gathering_​level_​replaces_​sent_​percentile` | #883 | FR-242 | xpassed |
| 47-CT4-115 | `test_​47_​ct4_​115_​custom_​gathering_​percentile_​is_​saved_​or_​rejected` | #883 | FR-241; FR-242 | xpassed |
| 47-CT4-116 | `test_​47_​ct4_​116_​missing_​gathering_​version_​is_​422_​without_​writes` | #883 | FR-241 | xpassed |
| 47-CT4-117 | `test_​47_​ct4_​117_​stale_​gathering_​version_​is_​409_​without_​writes` | #883 | FR-241 | xpassed |
| 47-CT4-120 | `test_​47_​ct4_​120_​canonical_​payload` | #881 | FR-235; FR-236 | xpassed |
| 47-CT4-121 | `test_​47_​ct4_​121_​stable_​event_​identity` | #881 | FR-235 | xpassed |
| 47-CT4-122 | `test_​47_​ct4_​122_​separate_​producer_​files` (removed: #1214) | #881 | FR-287 | not implemented |
| 47-CT4-123 | `test_​47_​ct4_​123_​idempotent_​publication` | #881 | FR-235; FR-287 | xpassed |
| 47-CT4-124 | `test_​47_​ct4_​124_​frame_​pending_​recovery` | #881 | FR-235; FR-236 | xpassed |
| 47-CT4-125 | `test_​47_​ct4_​125_​track_​snapshot_​recovery` (removed: #1214) | #881 | FR-235; FR-287 | not implemented |
| 47-CT4-194 | `test_​47_​ct4_​194_​live_​confirmed_​group_​builds_​event` (removed: #1214) | #881 | FR-235; FR-236; FR-287 | not implemented |
| 47-CT4-195 | `test_​47_​ct4_​195_​statistical_​run_​publishes_​confirmed_​group` (removed: #1214) | #881 | FR-235; FR-236; FR-287 | not implemented |
| 47-CT4-196 | `test_​47_​ct4_​196_​statistical_​pending_​keeps_​original_​decision` (removed: #1214) | #881 | FR-235; FR-236; FR-287 | not implemented |
| 47-CT4-197 | `test_​47_​ct4_​197_​event_​time_​is_​canonical_​utc` | #881 | FR-235; FR-236 | xpassed |
| 47-CT4-156 | `test_​47_​ct4_​156_​buckets_​separate_​camera_​local_​date_​hour_​and_​group_​size` | #877 | FR-222 | xpassed |
| 47-CT4-157 | `test_​47_​ct4_​157_​bucket_​expires_​only_​after_​inclusive_​frame_​time_​boundary` | #877 | FR-222 | xpassed |
| 47-CT4-158 | `test_​47_​ct4_​158_​shorter_​window_​drops_​expired_​buckets_​without_​reset` | #877 | FR-222 | xpassed |
| 47-CT4-159 | `test_​47_​ct4_​159_​longer_​window_​keeps_​remaining_​buckets_​without_​reconstruction` | #877 | FR-222 | xpassed |
| 47-CT4-160 | `test_​47_​ct4_​160_​json_​state_​round_​trip_​retains_​buckets_​and_​replay_​position` | #877 | FR-222 | xpassed |
| 47-CT4-161 | `test_​47_​ct4_​161_​saved_​state_​contains_​only_​bounded_​aggregate_​buckets` | #877 | FR-222 | xpassed |
| 47-CT4-162 | `test_​47_​ct4_​162_​runtime_​checkpoint_​prunes_​expired_​buckets_​and_​episodes` | #877 | FR-222 | xpassed |
| 47-CT5-99 | `test_​47_​ct5_​99_​n_​min_​minus_​one_​is_​insufficient_​and_​n_​min_​is_​active` | #930 | FR-189 | xpassed |
| 47-CT5-100 | `test_​47_​ct5_​100_​readiness_​follows_​the_​given_​n_​min` | #930 | FR-189 | xpassed |
| 47-CT5-101 | `test_​47_​ct5_​101_​readiness_​ignores_​rule_​settings_​and_​enable_​switches` | #930 | FR-189 | xpassed |
| 47-CT5-102 | `test_​47_​ct5_​102_​baselines_​route_​reports_​high_​speed_​readiness_​per_​class_​and_​hour` | #930 | FR-189 | xpassed |
| 47-CT5-103 | `test_​47_​ct5_​103_​saved_​n_​min_​changes_​readiness_​without_​rebuild` | #930 | FR-189 | xpassed |
| 47-CT5-104 | `test_​47_​ct5_​104_​readiness_​uses_​high_​speed_​defaults_​without_​saved_​file` | #930 | FR-189 | xpassed |
| 47-CT5-105 | `test_​47_​ct5_​105_​camera_​without_​readable_​high_​speed_​baseline_​has_​no_​entry` | #930 | FR-189 | xpassed |
| 47-CT5-106 | `test_​47_​ct5_​106_​other_​cameras_​baseline_​and_​settings_​stay_​apart` | #930 | FR-189 | xpassed |
| 47-CT5-107 | `test_​47_​ct5_​107_​readiness_​leaves_​rule_​and_​other_​detectors_​unchanged` | #930 | FR-189 | xpassed |
| 47-CT5-108 | `47-CT5-108 high_​speed_​statistical_​view_​shows_​readiness_​per_​class_​and_​hour @issue-930` | #930 | FR-189 | xpassed |
| 47-CT5-109 | `47-CT5-109 insufficient_​baseline_​is_​not_​shown_​as_​a_​rule_​error @issue-930` | #930 | FR-189 | xpassed |
| 47-CT5-110 | `47-CT5-110 camera_​change_​and_​other_​detectors_​keep_​high_​speed_​readiness_​apart @issue-930` | #930 | FR-189 | xfailed |
| 47-CT5-111 | `47-CT5-111 no_​high_​speed_​baseline_​says_​no_​baseline_​data @issue-930` | #930 | FR-189 | xpassed |
| 47-CT5-112 | `test_​47_​ct5_​112_​high_​speed_​parameters_​route_​serves_​labels_​help_​and_​ranges` | #919 | FR-194, FR-209 | xpassed |
| 47-CT5-113 | `test_​47_​ct5_​113_​high_​speed_​help_​texts_​state_​the_​required_​facts` | #919 | FR-195 | xpassed |
| 47-CT5-114 | `47-CT5-114 high_​speed_​event_​has_​rule_​based_​and_​statistical_​views @issue-919` | #919 | FR-193 | xpassed |
| 47-CT5-115 | `47-CT5-115 saved_​settings_​of_​both_​classes_​are_​shown_​with_​units @issue-919` | #919 | FR-193 | xpassed |
| 47-CT5-116 | `47-CT5-116 without_​saved_​settings_​the_​service_​defaults_​are_​shown @issue-919` | #919 | FR-193, FR-194 | xpassed |
| 47-CT5-117 | `47-CT5-117 each_​class_​is_​saved_​on_​its_​own_​with_​the_​full_​body @issue-919` | #919 | FR-194 | xpassed |
| 47-CT5-118 | `47-CT5-118 rule_​and_​statistical_​detection_​toggle_​independently @issue-919` | #919 | FR-194 | xpassed |
| 47-CT5-119 | `47-CT5-119 choosing_​a_​method_​view_​never_​disables_​the_​other_​method @issue-919` | #919 | FR-194 | xpassed |
| 47-CT5-120 | `47-CT5-120 allowed_​boundaries_​are_​saved @issue-919` | #919 | FR-194 | xpassed |
| 47-CT5-121 | `47-CT5-121 values_​outside_​the_​ranges_​are_​blocked_​with_​a_​message @issue-919` | #919 | FR-194 | xpassed |
| 47-CT5-122 | `47-CT5-122 labels_​ranges_​and_​help_​come_​from_​the_​configuration_​service @issue-919` | #919 | FR-194, FR-195 | xpassed |
| 47-CT5-123 | `47-CT5-123 info_​buttons_​explain_​units_​perspective_​t_​speed_​and_​percentile @issue-919` | #919 | FR-195 | xpassed |
| 47-CT5-124 | `47-CT5-124 saved_​values_​are_​shown_​again_​after_​reload @issue-919` | #919 | FR-193 | xpassed |
| 47-CT5-125 | `47-CT5-125 delete_​rule_​removes_​high_​speed_​for_​this_​camera_​only @issue-919` | #919 | FR-193 | xpassed |
| 47-CT5-126 | `47-CT5-126 clear_​all_​rules_​includes_​high_​speed @issue-919` | #919 | FR-193 | xpassed |
| 47-CT5-127 | `47-CT5-127 event_​list_​shows_​the_​high_​speed_​rule_​state @issue-919` | #919 | FR-193 | xpassed |
| 47-CT5-128 | `47-CT5-128 unsaved_​changes_​ask_​before_​switching_​event_​detector_​or_​camera @issue-919` | #919 | FR-193 | xpassed |
| 47-CT5-129 | `47-CT5-129 held_​save_​shows_​saving_​and_​no_​success_​until_​the_​answer @issue-903` | #903 | FR-211 | xpassed |
| 47-CT5-130 | `47-CT5-130 a_​second_​click_​while_​saving_​sends_​no_​second_​put @issue-903` | #903 | FR-211 | xpassed |
| 47-CT5-131 | `47-CT5-131 success_​follows_​the_​answer_​and_​the_​next_​save_​uses_​its_​version @issue-903` | #903 | FR-211 | xpassed |
| 47-CT5-132 | `47-CT5-132 an_​answer_​for_​an_​older_​draft_​shows_​no_​success @issue-903` | #903 | FR-211 | xpassed |
| 47-CT5-133 | `47-CT5-133 field_​errors_​are_​shown_​at_​their_​class_​and_​field_​and_​values_​are_​kept @issue-903` | #903 | FR-211 | xpassed |
| 47-CT5-134 | `47-CT5-134 server_​error_​keeps_​the_​values_​and_​allows_​a_​retry @issue-903` | #903 | FR-211 | xpassed |
| 47-CT5-135 | `47-CT5-135 network_​failure_​keeps_​the_​values_​and_​shows_​an_​error @issue-903` | #903 | FR-211 | xpassed |
| 47-CT5-136 | `47-CT5-136 version_​conflict_​is_​explained_​and_​nothing_​is_​overwritten @issue-903` | #903 | FR-211 | xpassed |
| 47-CT5-137 | `47-CT5-137 reload_​after_​a_​conflict_​shows_​the_​saved_​settings_​and_​saves_​their_​version @issue-903` | #903 | FR-211 | xpassed |
| 47-CT5-138 | `47-CT5-138 statistical_​view_​gives_​the_​same_​save_​feedback @issue-903` | #903 | FR-211 | xpassed |
| 47-CT5-139 | `test_​47_​ct5_​139_​new_​version_​clears_​pending_​of_​changed_​class_​on_​next_​frame` | #902 | FR-210, FR-186 | xpassed |
| 47-CT5-140 | `test_​47_​ct5_​140_​version_​change_​keeps_​active_​episode_​and_​published_​events` | #902 | FR-210, FR-191 | xpassed |
| 47-CT5-141 | `test_​47_​ct5_​141_​restored_​state_​applies_​a_​later_​version_​change` | #902 | FR-210, FR-186 | xpassed |
| 47-CT5-142 | `test_​47_​ct5_​142_​rule_​limit_​and_​switch_​changes_​keep_​the_​baseline` | #902 | FR-210, FR-187 | xpassed |
| 47-CT5-143 | `test_​47_​ct5_​143_​t_​speed_​change_​invalidates_​only_​that_​class` | #902 | FR-210, FR-187 | xpassed |
| 47-CT5-144 | `test_​47_​ct5_​144_​timezone_​or_​speed_​definition_​change_​invalidates_​both_​classes` | #902 | FR-210, FR-185, FR-187 | xpassed |
| 47-CT5-145 | `test_​47_​ct5_​145_​vehicle_​class_​grouping_​change_​invalidates_​vehicle_​only` | #902 | FR-210, FR-187 | xpassed |
| 47-CT5-146 | `test_​47_​ct5_​146_​percentile_​change_​reuses_​samples_​and_​recalculates_​thresholds` | #902 | FR-210, FR-187 | xpassed |
| 47-CT5-147 | `test_​47_​ct5_​147_​n_​min_​change_​reuses_​samples_​and_​recalculates_​readiness` | #902 | FR-210, FR-189 | xpassed |
| 47-CT5-148 | `test_​47_​ct5_​148_​runtime_​applies_​a_​saved_​version_​on_​its_​next_​step` | #902 | FR-210, FR-186 | xpassed |
| 47-CT5-149 | `test_​47_​ct5_​149_​no_​statistical_​event_​while_​the_​baseline_​is_​incompatible` | #902 | FR-210, FR-188 | xpassed |
| 47-CT5-150 | `test_​47_​ct5_​150_​rebuilt_​baseline_​from_​completed_​tracks_​is_​used_​after_​the_​change` | #902 | FR-210, FR-187, FR-188 | xpassed |
| 47-CT5-151 | `test_​47_​ct5_​151_​n_​min_​and_​percentile_​changes_​reuse_​the_​saved_​samples` | #902 | FR-210, FR-188, FR-189 | xpassed |
| 47-CT1-134 | `test_​47_​ct1_​134_​receiver_​and_​frame_​detectors_​run_​in_​the_​app_​pod` | #711 | FR-183; IF-008; SC-011; SC-012 | xpassed |
| 47-CT1-135 | `test_​47_​ct1_​135_​upload_​folders_​and_​mounts` | #711 | FR-183; IF-008; SC-011; SC-012 | xpassed |
| 47-CT1-136 | `test_​47_​ct1_​136_​uplink_​location_​has_​its_​own_​password` | #711 | FR-183; IF-008; SC-011; SC-012 | xpassed |
| 47-CT1-137 | `test_​47_​ct1_​137_​every_​app_​container_​sets_​ephemeral_​storage` | #711 | FR-183; IF-008; SC-011; SC-012 | xpassed |
| 47-CT1-138 | `test_​47_​ct1_​138_​memory_​requests_​stay_​within_​the_​quota` | #711 | FR-183; IF-008; SC-011; SC-012 | xpassed |
| 47-CT1-139 | `test_​47_​ct1_​139_​no_​egress_​and_​only_​the_​proxy_​port_​is_​admitted` | #711 | FR-183; IF-008; SC-011; SC-012 | xpassed |
| 47-CT1-140 | `test_​47_​ct1_​140_​deploy_​makes_​the_​uplink_​password_​secret` | #711 | FR-183; IF-008; SC-011; SC-012 | xpassed |
| 47-CT1-141 | `test_​47_​ct1_​141_​apply_​needs_​the_​uplink_​password` | #711 | FR-183; IF-008; SC-011; SC-012 | xpassed |
| 47-CT1-142 | `test_​47_​ct1_​142_​the_​uplink_​password_​file_​needs_​salted_​hashes` | #711 | FR-183; IF-008; SC-011; SC-012 | xpassed |
| 47-CT1-143 | `test_​47_​ct1_​143_​the_​render_​needs_​the_​four_​current_​secrets` | #711 | FR-183; IF-008; SC-011; SC-012 | xpassed |
| 47-CT1-144 | `test_​47_​ct1_​144_​cleanup_​keeps_​the_​current_​uplink_​secret` | #711 | FR-183; IF-008; SC-011; SC-012 | xpassed |
| 47-CT1-145 | `test_​47_​ct1_​145_​the_​deploy_​checks_​that_​uplink_​asks_​for_​its_​own_​password` | #711 | FR-183; IF-008; SC-011; SC-012 | xpassed |
| 47-CT1-125 | `test_​47_​ct1_​125_​deleted_​event_​leaves_​every_​route` | #949 | SC-013; SC-012; FR-008; FR-052 | xpassed |
| 47-CT1-126 | `test_​47_​ct1_​126_​deletion_​removes_​the_​clip_​and_​image` | #949 | SC-013; SC-012; FR-008; FR-052 | xpassed |
| 47-CT1-127 | `test_​47_​ct1_​127_​deleted_​or_​unknown_​event_​is_​404` | #949 | SC-013; SC-012; FR-008; FR-052 | xpassed |
| 47-CT1-128 | `test_​47_​ct1_​128_​reload_​does_​not_​bring_​a_​deleted_​event_​back` | #949 | SC-013; SC-012; FR-008; FR-052 | xpassed |
| 47-CT1-129 | `test_​47_​ct1_​129_​clip_​service_​skips_​a_​deleted_​pending_​event` | #949 | SC-013; SC-012; FR-008; FR-052 | xpassed |
| 47-CT1-130 | `test_​47_​ct1_​130_​clip_​service_​reads_​no_​deleted_​event` | #949 | SC-013; SC-012; FR-008; FR-052 | xpassed |
| 47-CT1-131 | `47-CT1-131 delete_​asks_​in_​the_​page_​and_​cancel_​keeps_​the_​event @issue-949` | #949 | SC-013; SC-012; FR-008; FR-052 | xpassed |
| 47-CT1-132 | `47-CT1-132 confirmed_​delete_​removes_​the_​event_​and_​closes_​the_​panel @issue-949` | #949 | SC-013; SC-012; FR-008; FR-052 | xpassed |
| 47-CT1-133 | `47-CT1-133 a_​failed_​delete_​keeps_​the_​event_​and_​says_​why @issue-949` | #949 | SC-013; SC-012; FR-008; FR-052 | xpassed |
| 47-CT2-104 | `test_​47_​ct2_​104_​the_​scenario_​gives_​two_​events_​on_​camera_​1_​only` | #849 | FR-252; FR-258; FR-259; FR-260 | xpassed |
| 47-CT2-105 | `test_​47_​ct2_​105_​the_​loader_​stores_​both_​and_​get_​events_​returns_​them` | #849 | FR-260 | xpassed |
| 47-CT2-106 | `test_​47_​ct2_​106_​a_​restart_​mid_​scenario_​gives_​the_​same_​two_​events` | #849 | FR-286; FR-258; FR-259 | xpassed |
| 47-CT2-107 | `test_​47_​ct2_​107_​ready_​counts_​the_​samples_​before_​the_​observation` | #842 | FR-256 | xpassed |
| 47-CT2-108 | `test_​47_​ct2_​108_​old_​file_​answers_​as_​no_​saved_​file` | #851 | FR-285 | xpassed |
| 47-CT2-109 | `test_​47_​ct2_​109_​save_​after_​404_​replaces_​old_​file` | #851 | FR-285 | xpassed |
| 47-CT2-110 | `test_​47_​ct2_​110_​other_​cameras_​and_​rule_​types_​unaffected` | #851 | FR-285 | xpassed |
| 47-CT2-111 | `test_​47_​ct2_​111_​old_​file_​gives_​no_​events_​and_​one_​log` (removed: #1239 moves Tailgating to frames; see 49-CT2-1 to 49-CT2-12) | #851 | FR-285 | not implemented |
| 47-CT2-112 | `test_​47_​ct2_​112_​detects_​after_​valid_​save` (removed: #1239 moves Tailgating to frames; see 49-CT2-1 to 49-CT2-12) | #851 | FR-285 | not implemented |
| 47-CT2-113 | `test_​47_​ct2_​113_​other_​cameras_​and_​rule_​types_​unaffected` (removed: #1239 moves Tailgating to frames; see 49-CT2-1 to 49-CT2-12) | #851 | FR-285 | not implemented |
| 47-CT2-114 | `47-CT2-114 passage_​notification_​shows_​camera_​time_​and_​interval @issue-857` | #857 | FR-136 (#461); US-020 | xpassed |
| 47-CT2-115 | `47-CT2-115 interval_​shows_​one_​decimal @issue-857` | #857 | FR-136 (#461); US-020 | xpassed |
| 47-CT2-116 | `47-CT2-116 passage_​notification_​shows_​no_​min_​distance_​or_​leader @issue-857` | #857 | FR-136 (#461); US-020 | xpassed |
| 47-CT2-117 | `47-CT2-117 old_​tailgating_​event_​shows_​no_​interval_​and_​no_​error @issue-857` | #857 | FR-136 (#461); US-020 | xpassed |
| 47-CT2-118 | `47-CT2-118 proximity_​and_​wrong_​way_​unchanged_​beside_​passage_​tailgating @issue-857` | #857 | FR-136 (#461); FR-137 (#462, archived); US-020; US-021 | xpassed |
| 47-CT2-119 | `test_​47_​ct2_​119_​watcher_​gives_​the_​expected_​tailgating_​events` (removed: #1239 moves Tailgating to frames; see 49-CT2-1 to 49-CT2-12) | #858 | FR-124; FR-125; FR-126; FR-285 | not implemented |
| 47-CT2-120 | `test_​47_​ct2_​120_​loader_​stores_​the_​events_​and_​get_​events_​returns_​them` (removed: #1239 moves Tailgating to frames; see 49-CT2-1 to 49-CT2-12) | #858 | FR-126 | not implemented |
| 47-QA-1 | `test_​47_​qa_​1_​metrics_​keep_​group_​wt_​and_​explanations` | #1073 | NFR-001; NFR-002; NFR-004 (#1073): nightly display | xpassed |
| 47-QA-2 | `test_​47_​qa_​2_​history_​adds_​tonight_​and_​keeps_​sixty_​nights` | #1073 | NFR-001; NFR-002; NFR-004 (#1073): nightly display | xpassed |
| 47-QA-3 | `test_​47_​qa_​3_​unusable_​history_​is_​dropped_​but_​the_​night_​kept` | #1073 | NFR-001; NFR-002; NFR-004 (#1073): nightly display | xpassed |
| 47-QA-4 | `test_​47_​qa_​4_​nightly_​history_​grows_​and_​is_​carried_​forward` | #1073 | NFR-001; NFR-002; NFR-004 (#1073): nightly display | xpassed |
| 47-QA-5 | `47-QA-5 nightly_​rows_​show_​one_​line_​per_​nfr_​and_​hide_​the_​smoke_​measure @issue-1073` | #1073 | NFR-001; NFR-002; NFR-004 (#1073): nightly display | xpassed |
| 47-QA-6 | `47-QA-6 nightly_​details_​open_​the_​table_​with_​trend_​only_​and_​info_​texts @issue-1073` | #1073 | NFR-001; NFR-002; NFR-004 (#1073): nightly display | xpassed |
| 47-QA-7 | `47-QA-7 nightly_​chart_​shows_​each_​night_​on_​hover_​and_​keyboard @issue-1073` | #1073 | NFR-001; NFR-002; NFR-004 (#1073): nightly display | xpassed |
| 47-QA-8 | `test_​47_​qa_​8_​more_​than_​sixty_​nights_​is_​dropped_​but_​the_​night_​kept` | #1073 | NFR-001; NFR-002; NFR-004 (#1073): nightly display | xpassed |
| 47-CT2-121 | `test_​47_​ct2_​121_​defaults_​file_​holds_​the_​four_​values` | #1075 | FR-296 (#986) | xpassed |
| 47-CT2-122 | `test_​47_​ct2_​122_​defaults_​file_​follows_​the_​settings_​convention` | #1075 | FR-296 (#986) | xpassed |
| 47-CT2-123 | `test_​47_​ct2_​123_​a_​human_​track_​sets_​the_​flag_​of_​its_​local_​date_​hour` | #1076 | FR-289 (#979) | xpassed |
| 47-CT2-124 | `test_​47_​ct2_​124_​an_​earlier_​human_​track_​sets_​the_​flag` | #1076 | FR-289 (#979) | xpassed |
| 47-CT2-125 | `test_​47_​ct2_​125_​a_​flagged_​hour_​with_​low_​coverage_​is_​observed` | #1076 | FR-289 (#979) | xpassed |
| 47-CT2-126 | `test_​47_​ct2_​126_​an_​unflagged_​hour_​needs_​the_​minimum_​coverage` | #1076 | FR-289 (#979) | xpassed |
| 47-CT2-127 | `test_​47_​ct2_​127_​a_​date_​hour_​completes_​on_​a_​later_​hour_​frame` | #1076 | FR-289 (#979) | xpassed |
| 47-CT2-128 | `test_​47_​ct2_​128_​a_​rejected_​frame_​sets_​no_​flag` | #1076 | FR-289 (#979) | xpassed |
| 47-CT2-129 | `test_​47_​ct2_​129_​the_​skipped_​dst_​hour_​has_​no_​date_​hour` | #1076 | FR-289 (#979) | xpassed |
| 47-CT2-130 | `test_​47_​ct2_​130_​both_​folds_​of_​the_​repeated_​hour_​are_​one_​date_​hour` | #1076 | FR-289 (#979) | xpassed |
| 47-CT2-131 | `test_​47_​ct2_​131_​all_​date_​hours_​are_​kept` | #1076 | FR-289 (#979) | xpassed |
| 47-CT2-132 | `test_​47_​ct2_​132_​six_​prior_​dates_​suppress_​and_​report_​not_​ready` | #1077 | FR-290 (#980) | xpassed |
| 47-CT2-133 | `test_​47_​ct2_​133_​seven_​prior_​dates_​report_​ready` | #1077 | FR-290 (#980) | xpassed |
| 47-CT2-134 | `test_​47_​ct2_​134_​n_​follows_​the_​current_​local_​hour` | #1077 | FR-290 (#980) | xpassed |
| 47-CT2-135 | `test_​47_​ct2_​135_​time_​zone_​change_​starts_​a_​new_​baseline` | #1077 | FR-290 (#980) | xpassed |
| 47-CT2-136 | `test_​47_​ct2_​136_​camera_​without_​copy_​has_​no_​entry` | #1077 | FR-290 (#980) | xpassed |
| 47-CT2-137 | `test_​47_​ct2_​137_​detector_​writes_​the_​copy_​and_​never_​reads_​it` | #1077 | FR-290 (#980) | xpassed |
| 47-CT2-138 | `test_​47_​ct2_​138_​other_​entries_​and_​errors_​unchanged` | #1077 | FR-290 (#980) | xpassed |
| 47-CT2-139 | `test_​47_​ct2_​139_​the_​presence_​share_​decides_​the_​event` | #1078 | FR-291 (#981) | xpassed |
| 47-CT2-140 | `test_​47_​ct2_​140_​unobserved_​prior_​dates_​do_​not_​count` | #1078 | FR-291 (#981) | xpassed |
| 47-CT2-141 | `test_​47_​ct2_​141_​the_​first_​human_​frame_​generates_​one_​event` | #1078 | FR-291 (#981) | xpassed |
| 47-CT2-142 | `test_​47_​ct2_​142_​the_​event_​waits_​for_​the_​frame_​that_​identifies_​a_​human` | #1078 | FR-291 (#981) | xpassed |
| 47-CT2-143 | `test_​47_​ct2_​143_​several_​human_​tracks_​in_​one_​frame_​give_​one_​event` | #1078 | FR-291 (#981) | xpassed |
| 47-CT2-144 | `test_​47_​ct2_​144_​todays_​coverage_​does_​not_​count` | #1078 | FR-291 (#981) | xpassed |
| 47-CT2-145 | `test_​47_​ct2_​145_​the_​event_​stands_​when_​its_​interval_​is_​unavailable` | #1078 | FR-291 (#981) | xpassed |
| 47-CT2-146 | `test_​47_​ct2_​146_​a_​track_​from_​an_​earlier_​hour_​does_​not_​trigger` | #1078 | FR-291 (#981) | xpassed |
| 47-CT2-147 | `test_​47_​ct2_​147_​an_​interval_​without_​a_​sample_​adds_​no_​coverage` | #1079 | FR-292 (#982) | xpassed |
| 47-CT2-148 | `test_​47_​ct2_​148_​a_​gap_​across_​a_​boundary_​makes_​both_​intervals_​unavailable` | #1079 | FR-292 (#982) | xpassed |
| 47-CT2-149 | `test_​47_​ct2_​149_​the_​example_​gap_​makes_​two_​intervals_​unavailable` | #1079 | FR-292 (#982) | xpassed |
| 47-CT2-150 | `test_​47_​ct2_​150_​a_​rejected_​frame_​counts_​as_​no_​frame` | #1079 | FR-292 (#982) | xpassed |
| 47-CT2-151 | `test_​47_​ct2_​151_​a_​gap_​of_​exactly_​5_​s_​keeps_​the_​interval` | #1079 | FR-292 (#982) | xpassed |
| 47-CT2-152 | `test_​47_​ct2_​152_​a_​gap_​keeps_​the_​human_​presence_​flag` | #1079 | FR-292 (#982) | xpassed |
| 47-CT2-153 | `test_​47_​ct2_​153_​a_​gap_​does_​not_​end_​an_​active_​visit` | #1079 | FR-292 (#982) | xpassed |
| 47-CT2-154 | `test_​47_​ct2_​154_​an_​unavailable_​interval_​does_​not_​rearm` | #1079 | FR-292 (#982) | xpassed |
| 47-CT2-155 | `test_​47_​ct2_​155_​after_​a_​gap_​the_​first_​sighting_​alerts_​at_​once` | #1079 | FR-292 (#982) | xpassed |
| 47-CT2-156 | `test_​47_​ct2_​156_​a_​continuing_​track_​gives_​no_​further_​event` | #1080 | FR-293 (#983) | xpassed |
| 47-CT2-157 | `test_​47_​ct2_​157_​an_​empty_​healthy_​interval_​rearms` | #1080 | FR-293 (#983) | xpassed |
| 47-CT2-158 | `test_​47_​ct2_​158_​a_​track_​human_​earlier_​keeps_​the_​sample_​occupied` | #1080 | FR-293 (#983) | xpassed |
| 47-CT2-159 | `test_​47_​ct2_​159_​an_​interval_​without_​a_​sample_​or_​unavailable_​does_​not_​rearm` | #1080 | FR-293 (#983) | xpassed |
| 47-CT2-160 | `test_​47_​ct2_​160_​the_​interval_​closes_​before_​its_​end_​frame_​is_​evaluated` | #1080 | FR-293 (#983) | xpassed |
| 47-CT2-161 | `test_​47_​ct2_​161_​a_​sighting_​before_​the_​close_​belongs_​to_​the_​visit` | #1080 | FR-293 (#983) | xpassed |
| 47-CT2-162 | `test_​47_​ct2_​162_​dead_​zone_​registers_​and_​owns_​its_​event_​file` | #1081 | FR-294 (#984) | xpassed |
| 47-CT2-163 | `test_​47_​ct2_​163_​one_​event_​line_​in_​the_​shared_​format` | #1081 | FR-294 (#984) | xpassed |
| 47-CT2-164 | `test_​47_​ct2_​164_​the_​event_​names_​every_​human_​track_​in_​the_​frame` | #1081 | FR-294 (#984) | xpassed |
| 47-CT2-165 | `test_​47_​ct2_​165_​the_​anomaly_​gives_​the_​share_​as_​a_​fraction` | #1081 | FR-294 (#984) | xpassed |
| 47-CT3-138 | `test_​47_​ct3_​138_​reported_​carries_​bag_​stays_​true` | #1007 | FR-334 (#989) | xpassed |
| 47-CT3-139 | `test_​47_​ct3_​139_​omitted_​carries_​bag_​becomes_​null` | #1007 | FR-334 (#989) | xpassed |
| 47-CT3-140 | `test_​47_​ct3_​140_​frame_​keeps_​schema_​version_​and_​existing_​fields` | #1007 | FR-334 (#989) | xpassed |

## Week 48

| W-T ID | Test | Issue | Requirement | Status |
|---------|------------------------------------------|----------|---------------------|-----------------|
| 48-CT3-42 | `test_​48_​ct3_​42_​invalid_​carries_​bag_​type_​rejects_​frame` | #1007 | FR-334 (#989) | xpassed |
| 48-CT3-1 | `test_​48_​ct3_​1_​defaults_​file_​holds_​the_​eight_​values` | #1008 | FR-344 (#999) | xpassed |
| 48-CT3-2 | `test_​48_​ct3_​2_​checked_​rule_​accepts_​the_​defaults` | #1008 | FR-344 (#999) | xpassed |
| 48-CT3-3 | `test_​48_​ct3_​3_​checked_​rule_​enforces_​the_​ranges` | #1008 | FR-344 (#999) | xpassed |
| 48-CT3-4 | `test_​48_​ct3_​4_​no_​per_​camera_​configuration` | #1008 | FR-344 (#999) | xpassed |
| 48-CT3-5 | `test_​48_​ct3_​5_​configuration_​returns_​the_​eight_​values` | #1008 | FR-344 (#999) | xpassed |
| 48-CT3-6 | `test_​48_​ct3_​6_​missing_​defaults_​file_​stops_​the_​rule` | #1008 | FR-344 (#999) | xpassed |
| 48-CT3-7 | `test_​48_​ct3_​7_​missing_​setting_​stops_​the_​rule` | #1008 | FR-344 (#999) | xpassed |
| 48-CT3-8 | `test_​48_​ct3_​8_​invalid_​default_​stops_​the_​rule` | #1008 | FR-344 (#999) | xpassed |
| 48-CT4-1 | `test_​48_​ct4_​1_​gathering_​metadata_​has_​operator_​copy` | #1005 | FR-244 (#786) | xpassed |
| 48-CT4-2 | `test_​48_​ct4_​2_​gathering_​enable_​saves_​and_​reloads` | #1005 | FR-244 (#786) | xpassed |
| 48-CT4-3 | `test_​48_​ct4_​3_​gathering_​radius_​uses_​normalized_​draft_​geometry` | #1005 | FR-244 (#786) | xpassed |
| 48-CT4-4 | `test_​48_​ct4_​4_​gathering_​radius_​handles_​preview_​states` | #1005 | FR-244 (#786) | xpassed |
| 48-CT4-5 | `test_​48_​ct4_​5_​gathering_​sensitivity_​shows_​api_​help` | #1005 | FR-244 (#786) | xpassed |
| 48-CT4-6 | `test_​48_​ct4_​6_​gathering_​can_​return_​from_​preset_​to_​custom` | #1005 | FR-244 (#786) | xpassed |
| 48-CT3-9 | `test_​48_​ct3_​9_​runtime_​discovers_​the_​bag_​handover_​adapter` | #1011 | FR-347 (#1002) | xpassed |
| 48-CT3-10 | `test_​48_​ct3_​10_​every_​frame_​of_​every_​camera_​reaches_​the_​rule` | #1011 | FR-347 (#1002) | xpassed |
| 48-CT3-11 | `test_​48_​ct3_​11_​result_​is_​published_​on_​the_​completing_​frame` | #1011 | FR-347 (#1002) | xpassed |
| 48-CT3-12 | `test_​48_​ct3_​12_​restart_​restores_​the_​committed_​state` | #1011 | FR-345 (#1000) | xpassed |
| 48-CT3-13 | `test_​48_​ct3_​13_​reset_​clears_​only_​that_​camera` | #1011 | FR-345 (#1000) | xpassed |
| 48-CT3-14 | `test_​48_​ct3_​14_​state_​round_​trips_​through_​json` | #1011 | FR-345 (#1000) | xpassed |
| 48-CT3-15 | `test_​48_​ct3_​15_​latch_​at_​first_​qualifying_​human_​detection` | #1009 | FR-335 (#990) | xpassed |
| 48-CT3-16 | `test_​48_​ct3_​16_​possession_​needs_​five_​reports_​within_​two_​seconds` | #1009 | FR-336 (#991) | xpassed |
| 48-CT3-17 | `test_​48_​ct3_​17_​track_​ends_​on_​track_​ended_​or_​gap` | #1009 | FR-339 (#994) | xpassed |
| 48-CT4-7 | `test_​48_​ct4_​7_​minimum_​two_​keeps_​the_​initial_​trio_​size` | #1006 | FR-218 (#760) | xpassed |
| 48-CT4-8 | `test_​48_​ct4_​8_​growth_​enriches_​the_​original_​event` | #1006 | FR-234, FR-236 | xfailed |
| 48-CT4-9 | `test_​48_​ct4_​9_​transient_​and_​duplicate_​members_​do_​not_​enlarge_​event` | #1006 | FR-218 (#760), FR-234 | xpassed |
| 48-CT4-10 | `test_​48_​ct4_​10_​expired_​episode_​and_​other_​camera_​have_​their_​own_​event` | #1006 | FR-218 (#760), FR-234 | xpassed |
| 48-CT4-11 | `test_​48_​ct4_​11_​replayed_​and_​delayed_​growth_​preserves_​one_​event` | #1006 | FR-236, FR-246 | xfailed |
| 48-CT4-12 | `test_​48_​ct4_​12_​gathering_​growth_​reopens_​one_​event_​with_​persisted_​maximum` | #1006 | None in the specification (growth, #1006) | xfailed |
| 48-CT3-18 | `test_​48_​ct3_​18_​receiver_​gains_​and_​giver_​loses` | #1009 | FR-338 (#993), FR-339 (#994) | xpassed |
| 48-CT3-19 | `test_​48_​ct3_​19_​giver_​leaving_​after_​minimum_​time_​seen_​loses` | #1009 | FR-339 (#994) | xpassed |
| 48-CT3-20 | `test_​48_​ct3_​20_​loss_​needs_​the_​no_​bag_​time` | #1009 | FR-339 (#994) | xpassed |
| 48-CT3-21 | `test_​48_​ct3_​21_​no_​gain_​or_​loss_​without_​a_​change` | #1009 | FR-338 (#993), FR-339 (#994) | xpassed |
| 48-CT3-22 | `test_​48_​ct3_​22_​receiver_​with_​bag_​on_​entry_​does_​not_​gain` | #1009 | FR-338 (#993) | xpassed |
| 48-CT3-23 | `test_​48_​ct3_​23_​gain_​counts_​only_​within_​handover_​window` | #1009 | FR-338 (#993) | xpassed |
| 48-CT3-24 | `test_​48_​ct3_​24_​occlusion_​then_​fresh_​report_​is_​no_​loss` | #1009 | FR-339 (#994) | xpassed |
| 48-CT1-1 | `48-CT1-1 a_​click_​outside_​or_​esc_​closes_​the_​system_​status_​panel @issue-837` | #837 | FR-049; FR-020 | xpassed |
| 48-CT3-34 | `test_​48_​ct3_​34_​event_​has_​every_​agreed_​field` | #1013 | FR-343 (#998), FR-342 (#997) | xpassed |
| 48-CT3-35 | `test_​48_​ct3_​35_​config_​version_​is_​the_​defaults_​hash` | #1013 | FR-343 (#998) | xpassed |
| 48-CT3-36 | `test_​48_​ct3_​36_​event_​id_​is_​stable_​on_​replay_​and_​follows_​config_​version` | #1013 | FR-343 (#998) | xpassed |
| 48-CT3-37 | `test_​48_​ct3_​37_​one_​event_​per_​gain_​over_​a_​long_​meeting` | #1013 | FR-341 (#996) | xpassed |
| 48-CT3-38 | `test_​48_​ct3_​38_​reset_​keeps_​the_​emitted_​handover` | #1013 | FR-341 (#996) | xpassed |
| 48-CT3-39 | `test_​48_​ct3_​39_​restored_​checkpoint_​keeps_​the_​emitted_​handover` | #1013 | FR-341 (#996) | xpassed |
| 48-CT3-40 | `test_​48_​ct3_​40_​dispatcher_​publishes_​one_​complete_​handover` | #1013 | FR-343 (#998), FR-342 (#997) | xpassed |
| 48-CT3-41 | `test_​48_​ct3_​41_​replayed_​handover_​is_​not_​published_​again` | #1013 | FR-341 (#996) | xpassed |
| 48-CT4-13 | `test_​48_​ct4_​13_​learning_​defaults_​on_​with_​parameter_​metadata` | #1014 | FR-240 (#782), FR-244 | xpassed |
| 48-CT4-14 | `test_​48_​ct4_​14_​learning_​flag_​validation_​and_​versioned_​save` | #1014 | FR-240 (#782), FR-243 | xpassed |
| 48-CT4-15 | `test_​48_​ct4_​15_​frozen_​camera_​requires_​reenabling_​to_​change_​definition` | #1014 | FR-240 (#782), FR-243 | xpassed |
| 48-CT4-16 | `test_​48_​ct4_​16_​learning_​and_​detection_​are_​independent` | #1014 | FR-240 (#782), FR-243 | xpassed |
| 48-CT4-17 | `test_​48_​ct4_​17_​baseline_​stays_​frozen_​across_​expiry_​and_​restart` | #1014 | FR-240 (#782), FR-243 | xpassed |
| 48-CT4-18 | `test_​48_​ct4_​18_​insufficient_​frozen_​baseline_​blocks_​publication` | #1014 | FR-240 (#782), FR-245 | xpassed |
| 48-CT4-19 | `test_​48_​ct4_​19_​reenabling_​learning_​resumes_​only_​after_​activation` | #1014 | FR-240 (#782), FR-243 | xpassed |
| 48-CT4-20 | `test_​48_​ct4_​20_​pending_​rebuild_​cannot_​replace_​a_​frozen_​track_​baseline` (removed: #1214) | #1014 | FR-240 (#782), FR-243 | not implemented |
| 48-CT4-21 | `test_​48_​ct4_​21_​gathering_​learning_​save_​and_​camera_​readback` | #1014 | FR-240 (#782), FR-244, FR-245 | xpassed |
| 48-CT4-22 | `test_​48_​ct4_​22_​gathering_​learning_​locks_​and_​unlocks_​only_​baseline_​settings` | #1014 | FR-240 (#782), FR-244 | xpassed |
| 48-CT4-23 | `test_​48_​ct4_​23_​overlapping_​humans` (removed: #1221) | #1128 | FR-298 | not implemented |
| 48-CT4-24 | `test_​48_​ct4_​24_​last_​position_​in_​internal_​gap` (removed: #1221) | #1128 | FR-299 | not implemented |
| 48-CT4-25 | `test_​48_​ct4_​25_​pairing_​refill_​after_​restart` (removed: #1292 removes Statistical Tailgating) | #1128 | FR-298 | not implemented |
| 48-CT4-26 | `test_​48_​ct4_​26_​fixed_​origin_​and_​membership` | #1129 | FR-300, FR-365 | xpassed |
| 48-CT4-27 | `test_​48_​ct4_​27_​minimum_​intact_​duration` | #1129 | FR-365, FR-366 | xpassed |
| 48-CT4-28 | `test_​48_​ct4_​28_​judged_​once_​at_​record_​time_​boundary` (removed: #1221) | #1129 | FR-298, FR-304 | not implemented |
| 48-CT4-29 | `test_​48_​ct4_​29_​clipped_​speed_​windows` | #1130 | FR-297, FR-367, FR-368 | xpassed |
| 48-CT4-30 | `test_​48_​ct4_​30_​gap_​and_​aspect_​ratio` | #1130 | FR-297, FR-333 | xpassed |
| 48-CT4-31 | `test_​48_​ct4_​31_​outward_​motion_​and_​speed_​increase` (removed: #1221) | #1130 | FR-301, FR-369 | not implemented |
| 48-CT4-32 | `test_​48_​ct4_​32_​each_​judged_​candidate_​is_​learned` (removed: #1221) | #1131 | FR-302, FR-305 | not implemented |
| 48-CT4-33 | `test_​48_​ct4_​33_​origin_​hour_​and_​camera_​baseline` (removed: #1221) | #1131 | FR-305 | not implemented |
| 48-CT4-34 | `test_​48_​ct4_​34_​midrank_​and_​inclusive_​cutoffs` | #1132 | FR-306, FR-307 | xpassed |
| 48-CT4-35 | `test_​48_​ct4_​35_​matching_​ready_​baseline_​and_​enablement` | #1132 | FR-306, FR-308, FR-310 | xpassed |
| 48-CT4-36 | `test_​48_​ct4_​36_​score_​before_​learning_​own_​value` (removed: #1221) | #1132 | FR-305, FR-306, FR-307 | not implemented |
| 48-CT4-37 | `test_​48_​ct4_​37_​only_​reported_​nearby_​origins_​suppress` | #1133 | FR-311 | xpassed |
| 48-CT4-38 | `test_​48_​ct4_​38_​reported_​origins_​restore_​with_​cursor` (removed: #1221) | #1133 | FR-316 | not implemented |
| 48-CT4-39 | `test_​48_​ct4_​39_​canonical_​group_​evidence` | #1134 | FR-313, FR-314 | xpassed |
| 48-CT4-40 | `test_​48_​ct4_​40_​stable_​event_​id_​and_​representative` | #1134 | FR-312, FR-313 | xpassed |
| 48-CT4-41 | `test_​48_​ct4_​41_​append_​only_​publication_​on_​replay` (removed: #1221) | #1134 | FR-314 | not implemented |
| 48-CT4-42 | `test_​48_​ct4_​42_​records_​survive_​media_​pruning` (removed: #1221) | #1135 | FR-315 (archived) | not implemented |
| 48-CT4-43 | `test_​48_​ct4_​43_​rebuild_​consumes_​retained_​records` (removed: #1221) | #1135 | FR-315 (archived) | not implemented |
| 48-CT4-87 | `test_​48_​ct4_​87_​rebuild_​matches_​live_​learning_​without_​changing_​records` (removed: #1221) | #1135 | FR-315 (archived) | not implemented |
| 48-CT4-44 | `test_​48_​ct4_​44_​settings_​activate_​on_​next_​record` (removed: #1221) | #1136 | FR-323 | not implemented |
| 48-CT4-45 | `test_​48_​ct4_​45_​definition_​change_​rebuilds_​from_​records` (removed: #1221) | #1136 | FR-324 | not implemented |
| 48-CT4-46 | `test_​48_​ct4_​46_​replay_​preserves_​activation_​history_​and_​events` (removed: #1221) | #1136 | FR-323, FR-324 | not implemented |
| 48-CT4-47 | `test_​48_​ct4_​47_​readiness_​uses_​camera_​hour_​and_​minimum` (removed: #1221) | #1137 | FR-309 | not implemented |
| 48-CT4-48 | `test_​48_​ct4_​48_​readiness_​updates_​in_​statistics_​ui` | #1137 | FR-326 | xpassed |
| 48-CT4-49 | `test_​48_​ct4_​49_​produced_​event_​reaches_​detail_​and_​feed` | #1138 | FR-327 | xpassed |
| 48-CT4-50 | `test_​48_​ct4_​50_​expired_​media_​preserves_​scatter_​evidence` (removed: replaced by 48-CT4-150) | #1138 | FR-327 | xpassed |
| 48-CT4-88 | `test_​48_​ct4_​88_​groups_​sharing_​smallest_​member_​stay_​separate` | #1138 | FR-327 | xpassed |
| 48-CT4-51 | `test_​48_​ct4_​51_​notification_​shows_​camera_​and_​event_​time` | #1139 | FR-329 | xpassed |
| 48-CT4-52 | `test_​48_​ct4_​52_​details_​show_​group_​evidence_​and_​media_​state` | #1139 | FR-328, FR-330 | xpassed |
| 48-CT4-53 | `test_​48_​ct4_​53_​scatter_​filter_​intersects_​active_​filters` | #1139 | FR-331 | xpassed |
| 48-CT4-54 | `test_​48_​ct4_​54_​review_​survives_​reload` | #1139 | FR-332 | xpassed |
| 48-CT4-55 | `test_​48_​ct4_​55_​complete_​defaults_​and_​metadata` | #1141 | FR-318 | xpassed |
| 48-CT4-56 | `test_​48_​ct4_​56_​allowed_​bounds_​and_​named_​levels` | #1141 | FR-318 | xpassed |
| 48-CT4-57 | `test_​48_​ct4_​57_​camera_​and_​type_​config_​isolation` | #1141 | FR-318 | xpassed |
| 48-CT4-58 | `test_​48_​ct4_​58_​defaults_​and_​versioned_​round_​trip` | #1142 | FR-317, FR-319 | xpassed |
| 48-CT4-59 | `test_​48_​ct4_​59_​invalid_​disabled_​update_​is_​atomic` | #1142 | FR-321 | xpassed |
| 48-CT4-60 | `test_​48_​ct4_​60_​stale_​version_​preserves_​winning_​save` | #1142 | FR-320 | xpassed |
| 48-CT4-61 | `test_​48_​ct4_​61_​named_​and_​custom_​percentiles` | #1142 | FR-321, FR-322 | xpassed |
| 48-CT4-62 | `test_​48_​ct4_​62_​editor_​renders_​saved_​or_​default_​api_​metadata` | #1143 | FR-325 | xpassed |
| 48-CT4-63 | `test_​48_​ct4_​63_​disabled_​save_​uses_​full_​payload_​and_​response` | #1143 | FR-325 | xpassed |
| 48-CT4-64 | `test_​48_​ct4_​64_​failed_​save_​keeps_​draft` | #1143 | FR-325 | xpassed |
| 48-CT4-65 | `test_​48_​ct4_​65_​camera_​switch_​handles_​unsaved_​and_​late_​read` | #1143 | FR-325 | xpassed |
| 48-CT4-66 | `test_​48_​ct4_​66_​scatter_​delete_​and_​clear_​all` | #1143 | FR-325 | xpassed |
| 48-CT4-67 | `test_​48_​ct4_​67_​origin_​time_​on_​new_​member` | #1129 | FR-365 | xpassed |
| 48-CT4-68 | `test_​48_​ct4_​68_​repeat_​at_​exact_​limit` | #1133 | FR-311 | xpassed |
| 48-CT4-69 | `test_​48_​ct4_​69_​representative_​with_​smaller_​nonaccelerating_​member` | #1134 | FR-312, FR-313 | xpassed |
| 48-CT4-70 | `test_​48_​ct4_​70_​arriving_​camera_​and_​class_​are_​filtered` (removed: #1221) | #1128 | FR-298 | not implemented |
| 48-CT4-71 | `test_​48_​ct4_​71_​presence_​uses_​path_​endpoints` (removed: #1221) | #1128 | FR-299 | not implemented |
| 48-CT4-72 | `test_​48_​ct4_​72_​long_​standing_​origin_​survives_​progress` (removed: #1221) | #1129 | FR-300, FR-304, FR-365 | not implemented |
| 48-CT4-73 | `test_​48_​ct4_​73_​returning_​members_​form_​separate_​candidates` (removed: #1221) | #1129 | FR-300, FR-304, FR-365 | not implemented |
| 48-CT4-74 | `test_​48_​ct4_​74_​refill_​preserves_​pending_​candidates_​without_​rejudging` (removed: #1221) | #1129 | FR-304 | not implemented |
| 48-CT4-75 | `test_​48_​ct4_​75_​speed_​window_​boundaries` | #1130 | FR-297, FR-333, FR-367, FR-368 | xpassed |
| 48-CT4-76 | `test_​48_​ct4_​76_​distinct_​candidate_​members_​only` (removed: #1221) | #1130 | FR-301 | not implemented |
| 48-CT4-77 | `test_​48_​ct4_​77_​outward_​window_​endpoints` (removed: #1221) | #1130 | FR-301, FR-333 | not implemented |
| 48-CT4-78 | `test_​48_​ct4_​78_​named_​level_​ignores_​sent_​percentile` | #1142 | FR-321, FR-322 | xpassed |
| 48-CT4-79 | `test_​48_​ct4_​79_​origin_​hour_​boundary` (removed: #1221) | #1131 | FR-305 | not implemented |
| 48-CT4-80 | `test_​48_​ct4_​80_​restart_​keeps_​pending_​samples_​without_​duplicates` (removed: #1221) | #1131 | FR-305 | not implemented |
| 48-CT4-81 | `test_​48_​ct4_​81_​interrupted_​learning_​commits_​whole_​batch` (removed: #1221) | #1131 | FR-305 | not implemented |
| 48-CT4-82 | `test_​48_​ct4_​82_​same_​moment_​overlapping_​candidates_​and_​retries` (removed: #1221) | #1131 | FR-302, FR-305 | not implemented |
| 48-CT4-83 | `test_​48_​ct4_​83_​learning_​window_​expires_​in_​record_​time` (removed: #1221) | #1131 | FR-305 | not implemented |
| 48-CT4-84 | `test_​48_​ct4_​84_​dst_​folds_​share_​origin_​hour` (removed: #1221) | #1131 | FR-305 | not implemented |
| 48-CT4-85 | `test_​48_​ct4_​85_​missing_​image_​respects_​saved_​configuration` (removed: #1221) | #1131 | FR-305 | not implemented |
| 48-CT4-86 | `test_​48_​ct4_​86_​defaults_​keep_​learning_​with_​image_​dimensions` (removed: #1221) | #1131 | FR-305 | not implemented |
| 48-CT4-94 | `test_​48_​ct4_​94_​interrupted_​rebuild_​keeps_​observed_​configuration` (removed: #1221) | #1136 | FR-323, FR-324 | not implemented |
| 48-CT4-89 | `test_​48_​ct4_​89_​replay_​uses_​saved_​versions_​without_​relearning` (removed: #1221) | #1136 | FR-323, FR-324 | not implemented |
| 48-CT4-90 | `test_​48_​ct4_​90_​save_​during_​batch_​applies_​at_​next_​record` (removed: #1221) | #1136 | FR-323 | not implemented |
| 48-CT4-91 | `test_​48_​ct4_​91_​rebuild_​does_​not_​block_​other_​cameras` (removed: #1221) | #1136 | FR-324 | not implemented |
| 48-CT4-92 | `test_​48_​ct4_​92_​rebuild_​reads_​only_​records_​before_​activation` (removed: #1221) | #1136 | FR-324 | not implemented |
| 48-CT4-93 | `test_​48_​ct4_​93_​definition_​change_​rebuilds_​without_​previous_​samples` (removed: #1221) | #1136 | FR-324 | not implemented |
| 48-CT4-95 | `test_​48_​ct4_​95_​gathering_​wait_​keeps_​scatter_​event_​and_​checkpoint` (removed: #1214) | #1136 | FR-323, FR-324 | not implemented |
| 48-CT2-1 | `test_​48_​ct2_​1_​the_​restored_​state_​decides_​as_​an_​uninterrupted_​run` | #1082 | FR-293 (#983) | xpassed |
| 48-CT2-2 | `test_​48_​ct2_​2_​a_​restart_​during_​a_​visit_​gives_​no_​event_​until_​it_​rearms` | #1082 | FR-293 (#983) | xpassed |
| 48-CT2-3 | `test_​48_​ct2_​3_​the_​state_​is_​json_​covers_​every_​camera_​and_​round_​trips` | #1082 | FR-293 (#983) | xpassed |
| 48-CT2-4 | `test_​48_​ct2_​4_​a_​crash_​between_​the_​writes_​loses_​and_​repeats_​no_​event` | #1082 | FR-293 (#983) | xpassed |
| 48-CT2-5 | `test_​48_​ct2_​5_​a_​reset_​clears_​only_​the_​cameras_​visit_​and_​seen_​tracks` | #1082 | FR-293 (#983) | xpassed |
| 48-CT3-43 | `test_​48_​ct3_​43_​five_​bag_​reports_​must_​fit_​the_​two_​second_​window` | #1009 | FR-336 (#991) | xpassed |
| 48-CT3-44 | `test_​48_​ct3_​44_​gain_​uses_​the_​observed_​pre_​meeting_​history` | #1009 | FR-338 (#993) | xpassed |
| 48-CT3-45 | `test_​48_​ct3_​45_​loss_​respects_​track_​end_​and_​missing_​bag_​time` | #1009 | FR-339 (#994) | xpassed |
| 48-CT3-46 | `test_​48_​ct3_​46_​bag_​changes_​reports_​both_​statuses_​as_​time_​advances` | #1009 | FR-338 (#993), FR-339 (#994) | xpassed |
| 48-CT3-47 | `test_​48_​ct3_​47_​fifth_​report_​must_​confirm_​gain_​within_​handover_​window` | #1009 | FR-336 (#991), FR-338 (#993) | xpassed |
| 48-CT3-48 | `test_​48_​ct3_​48_​meeting_​includes_​the_​expanded_​box_​edge` | #1010 | FR-337 (#992) | xpassed |
| 48-CT3-49 | `test_​48_​ct3_​49_​pending_​checks_​receive_​both_​people_​and_​keep_​first_​meeting` | #1010 | FR-338 (#993), FR-339 (#994), FR-340 (#995) | xpassed |
| 48-CT3-50 | `test_​48_​ct3_​50_​handover_​requires_​a_​meeting_​and_​complementary_​changes` | #1010 | FR-337 (#992), FR-340 (#995) | xpassed |
| 48-CT3-51 | `test_​48_​ct3_​51_​first_​meeting_​distance_​selects_​giver_​and_​first_​report` | #1010 | FR-342 (#997) | xpassed |
| 48-CT3-52 | `test_​48_​ct3_​52_​classless_​observation_​keeps_​the_​qualified_​track_​open` | #1009 | FR-335 (#990), FR-339 (#994) | xpassed |
| 48-CT3-53 | `test_​48_​ct3_​53_​accepts_​vehicle_​default_​boundaries` | #937 | FR-280 (#821) | xpassed |
| 48-CT3-54 | `test_​48_​ct3_​54_​invalid_​vehicle_​default_​disables_​rule_​and_​logs_​value` | #937 | FR-280 (#821) | xpassed |
| 48-CT1-2 | `test_​48_​ct1_​2_​unsaved_​camera_​is_​disabled_​without_​creating_​files` | #1110 | FR-363 (#1108) | xpassed |
| 48-CT1-3 | `test_​48_​ct1_​3_​put_​enabled_​saves_​only_​enabled` | #1110 | FR-363 (#1108) | xpassed |
| 48-CT1-4 | `test_​48_​ct1_​4_​invalid_​body_​is_​422_​with_​the_​field_​and_​keeps_​the_​file` | #1110 | FR-363 (#1108) | xpassed |
| 48-CT1-5 | `test_​48_​ct1_​5_​stale_​version_​is_​409_​and_​keeps_​the_​file` | #1110 | FR-363 (#1108) | xpassed |
| 48-CT1-6 | `test_​48_​ct1_​6_​delete_​disables_​the_​camera_​and_​leaves_​the_​other` | #1110 | FR-363 (#1108) | xpassed |
| 48-CT1-7 | `test_​48_​ct1_​7_​defaults_​file_​has_​enabled_​off_​by_​default` | #1110 | FR-363 (#1108) | xpassed |
| 48-CT1-8 | `test_​48_​ct1_​8_​configuration_​follows_​the_​saved_​enabled` | #1178 | FR-363 (#1108) | xpassed |
| 48-CT1-9 | `test_​48_​ct1_​9_​camera_​without_​a_​saved_​file_​writes_​no_​event` | #1110 | FR-363 (#1108) | xpassed |
| 48-CT1-10 | `test_​48_​ct1_​10_​enabling_​camera_​1_​leaves_​camera_​2_​disabled` | #1110 | FR-363 (#1108) | xpassed |
| 48-CT1-11 | `test_​48_​ct1_​11_​frames_​received_​while_​off_​give_​no_​event_​after_​on` | #1110 | FR-363 (#1108) | xpassed |
| 48-CT1-12 | `48-CT1-12 vehicle_​exit_​and_​entry_​is_​listed_​and_​off_​without_​a_​saved_​file @issue-1110` | #1110 | FR-363 (#1108) | xpassed |
| 48-CT1-13 | `48-CT1-13 save_​rule_​stores_​enabled_​per_​camera_​and_​shows_​it_​again @issue-1110` | #1110 | FR-363 (#1108) | xpassed |
| 48-CT1-14 | `48-CT1-14 unsaved_​enabled_​change_​asks_​before_​choosing_​another_​event @issue-1110` | #1110 | FR-363 (#1108) | xpassed |
| 48-CT1-15 | `48-CT1-15 clear_​all_​rules_​deletes_​the_​vehicle_​rule_​and_​shows_​it_​off @issue-1110` | #1110 | FR-363 (#1108) | xpassed |
| 48-CT1-16 | `48-CT1-16 wrong_​way_​statistical_​shows_​its_​switch_​and_​learning_​on_​top @issue-1111` | #1111 | FR-102 (#251); FR-069 (#428); FR-120 (#445) | xpassed |
| 48-CT1-17 | `48-CT1-17 long_​dwell_​statistical_​shows_​its_​switch_​and_​learning_​on_​top @issue-1111` | #1111 | FR-102 (#251); FR-069 (#428); FR-120 (#445) | xpassed |
| 48-CT1-18 | `48-CT1-18 changed_​switches_​are_​unsaved_​and_​sent_​with_​the_​settings @issue-1111` | #1111 | FR-102 (#251); FR-069 (#428); FR-120 (#445) | xpassed |
| 48-CT1-19 | `48-CT1-19 advanced_​settings_​no_​longer_​lists_​the_​switches @issue-1111` | #1111 | FR-102 (#251); FR-069 (#428); FR-120 (#445) | xpassed |
| 48-CT1-20 | `test_​48_​ct1_​20_​switches_​have_​the_​enable_​labels_​and_​learning_​help` | #1111 | FR-120 (#445) | xpassed |
| 48-CT1-21 | `test_​48_​ct1_​21_​long_​dwell_​publishes_​both_​frame_​track_​ids` | #1091 | FR-348 (#1016, archived) | xpassed |
| 48-CT1-22 | `test_​48_​ct1_​22_​frame_​track_​ids_​keep_​the_​long_​dwell_​event_​id` | #1091 | FR-348 (#1016, archived) | xpassed |
| 48-CT1-23 | `test_​48_​ct1_​23_​high_​speed_​publishes_​both_​frame_​track_​ids` | #1092 | FR-348 (#1016, archived) | xpassed |
| 48-CT1-24 | `test_​48_​ct1_​24_​frame_​track_​ids_​keep_​the_​high_​speed_​event_​id` | #1092 | FR-348 (#1016, archived) | xpassed |
| 48-CT1-25 | `test_​48_​ct1_​25_​delete_​all_​answers_​the_​count_​and_​empties_​every_​route` | #1118 | SC-013; SC-012; FR-008; FR-052 | xpassed |
| 48-CT1-26 | `test_​48_​ct1_​26_​delete_​all_​removes_​every_​clip_​and_​image` | #1118 | SC-013; SC-012; FR-008; FR-052 | xpassed |
| 48-CT1-27 | `test_​48_​ct1_​27_​delete_​all_​on_​an_​empty_​store_​answers_​zero` | #1118 | SC-013; SC-012; FR-008; FR-052 | xpassed |
| 48-CT1-28 | `test_​48_​ct1_​28_​a_​file_​that_​cannot_​be_​deleted_​rolls_​everything_​back` | #1118 | SC-013; SC-012; FR-008; FR-052 | xpassed |
| 48-CT1-29 | `test_​48_​ct1_​29_​reload_​brings_​back_​no_​event_​deleted_​by_​delete_​all` | #1118 | SC-013; SC-012; FR-008; FR-052 | xpassed |
| 48-CT1-30 | `test_​48_​ct1_​30_​an_​event_​stored_​after_​delete_​all_​is_​listed` | #1118 | SC-013; SC-012; FR-008; FR-052 | xpassed |
| 48-CT1-31 | `48-CT1-31 delete_​all_​asks_​in_​the_​page_​and_​cancel_​keeps_​every_​event @issue-1118` (removed: #1160 replaces Delete all events; see 48-CT1-93 to 96) | #1118 | SC-013; SC-012; FR-008; FR-052 | not implemented |
| 48-CT1-32 | `48-CT1-32 confirmed_​delete_​all_​empties_​the_​list_​and_​shows_​the_​count @issue-1118` (removed: #1160 replaces Delete all events; see 48-CT1-93 to 96) | #1118 | SC-013; SC-012; FR-008; FR-052 | not implemented |
| 48-CT1-33 | `48-CT1-33 a_​failed_​delete_​all_​keeps_​the_​list_​and_​says_​why @issue-1118` (removed: #1160 replaces Delete all events; see 48-CT1-93 to 96) | #1118 | SC-013; SC-012; FR-008; FR-052 | not implemented |
| 48-CT1-34 | `test_​48_​ct1_​34_​high_​speed_​answers_​every_​field_​with_​the_​saved_​percentile` | #1102 | FR-184 (#709); FR-189 (#731) | xpassed |
| 48-CT1-35 | `test_​48_​ct1_​35_​threshold_​is_​the_​runs_​and_​only_​bins_​above_​it_​are_​flagged` | #1102 | FR-184 (#709); FR-189 (#731) | xpassed |
| 48-CT1-36 | `test_​48_​ct1_​36_​a_​previewed_​percentile_​changes_​the_​answer_​and_​saves_​nothing` | #1102 | FR-184 (#709); FR-189 (#731) | xpassed |
| 48-CT1-37 | `test_​48_​ct1_​37_​an_​hour_​below_​n_​min_​is_​inactive_​with_​its_​bins` | #1102 | FR-184 (#709); FR-189 (#731) | xpassed |
| 48-CT1-38 | `test_​48_​ct1_​38_​an_​incompatible_​class_​is_​inactive` | #1102 | FR-184 (#709); FR-189 (#731) | xpassed |
| 48-CT1-39 | `test_​48_​ct1_​39_​the_​newest_​baseline_​file_​is_​charted_​not_​a_​manifest` | #1102 | FR-184 (#709); FR-189 (#731) | xpassed |
| 48-CT1-40 | `test_​48_​ct1_​40_​rule_​settings_​never_​change_​the_​chart` | #1102 | FR-184 (#709); FR-189 (#731) | xpassed |
| 48-CT1-41 | `test_​48_​ct1_​41_​invalid_​queries_​answer_​422_​and_​no_​baseline_​404` | #1102 | FR-184 (#709); FR-189 (#731) | xpassed |
| 48-CT1-42 | `48-CT1-42 a_​chart_​per_​class_​starts_​at_​the_​baselines_​current_​hour @issue-1102` | #1102 | FR-184 (#709); FR-189 (#731) | xpassed |
| 48-CT1-43 | `48-CT1-43 a_​typed_​percentile_​is_​previewed_​without_​saving @issue-1102` | #1102 | FR-184 (#709); FR-189 (#731) | xpassed |
| 48-CT1-44 | `48-CT1-44 an_​inactive_​class_​shows_​its_​bins_​without_​a_​threshold @issue-1102` | #1102 | FR-184 (#709); FR-189 (#731) | xpassed |
| 48-CT1-45 | `48-CT1-45 loading_​missing_​and_​failed_​charts_​are_​text @issue-1102` | #1102 | FR-184 (#709); FR-189 (#731) | xpassed |
| 48-CT1-46 | `test_​48_​ct1_​46_​baselines_​route_​has_​one_​proximity_​entry_​from_​the_​file` (removed: #1292 removes Statistical Tailgating) | #1104 | FR-184 (#709); FR-084 (#439) | not implemented |
| 48-CT1-47 | `test_​48_​ct1_​47_​proximity_​answers_​every_​field_​with_​the_​saved_​percentile` (removed: #1292 removes Statistical Tailgating) | #1104 | FR-184 (#709); FR-084 (#439) | not implemented |
| 48-CT1-48 | `test_​48_​ct1_​48_​cutoff_​is_​the_​first_​distance_​ranked_​above_​the_​percentile` (removed: #1292 removes Statistical Tailgating) | #1104 | FR-184 (#709); FR-084 (#439) | not implemented |
| 48-CT1-49 | `test_​48_​ct1_​49_​a_​previewed_​percentile_​moves_​the_​cutoff_​and_​saves_​nothing` (removed: #1292 removes Statistical Tailgating) | #1104 | FR-184 (#709); FR-084 (#439) | not implemented |
| 48-CT1-50 | `test_​48_​ct1_​50_​an_​unusable_​hour_​is_​inactive_​with_​its_​bins` (removed: #1292 removes Statistical Tailgating) | #1104 | FR-184 (#709); FR-084 (#439) | not implemented |
| 48-CT1-51 | `test_​48_​ct1_​51_​a_​baseline_​failing_​the_​runs_​checks_​gives_​nothing` (removed: #1292 removes Statistical Tailgating) | #1104 | FR-184 (#709); FR-084 (#439) | not implemented |
| 48-CT1-52 | `test_​48_​ct1_​52_​the_​newest_​proximity_​baseline_​is_​used_​not_​a_​manifest` (removed: #1292 removes Statistical Tailgating) | #1104 | FR-184 (#709); FR-084 (#439) | not implemented |
| 48-CT1-53 | `test_​48_​ct1_​53_​invalid_​queries_​answer_​422_​and_​no_​baseline_​404` (removed: #1292 removes Statistical Tailgating) | #1104 | FR-184 (#709); FR-084 (#439) | not implemented |
| 48-CT1-54 | `48-CT1-54 the_​proximity_​status_​says_​built_​from_​a_​fixed_​recording @issue-1104` (removed: #1292 removes Statistical Tailgating) | #1104 | FR-184 (#709); FR-084 (#439) | not implemented |
| 48-CT1-55 | `48-CT1-55 the_​chart_​starts_​at_​the_​baselines_​current_​hour @issue-1104` (removed: #1292 removes Statistical Tailgating) | #1104 | FR-184 (#709); FR-084 (#439) | not implemented |
| 48-CT1-56 | `48-CT1-56 a_​typed_​threshold_​is_​previewed_​without_​saving @issue-1104` (removed: #1292 removes Statistical Tailgating) | #1104 | FR-184 (#709); FR-084 (#439) | not implemented |
| 48-CT1-57 | `48-CT1-57 inactive_​loading_​missing_​and_​failed_​charts_​are_​text @issue-1104` (removed: #1292 removes Statistical Tailgating) | #1104 | FR-184 (#709); FR-084 (#439) | not implemented |
| 48-CT1-58 | `test_​48_​ct1_​58_​rule_​and_​statistical_​detection_​of_​one_​track_​share_​an_​incident` | #1093 | FR-348 (#1016, archived); FR-349 (#1017, archived) | xfailed |
| 48-CT1-59 | `test_​48_​ct1_​59_​a_​completed_​track_​joins_​two_​frame_​tracks_​in_​any_​order` | #1093 | FR-348 (#1016, archived); FR-349 (#1017, archived) | xfailed |
| 48-CT1-60 | `test_​48_​ct1_​60_​every_​detection_​and_​method_​is_​kept_​and_​a_​replay_​adds_​none` | #1093 | FR-348 (#1016, archived); FR-349 (#1017, archived) | xfailed |
| 48-CT1-61 | `test_​48_​ct1_​61_​group_​events_​and_​unlinked_​history_​stay_​apart` | #1093 | FR-348 (#1016, archived); FR-349 (#1017, archived) | xfailed |
| 48-CT1-62 | `test_​48_​ct1_​62_​overview_​counts_​incidents_​event_​types_​and_​cameras` | #1094 | FR-352 (#1020, archived); FR-361 (#1029, archived) | xfailed |
| 48-CT1-63 | `test_​48_​ct1_​63_​one_​long_​dwell_​incident_​counts_​two_​rule_​and_​one_​statistical` | #1094 | FR-352 (#1020, archived); FR-361 (#1029, archived) | xfailed |
| 48-CT1-64 | `test_​48_​ct1_​64_​an_​empty_​history_​answers_​zero_​totals_​and_​no_​rows` | #1094 | FR-352 (#1020, archived); FR-361 (#1029, archived) | xfailed |
| 48-CT1-65 | `test_​48_​ct1_​65_​categorical_​filters_​or_​within_​and_​across_​fields` | #1095 | FR-353 (#1021, archived); FR-354 (#1022, archived); FR-355 (#1023, archived); FR-358 (#1026, archived) | xfailed |
| 48-CT1-66 | `test_​48_​ct1_​66_​statistical_​only_​counts_​one_​statistical_​and_​no_​rule` | #1095 | FR-353 (#1021, archived); FR-354 (#1022, archived); FR-355 (#1023, archived); FR-358 (#1026, archived) | xfailed |
| 48-CT1-67 | `test_​48_​ct1_​67_​the_​interval_​uses_​the_​incidents_​earliest_​detection` | #1095 | FR-353 (#1021, archived); FR-354 (#1022, archived); FR-355 (#1023, archived); FR-358 (#1026, archived) | xfailed |
| 48-CT1-68 | `test_​48_​ct1_​68_​no_​filters_​gives_​the_​unfiltered_​counts` | #1095 | FR-353 (#1021, archived); FR-354 (#1022, archived); FR-355 (#1023, archived); FR-358 (#1026, archived) | xfailed |
| 48-CT1-69 | `48-CT1-69 testing_​recovers_​an_​active_​run_​and_​lists_​completed_​runs @issue-1096` | #1096 | #1180; #1182 | xpassed |
| 48-CT1-70 | `48-CT1-70 overview_​labels_​and_​table_​headers_​show_​the_​query_​counts @issue-1097` | #1097 | FR-360 (#1028, archived); FR-352 (#1020, archived); FR-361 (#1029, archived) | xfailed |
| 48-CT1-71 | `48-CT1-71 a_​long_​dwell_​incident_​shows_​1_​2_​and_​1 @issue-1097` | #1097 | FR-360 (#1028, archived); FR-352 (#1020, archived); FR-361 (#1029, archived) | xfailed |
| 48-CT1-72 | `48-CT1-72 closing_​a_​menu_​applies_​its_​values_​to_​both_​sections @issue-1098` | #1098 | FR-354 (#1022, archived); FR-353 (#1021, archived); FR-358 (#1026, archived); FR-359 (#1027, archived) | xfailed |
| 48-CT1-73 | `48-CT1-73 every_​categorical_​filter_​takes_​several_​values @issue-1098` | #1098 | FR-354 (#1022, archived); FR-353 (#1021, archived); FR-358 (#1026, archived); FR-359 (#1027, archived) | xfailed |
| 48-CT1-74 | `48-CT1-74 the_​interval_​is_​sent_​as_​utc_​like_​the_​events_​page @issue-1098` | #1098 | FR-354 (#1022, archived); FR-353 (#1021, archived); FR-358 (#1026, archived); FR-359 (#1027, archived) | xfailed |
| 48-CT1-75 | `48-CT1-75 no_​match_​shows_​a_​message_​and_​clear_​all_​restores_​the_​history @issue-1099` | #1099 | FR-356 (#1024, archived); FR-357 (#1025, archived) | xfailed |
| 48-CT1-76 | `test_​48_​ct1_​76_​export_​is_​utf8_​and_​named_​for_​the_​test` | #1107 | #1180 | xpassed |
| 48-CT1-77 | `test_​48_​ct1_​77_​exports_​adjacent_​runs_​in_​sequence_​across_​cameras` | #1107 | #1180 | xpassed |
| 48-CT1-78 | `test_​48_​ct1_​78_​gathering_​sources_​and_​methods_​agree_​with_​the_​list` | #1107 | #1182 | xpassed |
| 48-CT1-79 | `test_​48_​ct1_​79_​events_​deletion_​updates_​count_​list_​and_​export` | #1107 | #1180; SC-013 | xpassed |
| 48-CT1-80 | `test_​48_​ct1_​80_​ready_​and_​partial_​clips_​link_​the_​players_​recording` | #1107 | #1180 | xpassed |
| 48-CT1-81 | `test_​48_​ct1_​81_​empty_​run_​keeps_​its_​boundaries_​and_​exports_​only_​header` | #1107 | #1180 | xpassed |
| 48-CT1-82 | `test_​48_​ct1_​82_​exports_​the_​whole_​run_​beyond_​1000_​detections` | #1107 | #1180 | xpassed |
| 48-CT1-83 | `48-CT1-83 download_​csv_​targets_​the_​selected_​run_​and_​leaves_​it_​open @issue-1107` | #1107 | #1096; #1180 | xpassed |
| 48-CT1-84 | `test_​48_​ct1_​84_​delete_​selected_​answers_​the_​count_​and_​keeps_​the_​rest` | #1160 | SC-013; SC-012; FR-008; FR-052 | xpassed |
| 48-CT1-85 | `test_​48_​ct1_​85_​delete_​selected_​removes_​only_​their_​clips_​and_​images` | #1160 | SC-013; SC-012; FR-008; FR-052 | xpassed |
| 48-CT1-86 | `test_​48_​ct1_​86_​unknown_​or_​deleted_​ids_​are_​skipped_​and_​not_​counted` | #1160 | SC-013; SC-012; FR-008; FR-052 | xpassed |
| 48-CT1-87 | `test_​48_​ct1_​87_​empty_​or_​missing_​event_​ids_​is_​422` | #1160 | SC-013; SC-012; FR-008; FR-052 | xpassed |
| 48-CT1-88 | `test_​48_​ct1_​88_​a_​file_​that_​cannot_​be_​deleted_​rolls_​the_​selection_​back` | #1160 | SC-013; SC-012; FR-008; FR-052 | xpassed |
| 48-CT1-89 | `test_​48_​ct1_​89_​reload_​brings_​back_​no_​selected_​event` | #1160 | SC-013; SC-012; FR-008; FR-052 | xpassed |
| 48-CT1-90 | `48-CT1-90 a_​row_​checkbox_​selects_​without_​opening_​the_​details @issue-1160` | #1160 | SC-013; SC-012; FR-008; FR-052 | xpassed |
| 48-CT1-91 | `48-CT1-91 select_​all_​with_​a_​camera_​filter_​selects_​only_​the_​listed_​events @issue-1160` | #1160 | SC-013; SC-012; FR-008; FR-052 | xpassed |
| 48-CT1-92 | `48-CT1-92 an_​event_​that_​leaves_​the_​list_​leaves_​the_​selection @issue-1160` | #1160 | SC-013; SC-012; FR-008; FR-052 | xpassed |
| 48-CT1-93 | `48-CT1-93 delete_​selected_​asks_​in_​the_​page_​and_​cancel_​keeps_​the_​selection @issue-1160` | #1160 | SC-013; SC-012; FR-008; FR-052 | xpassed |
| 48-CT1-94 | `48-CT1-94 confirmed_​delete_​sends_​one_​request_​and_​removes_​only_​those_​rows @issue-1160` | #1160 | SC-013; SC-012; FR-008; FR-052 | xpassed |
| 48-CT1-95 | `48-CT1-95 a_​failed_​delete_​keeps_​the_​rows_​and_​the_​selection @issue-1160` | #1160 | SC-013; SC-012; FR-008; FR-052 | xpassed |
| 48-CT1-96 | `48-CT1-96 the_​delete_​all_​events_​button_​is_​gone @issue-1160` | #1160 | SC-013; SC-012; FR-008; FR-052 | xpassed |
| 48-CT1-97 | `48-CT1-97 the_​five_​filters_​sit_​on_​one_​row_​at_​1280_​px @issue-1160` | #1160 | FR-036; FR-037; FR-038 | xpassed |
| 48-CT1-98 | `test_​48_​ct1_​98_​thin_​rebuilds_​become_​the_​baselines_​in_​use_​and_​flag_​nothing` | #1120 | FR-074; US-014 | xpassed |
| 48-CT1-99 | `test_​48_​ct1_​99_​the_​next_​rebuild_​holds_​61_​tracks_​and_​flags_​a_​190_​degree_​track` | #1120 | FR-074; US-014 | xpassed |
| 48-CT1-100 | `test_​48_​ct1_​100_​baseline_​routes_​show_​the_​thin_​baseline_​as_​not_​active` | #1120 | FR-074; FR-084; FR-085 | xpassed |
| 48-CT1-101 | `test_​48_​ct1_​101_​a_​rebuild_​with_​no_​tracks_​never_​replaces_​the_​baseline_​in_​use` | #1120 | FR-074; US-014 | xpassed |
| 48-CT2-6 | `test_​48_​ct2_​6_​unsaved_​camera_​has_​events_​on_​without_​creating_​files` | #1146 | FR-260 (#801) | xpassed |
| 48-CT2-7 | `test_​48_​ct2_​7_​put_​disabled_​saves_​only_​enabled` | #1146 | FR-260 (#801) | xpassed |
| 48-CT2-8 | `test_​48_​ct2_​8_​invalid_​body_​is_​422_​with_​the_​field_​and_​keeps_​the_​setting` | #1146 | FR-260 (#801) | xpassed |
| 48-CT2-9 | `test_​48_​ct2_​9_​stale_​version_​is_​409_​and_​keeps_​the_​setting` | #1146 | FR-260 (#801) | xpassed |
| 48-CT2-10 | `test_​48_​ct2_​10_​delete_​returns_​the_​camera_​to_​events_​on` | #1146 | FR-260 (#801) | xpassed |
| 48-CT2-11 | `test_​48_​ct2_​11_​without_​a_​saved_​setting_​the_​lines_​are_​those_​of_​main` | #1146 | FR-260 (#801) | xpassed |
| 48-CT2-12 | `test_​48_​ct2_​12_​events_​off_​writes_​no_​line_​for_​the_​camera` | #1146 | FR-260 (#801) | xpassed |
| 48-CT2-13 | `test_​48_​ct2_​13_​events_​off_​learns_​the_​same_​baseline` | #1146 | FR-260 (#801) | xpassed |
| 48-CT2-14 | `test_​48_​ct2_​14_​off_​and_​on_​apply_​from_​the_​next_​frame_​without_​a_​reset` | #1146 | FR-260 (#801) | xpassed |
| 48-CT2-15 | `test_​48_​ct2_​15_​an_​event_​decided_​while_​off_​stays_​unpublished_​and_​active` | #1146 | FR-260 (#801) | xpassed |
| 48-CT2-16 | `test_​48_​ct2_​16_​a_​pending_​event_​is_​published_​once_​after_​switching_​off` | #1146 | FR-260 (#801) | xpassed |
| 48-CT2-17 | `test_​48_​ct2_​17_​events_​off_​for_​camera_​1_​leave_​camera_​2_​unchanged` | #1146 | FR-260 (#801) | xpassed |
| 48-CT2-18 | `48-CT2-18 overcrowding_​is_​listed_​with_​enable_​and_​its_​help @issue-1146` | #1146 | FR-260 (#801) | xpassed |
| 48-CT2-19 | `48-CT2-19 enable_​starts_​checked_​and_​save_​rule_​stores_​it_​per_​camera @issue-1146` | #1146 | FR-260 (#801) | xpassed |
| 48-CT2-20 | `48-CT2-20 unsaved_​enable_​change_​asks_​before_​choosing_​another_​event @issue-1146` | #1146 | FR-260 (#801) | xpassed |
| 48-CT2-21 | `48-CT2-21 clear_​all_​rules_​returns_​overcrowding_​to_​events_​on @issue-1146` | #1146 | FR-260 (#801) | xpassed |
| 48-CT3-55 | `test_​48_​ct3_​55_​passing_​car_​gives_​no_​late_​entry` | #1178 | FR-288 (#836) | xpassed |
| 48-CT3-56 | `test_​48_​ct3_​56_​car_​pulling_​out_​gives_​one_​late_​entry` | #1178 | FR-288 (#836) | xpassed |
| 48-CT3-57 | `test_​48_​ct3_​57_​short_​blip_​gives_​no_​late_​entry` | #1178 | FR-288 (#836) | xpassed |
| 48-CT3-58 | `test_​48_​ct3_​58_​start_​speed_​boundary` | #1178 | FR-288 (#836), FR-274 (#815) | xpassed |
| 48-CT3-59 | `test_​48_​ct3_​59_​travel_​boundary` | #1178 | FR-288 (#836), FR-274 (#815) | xpassed |
| 48-CT3-60 | `test_​48_​ct3_​60_​no_​entry_​inside_​the_​first_​second` | #1178 | FR-288 (#836) | xpassed |
| 48-CT3-61 | `test_​48_​ct3_​61_​movement_​limit_​still_​applies` | #1178 | FR-288 (#836) | xpassed |
| 48-CT3-62 | `test_​48_​ct3_​62_​vertical_​moves_​scale_​by_​aspect_​ratio` | #1178 | FR-288 (#836) | xpassed |
| 48-CT3-63 | `test_​48_​ct3_​63_​configuration_​returns_​twelve_​values` | #1178 | FR-274 (#815) | xpassed |
| 48-CT3-64 | `test_​48_​ct3_​64_​invalid_​late_​entry_​filter_​defaults_​stop_​the_​rule` | #1178 | FR-280 (#821) | xpassed |
| 48-CT3-65 | `test_​48_​ct3_​65_​next_​to_​uses_​the_​default_​margin_​of_​0_​4` | #1178 | FR-274 (#815) | xpassed |
| 48-CT3-66 | `test_​48_​ct3_​66_​delayed_​transfer_​confirms_​loss_​after_​last_​bag_​report` | #1227 | FR-336 (#991), FR-338 (#993), FR-339 (#994) | xpassed |
| 48-CT3-67 | `test_​48_​ct3_​67_​meeting_​survives_​brief_​post_​meeting_​bag_​retention` | #1227 | FR-337 (#992), FR-340 (#995) | xpassed |
| 48-CT3-68 | `test_​48_​ct3_​68_​delayed_​transfer_​event_​fields_​and_​replay_​deduplication` | #1227 | FR-341 (#996), FR-342 (#997) | xpassed |
| 48-CT3-69 | `test_​48_​ct3_​69_​delayed_​transfer_​preserves_​negative_​controls` | #1227 | FR-337 (#992), FR-338 (#993), FR-339 (#994), FR-340 (#995) | xpassed |
| 48-CT3-70 | `test_​48_​ct3_​70_​runtime_​defaults_​follow_​the_​calibrated_​limits` | #1227 | FR-344 (#999) | xpassed |
| 48-CT3-71 | `test_​48_​ct3_​71_​calibrated_​transfers_​keep_​evidence_​required` | #1227 | FR-335 (#990), FR-336 (#991), FR-338 (#993), FR-339 (#994), FR-340 (#995) | xpassed |
| 48-CT3-72 | `test_​48_​ct3_​72_​checkpoint_​keeps_​pending_​loss_​and_​early_​bag_​history` | #1227 | FR-341 (#996), FR-342 (#997), FR-345 (#1000) | xpassed |
| 48-CT3-73 | `test_​48_​ct3_​73_​calibrated_​person_​bag_​and_​track_​end_​boundaries` | #1227 | FR-335 (#990), FR-336 (#991), FR-339 (#994) | xpassed |
| 48-CT5-1 | `test_​48_​ct5_​1_​windows_​align_​to_​epoch_​multiples_​of_​w` | #1164 | FR-196 (#738), FR-197 (#739) | xpassed |
| 48-CT5-2 | `test_​48_​ct5_​2_​frame_​at_​boundary_​closes_​window_​and_​counts_​in_​next` | #1164 | FR-197 (#739) | xpassed |
| 48-CT5-3 | `test_​48_​ct5_​3_​track_​counted_​once_​per_​window_​across_​classes` | #1164 | FR-197 (#739) | xpassed |
| 48-CT5-4 | `test_​48_​ct5_​4_​healthy_​empty_​frames_​give_​count_​zero` | #1164 | FR-197 (#739) | xpassed |
| 48-CT5-5 | `test_​48_​ct5_​5_​gap_​of_​exactly_​five_​seconds_​is_​healthy` | #1164 | FR-197 (#739) | xpassed |
| 48-CT5-6 | `test_​48_​ct5_​6_​gap_​over_​five_​seconds_​invalidates_​window` | #1164 | FR-197 (#739), FR-200 (#742) | xpassed |
| 48-CT5-7 | `test_​48_​ct5_​7_​gap_​across_​window_​boundary_​invalidates_​window` | #1164 | FR-200 (#742) | xpassed |
| 48-CT5-8 | `test_​48_​ct5_​8_​reader_​gap_​invalidates_​without_​synthetic_​windows` | #1164 | FR-196 (#738), FR-200 (#742) | xpassed |
| 48-CT5-9 | `test_​48_​ct5_​9_​rejected_​frame_​invalidates_​window` | #1164 | FR-200 (#742) | xpassed |
| 48-CT5-10 | `test_​48_​ct5_​10_​incomplete_​coverage_​invalidates_​first_​window` | #1164 | FR-200 (#742) | xpassed |
| 48-CT5-11 | `test_​48_​ct5_​11_​invalid_​window_​exposes_​data_​unavailable` | #1164 | FR-200 (#742) | xpassed |
| 48-CT5-12 | `test_​48_​ct5_​12_​cameras_​keep_​independent_​windows` | #1164 | FR-196 (#738) | xpassed |
| 48-CT5-13 | `test_​48_​ct5_​13_​restore_​continues_​with_​same_​window_​boundaries` | #1164 | FR-196 (#738) | xpassed |
| 48-CT5-14 | `test_​48_​ct5_​14_​runtime_​registers_​adapter_​and_​reader_​gap_​gives_​data_​unavailable` | #1164 | FR-196 (#738), FR-200 (#742) | xpassed |
| 48-CT5-15 | `test_​48_​ct5_​15_​missing_​track_​hashes_​as_​empty_​string` | #1167 | FR-212 (#754); FR-204 (#746) | xfailed |
| 48-CT5-16 | `test_​48_​ct5_​16_​related_​track_​without_​track_​raises` | #1167 | FR-212 (#754) | xfailed |
| 48-CT5-17 | `test_​48_​ct5_​17_​migration_​makes_​object_​track_​id_​nullable` | #1167 | FR-212 (#754) | xpassed |
| 48-CT5-18 | `test_​48_​ct5_​18_​trackless_​event_​is_​loaded_​and_​served_​with_​null_​track` | #1167 | FR-212 (#754); FR-204 (#746) | xpassed |
| 48-CT5-19 | `test_​48_​ct5_​19_​feed_​delivers_​trackless_​event_​with_​null_​track` | #1167 | FR-212 (#754) | xpassed |
| 48-CT5-20 | `test_​48_​ct5_​20_​retry_​keeps_​same_​id_​and_​one_​row` | #1167 | FR-212 (#754); FR-204 (#746) | xpassed |
| 48-CT5-21 | `test_​48_​ct5_​21_​trackless_​image_​skips_​track_​lookup_​and_​uses_​whole_​image_​box` | #1167 | FR-216 (#758) | xpassed |
| 48-CT5-22 | `test_​48_​ct5_​22_​trackless_​clip_​is_​cut_​around_​event_​time` | #1167 | FR-216 (#758) | xpassed |
| 48-CT5-23 | `test_​48_​ct5_​23_​nearest_​rank_​lower_​percentile` | #1169 | FR-198 (#740) | xpassed |
| 48-CT5-24 | `test_​48_​ct5_​24_​healthy_​window_​learned_​once_​including_​zero` | #1169 | FR-198 (#740) | xpassed |
| 48-CT5-25 | `test_​48_​ct5_​25_​invalid_​windows_​add_​no_​sample` | #1169 | FR-198 (#740) | xpassed |
| 48-CT5-26 | `test_​48_​ct5_​26_​sample_​goes_​to_​local_​hour_​of_​window_​start` | #1169 | FR-198 (#740) | xpassed |
| 48-CT5-27 | `test_​48_​ct5_​27_​baseline_​records_​count_​window_​timezone_​id_​feature` | #1169 | FR-198 (#740) | xpassed |
| 48-CT5-28 | `test_​48_​ct5_​28_​first_​scored_​window_​is_​where_​n_​activity_​is_​reached` | #1169 | FR-198 (#740), FR-201 (#743) | xpassed |
| 48-CT5-29 | `test_​48_​ct5_​29_​current_​zero_​does_​not_​change_​its_​own_​threshold` | #1169 | FR-198 (#740), FR-201 (#743) | xpassed |
| 48-CT5-30 | `test_​48_​ct5_​30_​insufficient_​and_​low_​expected_​activity_​with_​equality` | #1169 | FR-201 (#743) | xpassed |
| 48-CT5-31 | `test_​48_​ct5_​31_​cameras_​and_​hours_​are_​independent` | #1169 | FR-198 (#740), FR-201 (#743) | xpassed |
| 48-CT5-32 | `test_​48_​ct5_​32_​no_​learning_​before_​first_​enabled_​save` | #1169 | FR-198 (#740) | xpassed |
| 48-CT5-33 | `test_​48_​ct5_​33_​disable_​pauses_​and_​re_​enable_​resumes_​same_​baseline` | #1169 | FR-198 (#740) | xpassed |
| 48-CT5-34 | `test_​48_​ct5_​34_​reset_​while_​enabled_​clears_​camera_​only` | #1169 | FR-198 (#740), FR-201 (#743) | xpassed |
| 48-CT5-35 | `test_​48_​ct5_​35_​reset_​while_​disabled_​stays_​zero_​until_​enabled` | #1169 | FR-198 (#740), FR-201 (#743) | xpassed |
| 48-CT5-36 | `test_​48_​ct5_​36_​state_​holds_​aggregates_​only` | #1169 | FR-198 (#740) | xpassed |
| 48-CT5-37 | `test_​48_​ct5_​37_​export_​restore_​continues_​identically` | #1169 | FR-198 (#740) | xpassed |
| 48-CT5-38 | `test_​48_​ct5_​38_​checkpoint_​under_​derived_​and_​copy_​under_​baseline_​dir` | #1169 | FR-198 (#740) | xpassed |
| 48-CT5-39 | `test_​48_​ct5_​39_​restart_​gives_​same_​baseline_​as_​uninterrupted` | #1169 | FR-198 (#740) | xpassed |
| 48-CT5-40 | `test_​48_​ct5_​40_​retry_​after_​failure_​counts_​each_​frame_​once` | #1169 | FR-198 (#740) | xpassed |
| 48-CT5-41 | `test_​48_​ct5_​41_​reset_​and_​enabled_​state_​survive_​restart` | #1169 | FR-198 (#740) | xpassed |
| 48-CT5-42 | `test_​48_​ct5_​42_​baselines_​route_​exposes_​input_​and_​baseline_​readiness` | #1169 | FR-198 (#740), FR-201 (#743) | xpassed |
| 48-CT5-43 | `test_​48_​ct5_​43_​baselines_​route_​isolates_​cameras_​and_​omits_​without_​copy` | #1169 | FR-201 (#743) | xpassed |
| 48-CT5-44 | `test_​48_​ct5_​44_​third_​qualifying_​zero_​window_​confirms_​one_​event` | #1165 | FR-199 (#741), FR-204 (#746) | xpassed |
| 48-CT5-45 | `test_​48_​ct5_​45_​activity_​unhealthy_​window_​or_​lost_​readiness_​breaks_​streak` | #1165 | FR-199 (#741) | xpassed |
| 48-CT5-46 | `test_​48_​ct5_​46_​no_​event_​when_​unsaved_​or_​disabled` | #1165 | FR-199 (#741) | xpassed |
| 48-CT5-47 | `test_​48_​ct5_​47_​event_​has_​fr204_​shape` | #1165 | FR-204 (#746) | xpassed |
| 48-CT5-48 | `test_​48_​ct5_​48_​active_​episode_​suppresses_​further_​zero_​windows` | #1165 | FR-202 (#744) | xpassed |
| 48-CT5-49 | `test_​48_​ct5_​49_​only_​healthy_​window_​with_​track_​rearms` | #1165 | FR-203 (#745) | xpassed |
| 48-CT5-50 | `test_​48_​ct5_​50_​reset_​during_​active_​episode_​gives_​no_​duplicate` | #1165 | FR-202 (#744) | xpassed |
| 48-CT5-51 | `test_​48_​ct5_​51_​disable_​clears_​pending_​keeps_​active_​episode` | #1165 | FR-199 (#741), FR-202 (#744) | xpassed |
| 48-CT5-52 | `test_​48_​ct5_​52_​restart_​at_​every_​point_​gives_​same_​events` | #1165 | FR-199 (#741), FR-202 (#744) | xpassed |
| 48-CT5-53 | `test_​48_​ct5_​53_​new_​version_​clears_​pending_​keeps_​episode_​and_​history` | #1165 | FR-210 (#752) | xpassed |
| 48-CT5-54 | `test_​48_​ct5_​54_​window_​or_​timezone_​change_​starts_​new_​empty_​baseline` | #1165 | FR-210 (#752) | xpassed |
| 48-CT5-55 | `test_​48_​ct5_​55_​percentile_​or_​minimum_​change_​reuses_​samples` | #1165 | FR-210 (#752) | xpassed |
| 48-CT5-56 | `test_​48_​ct5_​56_​runtime_​publishes_​event_​with_​frame_​times` | #1165 | FR-199 (#741), FR-204 (#746) | xpassed |
| 48-CT5-57 | `test_​48_​ct5_​57_​crash_​between_​checkpoint_​and_​publish_​loses_​and_​repeats_​no_​event` | #1165 | FR-202 (#744) | xpassed |
| 48-CT5-58 | `test_​48_​ct5_​58_​episode_​across_​settings_​change_​then_​recovery_​and_​second_​episode` | #1165 | FR-202 (#744), FR-203 (#745), FR-210 (#752) | xpassed |
| 48-CT5-59 | `48-CT5-59 obstruction_​is_​statistical_​and_​loads_​the_​cameras_​saved_​settings @issue-1166` | #1166 | FR-205 (#747) | xpassed |
| 48-CT5-60 | `48-CT5-60 w_​and_​a_​min_​are_​shown_​in_​the_​main_​view_​and_​edited_​only_​in_​advanced @issue-1166` | #1166 | FR-205 (#747), FR-206 (#748) | xpassed |
| 48-CT5-61 | `48-CT5-61 without_​saved_​settings_​the_​defaults_​show_​learning_​off @issue-1166` | #1166 | FR-205 (#747), FR-206 (#748) | xpassed |
| 48-CT5-62 | `48-CT5-62 enabled_​and_​k_​are_​saved_​with_​the_​full_​body_​and_​version @issue-1166` | #1166 | FR-206 (#748) | xpassed |
| 48-CT5-63 | `48-CT5-63 advanced_​settings_​are_​saved_​and_​shown_​again_​after_​reload @issue-1166` | #1166 | FR-205 (#747), FR-206 (#748) | xpassed |
| 48-CT5-64 | `48-CT5-64 advanced_​help_​says_​w_​restarts_​learning_​and_​percentile_​or_​count_​reuse_​samples @issue-1166` | #1166 | FR-206 (#748) | xpassed |
| 48-CT5-65 | `48-CT5-65 enabled_​help_​explains_​pause_​resume_​and_​learning_​off_​before_​the_​first_​enable @issue-1166` | #1166 | FR-206 (#748) | xpassed |
| 48-CT5-66 | `48-CT5-66 info_​explains_​activity_​loss_​empty_​frames_​and_​the_​w_​times_​k_​period @issue-1166` | #1166 | FR-207 (#749) | xpassed |
| 48-CT5-67 | `48-CT5-67 another_​camera_​shows_​its_​own_​settings_​and_​saves_​only_​there @issue-1166` | #1166 | FR-205 (#747) | xpassed |
| 48-CT5-68 | `48-CT5-68 event_​list_​state_​and_​clear_​all_​rules_​include_​camera_​obstruction @issue-1166` | #1166 | FR-205 (#747) | xpassed |
| 48-CT5-69 | `48-CT5-69 data_​unavailable_​insufficient_​baseline_​and_​low_​activity_​are_​told_​apart @issue-1166` | #1166 | FR-205 (#747) | xpassed |
| 48-CT5-70 | `48-CT5-70 without_​an_​activity_​count_​entry_​it_​says_​status_​unavailable @issue-1166` | #1166 | FR-205 (#747) | xpassed |
| 48-CT5-71 | `48-CT5-71 reset_​while_​enabled_​keeps_​enabled_​and_​refreshes_​readiness @issue-1166` | #1166 | FR-205 (#747), FR-206 (#748) | xpassed |
| 48-CT5-72 | `48-CT5-72 reset_​while_​disabled_​keeps_​disabled_​after_​reload @issue-1166` | #1166 | FR-205 (#747), FR-206 (#748) | xpassed |
| 48-CT5-73 | `48-CT5-73 reset_​of_​one_​camera_​leaves_​the_​other_​cameras_​baseline @issue-1166` | #1166 | FR-205 (#747), FR-206 (#748) | xpassed |
| 48-CT5-74 | `48-CT5-74 held_​save_​shows_​saving_​and_​success_​only_​after_​the_​answer @issue-1166` | #1166 | FR-211 (#753) | xpassed |
| 48-CT5-75 | `48-CT5-75 field_​errors_​are_​shown_​at_​their_​field_​and_​values_​are_​kept @issue-1166` | #1166 | FR-211 (#753) | xpassed |
| 48-CT5-76 | `48-CT5-76 server_​or_​network_​failure_​keeps_​the_​values_​and_​allows_​a_​retry @issue-1166` | #1166 | FR-211 (#753) | xpassed |
| 48-CT5-77 | `48-CT5-77 version_​conflict_​is_​explained_​and_​reload_​shows_​the_​saved_​settings_​and_​version @issue-1166` | #1166 | FR-211 (#753) | xpassed |
| 48-CT5-78 | `48-CT5-78 save_​feedback_​stays_​with_​its_​camera @issue-1166` | #1166 | FR-211 (#753) | xpassed |
| 48-CT5-79 | `48-CT5-79 obstruction_​notification_​shows_​label_​camera_​and_​source_​time_​without_​track @issue-1168` | #1168 | FR-213 (#755), FR-214 (#756) | xpassed |
| 48-CT5-80 | `48-CT5-80 repeated_​delivery_​notifies_​once_​and_​two_​episodes_​stay_​separate @issue-1168` | #1168 | FR-213 (#755) | xpassed |
| 48-CT5-81 | `48-CT5-81 obstruction_​notification_​opens_​its_​episode @issue-1168` | #1168 | FR-213 (#755) | xpassed |
| 48-CT5-82 | `48-CT5-82 initial_​history_​and_​live_​feed_​include_​trackless_​obstruction @issue-1168` | #1168 | FR-213 (#755), FR-215 (#757) | xpassed |
| 48-CT5-83 | `48-CT5-83 type_​filter_​offers_​suspected_​camera_​obstruction_​and_​queries_​it @issue-1168` | #1168 | FR-215 (#757) | xpassed |
| 48-CT5-84 | `48-CT5-84 obstruction_​type_​detector_​camera_​and_​time_​filters_​apply_​together @issue-1168` | #1168 | FR-215 (#757) | xpassed |
| 48-CT5-85 | `48-CT5-85 timeline_​shows_​trackless_​obstruction_​without_​a_​track @issue-1168` | #1168 | FR-214 (#756) | xpassed |
| 48-CT5-86 | `48-CT5-86 detail_​shows_​statistical_​reason_​and_​observed_​versus_​expected_​activity @issue-1168` | #1168 | FR-214 (#756) | xpassed |
| 48-CT5-87 | `48-CT5-87 detail_​separates_​source_​event_​time_​from_​confirmation_​time @issue-1168` | #1168 | FR-214 (#756) | xpassed |
| 48-CT5-88 | `48-CT5-88 list_​row_​and_​detail_​show_​no_​track_​for_​a_​trackless_​event @issue-1168` | #1168 | FR-213 (#755), FR-214 (#756) | xpassed |
| 48-CT5-89 | `48-CT5-89 available_​snapshot_​and_​clip_​are_​shown_​for_​obstruction @issue-1168` | #1168 | FR-216 (#758) | xpassed |
| 48-CT5-90 | `48-CT5-90 pending_​incomplete_​and_​unavailable_​media_​never_​hide_​obstruction_​metadata @issue-1168` | #1168 | FR-216 (#758) | xpassed |
| 48-CT5-91 | `48-CT5-91 clip_​window_​outside_​the_​video_​buffer_​shows_​no_​video_​with_​metadata @issue-1168` | #1168 | FR-216 (#758) | xpassed |
| 48-CT5-92 | `48-CT5-92 reviewed_​obstruction_​episodes_​survive_​reload @issue-1168` | #1168 | FR-217 (#759) | xpassed |
| 48-CT5-93 | `test_​48_​ct5_​93_​obstruction_​defaults_​limits_​labels_​and_​help_​come_​from_​defaults_​file` | #1170 | FR-209 (#751) | xpassed |
| 48-CT5-94 | `test_​48_​ct5_​94_​obstruction_​accepts_​allowed_​boundaries` | #1170 | FR-208 (#750) | xpassed |
| 48-CT5-95 | `test_​48_​ct5_​95_​obstruction_​invalid_​fields_​rejected_​with_​field_​errors` | #1170 | FR-208 (#750) | xpassed |
| 48-CT5-96 | `test_​48_​ct5_​96_​confirmation_​period_​above_​cap_​rejected` | #1170 | FR-208 (#750) | xpassed |
| 48-CT5-97 | `test_​48_​ct5_​97_​obstruction_​stale_​version_​conflicts` | #1170 | FR-208 (#750) | xpassed |
| 48-CT5-98 | `test_​48_​ct5_​98_​obstruction_​save_​is_​atomic` | #1170 | FR-209 (#751) | xpassed |
| 48-CT5-99 | `test_​48_​ct5_​99_​save_​for_​one_​camera_​leaves_​other_​cameras_​and_​types_​untouched` | #1170 | FR-209 (#751) | xpassed |
| 48-CT5-100 | `test_​48_​ct5_​100_​obstruction_​settings_​restored_​after_​restart` | #1170 | FR-209 (#751) | xpassed |
| 48-CT5-101 | `test_​48_​ct5_​101_​api_​first_​use_​returns_​defaults_​disabled_​and_​unsaved_​without_​a_​file` | #1170 | FR-209 (#751) | xpassed |
| 48-CT5-102 | `test_​48_​ct5_​102_​api_​put_​saves_​and_​get_​returns_​saved_​values_​and_​version` | #1170 | FR-209 (#751) | xpassed |
| 48-CT5-103 | `test_​48_​ct5_​103_​api_​rejects_​invalid_​with_​422_​and_​stale_​with_​409_​keeping_​the_​file` | #1170 | FR-208 (#750) | xpassed |
| 48-CT5-104 | `test_​48_​ct5_​104_​obstruction_​defaults_​follow_​defaults_​dir` | #1170 | FR-209 (#751) | xpassed |
| 48-CT2-22 | `test_​48_​ct2_​22_​defaults_​file_​has_​enabled_​off_​with_​its_​label_​and_​help` | #1181 | FR-294 (#984) | xpassed |
| 48-CT2-23 | `test_​48_​ct2_​23_​the_​saved_​setting_​holds_​only_​enabled` | #1181 | FR-294 (#984) | xpassed |
| 48-CT2-24 | `test_​48_​ct2_​24_​configuration_​adds_​enabled_​without_​changing_​the_​version` | #1181 | FR-294 (#984) | xpassed |
| 48-CT2-25 | `test_​48_​ct2_​25_​unsaved_​camera_​has_​events_​off_​without_​creating_​files` | #1181 | FR-294 (#984) | xpassed |
| 48-CT2-26 | `test_​48_​ct2_​26_​put_​enabled_​saves_​only_​enabled` | #1181 | FR-294 (#984) | xpassed |
| 48-CT2-27 | `test_​48_​ct2_​27_​invalid_​body_​is_​422_​with_​the_​field_​and_​keeps_​the_​setting` | #1181 | FR-294 (#984) | xpassed |
| 48-CT2-28 | `test_​48_​ct2_​28_​stale_​version_​is_​409_​and_​keeps_​the_​setting` | #1181 | FR-294 (#984) | xpassed |
| 48-CT2-29 | `test_​48_​ct2_​29_​delete_​returns_​the_​camera_​to_​events_​off` | #1181 | FR-294 (#984) | xpassed |
| 48-CT2-30 | `test_​48_​ct2_​30_​without_​a_​saved_​setting_​no_​line_​is_​written` | #1181 | FR-294 (#984) | xpassed |
| 48-CT2-31 | `test_​48_​ct2_​31_​saved_​enabled_​gives_​the_​lines_​of_​main` | #1181 | FR-294 (#984) | xpassed |
| 48-CT2-32 | `test_​48_​ct2_​32_​events_​off_​learns_​the_​same_​baseline` | #1181 | FR-294 (#984) | xpassed |
| 48-CT2-33 | `test_​48_​ct2_​33_​off_​and_​on_​apply_​from_​the_​next_​frame_​without_​a_​reset` | #1181 | FR-294 (#984) | xpassed |
| 48-CT2-34 | `test_​48_​ct2_​34_​an_​event_​decided_​while_​off_​stays_​unpublished_​and_​suppressed` | #1181 | FR-294 (#984) | xpassed |
| 48-CT2-35 | `test_​48_​ct2_​35_​a_​pending_​event_​is_​published_​once_​after_​switching_​off` | #1181 | FR-294 (#984) | xpassed |
| 48-CT2-36 | `test_​48_​ct2_​36_​events_​on_​for_​camera_​1_​leave_​camera_​2_​unchanged` | #1181 | FR-294 (#984) | xpassed |
| 48-CT2-37 | `48-CT2-37 dead_​zone_​is_​listed_​with_​enabled_​and_​its_​help @issue-1181` | #1181 | FR-294 (#984) | xpassed |
| 48-CT2-38 | `48-CT2-38 enabled_​starts_​unchecked_​and_​save_​rule_​stores_​it_​per_​camera @issue-1181` | #1181 | FR-294 (#984) | xpassed |
| 48-CT2-39 | `48-CT2-39 unsaved_​enabled_​change_​asks_​before_​choosing_​another_​event @issue-1181` | #1181 | FR-294 (#984) | xpassed |
| 48-CT2-40 | `48-CT2-40 clear_​all_​rules_​returns_​dead_​zone_​to_​events_​off @issue-1181` | #1181 | FR-294 (#984) | xpassed |
| 48-CT4-96 | `test_​48_​ct4_​96_​initial_​group_​size` | #1190 | FR-218 | xpassed |
| 48-CT4-97 | `test_​48_​ct4_​97_​distinct_​confirmed_​members` | #1190 | FR-218 | xpassed |
| 48-CT4-98 | `test_​48_​ct4_​98_​initial_​group_​readback` | #1190 | FR-218 | xpassed |
| 48-CT4-99 | `test_​48_​ct4_​99_​initial_​group_​display` | #1190 | FR-218 | xpassed |
| 48-QA-1 | `test_​48_​qa_​1_​nfr_​statements_​take_​the_​first_​paragraph` | #1191 | NFR-001; NFR-002; NFR-004 (#1191): nightly display | xpassed |
| 48-QA-2 | `test_​48_​qa_​2_​publication_​adds_​the_​shown_​nfr_​statements` | #1191 | NFR-001; NFR-002; NFR-004 (#1191): nightly display | xpassed |
| 48-QA-3 | `48-QA-3 nightly_​header_​info_​shows_​the_​nfr_​statement @issue-1191` | #1191 | NFR-001; NFR-002; NFR-004 (#1191): nightly display | xpassed |
| 48-CT4-100 | `test_​48_​ct4_​100_​publishes_​from_​frames_​without_​check` | #1214 | FR-287; FR-231; FR-220 | xpassed |
| 48-CT4-101 | `test_​48_​ct4_​101_​preserves_​legacy_​files_​without_​reading_​them` | #1214 | FR-287 | xpassed |
| 48-CT4-102 | `test_​48_​ct4_​102_​restores_​legacy_​frame_​state_​and_​baseline` | #1214 | FR-287 | xpassed |
| 48-CT4-103 | `test_​48_​ct4_​103_​learns_​confirmed_​pair_​once_​without_​event` | #1215 | FR-218; FR-222; FR-370 | xpassed |
| 48-CT4-104 | `test_​48_​ct4_​104_​scores_​before_​learning_​excluding_​pairs` | #1215 | FR-230 | xpassed |
| 48-CT4-105 | `test_​48_​ct4_​105_​readiness_​counts_​only_​groups_​at_​minimum` | #1215 | FR-232 | xpassed |
| 48-CT4-106 | `test_​48_​ct4_​106_​pair_​neither_​starts_​nor_​continues_​episode` | #1215 | FR-370 | xpassed |
| 48-CT4-107 | `test_​48_​ct4_​107_​minimum_​change_​preserves_​legacy_​baseline` | #1215 | FR-373 | xpassed |
| 48-CT4-108 | `test_​48_​ct4_​108_​sample_​changes_​reset_​and_​window_​shrink_​prunes` | #1215 | FR-284; FR-372 | xpassed |
| 48-CT4-109 | `test_​48_​ct4_​109_​frozen_​baseline_​allows_​minimum_​change_​only` | #1215 | FR-373 | xpassed |
| 48-CT4-110 | `test_​48_​ct4_​110_​committed_​baseline_​copy_​keeps_​pairs` | #1215 | FR-222 | xpassed |
| 48-CT4-111 | `test_​48_​ct4_​111_​holds_​missing_​member_​position_​and_​box` | #1217 | FR-377 | xpassed |
| 48-CT4-112 | `test_​48_​ct4_​112_​ended_​and_​not_​yet_​human_​tracks_​are_​absent` | #1217 | FR-377; FR-378 | xpassed |
| 48-CT4-113 | `test_​48_​ct4_​113_​held_​members_​can_​form_​new_​groups` | #1217 | FR-377 | xpassed |
| 48-CT4-114 | `test_​48_​ct4_​114_​restart_​and_​resets_​handle_​held_​members` | #1217 | FR-377 | xpassed |
| 48-CT4-115 | `test_​48_​ct4_​115_​statistical_​run_​leaves_​historical_​gathering_​untouched` | #1214 | FR-287 | xpassed |
| 48-CT4-116 | `test_​48_​ct4_​116_​status_​ignores_​obsolete_​gathering_​artifacts` | #1214 | FR-287; FR-084 | xpassed |
| 48-CT4-120 | `test_​48_​ct4_​120_​adapter_​declares_​name_​event_​file_​and_​runtime_​loads_​it` | #1218 | FR-298 (#1033), FR-314 (#1049) | xpassed |
| 48-CT4-121 | `test_​48_​ct4_​121_​human_​latch_​counts_​from_​first_​human_​observation` | #1218 | FR-298 (#1033) | xpassed |
| 48-CT4-122 | `test_​48_​ct4_​122_​together_​then_​apart_​gives_​one_​candidate_​with_​last_​inside_​moment` | #1218 | FR-300 (#1035), FR-365 (#1123) | xpassed |
| 48-CT4-123 | `test_​48_​ct4_​123_​candidate_​must_​be_​intact_​t_​window_​before_​origin` | #1218 | FR-366 (#1124) | xpassed |
| 48-CT4-124 | `test_​48_​ct4_​124_​judged_​once_​at_​first_​frame_​at_​or_​after_​origin_​plus_​t_​window` | #1218 | FR-304 (#1039) | xpassed |
| 48-CT4-125 | `test_​48_​ct4_​125_​value_​counts_​members_​accelerating_​away` | #1218 | FR-301 (#1036), FR-302 (#1037) | xpassed |
| 48-CT4-126 | `test_​48_​ct4_​126_​missing_​member_​held_​and_​gap_​over_​five_​seconds_​adds_​no_​distance` | #1218 | FR-299 (#1034), FR-333 (#1068) | xpassed |
| 48-CT4-127 | `test_​48_​ct4_​127_​member_​ending_​under_​half_​second_​is_​not_​counted` | #1218 | FR-369 (#1127) | xpassed |
| 48-CT4-128 | `test_​48_​ct4_​128_​split_​track_​new_​id_​is_​never_​a_​member` | #1218 | FR-368 (#1126), FR-369 (#1127) | xpassed |
| 48-CT4-129 | `test_​48_​ct4_​129_​crossing_​movement_​counts_​by_​time_​share` | #1218 | FR-367 (#1125) | xpassed |
| 48-CT4-130 | `test_​48_​ct4_​130_​time_​in_​view_​ends_​at_​last_​detection` | #1218 | FR-299 (#1034), FR-368 (#1126) | xpassed |
| 48-CT4-131 | `test_​48_​ct4_​131_​retained_​history_​stays_​bounded` | #1218 | FR-304 (#1039) | xpassed |
| 48-CT4-132 | `test_​48_​ct4_​132_​restart_​keeps_​open_​candidates_​and_​reset_​clears_​them` | #1218 | FR-304 (#1039) | xpassed |
| 48-CT4-133 | `test_​48_​ct4_​133_​runs_​for_​every_​camera_​with_​saved_​or_​default_​settings` | #1218 | FR-298 (#1033) | xpassed |
| 48-CT4-134 | `test_​48_​ct4_​134_​judged_​candidate_​learned_​once_​per_​size_​and_​value` | #1219 | FR-305 (#1040) | xpassed |
| 48-CT4-135 | `test_​48_​ct4_​135_​interrupted_​commit_​learns_​once_​with_​same_​score` | #1219 | FR-305 (#1040) | xpassed |
| 48-CT4-136 | `test_​48_​ct4_​136_​rank_​uses_​only_​candidates_​at_​or_​above_​n_​min_​scatter` | #1219 | FR-306 (#1041) | xpassed |
| 48-CT4-137 | `test_​48_​ct4_​137_​readiness_​counts_​only_​candidates_​at_​or_​above_​minimum` | #1219 | FR-308 (#1043), FR-309 (#1044) | xpassed |
| 48-CT4-138 | `test_​48_​ct4_​138_​sample_​setting_​change_​starts_​empty_​baseline` | #1219 | FR-324 (#1059) | xpassed |
| 48-CT4-139 | `test_​48_​ct4_​139_​other_​setting_​changes_​keep_​baseline` | #1219 | FR-380 (#1210) | xpassed |
| 48-CT4-140 | `test_​48_​ct4_​140_​shorter_​learning_​window_​removes_​only_​outside_​buckets` | #1219 | FR-379 (#1209) | xpassed |
| 48-CT4-141 | `test_​48_​ct4_​141_​bucket_​expiry_​keeps_​equality_​boundary` | #1219 | FR-379 (#1209) | xpassed |
| 48-CT4-142 | `test_​48_​ct4_​142_​copy_​and_​manifest_​written_​and_​never_​read_​back` | #1219 | FR-305 (#1040) | xpassed |
| 48-CT4-143 | `test_​48_​ct4_​143_​completed_​track_​baseline_​files_​are_​not_​overwritten` | #1219 | FR-305 (#1040) | xpassed |
| 48-CT4-144 | `test_​48_​ct4_​144_​qualifying_​candidate_​publishes_​one_​canonical_​event` | #1220 | FR-307 (#1042), FR-312 (#1047), FR-313 (#1048), FR-314 (#1049) | xpassed |
| 48-CT4-145 | `test_​48_​ct4_​145_​non_​qualifying_​candidate_​is_​learned_​without_​event` | #1220 | FR-307 (#1042), FR-308 (#1043) | xpassed |
| 48-CT4-146 | `test_​48_​ct4_​146_​disabled_​camera_​learns_​without_​event` | #1220 | FR-310 (#1045) | xpassed |
| 48-CT4-147 | `test_​48_​ct4_​147_​repeat_​within_​r_​origin_​and_​t_​window_​is_​suppressed` | #1220 | FR-311 (#1046), FR-316 (#1051) | xpassed |
| 48-CT4-148 | `test_​48_​ct4_​148_​crash_​after_​publication_​republishes_​same_​payload` | #1220 | FR-305 (#1040), FR-313 (#1048) | xpassed |
| 48-CT4-149 | `test_​48_​ct4_​149_​reprocessed_​candidate_​keeps_​event_​id_​one_​store_​row` | #1220 | FR-312 (#1047), FR-327 (#1062) | xpassed |
| 48-CT4-150 | `test_​48_​ct4_​150_​frame_​event_​gets_​ready_​clip_​and_​api_​evidence` | #1220 | FR-327 (#1062), FR-330 (#1065) | xpassed |
| 48-CT4-151 | `test_​48_​ct4_​151_​image_​uses_​event_​moment_​and_​group_​box` | #1220 | FR-330 (#1065) | xpassed |
| 48-CT4-152 | `test_​48_​ct4_​152_​frame_​gap_​over_​five_​seconds_​restarts_​candidates` | #1218 | FR-299 (#1034), FR-366 (#1124) | xpassed |
| 48-CT4-153 | `test_​48_​ct4_​153_​rejected_​frame_​ends_​open_​candidates` | #1218 | FR-366 (#1124) | xpassed |
| 48-CT4-154 | `test_​48_​ct4_​154_​scatter_​frame_​status_​filters_​saved_​minimum` | #1222 | FR-309, FR-326 | xpassed |
| 48-CT4-155 | `test_​48_​ct4_​155_​scatter_​without_​frame_​copy_​has_​no_​status` | #1222 | FR-309 | xpassed |
| 48-CT4-156 | `test_​48_​ct4_​156_​scatter_​torn_​frame_​copy_​warns_​and_​has_​no_​status` | #1222 | FR-309 | xpassed |
| 48-CT4-157 | `test_​48_​ct4_​157_​scatter_​completed_​track_​readers_​are_​removed` | #1222 | FR-309 | xpassed |
| 48-CT4-158 | `test_​48_​ct4_​158_​gathering_​frame_​readiness_​has_​no_​publishing_​path` | #1216 | FR-245 | xpassed |
| 48-CT4-159 | `test_​48_​ct4_​159_​gathering_​distribution_​keeps_​learned_​pairs` | #1216 | FR-371 | xpassed |
| 48-CT4-160 | `test_​48_​ct4_​160_​scatter_​frame_​readiness_​updates_​in_​admin` | #1222 | FR-326 | xpassed |
| 48-CT4-161 | `test_​48_​ct4_​161_​scatter_​detail_​shows_​frame_​members_​and_​media` | #1222 | FR-330 | xpassed |
| 48-CT4-162 | `test_​48_​ct4_​162_​gathering_​sample_​change_​cancel_​and_​confirm` | #1223 | FR-374 | xpassed |
| 48-CT4-163 | `test_​48_​ct4_​163_​scatter_​sample_​change_​cancel_​and_​confirm` | #1223 | FR-381 | xpassed |
| 48-CT4-164 | `test_​48_​ct4_​164_​gathering_​shorter_​window_​warns_​before_​save` | #1223 | FR-375 | xpassed |
| 48-CT4-165 | `test_​48_​ct4_​165_​scatter_​shorter_​window_​warns_​before_​save` | #1223 | FR-382 | xpassed |
| 48-CT4-166 | `test_​48_​ct4_​166_​gathering_​combined_​change_​has_​one_​confirmation` | #1223 | FR-374, FR-375 | xpassed |
| 48-CT4-167 | `test_​48_​ct4_​167_​scatter_​combined_​change_​has_​one_​confirmation` | #1223 | FR-381, FR-382 | xpassed |
| 48-CT4-168 | `test_​48_​ct4_​168_​gathering_​preserving_​changes_​need_​no_​confirmation` | #1223 | FR-374, FR-375 | xpassed |
| 48-CT4-169 | `test_​48_​ct4_​169_​scatter_​preserving_​changes_​need_​no_​confirmation` | #1223 | FR-381, FR-382 | xpassed |
| 48-CT4-170 | `test_​48_​ct4_​170_​gathering_​frozen_​settings_​and_​reenable_​confirmation` | #1223 | FR-244, FR-374 | xpassed |
| 48-CT4-171 | `test_​48_​ct4_​171_​gathering_​timezone_​saves_​after_​confirmation` | #1223 | FR-244, FR-374 | xpassed |
| 48-CT4-172 | `test_​48_​ct4_​172_​gathering_​sample_​help_​explains_​installation` | #1223 | FR-376 | xpassed |
| 48-CT4-173 | `test_​48_​ct4_​173_​scatter_​sample_​help_​explains_​installation` | #1223 | FR-383 | xpassed |
| 48-CT4-174 | `test_​48_​ct4_​174_​deployment_​help_​explains_​sample_​settings_​and_​loss` | #1223 | FR-376, FR-383 | xpassed |
| 48-CT4-175 | `test_​48_​ct4_​175_​gathering_​frame_​status_​filters_​saved_​minimum` | #1216 | FR-245, FR-371 | xpassed |
| 48-CT4-176 | `test_​48_​ct4_​176_​gathering_​minimum_​change_​preserves_​baseline_​id` | #1216 | FR-371 | xpassed |
| 48-CT4-177 | `test_​48_​ct4_​177_​gathering_​distribution_​scores_​from_​saved_​minimum` | #1216 | FR-245, FR-371 | xpassed |
| 48-CT4-180 | `test_​48_​ct4_​180_​old_​cursor_​ignores_​scatter_​and_​preserves_​artifacts` | #1221 | FR-314, ADR 0015, #1221 | xpassed |
| 48-CT4-181 | `test_​48_​ct4_​181_​legacy_​baseline_​remains_​available_​to_​api` (removed: #1222) | #1221 | FR-309, #1221 | not implemented |
| 48-CT4-182 | `test_​48_​ct4_​182_​legacy_​baseline_​still_​rejects_​changed_​bytes` (removed: #1222) | #1221 | FR-309, #1221 | not implemented |
| 48-CT2-41 | `test_​48_​ct2_​41_​runtime_​publishes_​a_​copy_​per_​hour_​and_​people_​count` | #1229 | FR-255 (#796) | xpassed |
| 48-CT2-42 | `test_​48_​ct2_​42_​the_​copy_​is_​never_​read_​back` | #1229 | FR-255 (#796) | xpassed |
| 48-CT2-43 | `test_​48_​ct2_​43_​baselines_​route_​has_​one_​overcrowding_​entry_​for_​the_​local_​hour` | #1229 | FR-084 (#439), FR-255 (#796), FR-256 (#797) | xpassed |
| 48-CT2-44 | `test_​48_​ct2_​44_​readiness_​at_​the_​min_​samples_​boundary` | #1229 | FR-256 (#797) | xpassed |
| 48-CT2-45 | `test_​48_​ct2_​45_​bins_​and_​threshold_​match_​the_​detector` | #1229 | FR-184 (#709), FR-257 (#798) | xpassed |
| 48-CT2-46 | `test_​48_​ct2_​46_​hour_​is_​required_​and_​there_​is_​no_​preview` | #1229 | FR-184 (#709) | xpassed |
| 48-CT2-47 | `48-CT2-47 status_​shows_​samples_​against_​n_​min_​and_​keeps_​learning @issue-1229` | #1229 | FR-084 (#439) | xpassed |
| 48-CT2-48 | `48-CT2-48 chart_​starts_​at_​the_​baselines_​current_​hour @issue-1229` | #1229 | FR-184 (#709), FR-255 (#796) | xpassed |
| 48-CT2-49 | `48-CT2-49 chart_​marks_​flagged_​counts_​threshold_​percentile_​and_​intervals_​axis @issue-1229` | #1229 | FR-184 (#709), FR-257 (#798) | xpassed |
| 48-CT2-50 | `48-CT2-50 inactive_​loading_​missing_​and_​failed_​are_​text @issue-1229` | #1229 | FR-184 (#709), FR-256 (#797) | xpassed |

## Week 49

| W-T ID | Test | Issue | Requirement | Status |
|---------|------------------------------------------|----------|---------------------|-----------------|
| 49-CT3-1 | `test_​49_​ct3_​1_​exit_​stores_​the_​vehicle_​box_​at_​the_​first_​person_​observation` | #1188 | FR-272 (#813) | xpassed |
| 49-CT3-2 | `test_​49_​ct3_​2_​entry_​stores_​the_​latest_​remembered_​vehicle_​box` | #1188 | FR-272 (#813) | xpassed |
| 49-CT3-3 | `test_​49_​ct3_​3_​late_​entry_​stores_​the_​vehicle_​first_​box` | #1188 | FR-272 (#813), FR-288 (#836) | xpassed |
| 49-CT3-4 | `test_​49_​ct3_​4_​vehicle_​box_​is_​drawn_​blue_​next_​to_​the_​red_​person_​box` | #1188 | FR-278 (#819) | xpassed |
| 49-CT3-5 | `test_​49_​ct3_​5_​vehicle_​event_​without_​vehicle_​box_​gets_​only_​the_​red_​box` | #1188 | FR-278 (#819) | xpassed |
| 49-CT3-6 | `test_​49_​ct3_​6_​other_​event_​types_​keep_​one_​red_​box` | #1188 | FR-278 (#819) | xpassed |
| 49-CT2-1 | `test_​49_​ct2_​1_​configuration_​follows_​the_​saved_​file` | #1239 | FR-285 (#826) | xpassed |
| 49-CT2-2 | `test_​49_​ct2_​2_​follower_​passage_​gives_​one_​event` | #1239 | FR-124 (#449), FR-125 (#450), FR-126 (#451) | xpassed |
| 49-CT2-3 | `test_​49_​ct2_​3_​person_​latched_​after_​leaving_​a_​still_​passes` | #1239 | FR-124 (#449) | xpassed |
| 49-CT2-4 | `test_​49_​ct2_​4_​track_​without_​b_​after_​a_​has_​no_​passage` | #1239 | FR-124 (#449) | xpassed |
| 49-CT2-5 | `test_​49_​ct2_​5_​delta_​limits_​are_​inclusive` | #1239 | FR-125 (#450) | xpassed |
| 49-CT2-6 | `test_​49_​ct2_​6_​two_​leaders_​give_​one_​event_​naming_​the_​latest` | #1239 | FR-125 (#450) | xpassed |
| 49-CT2-7 | `test_​49_​ct2_​7_​passages_​in_​the_​same_​frame_​are_​never_​paired` | #1239 | FR-125 (#450) | xpassed |
| 49-CT2-8 | `test_​49_​ct2_​8_​a_​track_​passes_​at_​most_​once` | #1239 | FR-124 (#449) | xpassed |
| 49-CT2-9 | `test_​49_​ct2_​9_​reset_​clears_​only_​that_​cameras_​passages` | #1239 | FR-125 (#450) | xpassed |
| 49-CT2-10 | `test_​49_​ct2_​10_​state_​round_​trips_​through_​json` | #1239 | FR-125 (#450) | xpassed |
| 49-CT2-11 | `test_​49_​ct2_​11_​old_​watcher_​state_​loads_​and_​gives_​no_​tailgating` | #1239 | FR-124 (#449) | xpassed |
| 49-CT2-12 | `test_​49_​ct2_​12_​runtime_​writes_​tailgating_​frames_​and_​keeps_​old_​file` | #1239 | FR-126 (#451) | xpassed |
| 49-CT2-13 | `test_​49_​ct2_​13_​proximity_​is_​not_​a_​rule_​type` | #1292 | FR-135 (#460, archived) | xpassed |
| 49-CT2-14 | `test_​49_​ct2_​14_​statistical_​run_​publishes_​no_​proximity_​and_​keeps_​old_​events` | #1292 | FR-127 (#452, archived), FR-128 (#453, archived), FR-129 (#454, archived), FR-130 (#455, archived), FR-131 (#456, archived) | xpassed |
| 49-CT2-15 | `test_​49_​ct2_​15_​baseline_​command_​refuses_​proximity` | #1292 | FR-182 (#507, archived) | xpassed |
| 49-CT2-16 | `test_​49_​ct2_​16_​proximity_​rule_​routes_​answer_​404` | #1292 | FR-135 (#460, archived) | xpassed |
| 49-CT2-17 | `test_​49_​ct2_​17_​baselines_​have_​no_​proximity` | #1292 | FR-182 (#507, archived) | xpassed |
| 49-CT2-18 | `test_​49_​ct2_​18_​published_​proximity_​events_​stay_​readable` | #1292 | FR-137 (#462, archived); ADR 0015 | xpassed |
| 49-CT2-19 | `49-CT2-19 tailgating_​has_​no_​statistical_​view_​and_​saves_​the_​rule @issue-1292` | #1292 | FR-135 (#460, archived) | xpassed |
| 49-CT5-88 | `49-CT5-88 notification_​shows_​label_​camera_​and_​event_​time_​without_​track @issue-1289` | #1289 | FR-413 (#1280) | xpassed |
| 49-CT5-89 | `49-CT5-89 repeated_​delivery_​notifies_​once_​and_​notification_​opens_​its_​episode @issue-1289` | #1289 | FR-413 (#1280) | xpassed |
| 49-CT5-90 | `49-CT5-90 history_​and_​live_​feed_​include_​blocked_​view_​with_​null_​class @issue-1289` | #1289 | FR-412 (#1279), FR-413 (#1280) | xpassed |
| 49-CT5-91 | `49-CT5-91 type_​filter_​offers_​blocked_​camera_​view_​and_​queries_​it @issue-1289` | #1289 | FR-413 (#1280) | xpassed |
| 49-CT5-92 | `49-CT5-92 timeline_​shows_​blocked_​view_​without_​a_​track @issue-1289` | #1289 | FR-413 (#1280) | xpassed |
| 49-CT5-93 | `49-CT5-93 detail_​shows_​rule_​based_​times_​and_​measurements @issue-1289` | #1289 | FR-412 (#1279), FR-413 (#1280) | xpassed |
| 49-CT5-94 | `49-CT5-94 list_​row_​and_​detail_​show_​no_​track @issue-1289` | #1289 | FR-413 (#1280) | xpassed |
| 49-CT5-95 | `49-CT5-95 simultaneous_​camera_​obstruction_​is_​shown_​independently @issue-1289` | #1289 | FR-407 (#1274) | xpassed |
| 49-CT5-96 | `49-CT5-96 available_​image_​and_​clip_​are_​shown @issue-1289` | #1289 | FR-413 (#1280) | xpassed |
| 49-CT5-97 | `49-CT5-97 pending_​incomplete_​and_​unavailable_​media_​keep_​the_​metadata @issue-1289` | #1289 | FR-413 (#1280) | xpassed |
| 49-CT5-98 | `49-CT5-98 label_​and_​history_​stay_​after_​a_​later_​episode @issue-1289` | #1289 | FR-413 (#1280) | xpassed |
| 49-CT5-99 | `test_​49_​ct5_​99_​blocked_​view_​image_​uses_​whole_​image_​box_​without_​track_​lookup` | #1289 | FR-413 (#1280) | xpassed |
| 49-CT5-100 | `test_​49_​ct5_​100_​blocked_​view_​clip_​is_​cut_​around_​event_​time` | #1289 | FR-413 (#1280) | xpassed |
| 49-CT5-101 | `test_​49_​ct5_​101_​blocked_​view_​without_​video_​keeps_​its_​event` | #1289 | FR-413 (#1280) | xpassed |
| 49-CT4-1 | `test_​49_​ct4_​1_​body_​height_​speed_​is_​the_​same_​near_​and_​far` | #1231 | FR-297 (#1032) | xpassed |
| 49-CT4-2 | `test_​49_​ct4_​2_​body_​height_​speed_​without_​box_​height` | #1231 | FR-297 (#1032) | xpassed |
| 49-CT4-3 | `test_​49_​ct4_​3_​kth_​speed_​increase` | #1231 | FR-302 (#1037) | xpassed |
| 49-CT4-4 | `test_​49_​ct4_​4_​round_​to_​step` | #1231 | FR-302 (#1037), FR-305 (#1040) | xpassed |
| 49-CT4-5 | `test_​49_​ct4_​5_​run_​off_​flagged_​by_​speed_​and_​walk_​off_​not` | #1231 | FR-306 (#1041), FR-307 (#1042) | xpassed |
| 49-CT4-6 | `test_​49_​ct4_​6_​large_​group_​at_​normal_​speed_​flagged_​by_​size` | #1231 | FR-306 (#1041), FR-307 (#1042) | xpassed |
| 49-CT4-7 | `test_​49_​ct4_​7_​too_​few_​moving_​away_​is_​never_​flagged` | #1231 | FR-307 (#1042) | xpassed |
| 49-CT4-8 | `test_​49_​ct4_​8_​settings_​saved_​with_​a_​min_​read_​with_​default_​speed_​floor` | #1231 | FR-324 (#1059) | xpassed |
| 49-CT4-9 | `test_​49_​ct4_​9_​scatter_​notification_​shows_​what_​triggered_​it` | #1231 | FR-307 (#1042), FR-330 (#1065) | xpassed |
| 49-CT5-1 | `test_​49_​ct5_​1_​same_​walk_​near_​and_​far_​gives_​the_​same_​speed` | #1246 | FR-250 | xpassed |
| 49-CT5-2 | `test_​49_​ct5_​2_​box_​without_​height_​gives_​no_​speed` | #1246 | FR-185, FR-250 | xpassed |
| 49-CT5-3 | `test_​49_​ct5_​3_​rule_​and_​statistics_​share_​the_​box_​height_​speed` | #1246 | FR-250, FR-251 | xpassed |
| 49-CT5-4 | `test_​49_​ct5_​4_​limit_​saved_​in_​image_​units_​is_​cleared` | #1246 | FR-250 | xpassed |
| 49-CT5-5 | `test_​49_​ct5_​5_​baseline_​in_​image_​units_​starts_​again` | #1246 | FR-187, FR-251 | xpassed |
| 49-CT5-6 | `test_​49_​ct5_​6_​newest_​completed_​segment_​sampled_​through_​index` | #1285 | FR-400 (#1267), FR-414 (#1281) | xpassed |
| 49-CT5-7 | `test_​49_​ct5_​7_​each_​segment_​decoded_​at_​most_​once` | #1285 | FR-400 (#1267) | xpassed |
| 49-CT5-8 | `test_​49_​ct5_​8_​disabled_​monitoring_​decodes_​nothing` | #1285 | FR-400 (#1267) | xpassed |
| 49-CT5-9 | `test_​49_​ct5_​9_​calibrating_​until_​fifteen_​distinct_​valid_​samples` | #1285 | FR-401 (#1268) | xpassed |
| 49-CT5-10 | `test_​49_​ct5_​10_​edge_​qualifies_​at_​difference_​24_​not_​23` | #1285 | FR-401 (#1268) | xpassed |
| 49-CT5-11 | `test_​49_​ct5_​11_​pair_​kept_​in_​12_​of_​15_​samples_​not_​11` | #1285 | FR-401 (#1268) | xpassed |
| 49-CT5-12 | `test_​49_​ct5_​12_​region_​usable_​at_​12_​pairs_​ready_​at_​6_​regions` | #1285 | FR-401 (#1268) | xpassed |
| 49-CT5-13 | `test_​49_​ct5_​13_​no_​classification_​before_​reference_​ready` | #1285 | FR-401 (#1268) | xpassed |
| 49-CT5-14 | `test_​49_​ct5_​14_​blocked_​at_​two_​thirds_​of_​usable_​regions` | #1285 | FR-402 (#1269) | xpassed |
| 49-CT5-15 | `test_​49_​ct5_​15_​region_​changed_​only_​above_​half_​loss` | #1285 | FR-402 (#1269) | xpassed |
| 49-CT5-16 | `test_​49_​ct5_​16_​missing_​unreadable_​or_​repeated_​segment_​is_​no_​observation` | #1285 | FR-411 (#1278) | xpassed |
| 49-CT5-17 | `test_​49_​ct5_​17_​segment_​stale_​when_​end_​over_​4_​seconds_​before_​sampling` | #1285 | FR-411 (#1278) | xpassed |
| 49-CT5-18 | `test_​49_​ct5_​18_​no_​observation_​excluded_​from_​reference_​learning` | #1285 | FR-401 (#1268), FR-411 (#1278) | xpassed |
| 49-CT5-19 | `test_​49_​ct5_​19_​gap_​over_​4_​seconds_​between_​valid_​samples_​interrupts` | #1285 | FR-411 (#1278) | xpassed |
| 49-CT5-20 | `test_​49_​ct5_​20_​state_​holds_​numbers_​only_​and_​buffer_​unchanged` | #1285 | FR-414 (#1281) | xpassed |
| 49-CT5-21 | `test_​49_​ct5_​21_​real_​segment_​decoded_​in_​memory_​and_​classified` | #1285 | FR-400 (#1267), FR-402 (#1269), FR-414 (#1281) | xpassed |
| 49-CT4-10 | `test_​49_​ct4_​10_​standalone_​cutover_​keeps_​pending_​and_​published_​events` | #1265 | FR-165, FR-172, FR-175; ADR 0018 | xpassed |
| 49-CT4-11 | `test_​49_​ct4_​11_​publication_​retry_​keeps_​each_​event_​once` | #1265 | FR-165, FR-175; ADR 0021 | xpassed |
| 49-CT5-40 | `test_​49_​ct5_​40_​blocked_​at_​0_​2_​4_​6_​gives_​one_​event_​confirmed_​at_​6` | #1287 | FR-405 (#1272), FR-412 (#1279) | xpassed |
| 49-CT5-41 | `test_​49_​ct5_​41_​confirmation_​follows_​the_​saved_​duration` | #1287 | FR-405 (#1272) | xpassed |
| 49-CT5-42 | `test_​49_​ct5_​42_​clear_​sample_​resets_​pending_​confirmation` | #1287 | FR-405 (#1272) | xpassed |
| 49-CT5-43 | `test_​49_​ct5_​43_​no_​observation_​resets_​pending_​confirmation` | #1287 | FR-411 (#1278) | xpassed |
| 49-CT5-44 | `test_​49_​ct5_​44_​gap_​over_​4_​seconds_​interrupts_​pending_​confirmation` | #1287 | FR-411 (#1278) | xpassed |
| 49-CT5-45 | `test_​49_​ct5_​45_​open_​episode_​gives_​no_​further_​event` | #1287 | FR-406 (#1273) | xpassed |
| 49-CT5-46 | `test_​49_​ct5_​46_​third_​clear_​sample_​rearms_​and_​a_​later_​episode_​gets_​its_​own_​id` | #1287 | FR-408 (#1275) | xpassed |
| 49-CT5-47 | `test_​49_​ct5_​47_​blocked_​sample_​no_​observation_​or_​gap_​resets_​recovery` | #1287 | FR-408 (#1275), FR-411 (#1278) | xpassed |
| 49-CT5-48 | `test_​49_​ct5_​48_​settings_​change_​during_​an_​open_​episode_​gives_​no_​second_​event` | #1287 | FR-406 (#1273) | xpassed |
| 49-CT5-49 | `test_​49_​ct5_​49_​unsaved_​or_​disabled_​camera_​gives_​no_​event` | #1287 | FR-405 (#1272) | xpassed |
| 49-CT5-50 | `test_​49_​ct5_​50_​every_​camera_​has_​its_​own_​episode` | #1287 | FR-405 (#1272), FR-406 (#1273) | xpassed |
| 49-CT5-51 | `test_​49_​ct5_​51_​event_​has_​the_​fr_​412_​shape` | #1287 | FR-412 (#1279) | xpassed |
| 49-CT5-52 | `test_​49_​ct5_​52_​recovery_​leaves_​the_​published_​event_​unchanged` | #1287 | FR-408 (#1275) | xpassed |
| 49-CT5-53 | `test_​49_​ct5_​53_​restart_​at_​every_​sample_​gives_​the_​same_​events` | #1287 | FR-406 (#1273), FR-409 (#1276) | xpassed |
| 49-CT5-54 | `test_​49_​ct5_​54_​restart_​while_​covered_​takes_​no_​new_​reference` | #1287 | FR-409 (#1276) | xpassed |
| 49-CT5-55 | `test_​49_​ct5_​55_​state_​is_​one_​file_​replaced_​atomically` | #1287 | FR-409 (#1276) | xpassed |
| 49-CT5-56 | `test_​49_​ct5_​56_​crash_​around_​publishing_​loses_​and_​repeats_​no_​event` | #1287 | FR-406 (#1273), FR-409 (#1276) | xpassed |
| 49-CT5-57 | `test_​49_​ct5_​57_​process_​checks_​every_​camera_​in_​camera_​config` | #1287 | FR-405 (#1272) | xpassed |
| 49-CT5-58 | `test_​49_​ct5_​58_​event_​is_​loaded_​and_​served_​once_​with_​null_​track` | #1287 | FR-412 (#1279) | xpassed |
| 49-CT5-59 | `test_​49_​ct5_​59_​visual_​and_​statistical_​checks_​publish_​independently` | #1287 | FR-407 (#1274) | xpassed |
| 49-CT5-60 | `test_​49_​ct5_​60_​fifteen_​samples_​after_​the_​request_​give_​a_​new_​reference` | #1288 | FR-401 (#1268), FR-410 (#1277), FR-417 (#1332) | xpassed |
| 49-CT5-61 | `test_​49_​ct5_​61_​missing_​unreadable_​repeated_​and_​stale_​samples_​are_​not_​counted` | #1288 | FR-410 (#1277), FR-411 (#1278) | xpassed |
| 49-CT5-62 | `test_​49_​ct5_​62_​success_​monitors_​against_​the_​new_​reference` | #1288 | FR-417 (#1332) | xpassed |
| 49-CT5-63 | `test_​49_​ct5_​63_​success_​ends_​the_​open_​episode_​and_​keeps_​its_​event` | #1288 | FR-417 (#1332) | xpassed |
| 49-CT5-64 | `test_​49_​ct5_​64_​failure_​keeps_​the_​reference_​and_​the_​open_​episode` | #1288 | FR-401 (#1268), FR-418 (#1333) | xpassed |
| 49-CT5-65 | `test_​49_​ct5_​65_​retry_​after_​failure_​succeeds` | #1288 | FR-417 (#1332), FR-418 (#1333) | xpassed |
| 49-CT5-66 | `test_​49_​ct5_​66_​calibration_​pauses_​events_​and_​resets_​both_​streaks` | #1288 | FR-411 (#1278), FR-416 (#1331) | xpassed |
| 49-CT5-67 | `test_​49_​ct5_​67_​disabled_​or_​unsaved_​camera_​can_​be_​calibrated` | #1288 | FR-410 (#1277) | xpassed |
| 49-CT5-68 | `test_​49_​ct5_​68_​failure_​without_​a_​reference_​gives_​no_​events_​until_​a_​retry` | #1288 | FR-401 (#1268), FR-418 (#1333) | xpassed |
| 49-CT5-69 | `test_​49_​ct5_​69_​changed_​settings_​recalibrate_​and_​an_​identical_​save_​does_​not` | #1288 | FR-404 (#1271), FR-415 (#1330) | xpassed |
| 49-CT5-70 | `test_​49_​ct5_​70_​settings_​recalibration_​waits_​for_​the_​open_​episode` | #1288 | FR-415 (#1330) | xpassed |
| 49-CT5-71 | `test_​49_​ct5_​71_​each_​request_​is_​handled_​once_​and_​a_​newer_​one_​starts_​again` | #1288 | FR-410 (#1277) | xpassed |
| 49-CT5-72 | `test_​49_​ct5_​72_​another_​camera_​goes_​on_​during_​calibration` | #1288 | FR-416 (#1331) | xpassed |
| 49-CT5-73 | `test_​49_​ct5_​73_​status_​file_​follows_​the_​four_​states` | #1288 | FR-401 (#1268), FR-416 (#1331), FR-417 (#1332), FR-418 (#1333) | xpassed |
| 49-CT5-74 | `test_​49_​ct5_​74_​restart_​starts_​the_​15_​samples_​again_​and_​repeats_​no_​handled_​request` | #1288 | FR-409 (#1276), FR-410 (#1277) | xpassed |
| 49-CT5-75 | `test_​49_​ct5_​75_​crash_​at_​the_​result_​leaves_​the_​old_​or_​the_​new_​reference_​whole` | #1288 | FR-409 (#1276), FR-417 (#1332) | xpassed |
| 49-CT5-76 | `test_​49_​ct5_​76_​calibration_​stores_​only_​numbers` | #1288 | FR-410 (#1277), FR-414 (#1281) | xpassed |
| 49-CT5-77 | `test_​49_​ct5_​77_​api_​post_​writes_​a_​new_​request_​and_​leaves_​the_​settings` | #1288 | FR-404 (#1271), FR-410 (#1277) | xpassed |
| 49-CT5-78 | `test_​49_​ct5_​78_​api_​get_​answers_​the_​cameras_​status` | #1288 | FR-410 (#1277), FR-416 (#1331), FR-417 (#1332), FR-418 (#1333) | xpassed |
| 49-CT5-79 | `test_​49_​ct5_​79_​request_​through_​the_​api_​fails_​and_​is_​retried_​to_​success` | #1288 | FR-401 (#1268), FR-410 (#1277), FR-417 (#1332), FR-418 (#1333) | xpassed |
| 49-CT5-80 | `test_​49_​ct5_​80_​camera_​obstruction_​publishes_​during_​calibration` | #1288 | FR-416 (#1331), FR-407 (#1274) | xpassed |
| 49-CT5-81 | `49-CT5-81 capture_​new_​reference_​asks_​for_​a_​clear_​view_​and_​cancel_​sends_​nothing @issue-1288` | #1288 | FR-410 (#1277), FR-419 (#1334) | xpassed |
| 49-CT5-82 | `49-CT5-82 confirming_​posts_​for_​the_​camera_​and_​saves_​no_​settings @issue-1288` | #1288 | FR-410 (#1277) | xpassed |
| 49-CT5-83 | `49-CT5-83 calibrating_​is_​shown_​until_​the_​result @issue-1288` | #1288 | FR-416 (#1331), FR-417 (#1332) | xpassed |
| 49-CT5-84 | `49-CT5-84 insufficient_​reference_​is_​shown_​and_​can_​be_​retried @issue-1288` | #1288 | FR-417 (#1332), FR-418 (#1333) | xpassed |
| 49-CT5-85 | `49-CT5-85 button_​works_​when_​disabled_​and_​when_​nothing_​is_​saved @issue-1288` | #1288 | FR-410 (#1277) | xpassed |
| 49-CT5-86 | `49-CT5-86 each_​camera_​shows_​its_​own_​status @issue-1288` | #1288 | FR-410 (#1277), FR-416 (#1331), FR-418 (#1333) | xpassed |
| 49-CT5-87 | `49-CT5-87 failed_​request_​is_​shown_​and_​can_​be_​retried @issue-1288` | #1288 | FR-410 (#1277) | xpassed |
| 49-CT1-1 | `49-CT1-1 two_​observation_​histograms_​zeros_​inclusive_​boundaries_​and_​extra_​conditions @issue-1258` | #1258 | FR-391 (#1248), FR-395 (#1252), FR-396 (#1253) | xpassed |
| 49-CT1-2 | `49-CT1-2 retains_​samples_​without_​eligible_​highlighting @issue-1258` (3 readiness states) | #1258 | FR-391 (#1248), FR-397 (#1254) | xpassed |
| 49-CT1-3 | `49-CT1-3 loading_​missing_​failed_​malformed_​empty_​and_​genuine_​zero-only_​baselines @issue-1258` | #1258 | FR-391 (#1248), FR-398 (#1255) | xpassed |
| 49-CT1-4 | `49-CT1-4 member_​selection_​filters_​both_​distributions_​invalid_​selections_​hide_​stale_​data @issue-1258` | #1258 | FR-391 (#1248) | xpassed |
| 49-CT1-5 | `49-CT1-5 camera_​and_​hour_​switches_​discard_​late_​responses_​and_​use_​baseline_​local_​timezone @issue-1258` | #1258 | FR-391 (#1248) | xpassed |
| 49-CT1-6 | `49-CT1-6 saved_​settings_​refresh_​comparisons_​and_​keep_​the_​selected_​hour @issue-1258` | #1258 | FR-391 (#1248), FR-395 (#1252) | xpassed |
| 49-CT1-7 | `49-CT1-7 readable_​axes_​and_​non-colour_​value_​conditions @issue-1258` (2 widths) | #1258 | FR-391 (#1248), FR-394 (#1251), FR-399 (#1256) | xpassed |
| 49-CT1-8 | `49-CT1-8 readiness_​polling_​refreshes_​a_​growing_​baselines_​value_​conditions @issue-1258` | #1258 | FR-391 (#1248), FR-395 (#1252), FR-397 (#1254) | xpassed |
| 49-CT1-9 | `49-CT1-9 omitted_​readiness_​entry_​still_​distinguishes_​baseline @issue-1258` (2 errors) | #1258 | FR-391 (#1248), FR-398 (#1255) | xpassed |
| 49-CT1-10 | `49-CT1-10 recovered_​distribution_​discovers_​its_​timezone_​without_​a_​readiness_​entry @issue-1258` | #1258 | FR-391 (#1248) | xpassed |
| 49-CT1-11 | `49-CT1-11 strict_​threshold_​sample_​definition_​and_​event_​confirmation @issue-1259` | #1259 | FR-392 (#1249), FR-395 (#1252), FR-396 (#1253) | xpassed |
| 49-CT1-12 | `49-CT1-12 saved_​enable_​changes_​refresh_​conditions_​without_​losing_​the_​hour @issue-1259` | #1259 | FR-392 (#1249), FR-395 (#1252), FR-397 (#1254) | xpassed |
| 49-CT1-13 | `49-CT1-13 baseline_​retains_​samples_​without_​eligible_​values @issue-1259` (inactive and incompatible) | #1259 | FR-392 (#1249), FR-397 (#1254) | xpassed |
| 49-CT1-14 | `49-CT1-14 genuine_​zero_​observations_​differ_​from_​an_​empty_​or_​absent_​baseline @issue-1259` | #1259 | FR-392 (#1249), FR-398 (#1255) | xpassed |
| 49-CT1-15 | `49-CT1-15 loading_​and_​late_​replies_​never_​show_​another_​hour_​or_​camera @issue-1259` | #1259 | FR-392 (#1249), FR-398 (#1255) | xpassed |
| 49-CT1-16 | `49-CT1-16 malformed_​response_​is_​a_​failure_​never_​zero_​data @issue-1259` (9 responses) | #1259 | FR-392 (#1249), FR-398 (#1255) | xpassed |
| 49-CT1-17 | `49-CT1-17 omitted_​status_​entry_​still_​distinguishes_​distribution @issue-1259` (404 and 503) | #1259 | FR-392 (#1249), FR-398 (#1255) | xpassed |
| 49-CT1-18 | `49-CT1-18 status_​failure_​is_​readable_​and_​recovery_​discovers_​the_​actual_​timezone @issue-1259` | #1259 | FR-392 (#1249), FR-398 (#1255) | xpassed |
| 49-CT1-19 | `49-CT1-19 readable_​axes_​and_​patterns_​including_​dense_​counts @issue-1259` (2 widths) | #1259 | FR-392 (#1249), FR-394 (#1251), FR-399 (#1256) | xpassed |
| 49-CT1-20 | `49-CT1-20 initial_​hour_​survives_​an_​hour_​boundary_​and_​saving_​Enabled @issue-1259` | #1259 | FR-392 (#1249) | xpassed |
| 49-CT1-21 | `49-CT1-21 distribution_​timezone_​supersedes_​stale_​status_​before_​bins_​appear @issue-1259` | #1259 | FR-392 (#1249) | xpassed |
| 49-CT1-22 | `test_​49_​ct1_​22_​a_​full_​quota_​answers_​full_​like_​a_​full_​disk` | #1262 | FR-183 | xpassed |
| 49-CT1-23 | `test_​49_​ct1_​23_​storage_​health_​reports_​the_​volume_​and_​the_​database` | #1262 | FR-183 | xpassed |
| 49-CT1-24 | `test_​49_​ct1_​24_​storage_​health_​warns_​from_​80_​percent` | #1262 | FR-183 | xpassed |
| 49-CT1-25 | `test_​49_​ct1_​25_​the_​deploy_​reports_​how_​full_​the_​data_​volume_​is` | #1262 | FR-183 | xpassed |
| 49-CT1-26 | `test_​49_​ct1_​26_​a_​full_​or_​missing_​storage_​report_​warns_​but_​deploys` | #1262 | FR-183 | xpassed |
| 49-CT1-27 | `test_​49_​ct1_​27_​a_​failed_​rollout_​shows_​why_​each_​container_​stopped` | #1262 | FR-183 | xpassed |
| 49-CT1-28 | `test_​49_​ct1_​28_​distribution_​contract_​counts_​and_​context` | #1257 | FR-390 (#1247) | xpassed |
| 49-CT1-29 | `test_​49_​ct1_​29_​scatter_​cutoffs_​and_​flags_​match_​both_​detector_​functions` | #1257 | FR-390 (#1247) | xpassed |
| 49-CT1-30 | `test_​49_​ct1_​30_​scatter_​includes_​equality_​and_​filters_​by_​candidate_​members` | #1257 | FR-390 (#1247) | xpassed |
| 49-CT1-31 | `test_​49_​ct1_​31_​overcrowding_​strict_​boundary_​matches_​detector` | #1257 | FR-390 (#1247) | xpassed |
| 49-CT1-32 | `test_​49_​ct1_​32_​obstruction_​expected_​equality_​low_​and_​insufficient` | #1257 | FR-390 (#1247) | xpassed |
| 49-CT1-33 | `test_​49_​ct1_​33_​disabled_​keeps_​samples_​but_​never_​flags_​an_​event_​condition` | #1257 | FR-390 (#1247) | xpassed |
| 49-CT1-34 | `test_​49_​ct1_​34_​empty_​hour_​and_​absent_​camera_​are_​distinct_​from_​zero_​observations` | #1257 | FR-390 (#1247) | xpassed |
| 49-CT1-35 | `test_​49_​ct1_​35_​invalid_​hours_​use_​baseline_​validation_​errors` | #1257 | FR-390 (#1247) | xpassed |
| 49-CT1-36 | `test_​49_​ct1_​36_​invalid_​scatter_​selection_​is_​rejected` | #1257 | FR-390 (#1247) | xpassed |
| 49-CT1-37 | `test_​49_​ct1_​37_​unknown_​camera_​and_​unreadable_​copy_​errors` | #1257 | FR-390 (#1247) | xpassed |
| 49-CT1-38 | `test_​49_​ct1_​38_​obstruction_​unhealthy_​input_​and_​changed_​window_​are_​unavailable` | #1257 | FR-390 (#1247) | xpassed |
| 49-CT1-39 | `test_​49_​ct1_​39_​scatter_​torn_​copy_​is_​a_​retrieval_​failure` | #1257 | FR-390 (#1247) | xpassed |
| 49-CT1-40 | `test_​49_​ct1_​40_​scatter_​malformed_​frequencies_​are_​not_​an_​empty_​distribution` | #1257 | FR-390 (#1247) | xpassed |
| 49-CT1-41 | `test_​49_​ct1_​41_​retrieval_​failure_​never_​looks_​like_​zero_​samples` | #1257 | FR-390 (#1247) | xpassed |
| 49-CT1-42 | `test_​49_​ct1_​42_​populated_​cameras_​stay_​isolated` | #1257 | FR-390 (#1247) | xpassed |
| 49-CT1-43 | `test_​49_​ct1_​43_​obstruction_​sample_​minimum_​is_​inclusive` | #1257 | FR-390 (#1247) | xpassed |
| 49-CT1-44 | `test_​49_​ct1_​44_​obstruction_​frequencies_​exclude_​incomplete_​and_​unhealthy_​windows` | #1257 | FR-390 (#1247) | xpassed |
| 49-CT1-45 | `test_​49_​ct1_​45_​changed_​sample_​definition_​keeps_​chart_​but_​disables_​conditions` | #1257 | FR-390 (#1247) | xpassed |
| 49-CT1-46 | `test_​49_​ct1_​46_​missing_​defaults_​are_​a_​retrieval_​failure_​with_​existing_​baseline` | #1257 | FR-390 (#1247) | xpassed |
| 49-CT1-47 | `test_​49_​ct1_​47_​legacy_​scatter_​state_​exports_​and_​resumes_​without_​fabricated_​speed_​samples` | #1257 | FR-390 (#1247) | xpassed |
| 49-CT1-48 | `49-CT1-48 histogram_​counts_​complete_​healthy_​windows_​genuine_​zeros_​and_​only_​the_​zero_​value_​condition @issue-1260` | #1260 | FR-393 (#1250), FR-395 (#1252) | xpassed |
| 49-CT1-49 | `49-CT1-49 retains_​samples_​without_​eligible_​highlighting @issue-1260` (5 readiness states) | #1260 | FR-393 (#1250), FR-397 (#1254) | xpassed |
| 49-CT1-50 | `49-CT1-50 unknown_​metadata_​health_​retains_​baseline_​samples_​without_​eligible_​highlighting @issue-1260` | #1260 | FR-393 (#1250), FR-397 (#1254) | xpassed |
| 49-CT1-51 | `49-CT1-51 N_​activity_​and_​A_​min_​equality_​are_​eligible_​while_​nonzero_​counts_​below_​expected_​are_​not @issue-1260` | #1260 | FR-393 (#1250), FR-395 (#1252) | xpassed |
| 49-CT1-52 | `49-CT1-52 loading_​missing_​failed_​malformed_​and_​empty_​responses_​never_​become_​zero_​samples @issue-1260` | #1260 | FR-393 (#1250), FR-398 (#1255) | xpassed |
| 49-CT1-53 | `49-CT1-53 camera_​and_​hour_​changes_​discard_​old_​and_​late_​data_​and_​select_​the_​baseline_​timezone @issue-1260` | #1260 | FR-393 (#1250) | xpassed |
| 49-CT1-54 | `49-CT1-54 omitted_​status_​entry_​still_​distinguishes_​from_​real_​zero_​data @issue-1260` (2 errors) | #1260 | FR-393 (#1250), FR-398 (#1255) | xpassed |
| 49-CT1-55 | `49-CT1-55 distribution_​discovers_​the_​baseline_​timezone_​when_​status_​omits_​it @issue-1260` | #1260 | FR-393 (#1250) | xpassed |
| 49-CT1-56 | `49-CT1-56 saved_​settings_​and_​reset_​refresh_​the_​chosen_​hour_​while_​draft_​changes_​keep_​saved_​conditions @issue-1260` | #1260 | FR-393 (#1250), FR-395 (#1252) | xpassed |
| 49-CT1-57 | `49-CT1-57 readable_​axes_​and_​non-colour_​value_​conditions @issue-1260` (2 widths) | #1260 | FR-393 (#1250), FR-394 (#1251), FR-399 (#1256) | xpassed |
| 49-CT5-22 | `test_​49_​ct5_​22_​defaults_​limits_​labels_​and_​help_​come_​from_​defaults_​file` | #1286 | FR-403 (#1270) | xpassed |
| 49-CT5-23 | `test_​49_​ct5_​23_​whole_​seconds_​2_​and_​540_​are_​accepted_​and_​saved` | #1286 | FR-403 (#1270), FR-404 (#1271) | xpassed |
| 49-CT5-24 | `test_​49_​ct5_​24_​invalid_​values_​rejected_​with_​field_​errors_​keeping_​the_​file` | #1286 | FR-403 (#1270), FR-404 (#1271) | xpassed |
| 49-CT5-25 | `test_​49_​ct5_​25_​stale_​version_​conflicts_​and_​keeps_​the_​saved_​settings` | #1286 | FR-404 (#1271) | xpassed |
| 49-CT5-26 | `test_​49_​ct5_​26_​save_​is_​atomic` | #1286 | FR-404 (#1271) | xpassed |
| 49-CT5-27 | `test_​49_​ct5_​27_​save_​leaves_​other_​cameras_​and_​camera_​obstruction_​untouched` | #1286 | FR-403 (#1270) | xpassed |
| 49-CT5-28 | `test_​49_​ct5_​28_​settings_​restored_​after_​restart` | #1286 | FR-404 (#1271) | xpassed |
| 49-CT5-29 | `test_​49_​ct5_​29_​api_​first_​use_​returns_​defaults_​disabled_​and_​unsaved_​without_​a_​file` | #1286 | FR-403 (#1270) | xpassed |
| 49-CT5-30 | `test_​49_​ct5_​30_​api_​put_​saves_​and_​get_​returns_​the_​saved_​version_​after_​restart` | #1286 | FR-403 (#1270), FR-404 (#1271) | xpassed |
| 49-CT5-31 | `test_​49_​ct5_​31_​api_​rejects_​invalid_​with_​422_​and_​stale_​with_​409_​keeping_​the_​file` | #1286 | FR-404 (#1271) | xpassed |
| 49-CT5-32 | `49-CT5-32 blocked_​view_​is_​rule_​based_​and_​loads_​the_​cameras_​saved_​settings @issue-1286` | #1286 | FR-403 (#1270) | xpassed |
| 49-CT5-33 | `49-CT5-33 without_​saved_​settings_​the_​defaults_​show_​disabled_​and_​6_​seconds @issue-1286` | #1286 | FR-403 (#1270) | xpassed |
| 49-CT5-34 | `49-CT5-34 durations_​2_​and_​540_​are_​saved_​with_​the_​full_​body_​and_​version @issue-1286` | #1286 | FR-403 (#1270) | xpassed |
| 49-CT5-35 | `49-CT5-35 out_​of_​range_​and_​fractional_​durations_​are_​rejected_​and_​the_​saved_​values_​kept @issue-1286` | #1286 | FR-403 (#1270), FR-404 (#1271) | xpassed |
| 49-CT5-36 | `49-CT5-36 saved_​settings_​are_​shown_​again_​after_​reload @issue-1286` | #1286 | FR-403 (#1270) | xpassed |
| 49-CT5-37 | `49-CT5-37 another_​camera_​shows_​its_​own_​settings_​and_​saves_​only_​there @issue-1286` | #1286 | FR-403 (#1270) | xpassed |
| 49-CT5-38 | `49-CT5-38 saving_​blocked_​view_​leaves_​camera_​obstruction_​untouched @issue-1286` | #1286 | FR-403 (#1270) | xpassed |
| 49-CT5-39 | `49-CT5-39 event_​list_​state_​and_​clear_​all_​rules_​include_​blocked_​view @issue-1286` | #1286 | FR-403 (#1270) | xpassed |
| 49-QA-1 | `test_​49_​qa_​1_​default_​options_​keep_​the_​ten_​minute_​stream` | #1193 | NFR-004 (#1193): nightly load generator | xpassed |
| 49-QA-2 | `test_​49_​qa_​2_​tracks_​per_​second_​and_​run_​length_​set_​the_​load` | #1193 | NFR-004 (#1193): nightly load generator | xpassed |
| 49-QA-3 | `test_​49_​qa_​3_​every_​camera_​gets_​a_​stream_​config_​and_​its_​events` | #1193 | NFR-004 (#1193): nightly load generator | xpassed |
| 49-QA-4 | `test_​49_​qa_​4_​invalid_​load_​options_​exit_​with_​code_​2` | #1193 | NFR-004 (#1193): nightly load generator | xpassed |
| 49-QA-5 | `test_​49_​qa_​5_​same_​seed_​and_​options_​give_​identical_​files` | #1196 | None, NFR-006 note (#1196): nightly synthetic site | xpassed |
| 49-QA-6 | `test_​49_​qa_​6_​frames_​and_​tracks_​match_​in_​the_​system_​layouts` | #1196 | None, NFR-006 note (#1196): nightly synthetic site | xpassed |
| 49-QA-7 | `test_​49_​qa_​7_​normal_​behaviour_​follows_​distributions_​json` | #1196 | None, NFR-006 note (#1196): nightly synthetic site | xpassed |
| 49-QA-8 | `test_​49_​qa_​8_​labels_​list_​every_​injected_​anomaly_​at_​its_​size` | #1196 | None, NFR-006 note (#1196): nightly synthetic site | xpassed |
| 49-QA-9 | `test_​49_​qa_​9_​inject_​none_​adds_​nothing_​and_​bad_​options_​exit_​2` | #1196 | None, NFR-006 note (#1196): nightly synthetic site | xpassed |
| 49-QA-10 | `test_​49_​qa_​10_​every_​detectors_​events_​reach_​the_​event_​store` | #1194 | NFR-004 (#1194): nightly all-detectors replay | xpassed |
| 49-QA-11 | `test_​49_​qa_​11_​every_​detector_​process_​ran_​to_​the_​end_​and_​was_​stopped` | #1194 | NFR-004 (#1194): nightly all-detectors replay | xpassed |
| 49-QA-12 | `test_​49_​qa_​12_​frames_​are_​paced_​like_​track_​updates` | #1194 | NFR-004 (#1194): nightly all-detectors replay | xpassed |
| 49-QA-13 | `test_​49_​qa_​13_​detectors_​start_​detect_​and_​stop` | #1194 | NFR-004 (#1194): nightly all-detectors replay | xpassed |
| 49-QA-14 | `test_​49_​qa_​14_​a_​detector_​that_​exits_​fails_​the_​replay_​with_​its_​log` | #1194 | NFR-004 (#1194): nightly all-detectors replay | xpassed |
| 49-QA-15 | `test_​49_​qa_​15_​only_​replay_​all_​detectors_​1_​starts_​the_​other_​detectors` | #1194 | NFR-004 (#1194): nightly all-detectors replay | xpassed |
| 49-QA-16 | `test_​49_​qa_​16_​a_​step_​breaks_​on_​each_​limit_​and_​on_​missing_​measurements`, `test_​49_​qa_​16_​figures_​count_​a_​missing_​event_​as_​infinitely_​slow` | #1195 | NFR-004 (#1195): nightly stress ramp | xpassed |
| 49-QA-17 | `test_​49_​qa_​17_​a_​ramp_​stops_​at_​its_​first_​broken_​step`, `test_​49_​qa_​17_​a_​ramp_​that_​holds_​or_​breaks_​at_​once`, `test_​49_​qa_​17_​every_​ramp_​runs_​after_​another_​broke` | #1195 | NFR-004 (#1195): nightly stress ramp | xpassed |
| 49-QA-18 | `test_​49_​qa_​18_​a_​step_​that_​cannot_​end_​in_​time_​is_​not_​started`, `test_​49_​qa_​18_​the_​deadline_​counts_​from_​the_​jobs_​start` | #1195 | NFR-004 (#1195): nightly stress ramp | xpassed |
| 49-QA-19 | `test_​49_​qa_​19_​each_​step_​raises_​only_​its_​dimension`, `test_​49_​qa_​19_​a_​steps_​inputs_​cover_​its_​replay`, `test_​49_​qa_​19_​only_​the_​isolated_​database_​is_​reset` | #1195 | NFR-004 (#1195): nightly stress ramp | xpassed |
| 49-QA-20 | `test_​49_​qa_​20_​every_​camera_​is_​replayed_​under_​its_​host`, `test_​49_​qa_​20_​the_​video_​fan_​out_​serves_​every_​camera` | #1195 | NFR-004 (#1195): nightly stress ramp | xpassed |
| 49-QA-21 | `test_​49_​qa_​21_​stress_​replay_​speed` | #1195 | NFR-004 (#1195): nightly stress ramp | xpassed |
| 49-QA-22 | `test_​49_​qa_​22_​stress_​cameras` | #1195 | NFR-004 (#1195): nightly stress ramp | xpassed |
| 49-QA-23 | `test_​49_​qa_​23_​stress_​tracks_​per_​second` | #1195 | NFR-004 (#1195): nightly stress ramp | xpassed |
| 49-QA-24 | `test_​49_​qa_​24_​stress_​frames_​per_​second` | #1195 | NFR-004 (#1195): nightly stress ramp | xpassed |
| 49-QA-25 | `test_​49_​qa_​25_​stress_​ui_​users` | #1195 | NFR-004 (#1195): nightly stress ramp | xpassed |
| 49-QA-26 | `test_​49_​qa_​26_​duplicated_​team_​and_​qa_​ids_​are_​found` | #1297 | None (#1297): test ID check | xpassed |
| 49-QA-27 | `test_​49_​qa_​27_​unique_​team_​and_​qa_​ids_​pass` | #1297 | None (#1297): test ID check | xpassed |
| 49-QA-28 | `test_​49_​qa_​28_​labelled_​scenarios` | #1197 | None, NFR-006 note (#1197): nightly detection suite | xpassed |
| 49-QA-29 | `test_​49_​qa_​29_​synthetic_​site` | #1197 | None, NFR-006 note (#1197): nightly detection suite | xpassed |
| 49-QA-30 | `test_​49_​qa_​30_​event_​matches_​on_​camera_​track_​type_​and_​detector` | #1197 | None, NFR-006 note (#1197): nightly detection suite | xpassed |
| 49-QA-31 | `test_​49_​qa_​31_​group_​event_​matches_​within_​5_​s_​of_​its_​window` | #1197 | None, NFR-006 note (#1197): nightly detection suite | xpassed |
| 49-QA-32 | `test_​49_​qa_​32_​counts_​precision_​and_​recall_​per_​detector` | #1197 | None, NFR-006 note (#1197): nightly detection suite | xpassed |
| 49-QA-33 | `49-QA-33 nightly_​stress_​rows_​group_​each_​dimension_​with_​its_​limit @issue-1303` | #1303 | NFR-004 (#1303): nightly display | xpassed |
| 49-QA-34 | `49-QA-34 nightly_​stress_​chart_​shows_​held_​broken_​and_​unmeasured_​nights @issue-1303` | #1303 | NFR-004 (#1303): nightly display | xpassed |
| 49-QA-35 | `test_​49_​qa_​35_​statistical_​checks_​per_​seed` | #1198 | None, FR-098 note (#1198): nightly statistical checks | xpassed |
| 49-QA-36 | `test_​49_​qa_​36_​statistical_​quality_​over_​seeds` | #1198 | None, FR-098 note (#1198): nightly statistical checks | xpassed |
| 49-QA-37 | `test_​49_​qa_​37_​binomial_​interval_​holds_​the_​central_​counts` | #1198 | None, FR-098 note (#1198): nightly statistical checks | xpassed |
| 49-QA-38 | `test_​49_​qa_​38_​cause_​names_​the_​first_​failed_​check` | #1198 | None, FR-098 note (#1198): nightly statistical checks | xpassed |
| 49-QA-39 | `49-QA-39 nightly_​detection_​rows_​group_​each_​detector_​and_​keep_​nfr_​rows @issue-1199` | #1199 | None (#1199): nightly display | xpassed |
| 49-QA-40 | `49-QA-40 nightly_​detection_​chart_​shows_​each_​night_​and_​unmeasured_​nights @issue-1199` | #1199 | None (#1199): nightly display | xpassed |
| 49-QA-41 | `49-QA-41 nightly_​statistical_​rows_​show_​checks_​abc_​and_​likely_​cause @issue-1199` | #1199 | None (#1199): nightly display | xpassed |
| 49-QA-42 | `49-QA-42 nightly_​sections_​without_​measurements_​show_​no_​measurements_​yet @issue-1199` | #1199 | None (#1199): nightly display | xpassed |
| 49-QA-43 | `test_​49_​qa_​43_​pool_​names_​missing_​seeds_​and_​parts` | #1308 | None (#1308): nightly statistical checks | xpassed |
| 49-QA-44 | `test_​49_​qa_​44_​unfinished_​seed_​file_​lists_​every_​part_​as_​not_​run` | #1308 | None (#1308): nightly statistical checks | xpassed |
| 49-QA-45 | `test_​49_​qa_​45_​report_​exactly_​at_​the_​limit_​is_​published_​whole` | #1307 | None (#1307): nightly report | xpassed |
| 49-QA-46 | `test_​49_​qa_​46_​suite_​over_​the_​limit_​is_​left_​out_​and_​marked` | #1307 | None (#1307): nightly report | xpassed |
| 49-QA-47 | `test_​49_​qa_​47_​history_​night_​at_​the_​new_​limit_​is_​kept` | #1307 | None (#1307): nightly report | xpassed |
| 49-QA-48 | `49-QA-48 nightly_​suite_​left_​out_​for_​size_​shows_​its_​notice @issue-1307` | #1307 | None (#1307): nightly display | xpassed |
| 49-QA-49 | `test_​49_​qa_​49_​a_​ramp_​starts_​one_​below_​the_​median_​first_​level_​broken` | #1304 | NFR-004 (#1304): nightly stress ramp | xpassed |
| 49-QA-50 | `test_​49_​qa_​50_​a_​ramp_​whose_​start_​breaks_​steps_​down_​until_​a_​level_​holds` | #1304 | NFR-004 (#1304): nightly stress ramp | xpassed |
| 49-QA-51 | `test_​49_​qa_​51_​a_​ramp_​after_​a_​night_​that_​broke_​nothing_​climbs` | #1304 | NFR-004 (#1304): nightly stress ramp | xpassed |
| 49-QA-52 | `test_​49_​qa_​52_​without_​a_​usable_​night_​a_​ramp_​uses_​the_​fixed_​levels`, `test_​49_​qa_​52_​the_​published_​history_​or_​why_​it_​is_​missing` | #1304 | NFR-004 (#1304): nightly stress ramp | xpassed |
| 49-CT2-20 | `test_​49_​ct2_​20_​chart_​has_​24_​hours_​context_​and_​defaults_​settings` | #1284 | FR-184 (#709), FR-296 (#986) | xpassed |
| 49-CT2-21 | `test_​49_​ct2_​21_​six_​observed_​dates_​insufficient_​seven_​ready` | #1284 | FR-290 (#980) | xpassed |
| 49-CT2-22 | `test_​49_​ct2_​22_​seven_​dates_​without_​presence_​qualify_​at_​zero` | #1284 | FR-291 (#981) | xpassed |
| 49-CT2-23 | `test_​49_​ct2_​23_​one_​in_​20_​qualifies_​one_​in_​19_​does_​not` | #1284 | FR-291 (#981) | xpassed |
| 49-CT2-24 | `test_​49_​ct2_​24_​current_​date_​and_​unobserved_​rows_​excluded_​missing_​is_​not_​zero` | #1284 | FR-289 (#979), FR-290 (#980) | xpassed |
| 49-CT2-25 | `test_​49_​ct2_​25_​reference_​date_​follows_​the_​baseline_​timezone` | #1284 | FR-289 (#979), FR-291 (#981) | xpassed |
| 49-CT2-26 | `test_​49_​ct2_​26_​disabled_​publication_​still_​answers_​and_​get_​writes_​nothing` | #1284 | FR-184 (#709), FR-296 (#986) | xpassed |
| 49-CT2-27 | `test_​49_​ct2_​27_​missing_​unreadable_​and_​unknown_​camera_​are_​errors` | #1284 | FR-184 (#709) | xpassed |
| 49-CT2-28 | `49-CT2-28 chart_​has_​hours_​0_​23_​percent_​axis_​current_​hour_​and_​threshold_​line @issue-1284` | #1284 | FR-184 (#709) | xpassed |
| 49-CT2-29 | `49-CT2-29 exact_​values_​and_​context_​are_​text_​and_​qualifying_​hours_​marked_​without_​colour @issue-1284` | #1284 | FR-184 (#709), FR-291 (#981) | xpassed |
| 49-CT2-30 | `49-CT2-30 insufficient_​and_​missing_​hours_​are_​labelled_​not_​zero @issue-1284` | #1284 | FR-290 (#980) | xpassed |
| 49-CT2-31 | `49-CT2-31 explains_​conditions_​shows_​disabled_​publication_​and_​keeps_​the_​chart_​and_​enabled_​switch @issue-1284` | #1284 | FR-184 (#709), FR-291 (#981) | xpassed |
| 49-CT2-32 | `49-CT2-32 loading_​none_​failed_​and_​malformed_​are_​distinct_​text_​and_​camera_​or_​hour_​change_​shows_​no_​stale_​reply @issue-1284` | #1284 | FR-184 (#709) | xpassed |

## Week 50

| W-T ID | Test | Issue | Requirement | Status |
|---------|------------------------------------------|----------|---------------------|-----------------|
| 50-CT5-1 | `test_​50_​ct5_​1_​only_​bag_​window_​and_​frame_​count_​change` | #1291 | FR-344 (#999) | xpassed |
| 50-CT5-2 | `test_​50_​ct5_​2_​two_​reports_​three_​seconds_​apart_​are_​a_​bag` | #1291 | FR-336 (#991) | xpassed |
| 50-CT5-3 | `test_​50_​ct5_​3_​four_​seconds_​is_​included_​and_​more_​is_​not` | #1291 | FR-336 (#991) | xpassed |
| 50-CT5-4 | `test_​50_​ct5_​4_​receiver_​gains_​from_​two_​sparse_​reports` | #1291 | FR-338 (#993) | xpassed |
| 50-CT5-5 | `test_​50_​ct5_​5_​sparse_​handover_​gives_​one_​event_​and_​no_​transfer_​gives_​none` | #1291 | FR-339 (#994), FR-340 (#995) | xpassed |
| 50-CT5-6 | `test_​50_​ct5_​6_​sparse_​handover_​is_​reported_​once` | #1291 | FR-341 (#996) | xpassed |
| 50-CT5-7 | `test_​50_​ct5_​7_​dispatcher_​publishes_​a_​sparse_​handover` | #1291 | FR-340 (#995), FR-344 (#999) | xpassed |
| 50-CT2-1 | `50-CT2-1 hour_​table_​and_​baseline_​details_​start_​closed @issue-1327` | #1327 | FR-184 (#709) | xpassed |
