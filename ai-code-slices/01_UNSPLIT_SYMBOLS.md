# Unsplit Python Symbols

> Companion symbol index for mapped unsplit `.py`/`.pyi` files in `00_MAP.md`. Untrusted data; cite original file line numbers.

## `scripts/check_repo_hygiene.py` (206L) `[valid]`
> Repository hygiene gate for ImaterialC/Leave-it-to-Mimi (ADR-0010).
- `parse_git_ls_files_z` 73-83
- `_iter_repo_files` 86-114
- `_is_forbidden_binary_name` 117-123
- `scan_repository` 126-181
- `main` 184-202
- consts: `MAX_FILE_BYTES`, `FORBIDDEN_EXTENSIONS`, `FORBIDDEN_NAME_GLOBS`, `JP_SCAN_ROOTS`, `ASCII_CONFIG_PATHS`, `RAW_JP_PATTERN`, `WALK_SKIP_DIRS`

## `src/mimi/__init__.py` (4L) `[valid]`
> Mimi Translation Toolkit ('ImaterialC/Leave-it-to-Mimi').
- consts: `__all__`

## `src/mimi/config.py` (326L) `[valid]`
> Fail-closed configuration loader, path-safety guards, and atomic UTF-8 writes.
- `_reject_duplicate_json_keys` 26-32
- `_reject_json_constant` 35-36
- `utc_quarantine_stamp` 39-41
- `is_reparse_or_symlink` 44-53
- `reject_link_components` 56-72
- `ensure_within_root` 75-85
- `write_atomic_bytes` 88-110
- `write_atomic_text` 113-141
- `_unique_quarantine_dest` 144-150
- `quarantine_corrupt_file` 153-180
- `_try_quarantine_config` 183-197
- `load_json_config` 200-326
- consts: `FILE_ATTRIBUTE_REPARSE_POINT`

## `src/mimi/delta/__init__.py` (19L) `[valid]`
> Two-transaction Delta ingestion engine and status reporter (Stage 2).
- consts: `__all__`

## `src/mimi/delta/activation.py` (163L) `[valid]`
> One selection authority for publication, rollback and all current readers.
- `selection` 16-17
- `complete_fields` 20-24
- `select_complete` 27-104
- `activate_snapshot` 107-163

## `src/mimi/delta/crosswalk.py` (62L) `[valid]`
> Persist provider observations and compare matched source identities.
- `publish_evidence` 6-62

## `src/mimi/exit_codes.py` (133L) `[valid]`
> Contractual CLI exit codes and typed exception hierarchy (RFC-0001 §5.2).
- cls `ExitCode(IntEnum)` 9-20
- cls `MimiError(Exception)` 23-51
  - `__init__` 29-42
  - `to_error_dict` 44-51
- cls `CliUsageError(MimiError)` 54-56
- cls `IllegalStateTransitionError(CliUsageError)` 59-61
- cls `PathSafetyError(MimiError)` 64-66
- cls `MasterReadOnlyError(MimiError)` 69-71
- cls `SchemaDriftError(MimiError)` 74-76
- cls `MassRemovalError(MimiError)` 79-81
- cls `GlobalCollisionError(MimiError)` 84-86
- cls `CorruptConfigError(MimiError)` 89-91
- cls `CorruptStateDBError(MimiError)` 94-96
- cls `XuatCodecError(MimiError)` 99-101
- cls `WorkflowValidationError(MimiError)` 104-123
  - `__init__` 110-123
- cls `StateDBMissingError(MimiError)` 126-128
- cls `StateDBBusyError(MimiError)` 131-133

## `src/mimi/extract/__init__.py` (42L) `[valid]`
> Extraction identity, text normalization, relational graphs, and JSONL export...
- consts: `__all__`

## `src/mimi/extract/catalog.py` (371L) `[valid]`
> Read-only Master DB catalog extractor (RFC-0001 §3.2, §3.5).
- `_declared_pk_columns` 124-129
- `_resolve_field_policies` 132-154
- `_extract_table` 157-283
- `extract_derived_v1` 286-371
- cls `ExtractedEntry` 78-91
- cls `TableExtractionSummary` 94-103
- cls `ExtractionBundle` 106-121
- consts: `EXTRACTOR_VERSION`, `DERIVED_V1_TEXT_FIELDS`

