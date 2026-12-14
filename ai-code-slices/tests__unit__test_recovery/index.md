# `tests/unit/test_recovery.py` — 705L | 30.2 KB | `python_ast` (valid) | Base: `e3ea857` | sha256-lf:47c8de74e9db
> Cite original lines (`orig_line = slice_start + local_line - 1`).

## Context
- **Imports:** `hashlib`, `json`, `sqlite3`, `contextlib`, `pathlib`, `pytest`, `mimi`, `tests`; 1 deferred

## Slices

| # | Slice | Orig Lines | KB | Span |
|---:|---|---:|---:|---|
| 1 | [`01_L1-335.py.txt`](01_L1-335.py.txt) | 1-335 | 14.4 | module: `test_upgrade_from_each_version`..`_files` (8) |
| 2 | [`02_L336-705.py.txt`](02_L336-705.py.txt) | 336-705 | 15.8 | module: `test_readonly_audit_layers_and_wal`..`test_f06_exact_positive_int_rejects_bad_owner_and_id_slots` (9) |

## Symbols

### `module`
- `test_upgrade_from_each_version` 38-69 [1]
- `test_a_b_a_reader_consistency_and_rollback` 72-148 [1]
- `test_unknown_scope_never_deletes` 151-162 [1]
- `test_stale_batch_after_round_trip` 165-183 [1]
- `_prepare_master` 186-214 [1]
- `test_crosswalk_and_hold` 217-302 [1]
  - `evidence` 241-246 [1]
- `test_no_mechanical_auto_seed_or_routing` 305-329 [1]
- `_files` 332-333 [1]
- `test_readonly_audit_layers_and_wal` 336-381 [2]
- `test_profile_mirror` 384-389 [2]
- `_ingest_synthetic_master` 392-396 [2]
- `test_shared_action_inherits_incomplete_parent` 399-444 [2]
- `test_negative_slot_is_not_an_owner` 447-457 [2]
- `test_empty_projection_preserves_removal_breaker` 460-487 [2]
- `test_f01_malformed_action_slot_marks_skill_and_shared_action_incomplete` 490-600 [2]
- `test_f01_bool_and_nan_action_slot_rejected_safely` 603-629 [2]
  - `fake_rows` 611-617 [2]
- `test_f06_exact_positive_int_rejects_bad_owner_and_id_slots` 632-705 [2]
