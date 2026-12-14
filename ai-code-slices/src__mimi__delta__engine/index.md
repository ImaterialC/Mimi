# `src/mimi/delta/engine.py` — 1143L | 41.9 KB | `python_ast` (valid) | Base: `05cb649` | sha256-lf:19c3720c3579
> Cite original lines (`orig_line = slice_start + local_line - 1`).

## Context
- **Imports:** `__future__`, `json`, `os`, `sqlite3`, `uuid`, `collections`, `dataclasses`, `datetime`, `pathlib`, `typing`, `mimi`
- **Classes (2):**
  - `DeltaIngestReport` L52-96 [1]
  - `_BaselineEntry` L99-107 [1]

## Slices

| # | Slice | Orig Lines | KB | Span |
|---:|---|---:|---:|---|
| 1 | [`01_L1-547.py.txt`](01_L1-547.py.txt) | 1-547 | 18.0 | module: `to_summary_dict`..`_verify_active_lease_and_preparing` (12) |
| 2 | [`02_L548-1143.py.txt`](02_L548-1143.py.txt) | 548-1143 | 24.0 | module: `_publish_extraction_bundle_tx2`..`get_state_status` (2) |

## Symbols

### `module`
- `_utc_plus_seconds_iso` 110-111 [1]
- `sweep_abandoned_preparing_snapshots` 114-150 [1]
- `_rollback_quietly` 153-158 [1]
- `_abort_preparing_snapshot` 161-197 [1]
- `_load_latest_complete_baseline` 200-244 [1]
- `_check_mass_removal_breaker` 247-278 [1]
- `_ensure_source_version` 281-306 [1]
- `_handle_context_change_on_existing_work` 309-370 [1]
- `_acquire_preparing_lease` 373-466 [1]
- `ingest_master_snapshot` 469-516 [1]
- `_verify_active_lease_and_preparing` 519-545 [1]
- `_publish_extraction_bundle_tx2` 548-1072 [2]
- `get_state_status` 1075-1143 [2]

### `class DeltaIngestReport` (52-96) [1]
- `to_summary_dict` 75-96 [1]

### `class _BaselineEntry` (99-107) [1]
