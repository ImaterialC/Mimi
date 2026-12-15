# `tests/unit/test_state_db.py` — 821L | 33.0 KB | `python_ast` (valid) | Base: `e7d55f6` | sha256-lf:832f636f79a8
> Cite original lines (`orig_line = slice_start + local_line - 1`).

## Context
- **Imports:** `__future__`, `importlib`, `os`, `sqlite3`, `pathlib`, `pytest`, `mimi`

## Slices

| # | Slice | Orig Lines | KB | Span |
|---:|---|---:|---:|---|
| 1 | [`01_L1-451.py.txt`](01_L1-451.py.txt) | 1-451 | 17.8 | module: `test_init_and_open_state_db_stage3_schema`..`test_upgrade_each_prior_schema_to_0007_is_integral_and_append_only` (6) |
| 2 | [`02_L452-821.py.txt`](02_L452-821.py.txt) | 452-821 | 15.2 | module: `test_v_compiled_requires_all_current_approval_pins_and_latest_ok_compile`..`test_atomic_write_and_path_containment` (13) |

## Symbols

### `module`
- `test_init_and_open_state_db_stage3_schema` 62-107 [1]
- `test_entry_unit_links_enforces_snapshot_entries_composite_fk` 110-161 [1]
- `test_full_integrity_check_detects_foreign_key_violation` 164-188 [1]
- `test_upgrade_stage1_0001_and_stage2_0002_db_to_stage3_0004` 191-316 [1]
- `test_upgrade_exact_0004_to_0007_is_additive_and_fk_clean` 319-350 [1]
- `test_upgrade_each_prior_schema_to_0007_is_integral_and_append_only` 353-449 [1]
- `test_v_compiled_requires_all_current_approval_pins_and_latest_ok_compile` 452-552 [2]
- `test_migration_0005_rejects_invalid_enums_and_retry_bounds` 555-582 [2]
- `test_open_state_db_fails_closed_when_missing` 585-591 [2]
- `test_init_preserves_and_quarantines_orphaned_sidecars_when_main_missing` 594-624 [2]
- `test_init_and_open_reject_directory_without_quarantining_it` 627-645 [2]
- `test_corrupt_state_db_quarantines_main_and_wal_sidecars_colon_free` 648-670 [2]
- `test_quarantine_rolls_back_on_second_rename_failure_and_raises_exit_6` 673-703 [2]
  - `_fail_second_replace` 685-690 [2]
- `test_quarantine_never_overwrites_existing_backup` 706-717 [2]
- `test_valid_db_with_corrupt_wal_sidecar_quarantines_full_set` 720-735 [2]
- `test_corrupt_btree_after_valid_header_closes_handle_and_quarantines` 738-752 [2]
- `test_state_db_busy_raises_exit_8_without_quarantine` 755-768 [2]
- `test_corrupt_and_unreadable_config_return_exit_6` 771-811 [2]
  - `_deny_read` 793-796 [2]
  - `_deny_link_walk` 804-805 [2]
- `test_atomic_write_and_path_containment` 814-821 [2]
