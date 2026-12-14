# `tests/unit/test_state_db.py` — 690L | 26.8 KB | `python_ast` (valid) | Base: `05cb649` | sha256-lf:10542c7b297e
> Cite original lines (`orig_line = slice_start + local_line - 1`).

## Context
- **Imports:** `__future__`, `importlib`, `os`, `sqlite3`, `pathlib`, `pytest`, `mimi`

## Slices

| # | Slice | Orig Lines | KB | Span |
|---:|---|---:|---:|---|
| 1 | [`01_L1-343.py.txt`](01_L1-343.py.txt) | 1-343 | 13.2 | module: `test_init_and_open_state_db_stage3_schema`..`test_upgrade_exact_0004_to_0005_is_additive_and_fk_clean` (5) |
| 2 | [`02_L344-690.py.txt`](02_L344-690.py.txt) | 344-690 | 13.6 | module: `test_v_compiled_requires_all_current_approval_pins_and_latest_ok_compile`..`test_atomic_write_and_path_containment` (13) |

## Symbols

### `module`
- `test_init_and_open_state_db_stage3_schema` 53-98 [1]
- `test_entry_unit_links_enforces_snapshot_entries_composite_fk` 101-152 [1]
- `test_full_integrity_check_detects_foreign_key_violation` 155-179 [1]
- `test_upgrade_stage1_0001_and_stage2_0002_db_to_stage3_0004` 182-307 [1]
- `test_upgrade_exact_0004_to_0005_is_additive_and_fk_clean` 310-341 [1]
- `test_v_compiled_requires_all_current_approval_pins_and_latest_ok_compile` 344-421 [2]
- `test_migration_0005_rejects_invalid_enums_and_retry_bounds` 424-451 [2]
- `test_open_state_db_fails_closed_when_missing` 454-460 [2]
- `test_init_preserves_and_quarantines_orphaned_sidecars_when_main_missing` 463-493 [2]
- `test_init_and_open_reject_directory_without_quarantining_it` 496-514 [2]
- `test_corrupt_state_db_quarantines_main_and_wal_sidecars_colon_free` 517-539 [2]
- `test_quarantine_rolls_back_on_second_rename_failure_and_raises_exit_6` 542-572 [2]
  - `_fail_second_replace` 554-559 [2]
- `test_quarantine_never_overwrites_existing_backup` 575-586 [2]
- `test_valid_db_with_corrupt_wal_sidecar_quarantines_full_set` 589-604 [2]
- `test_corrupt_btree_after_valid_header_closes_handle_and_quarantines` 607-621 [2]
- `test_state_db_busy_raises_exit_8_without_quarantine` 624-637 [2]
- `test_corrupt_and_unreadable_config_return_exit_6` 640-680 [2]
  - `_deny_read` 662-665 [2]
  - `_deny_link_walk` 673-674 [2]
- `test_atomic_write_and_path_containment` 683-690 [2]
