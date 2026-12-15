# `tests/unit/test_extract_delta.py` — 991L | 37.7 KB | `python_ast` (valid) | Base: `e7d55f6` | sha256-lf:6d862f81ea7f
> Cite original lines (`orig_line = slice_start + local_line - 1`).

## Context
- **Imports:** `__future__`, `json`, `sqlite3`, `pathlib`, `pytest`, `mimi`, `tests`

## Slices

| # | Slice | Orig Lines | KB | Span |
|---:|---|---:|---:|---|
| 1 | [`01_L1-550.py.txt`](01_L1-550.py.txt) | 1-550 | 21.4 | module: `test_db_text_normalization_per_field_policy_and_signatures`..`test_delta_tx2_revalidates_duplicate_baseline_and_rowcount_guard` (8) |
| 2 | [`02_L551-991.py.txt`](02_L551-991.py.txt) | 551-991 | 16.3 | module: `test_delta_post_ingest_detects_foreign_key_violation`..`test_export_jsonl_writes_deterministic_records_and_protects_state_db` (6) |

## Symbols

### `module`
- `test_db_text_normalization_per_field_policy_and_signatures` 46-86 [1]
- `test_extract_derived_v1_per_field_newline_policy_and_deep_rf_closure` 89-115 [1]
- `test_rf_base_skill_retargeting_changes_context_sha256_and_demotes_approval` 118-197 [1]
- `test_delta_never_auto_resurrects_manually_archived_entry` 200-237 [1]
- `test_delta_observes_preparing_row_before_extraction_and_marks_failed_on_drift` 240-291 [1]
  - `_observing_extract` 253-270 [1]
- `test_delta_concurrent_lease_protection_and_expired_lease_takeover` 294-351 [1]
  - `_hook_live_collision` 311-319 [1]
  - `_hook_expired_takeover` 328-338 [1]
- `_assert_competing_writer_is_locked` 354-360 [1]
- `test_delta_tx2_revalidates_duplicate_baseline_and_rowcount_guard` 363-548 [1]
  - `_spy_verify_for_dup` 384-388 [1]
  - `_extract_then_insert_concurrent_complete` 390-407 [1]
  - `_spy_baseline` 448-453 [1]
  - `_extract_then_inject_complete_baseline` 455-494 [1]
  - `_extract_and_flip_status_externally` 520-525 [1]
- `test_delta_post_ingest_detects_foreign_key_violation` 551-575 [2]
- `test_delta_ingest_idempotent_noop_and_preparing_sweep` 578-614 [2]
- `test_delta_raw_drift_context_demotion_modified_removed_restored` 617-738 [2]
  - `_approve` 629-674 [2]
- `test_delta_mass_removal_circuit_breaker_aborts_and_allows_override` 741-779 [2]
- `test_state_transitions_enforce_review_gate_and_atomic_audit_rollback` 782-952 [2]
  - `_boom_audit` 844-845 [2]
- `test_export_jsonl_writes_deterministic_records_and_protects_state_db` 955-991 [2]
