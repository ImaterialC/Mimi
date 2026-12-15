# `src/mimi/delta/engine.py` — 1225L | 45.4 KB | `python_ast` (valid) | Base: `e7d55f6` | sha256-lf:d4e4879f9f6e
> Cite original lines (`orig_line = slice_start + local_line - 1`).

## Context
- **Imports:** `__future__`, `json`, `os`, `sqlite3`, `uuid`, `collections`, `dataclasses`, `datetime`, `pathlib`, `typing`, `mimi`
- **Classes (2):**
  - `DeltaIngestReport` L54-100 [1]
  - `_BaselineEntry` L103-112 [1]

## Slices

| # | Slice | Orig Lines | KB | Span |
|---:|---|---:|---:|---|
| 1 | [`01_L1-563.py.txt`](01_L1-563.py.txt) | 1-563 | 18.6 | module: `to_summary_dict`..`_verify_active_lease_and_preparing` (12) |
| 2 | [`02_L564-1154.py.txt`](02_L564-1154.py.txt) | 564-1154 | 24.0 | module: `_publish_extraction_bundle_tx2` |
| 3 | [`03_L1155-1225.py.txt`](03_L1155-1225.py.txt) | 1155-1225 | 2.8 | module: `get_state_status` |

## Symbols

### `module`
- `_utc_plus_seconds_iso` 115-116 [1]
- `sweep_abandoned_preparing_snapshots` 119-155 [1]
- `_rollback_quietly` 158-163 [1]
- `_abort_preparing_snapshot` 166-202 [1]
- `_load_current_baseline` 205-247 [1]
- `_check_mass_removal_breaker` 250-281 [1]
- `_ensure_source_version` 284-309 [1]
- `_handle_context_change_on_existing_work` 312-384 [1]
- `_acquire_preparing_lease` 387-480 [1]
- `ingest_master_snapshot` 483-532 [1]
- `_verify_active_lease_and_preparing` 535-561 [1]
- `_publish_extraction_bundle_tx2` 564-1152 [2]
- `get_state_status` 1155-1225 [3]

### `class DeltaIngestReport` (54-100) [1]
- `to_summary_dict` 78-100 [1]

### `class _BaselineEntry` (103-112) [1]
