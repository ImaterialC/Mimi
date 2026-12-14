# `src/mimi/cli.py` — 1414L | 50.8 KB | `python_ast` (valid) | Base: `e3ea857` | sha256-lf:25f7aa09c7a1
> Cite original lines (`orig_line = slice_start + local_line - 1`).

## Context
- **Imports:** `__future__`, `argparse`, `json`, `sys`, `pathlib`, `typing`, `mimi`; 10 deferred
- **Classes (5):**
  - `_HelpRequested(Exception)` L36-40 [1]
  - `_VersionRequested(Exception)` L43-44 [1]
  - `_HelpAction(argparse.Action)` L47-71 [1]
  - `_VersionAction(argparse.Action)` L74-97 [1]
  - `_MimiArgumentParser(argparse.ArgumentParser)` L100-114 [1]

## Slices

| # | Slice | Orig Lines | KB | Span |
|---:|---|---:|---:|---|
| 1 | [`01_L1-518.py.txt`](01_L1-518.py.txt) | 1-518 | 18.8 | module: `__init__`..`_cmd_db_inspect` (14) |
| 2 | [`02_L519-1045.py.txt`](02_L519-1045.py.txt) | 519-1045 | 19.4 | module: `_cmd_activate`..`_cmd_batch_status` (14) |
| 3 | [`03_L1046-1414.py.txt`](03_L1046-1414.py.txt) | 1046-1414 | 12.7 | module: `_cmd_batch_cancel`..`main` (9) |

## Symbols

### `module`
- `_configure_utf8_streams` 117-124 [1]
- `build_envelope` 127-150 [1]
- `_add_shared_flags` 153-176 [1]
- `_build_parser` 179-467 [1]
- `_resolve_state_db_path` 470-473 [1]
- `_cmd_init` 476-492 [1]
- `_cmd_db_inspect` 495-516 [1]
- `_cmd_activate` 519-528 [2]
- `_cmd_audit` 531-538 [2]
- `_cmd_ingest` 541-565 [2]
- `_cmd_export_jsonl` 568-589 [2]
- `_cmd_status` 592-626 [2]
- `_cmd_index_tl` 629-651 [2]
- `_cmd_seed_tl` 654-669 [2]
- `_cmd_check_collisions` 672-687 [2]
- `_cmd_check_codec` 690-705 [2]
- `_workflow_db` 708-711 [2]
- `_read_workflow_input` 714-733 [2]
- `_cmd_batch_create` 736-814 [2]
- `_cmd_batch_import` 817-836 [2]
- `_cmd_batch_status` 839-1043 [2]
- `_cmd_batch_cancel` 1046-1091 [3]
- `_cmd_review_import` 1094-1111 [3]
- `_cmd_approve` 1114-1196 [3]
- `_cmd_entry_presence` 1199-1207 [3]
- `_cmd_tl_seed` 1210-1231 [3]
- `_detect_command_label` 1234-1265 [3]
- `_emit_output` 1268-1283 [3]
- `_sanitize_envelope` 1286-1295 [3]
- `main` 1298-1414 [3]

### `class _HelpRequested` (36-40) [1]
- `__init__` 37-40 [1]

### `class _VersionRequested` (43-44) [1]

### `class _HelpAction` (47-71) [1]
- `__init__` 48-61 [1]
- `__call__` 63-71 [1]

### `class _VersionAction` (74-97) [1]
- `__init__` 75-88 [1]
- `__call__` 90-97 [1]

### `class _MimiArgumentParser` (100-114) [1]
- `__init__` 103-107 [1]
- `error` 109-114 [1]
