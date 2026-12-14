# `tests/unit/test_extract_delta.py` — 976L | 37.1 KB | `python_ast` (valid) | Base: `05cb649` | sha256-lf:b02b4a20c7ac
> Cite original lines (`orig_line = slice_start + local_line - 1`).

## Context
- **Imports:** `__future__`, `json`, `sqlite3`, `pathlib`, `pytest`, `mimi`, `tests`

## Slices

| # | Slice | Orig Lines | KB | Span |
|---:|---|---:|---:|---|
| 1 | [`01_L1-537.py.txt`](01_L1-537.py.txt) | 1-537 | 20.9 | module: `test_db_text_normalization_per_field_policy_and_signatures`..`test_delta_tx2_revalidates_duplicate_baseline_and_rowcount_guard` (8) |
| 2 | [`02_L538-976.py.txt`](02_L538-976.py.txt) | 538-976 | 16.2 | module: `test_delta_post_ingest_detects_foreign_key_violation`..`test_export_jsonl_writes_deterministic_records_and_protects_state_db` (6) |

## Symbols

### `module`
- `test_db_text_normalization_per_field_policy_and_signatures` 42-82 [1]
- `test_extract_derived_v1_per_field_newline_policy_and_deep_rf_closure` 85-111 [1]
- `test_rf_base_skill_retargeting_changes_context_sha256_and_demotes_approval` 114-191 [1]
- `test_delta_never_auto_resurrects_manually_archived_entry` 194-231 [1]
- `test_delta_observes_preparing_row_before_extraction_and_marks_failed_on_drift` 234-285 [1]
  - `_observing_extract` 247-264 [1]
- `test_delta_concurrent_lease_protection_and_expired_lease_takeover` 288-345 [1]
  - `_hook_live_collision` 305-313 [1]
  - `_hook_expired_takeover` 322-332 [1]
- `_assert_competing_writer_is_locked` 348-354 [1]
- `test_delta_tx2_revalidates_duplicate_baseline_and_rowcount_guard` 357-535 [1]
  - `_spy_verify_for_dup` 378-382 [1]
  - `_extract_then_insert_concurrent_complete` 384-401 [1]
  - `_spy_baseline` 442-447 [1]
  - `_extract_then_inject_complete_baseline` 449-481 [1]
  - `_extract_and_flip_status_externally` 507-512 [1]
- `test_delta_post_ingest_detects_foreign_key_violation` 538-562 [2]
- `test_delta_ingest_idempotent_noop_and_preparing_sweep` 565-601 [2]
- `test_delta_raw_drift_context_demotion_modified_removed_restored` 604-723 [2]
  - `_approve` 615-659 [2]
- `test_delta_mass_removal_circuit_breaker_aborts_and_allows_override` 726-764 [2]
- `test_state_transitions_enforce_review_gate_and_atomic_audit_rollback` 767-937 [2]
  - `_boom_audit` 829-830 [2]
- `test_export_jsonl_writes_deterministic_records_and_protects_state_db` 940-976 [2]
