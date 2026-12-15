# `src/mimi/cli.py` — 1617L | 58.3 KB | `python_ast` (valid) | Base: `e7d55f6` | sha256-lf:fdb7386d7555
> Cite original lines (`orig_line = slice_start + local_line - 1`).

## Context
- **Imports:** `__future__`, `argparse`, `json`, `sys`, `pathlib`, `typing`, `mimi`; 15 deferred
- **Classes (5):**
  - `_HelpRequested(Exception)` L36-40 [1]
  - `_VersionRequested(Exception)` L43-44 [1]
  - `_HelpAction(argparse.Action)` L47-71 [1]
  - `_VersionAction(argparse.Action)` L74-97 [1]
  - `_MimiArgumentParser(argparse.ArgumentParser)` L100-114 [1]

## Slices

| # | Slice | Orig Lines | KB | Span |
|---:|---|---:|---:|---|
| 1 | [`01_L1-578.py.txt`](01_L1-578.py.txt) | 1-578 | 21.6 | module: `__init__`..`_cmd_init` (13) |
| 2 | [`02_L579-1137.py.txt`](02_L579-1137.py.txt) | 579-1137 | 20.6 | module: `_cmd_db_inspect`..`_cmd_batch_status` (15) |
| 3 | [`03_L1138-1617.py.txt`](03_L1138-1617.py.txt) | 1138-1617 | 16.2 | module: `_cmd_batch_cancel`..`main` (14) |

## Symbols

### `module`
- `_configure_utf8_streams` 117-124 [1]
- `build_envelope` 127-150 [1]
- `_add_shared_flags` 153-176 [1]
- `_build_parser` 179-551 [1]
- `_resolve_state_db_path` 554-557 [1]
- `_cmd_init` 560-576 [1]
- `_cmd_db_inspect` 579-600 [2]
- `_cmd_activate` 603-612 [2]
- `_cmd_audit` 615-622 [2]
- `_cmd_ingest` 625-649 [2]
- `_cmd_export_jsonl` 652-673 [2]
- `_cmd_status` 676-718 [2]
- `_cmd_index_tl` 721-743 [2]
- `_cmd_seed_tl` 746-761 [2]
- `_cmd_check_collisions` 764-779 [2]
- `_cmd_check_codec` 782-797 [2]
- `_workflow_db` 800-803 [2]
- `_read_workflow_input` 806-825 [2]
- `_cmd_batch_create` 828-906 [2]
- `_cmd_batch_import` 909-928 [2]
- `_cmd_batch_status` 931-1135 [2]
- `_cmd_batch_cancel` 1138-1183 [3]
- `_cmd_review_import` 1186-1203 [3]
- `_cmd_approve` 1206-1288 [3]
- `_cmd_entry_presence` 1291-1299 [3]
- `_cmd_tl_seed` 1302-1323 [3]
- `_cmd_docs_verify_release` 1326-1337 [3]
- `_cmd_docs_generate` 1340-1360 [3]
- `_cmd_ledger_record` 1363-1384 [3]
- `_cmd_ledger_import_textures` 1387-1402 [3]
- `_cmd_ledger_export` 1405-1417 [3]
- `_detect_command_label` 1420-1468 [3]
- `_emit_output` 1471-1486 [3]
- `_sanitize_envelope` 1489-1498 [3]
- `main` 1501-1617 [3]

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
