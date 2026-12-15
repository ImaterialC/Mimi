# `tests/unit/test_cli_envelope.py` — 713L | 24.4 KB | `python_ast` (valid) | Base: `e7d55f6` | sha256-lf:ba1790dad4d5
> Cite original lines (`orig_line = slice_start + local_line - 1`).

## Context
- **Imports:** `__future__`, `json`, `os`, `sqlite3`, `subprocess`, `sys`, `pathlib`, `pytest`, `mimi`, `tests`

## Slices

| # | Slice | Orig Lines | KB | Span |
|---:|---|---:|---:|---|
| 1 | [`01_L1-325.py.txt`](01_L1-325.py.txt) | 1-325 | 10.6 | module: `_run_mimi`..`test_cli_check_codec_exit_7_emits_error_envelope_for_active_invalid_candidate` (6) |
| 2 | [`02_L326-713.py.txt`](02_L326-713.py.txt) | 326-713 | 13.8 | module: `test_external_pathological_regex_fails_closed_with_bounded_cli_runtime`..`test_approve_batch_id_zero_is_not_treated_as_missing` (12) |

## Symbols

### `module`
- `_run_mimi` 32-49 [1]
- `test_cli_json_help_and_version_emit_valid_envelopes` 52-65 [1]
- `test_cli_json_init_and_db_inspect_success` 68-91 [1]
- `test_cli_json_stage2_ingest_noop_status_export_and_mass_removal` 94-166 [1]
- `test_cli_json_stage3_index_seed_and_check_collisions` 169-281 [1]
- `test_cli_check_codec_exit_7_emits_error_envelope_for_active_invalid_candidate` 284-323 [1]
- `test_external_pathological_regex_fails_closed_with_bounded_cli_runtime` 326-395 [2]
  - `prepare_workspace` 331-340 [2]
  - `run_bounded_cli` 342-356 [2]
- `test_cli_export_jsonl_refuses_state_db_and_sidecar_overwrite` 398-433 [2]
- `test_cli_json_argument_error_emits_envelope_exit_2` 436-440 [2]
- `test_cli_json_sidecar_and_schema_drift_exit_codes` 443-470 [2]
- `test_cli_json_corrupt_profile_config_exit_6` 473-491 [2]
- `test_m2_docs_and_ledger_commands_emit_json_contract_envelopes` 494-553 [2]
- `test_m2_cli_error_envelopes_cover_usage_master_config_and_validation_exits` 556-589 [2]
- `test_cli_json_state_db_corrupt_exit_6_and_busy_exit_8_subprocess` 592-626 [2]
- `test_cli_init_rejects_workspace_link_before_creating_subdirs` 629-658 [2]
- `test_cli_json_unexpected_exception_emits_exit_1` 661-671 [2]
  - `_boom` 662-663 [2]
- `test_stage4_status_counts_and_nested_usage_labels_are_additive` 674-697 [2]
- `test_approve_batch_id_zero_is_not_treated_as_missing` 700-713 [2]