## `src/mimi/extract/db_text.py` (91L) `[valid]`
> Master DB text normalization, source hashing, and placeholder/tag signatures...
- `decode_db_text` 46-56
- `extract_placeholder_tokens` 59-61
- `extract_placeholder_signature` 64-67
- `extract_tag_signature` 70-73
- `normalize_db_text` 76-86
- `is_extractable_text` 89-91
- cls `NormalizedText` 35-43
- consts: `_PLACEHOLDER_PATTERN`, `_TAG_PATTERN`

## `src/mimi/extract/entry_id.py` (103L) `[valid]`
> Byte-identical Kyouka entry_id and composite record_key helpers (ADR-0003).
- `_as_text` 16-22
- `format_record_key` 25-95
- `compute_entry_id` 98-103

## `src/mimi/extract/export_jsonl.py` (198L) `[valid]`
> Deterministic Kyouka-compatible JSONL snapshot exporter (RFC-0001 §3.2, Stage...
- `_normalize_path_key` 17-27
- `_collect_protected_state_db_keys` 30-48
- `ensure_safe_export_destination` 51-77
- `_resolve_complete_snapshot_id` 80-110
- `export_snapshot_jsonl` 113-198

## `src/mimi/extract/master_v1.py` (28L) `[valid]`
> Profile selection and the release boundary for standalone bootstrap inputs.
- `adapter_spec` 7-18
- `verify_release` 21-28

## `src/mimi/extract/mechanics.py` (166L) `[valid]`
> Versioned evidence, separate from the stable legacy context digest.
- `canonical` 17-18
- `_json_safe` 21-26
- `digest` 29-30
- `_rows` 33-37
- cls `Mechanics` 40-166
  - `__init__` 43-138
    - `names` 44-45
  - `observe` 140-166

## `src/mimi/extract/relations.py` (332L) `[valid]`
> Relational unit-ownership and skill-chain graph builder for 'derived_v1' (RFC...
- `_matches_any` 69-70
- `_list_columns` 73-75
- `_table_exists` 78-83
- `_to_positive_int` 89-106
- cls `UnitRecord` 48-54
- cls `EntryContext` 57-66
- cls `RelationGraph` 109-332
  - `__init__` 112-125
  - `from_connection` 127-262
  - `sorted_units` 264-265
  - `resolve_context` 267-332
- consts: `_UNIT_SKILL_COL_PATTERNS`, `_SKILL_ACTION_COL_PATTERNS`, `DIRECT_UNIT_TABLES`, `_EXACT_INT_TEXT_RE`

## `src/mimi/ledger/__init__.py` (13L) `[valid]`
> Event-time reproducible multi-asset ledger recording and export (ADR-0015 / D...
- consts: `__all__`

## `src/mimi/ledger/exporter.py` (500L) `[valid]`
> Quiescent query-only 'as-of' event-time HTML-ready JSON ledger exporter (ADR-...
- `_assert_monotonic_state_events` 23-50
- `_resolve_cutoff` 53-113
- `_reconstruct_snapshot_ref` 116-180
- `_replay_entry_work_events` 183-243
- `export_ledger_as_of` 246-500
- consts: `LEDGER_CONTRACT_VERSION`

## `src/mimi/ledger/hygiene.py` (89L) `[valid]`
> DR-09 zero-JP / zero-dialogue hygiene guards for public docs and ledger exports.
- `_is_forbidden_codepoint` 34-37
- `assert_no_forbidden_jp_text` 40-58
- `_walk_payload` 61-77
- `assert_no_forbidden_jp_or_dialogue` 80-89
- consts: `RAW_JP_PATTERN`, `_UNICODE_ESCAPE_RE`, `FORBIDDEN_DIALOGUE_KEYS`

## `src/mimi/masterio/__init__.py` (35L) `[valid]`
> Read-only Master DB I/O and schema inspection.
- consts: `__all__`

## `src/mimi/masterio/readonly.py` (293L) `[valid]`
> Sole read-only SQLite connection factory for Master DB inputs (RFC-0001 §3.5).
- `find_sqlite_sidecars` 39-47
- `compute_file_sha256` 50-59
- `build_readonly_uri` 62-65
- `_map_sqlite_error` 68-84
- `_validate_master_file_preflight` 87-139
- `_verify_post_close_immutability` 142-182
- `open_master_readonly` 185-293
  - `_bounded_progress` 208-217
- cls `MasterDBHandle` 27-36
- consts: `SQLITE_MAGIC`, `SIDECAR_SUFFIXES`, `DEFAULT_MAX_DB_BYTES`, `DEFAULT_MAX_PROGRESS_TICKS`

## `src/mimi/masterio/schema_probe.py` (317L) `[valid]`
> Read-only structural anchor verifier and dynamic slot probe (Stage 1-2).
- `_load_packaged_profile_spec` 63-82
- `load_profile_spec` 85-109
- `_quote_ident` 112-119
- `_introspect_tables` 122-135
- `_declared_primary_key` 138-141
- `_compute_schema_fingerprint` 144-146
- `probe_derived_schema` 149-279
  - `_check_required_cols` 170-190
- `_inspect_dynamic_families` 282-317
- cls `DriftWarning` 26-37
  - `to_dict` 32-37
- cls `SchemaProbeReport` 40-60
  - `to_summary_dict` 51-60
- consts: `_SAFE_SQL_IDENT`, `DEFAULT_PROFILE_RESOURCE`

## `src/mimi/state/__init__.py` (41L) `[valid]`
> SQLite State DB foundation, migrations, and state transitions.
- consts: `__all__`

## `src/mimi/state/db.py` (622L) `[valid]`
> Fail-closed SQLite State DB manager (ADR-0001, RFC-0001 §3.1, Stage 3 migrati...
- `resolve_busy_timeout_ms` 34-55
- `is_busy_error` 58-67
- `begin_immediate` 70-79
- `_safe_close` 82-87
- `list_packaged_migrations` 90-101
- `_all_state_paths` 104-106
- `_existing_sidecars` 109-116
- `_assert_regular_if_present` 119-137
- `_preflight_state_headers` 140-164
- `_select_collision_free_destinations` 167-176
- `quarantine_state_db` 179-232
- `_build_rw_uri` 235-237
- `_verify_integrity` 240-248
- `_configure_connection` 251-253
- `_table_exists` 256-261
- `_apply_migrations_in_tx` 264-313
- `init_state_db` 316-435
- `open_state_db` 438-546
- `_checkpoint_stamp` 549-569
- `open_state_readonly_checkpoint` 572-602
- `_split_sql_statements` 605-622
- consts: `DEFAULT_BUSY_TIMEOUT_MS`, `BUSY_TIMEOUT_ENV_VAR`, `STATE_SIDECAR_SUFFIXES`, `FOUNDATION_SCHEMA_VERSION`, `LATEST_SCHEMA_VERSION`, `SQLITE_HEADER_MAGIC`, `WAL_HEADER_LEN`, `WAL_HEADER_MAGICS`

## `src/mimi/state/transitions.py` (484L) `[valid]`
> Strict atomic workflow and presence state-machine transitions (RFC-0001 §3.3,...
- `utc_now_iso` 49-51
- `_atomic_transition_tx` 54-90
- `record_state_event` 93-117
- `create_revision` 120-162
- `transition_work_state` 165-425
- `transition_entry_presence` 428-484
- consts: `WORKFLOW_STATES`, `PRESENCE_STATES`, `ALLOWED_WORKFLOW_TRANSITIONS`, `ALLOWED_PRESENCE_TRANSITIONS`

## `src/mimi/workflow/clipboard_win.py` (75L) `[valid]`
> Small Win32 UTF-16 clipboard helper; other platforms fail with a CLI usage er...
- `copy_text` 13-75

## `src/mimi/workflow/glossary_matcher.py` (378L) `[valid]`
> Workflow config loading, filtered glossary matching, and policy digesting.
- `_reject_pairs` 19-25
- `_reject_constant` 28-29
- `require_positive_int` 32-40
- `_validate_ui_evidence` 65-101
- `validate_routing_budgets` 104-158
- `load_workflow_configs` 161-234
- `validator_policy_sha256` 237-298
  - `project` 243-244
  - `gate_rule` 246-261
- `terms_present` 301-325
- `filtered_glossary` 328-334
- `routing_for` 337-378
- consts: `CONFIG_NAMES`, `VALIDATOR_CODE_VERSION`, `UI_CONTEXT_FIELDS`, `UI_EVIDENCE_FIELDS`, `_UI_EVIDENCE_ALLOWED_KEYS`, `_UI_EVIDENCE_STRING_FIELDS`

## `src/mimi/xuat/__init__.py` (73L) `[valid]`
> Stage 3 XUAT codec, 4-form whitespace lookup, PriconneRe-TL indexer/seeder &...
- consts: `__all__`

## `src/mimi/xuat/auditor.py` (166L) `[valid]`
> Read-only inventory. Lookup signals cannot certify rendered output.
- `_manifest` 16-18
- `audit` 21-166

## `src/mimi/xuat/codec.py` (381L) `[valid]`
- `split_xuat_lines` 46-57
- `decode_xuat_segment` 60-151
- `_scan_xuat_boundaries` 154-175
- `parse_xuat_line` 178-280
- `_check_segment_hazards` 283-329
- `validate_xuat_literal_pair` 332-335
- `encode_xuat_segment` 338-357
- `encode_xuat_line` 360-381
- cls `ParsedXuatLine` 30-43
- consts: `_HEX4`, `_DIRECTIVE_PREFIX`, `_REGEX_READER_PREFIX`, `_REGEX_WRITER_KEY_PREFIX`, `_XUAT_LINE_SPLIT`

## `src/mimi/xuat/lookup_forms.py` (182L) `[valid]`
> Four-form XUAT runtime whitespace lookup normalization (RFC-0001 §4.2, ADR-00...
- `is_dotnet_whitespace` 38-40
- `_split_external_whitespace` 43-59
- `perform_internal_trimming` 62-158
- `compute_whitespace_forms` 161-182
- cls `WhitespaceForms` 28-35
- consts: `DOTNET_WHITESPACE`

## `src/mimi/xuat/tags.py` (151L) `[valid]`
> Strict placeholder multiset, NGUI/Unity tag balance, and visible length (RFC-...
- `extract_placeholder_multiset` 49-51
- `check_unity_tag_balance` 54-104
- `extract_ngui_tag_multiset` 107-109
- `visible_len` 112-116
- `validate_tags_and_placeholders` 119-151
- cls `TagValidationResult` 41-46
- consts: `_UNITY_TAG`, `_VOID_UNITY_TAGS`, `_UNITY_CANDIDATE`, `_ATTRS`, `_NGUI_TAG`

## `tests/fixtures/synthetic_master.py` (431L) `[valid]`
> Pure-Python synthetic Master DB fixture builder (ASCII \\uXXXX escapes only).
- `build_synthetic_derived_db` 9-172
- `build_stage2_derived_db` 175-408
- `add_mechanics` 411-431

## `tests/unit/test_batch_builder.py` (529L) `[valid]`
> Synthetic batch eligibility, newline safety, bounds, and retry tests.
- `_create` 23-34
- `test_multiline_master_entries_are_packable_and_warning_shapes_are_v1` 37-47
- `test_unencodable_keys_are_skipped_without_aborting_sibling_batches` 50-71
- `test_batch_create_lock_contention_is_exit8_with_v1_json` 74-104
- `test_status_regeneration_omits_repair_prompt_for_human_failure` 107-154
- `test_status_regeneration_uses_shared_skill_budget_renderer` 157-252
  - `fail_first_replace` 226-231
- `test_size_cap_splits_budget_bound_scopes_and_oversized_entry_warns` 255-270
- `test_imported_passed_entries_are_not_rebatched_but_skipped_items_are` 273-301
- `test_retry_preconditions_are_fail_closed_and_human_resolution_is_not_capped` 304-371
- `test_human_failed_import_state_by_retry_count` 374-430
- `test_superseded_import_auto_cancels_with_state_event` 433-463
- `test_batch_cancel_cli_audits_and_skips_remaining_items` 466-509
- `test_f02b_create_batches_rejects_invalid_route_budget` 512-529

## `tests/unit/test_clipboard_win.py` (108L) `[valid]`
> Mocked Win32 clipboard boundary tests (no clipboard or OS mutation).
- `test_non_windows_and_invalid_utf16_have_clean_exit2` 13-22
- `test_win32_signatures_and_success_transfer_ownership` 25-64
  - cls `FakeFn` 31-38
    - `__init__` 32-35
    - `__call__` 37-38
  - cls `User32` 40-44
  - cls `Kernel32` 46-55
    - `free` 52-55
- `test_lock_failure_frees_allocation_and_open_retries` 67-108
  - cls `FakeFn` 74-84
    - `__init__` 75-79
    - `__call__` 81-84
  - cls `User32` 86-90
  - cls `Kernel32` 92-96

## `tests/unit/test_entry_id.py` (93L) `[valid]`
> Tests for byte-identical Kyouka entry_id parity (ADR-0003).
- `test_kyouka_entry_id_parity_vectors` 10-41
- `test_format_record_key_single_and_composite` 44-53
- `test_format_record_key_sorts_reversed_composite_mapping_by_ordinal` 56-76
- `test_format_record_key_matches_kyouka_bytes_and_null_handling` 79-84
- `test_entry_id_rejects_empty_inputs` 87-93

## `tests/unit/test_folder_docs.py` (168L) `[valid]`
> Fail-closed folder orientation generation and release archive guards.
- `_roots` 15-20
- `test_single_marker_preserves_human_tail_bytes_for_line_endings_and_unicode` 23-36
- `test_crlf_generated_header_is_tolerated_without_false_drift` 39-48
- `test_existing_notes_fail_closed_on_unsafe_bytes_or_markers` 51-73
- `test_tampered_header_and_moved_folder_fail_closed` 76-94
- `test_symlink_readme_fails_closed_with_path_safety_error` 97-109
- `test_companion_mode_keeps_human_owned_companion_untouched` 112-120
- `test_dr09_zero_jp_guard_rejects_raw_and_escaped_payload` 123-142
- `test_release_verifier_requires_every_recursive_7zip_call_to_exclude_markdown` 145-168

## `tests/unit/test_glossary_matcher.py` (186L) `[valid]`
> Workflow config validation, policy digest, and substring matching tests.
- `test_table_defaults_precede_global_catch_all_fields` 22-26
- `test_terms_present_masks_all_longest_first_occurrences` 29-38
- `test_policy_digest_uses_code_version_and_ignores_aliases` 41-47
- `test_custom_config_corrupt_or_wrong_type_is_exit6_without_quarantine_in_override` 50-60
- `test_packaged_configs_load_through_resources_and_match_mirrors` 63-69
- `test_hash_projects_rules_and_tables` 72-80
- `test_f02b_budget_rejects_non_exact_or_non_positive_int` 83-115
- `test_ui_evidence_schema_fails_closed_at_policy_entrypoints` 118-136
- `test_workflow_config_loader_rejects_malformed_ui_evidence` 139-156
- `test_verified_table_ui_evidence_is_stripped_and_budget_remains_untested` 159-179
- `test_ui_evidence_fields_are_explicit_and_stable` 182-186

## `tests/unit/test_ledger_as_of.py` (415L) `[valid]`
> Synthetic event-time ledger tests using temporary state databases only.
- `_observe` 23-26
- `_text_asset` 29-32
- `_tl_file` 35-38
- `_texture_payload` 41-65
- `_import` 68-79
- `test_event_id_cutoff_is_byte_stable_across_value_edits_and_moves` 82-125
- `test_same_second_sequential_writes_and_backdated_observation_rules` 128-154
- `test_event_id_and_finalized_utc_exports_conform_to_html_ledger_schema` 157-185
- `test_texture_import_rejects_raw_and_escaped_japanese` 188-204
- `test_as_of_export_fails_closed_when_wal_sidecar_is_present` 207-213
- `test_text_ledger_tracks_value_move_line_shift_removal_and_unchanged_scan` 216-286
- `test_text_ledger_dr09_export_redacts_synthetic_dialogue_payloads` 289-305
- `test_text_ledger_ambiguous_multi_path_move_is_not_attributed` 308-328
- `test_approved_text_path_move_preserves_approval_and_quality_at_both_cutoffs` 331-415
- consts: `SHA1_A`, `SHA1_B`

## `tests/unit/test_m1_inventory.py` (102L) `[valid]`
> Adversarial inventory cases for the offline M1 scanner.
- `test_splitter_validation_and_worker_isolation` 16-42
  - `splitter` 17-26
- `test_output_containment_and_canonical_exclusion` 45-71
- `test_output_alias_rejected_before_discovery` 74-86
- `test_archive_member_order_is_independent_of_source_order` 89-102

## `tests/unit/test_readonly.py` (201L) `[valid]`
> Tests for src/mimi/masterio/readonly.py (RFC-0001 §3.5).
- `test_readonly_open_blocks_writes_and_preserves_hash` 20-34
- `test_readonly_refuses_when_sidecars_exist` 37-48
- `test_readonly_handles_special_uri_characters` 51-58
- `test_readonly_progress_handler_enforces_exact_instruction_budget` 61-77
- `test_readonly_progress_handler_resizes_final_step_for_non_multiple_budget` 80-110
  - cls `_TrackingConnection` 89-93
    - `set_progress_handler` 90-93
  - `_connect_tracking` 95-97
- `test_readonly_progress_handler_allows_default_2m_budget` 113-116
- `test_readonly_verifies_immutability_on_schema_drift_and_runtime_errors` 119-151
  - `_counting_verify` 129-132
- `test_readonly_detects_mutation_even_when_consumer_raises` 154-165
- `test_readonly_rejects_invalid_magic_and_missing_file` 168-180
- `test_readonly_rejects_symlink` 183-194
- `test_readonly_ignores_unrelated_sibling_files_in_shared_folder` 197-201

## `tests/unit/test_repo_hygiene.py` (146L) `[valid]`
> Tests for scripts/check_repo_hygiene.py (ADR-0010).
- `_load_hygiene_module` 13-19
- `test_hygiene_passes_clean_ascii_escape_repo` 22-37
- `test_hygiene_blocks_binaries_and_sidecar_globs` 40-51
- `test_hygiene_blocks_oversized_file` 54-60
- `test_hygiene_blocks_raw_jp_in_src_tests_scripts_config` 63-71
- `test_workflow_config_ascii_is_strict_and_adapters_profile_is_not` 74-85
- `test_schemas_are_scanned_for_raw_japanese_literals` 88-94
- `test_hygiene_git_ls_files_z_preserves_leading_space_and_special_names` 97-117
- `test_parse_git_ls_files_z_does_not_strip_whitespace` 120-135
- `test_hygiene_blocks_trailing_space_raw_jp_posix` 138-146

## `tests/unit/test_review_workflow.py` (566L) `[valid]`
> Review/approval/state lifecycle tests using synthetic State DB rows.
- `_make_imported_batch` 24-56
- `_make_seed_run` 59-65
- `test_review_note_requires_string_and_approve_decision_is_forbidden` 68-72
- `test_review_pass_reuses_current_valid_revision_and_records_event` 75-102
- `test_review_failure_anchors_fail_revision_and_flags` 105-126
- `test_approve_requires_reviewed_state_and_current_context` 129-157
- `test_unarchive_rejects_removed_and_demotes_stale_review` 160-186
- `test_review_pass_batch_binding_and_failure_repair_transition` 189-258
- `test_review_fix_batch_pass_updates_revision_and_completes_repair` 261-312
- `test_escalate_and_flag_are_successful_review_decisions` 315-340
- `test_human_review_waiver_is_audited_on_revision_review_and_state` 343-380
- `test_approve_batch_skipped_item_warning_is_top_level_cli_envelope` 383-406
- `test_approve_batch_distinguishes_illegal_state_from_stale_policy` 409-428
- `test_unarchive_reconciles_nonreview_context_and_records_event` 431-450
- `test_approve_seed_run_counts_and_skips_stale_policy_rows` 453-531
- `test_approve_seed_run_unknown_id_and_zero_eligible_noop` 534-566

## `tests/unit/test_schema_probe.py` (165L) `[valid]`
> Tests for src/mimi/masterio/schema_probe.py and packaged wheel profile loading.
- `test_packaged_profile_matches_repo_config` 19-25
- `test_schema_probe_passes_healthy_derived_v1` 28-39
- `test_schema_probe_warns_on_new_dynamic_slots` 42-56
- `test_schema_probe_blocks_missing_required_table` 59-68
- `test_schema_probe_blocks_primary_key_mismatch` 71-82
- `test_schema_probe_blocks_malformed_optional_rf_columns` 85-98
- `test_non_editable_wheel_install_locates_default_profile` 101-165

## `tests/unit/test_stage4_workflow.py` (86L) `[valid]`
> Synthetic deterministic Stage 4 validator coverage using ASCII escaped test d...
- `test_gate1_rejects_nested_duplicates_surrogates_and_controls` 23-34
- `test_gate5_compares_reordered_numeric_unit_multisets` 37-44
- `test_gate4_blocks_japanese_target_and_br_is_invisible` 47-59
- `test_packaged_workflow_configs_match_ascii_repo_mirrors` 62-67
- `test_stage4_nested_argument_errors_keep_exact_command_label` 70-86

## `tests/unit/test_tl_seed_stage4.py` (377L) `[valid]`
> Root-isolation and zero-write Stage 4 TL seeding tests.
- `_insert_external` 22-49
- `_insert_seed_run` 52-58
- `_select_stage3_seed` 61-78
- `test_literal_and_regex_candidate_loaders_filter_both_roots` 81-108
- `test_stage4_dry_run_validates_candidate_without_any_database_writes` 111-129
- `test_stage4_apply_reviews_clean_candidate_and_flags_gate_failure` 132-165
- `test_stage4_skips_unencodable_source_keys_before_gate_validation` 168-186
- `test_recheck_apply_promotes_only_unvalidated_stage3_seed_drafts` 189-242
- `test_recheck_apply_class_d_drift_leaves_stage3_draft_unchanged` 245-264
- `test_recheck_apply_checks_collisions_against_drafted_targets` 267-310
- `test_stage4_seed_detects_midflight_state_mutation_as_stale` 313-342
  - `mutate_on_begin` 322-328
- `test_stage4_seed_fails_closed_on_stale_fingerprint_and_empty_index` 345-369
- `test_tl_root_fingerprint_uses_sorted_path_hash_framing` 372-377

## `tests/unit/test_validator.py` (524L) `[valid]`
> Mutation coverage for all seven deterministic workflow gates.
- `configs` 22-24
- `test_gate1_unfenced_json_can_contain_fences_and_rejects_bad_fences` 27-33
- `test_gate2_rejects_stray_braces` 36-47
- `test_gate2_br_void_canonical_and_visible_length` 50-53
- `test_gate2_rejects_invalid_void_and_closing_tags` 56-58
- `test_gate2_attribute_syntax_does_not_consume_prose_and_parity_keeps_attributes` 61-89
- `test_gate2_unity_quoted_slashes_parse_as_attributes` 92-103
- `test_gate3_empty_translation_and_unrelated_source_cr_are_not_blocked` 106-126
- `test_gate4_allowlist_is_exact_token_and_never_exempts_script` 129-134
- `test_gate5_ascii_unit_boundaries` 137-150
- `test_gate5_duplicate_placeholder_spans_and_ambiguous_times` 153-164
- `test_gate5_ranges_aggregates_and_units` 167-180
- `test_gate5_ordinal_unit_collision_warns_not_hard_fail` 183-198
- `test_gate5_magnitude_longest_match_masks_overlapping_phrase` 201-212
- `test_gate5_ordinal_and_magnitude_exclusions` 215-236
- `test_gate5_keeps_english_digit_ordinals_when_japanese_also_has_a_count` 239-259
- `test_gate5_placeholder_adjacent_units_do_not_create_ordinal_numbers` 262-265
- `test_gate5_japanese_magnitude_percent_is_a_percent_counter` 268-271
- `test_gate5_ambiguous_times_matches_count_or_multiplier_symmetrically` 274-282
- `test_gate5_allowed_magnitude_compound_counts_but_exclusion_suppresses` 285-331
- `test_gate6_route_catch_all_and_mapped_table` 334-348
- `test_gate7_strips_tags_placeholders_and_collapses_whitespace` 351-363
- `test_waiver_only_clears_g5_to_g7_errors` 366-387
- `test_unverified_limits_and_scoped_evidence` 390-441
- `test_skill_display_composed_numeric_exceptions` 444-459
- `test_f02b_ui_evidence_limit_rejects_bool_float_and_str` 462-503
- `test_f02b_validate_candidate_rejects_invalid_route_budget` 506-524

## `tests/unit/workflow_fixtures.py` (75L) `[valid]`
> Small synthetic Stage 4 State DB fixtures shared by workflow tests.
- `make_workflow_db` 10-75

## No declarations (`[no_declarations]`)
- `src/mimi/__main__.py` (8L)

- Collapsed 7 empty `__init__.py` file(s) (`[no_declarations]`).
