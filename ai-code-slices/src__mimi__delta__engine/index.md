# `src/mimi/delta/engine.py` — 1169L | 43.1 KB | `python_ast` (valid) | Base: `e3ea857` | sha256-lf:a5830b45f648
> Cite original lines (`orig_line = slice_start + local_line - 1`).

## Context
- **Imports:** `__future__`, `json`, `os`, `sqlite3`, `uuid`, `collections`, `dataclasses`, `datetime`, `pathlib`, `typing`, `mimi`
- **Classes (2):**
  - `DeltaIngestReport` L54-100 [1]
  - `_BaselineEntry` L103-112 [1]

## Slices

| # | Slice | Orig Lines | KB | Span |
|---:|---|---:|---:|---|
| 1 | [`01_L1-552.py.txt`](01_L1-552.py.txt) | 1-552 | 18.2 | module: `to_summary_dict`..`_verify_active_lease_and_preparing` (12) |
| 2 | [`02_L553-1169.py.txt`](02_L553-1169.py.txt) | 553-1169 | 24.9 | module: `_publish_extraction_bundle_tx2`..`get_state_status` (2) |

## Symbols

### `module`
- `_utc_plus_seconds_iso` 115-116 [1]
- `sweep_abandoned_preparing_snapshots` 119-155 [1]
- `_rollback_quietly` 158-163 [1]
- `_abort_preparing_snapshot` 166-202 [1]
- `_load_current_baseline` 205-247 [1]
- `_check_mass_removal_breaker` 250-281 [1]
- `_ensure_source_version` 284-309 [1]
- `_handle_context_change_on_existing_work` 312-373 [1]
- `_acquire_preparing_lease` 376-469 [1]
- `ingest_master_snapshot` 472-521 [1]
- `_verify_active_lease_and_preparing` 524-550 [1]
- `_publish_extraction_bundle_tx2` 553-1096 [2]
- `get_state_status` 1099-1169 [2]

### `class DeltaIngestReport` (54-100) [1]
- `to_summary_dict` 78-100 [1]

### `class _BaselineEntry` (103-112) [1]

## Warnings
- Part 2 keeps a complete structural span at 617 lines (17 above the 600-line target; within the 10% semantic allowance). Byte and token limits remain enforced.
