# `tests/unit/test_state_db.py` — 717L | 28.5 KB | `python_ast` (valid) | Base: `e3ea857` | sha256-lf:abb8aca99bff
> Cite original lines (`orig_line = slice_start + local_line - 1`).

## Context
- **Imports:** `__future__`, `importlib`, `os`, `sqlite3`, `pathlib`, `pytest`, `mimi`

## Slices

| # | Slice | Orig Lines | KB | Span |
|---:|---|---:|---:|---|
| 1 | [`01_L1-347.py.txt`](01_L1-347.py.txt) | 1-347 | 13.4 | module: `test_init_and_open_state_db_stage3_schema`..`test_upgrade_exact_0004_to_0006_is_additive_and_fk_clean` (5) |
| 2 | [`02_L348-717.py.txt`](02_L348-717.py.txt) | 348-717 | 15.2 | module: `test_v_compiled_requires_all_current_approval_pins_and_latest_ok_compile`..`test_atomic_write_and_path_containment` (13) |

## Symbols

### `module`
- `test_init_and_open_state_db_stage3_schema` 57-102 [1]
- `test_entry_unit_links_enforces_snapshot_entries_composite_fk` 105-156 [1]
- `test_full_integrity_check_detects_foreign_key_violation` 159-183 [1]
- `test_upgrade_stage1_0001_and_stage2_0002_db_to_stage3_0004` 186-311 [1]
- `test_upgrade_exact_0004_to_0006_is_additive_and_fk_clean` 314-345 [1]
- `test_v_compiled_requires_all_current_approval_pins_and_latest_ok_compile` 348-448 [2]
- `test_migration_0005_rejects_invalid_enums_and_retry_bounds` 451-478 [2]
- `test_open_state_db_fails_closed_when_missing` 481-487 [2]
- `test_init_preserves_and_quarantines_orphaned_sidecars_when_main_missing` 490-520 [2]
- `test_init_and_open_reject_directory_without_quarantining_it` 523-541 [2]
- `test_corrupt_state_db_quarantines_main_and_wal_sidecars_colon_free` 544-566 [2]
- `test_quarantine_rolls_back_on_second_rename_failure_and_raises_exit_6` 569-599 [2]
  - `_fail_second_replace` 581-586 [2]
- `test_quarantine_never_overwrites_existing_backup` 602-613 [2]
- `test_valid_db_with_corrupt_wal_sidecar_quarantines_full_set` 616-631 [2]
- `test_corrupt_btree_after_valid_header_closes_handle_and_quarantines` 634-648 [2]
- `test_state_db_busy_raises_exit_8_without_quarantine` 651-664 [2]
- `test_corrupt_and_unreadable_config_return_exit_6` 667-707 [2]
  - `_deny_read` 689-692 [2]
  - `_deny_link_walk` 700-701 [2]
- `test_atomic_write_and_path_containment` 710-717 [2]
