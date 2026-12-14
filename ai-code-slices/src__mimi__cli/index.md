# `src/mimi/cli.py` — 1344L | 48.1 KB | `python_ast` (valid) | Base: `05cb649` | sha256-lf:8778a6fedd85
> Cite original lines (`orig_line = slice_start + local_line - 1`).

## Context
- **Imports:** `__future__`, `argparse`, `json`, `sys`, `pathlib`, `typing`, `mimi`; 9 deferred
- **Classes (5):**
  - `_HelpRequested(Exception)` L34-38 [1]
  - `_VersionRequested(Exception)` L41-42 [1]
  - `_HelpAction(argparse.Action)` L45-69 [1]
  - `_VersionAction(argparse.Action)` L72-95 [1]
  - `_MimiArgumentParser(argparse.ArgumentParser)` L98-112 [1]

## Slices

| # | Slice | Orig Lines | KB | Span |
|---:|---|---:|---:|---|
| 1 | [`01_L1-499.py.txt`](01_L1-499.py.txt) | 1-499 | 17.7 | module: `__init__`..`_cmd_db_inspect` (14) |
| 2 | [`02_L500-988.py.txt`](02_L500-988.py.txt) | 500-988 | 17.9 | module: `_cmd_ingest`..`_cmd_batch_status` (12) |
| 3 | [`03_L989-1344.py.txt`](03_L989-1344.py.txt) | 989-1344 | 12.4 | module: `_cmd_batch_cancel`..`main` (9) |

## Symbols

### `module`
- `_configure_utf8_streams` 115-122 [1]
- `build_envelope` 125-148 [1]
- `_add_shared_flags` 151-174 [1]
- `_build_parser` 177-449 [1]
- `_resolve_state_db_path` 452-455 [1]
- `_cmd_init` 458-474 [1]
- `_cmd_db_inspect` 477-497 [1]
- `_cmd_ingest` 500-523 [2]
- `_cmd_export_jsonl` 526-547 [2]
- `_cmd_status` 550-577 [2]
- `_cmd_index_tl` 580-602 [2]
- `_cmd_seed_tl` 605-620 [2]
- `_cmd_check_collisions` 623-638 [2]
- `_cmd_check_codec` 641-656 [2]
- `_workflow_db` 659-662 [2]
- `_read_workflow_input` 665-684 [2]
- `_cmd_batch_create` 687-766 [2]
- `_cmd_batch_import` 769-788 [2]
- `_cmd_batch_status` 791-986 [2]
- `_cmd_batch_cancel` 989-1034 [3]
- `_cmd_review_import` 1037-1054 [3]
- `_cmd_approve` 1057-1139 [3]
- `_cmd_entry_presence` 1142-1150 [3]
- `_cmd_tl_seed` 1153-1174 [3]
- `_detect_command_label` 1177-1196 [3]
- `_emit_output` 1199-1214 [3]
- `_sanitize_envelope` 1217-1226 [3]
- `main` 1229-1344 [3]

### `class _HelpRequested` (34-38) [1]
- `__init__` 35-38 [1]

### `class _VersionRequested` (41-42) [1]

### `class _HelpAction` (45-69) [1]
- `__init__` 46-59 [1]
- `__call__` 61-69 [1]

### `class _VersionAction` (72-95) [1]
- `__init__` 73-86 [1]
- `__call__` 88-95 [1]

### `class _MimiArgumentParser` (98-112) [1]
- `__init__` 101-105 [1]
- `error` 107-112 [1]
