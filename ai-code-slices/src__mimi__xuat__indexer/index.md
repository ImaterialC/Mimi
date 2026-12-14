# `src/mimi/xuat/indexer.py` — 2050L | 79.3 KB | `python_ast` (valid) | Base: `05cb649` | sha256-lf:2efe31bcfb56
> Cite original lines (`orig_line = slice_start + local_line - 1`). Cross-slice: `seed_from_external_keys` [3-4]

## Context
- **Imports:** `__future__`, `hashlib`, `json`, `os`, `sqlite3`, `stat`, `zipfile`, `zlib`, `bisect`, `collections`, `dataclasses`, `pathlib`, `typing`, `mimi`; 4 deferred
- **Classes (5):**
  - `IndexSummary` L59-92 [1]
  - `SeedSummary` L95-134 [1]
  - `_UnmanagedExternalKey` L137-146 [1]
  - `_ActiveMimiEntry` L149-154 [1]
  - `_PlannedSeed` L157-165 [1]

## Slices

| # | Slice | Orig Lines | KB | Span |
|---:|---|---:|---:|---|
| 1 | [`01_L1-587.py.txt`](01_L1-587.py.txt) | 1-587 | 21.3 | module: `to_summary_dict`..`_extract_zip_txt_members` (12) |
| 2 | [`02_L588-1150.py.txt`](02_L588-1150.py.txt) | 588-1150 | 21.1 | module: `_parse_text_source`..`index_tl_root` (6) |
| 3 | [`03_L1151-1595.py.txt`](03_L1151-1595.py.txt) | 1151-1595 | 16.9 | module: `_load_unmanaged_external_keys`..`seed_from_external_keys` (4) |
| 4 | [`04_L1596-2050.py.txt`](04_L1596-2050.py.txt) | 1596-2050 | 20.0 | cont: `seed_from_external_keys` |

## Symbols

### `module`
- `resolve_complete_snapshot` 168-204 [1]
- `_should_ignore_filename` 207-216 [1]
- `_should_ignore_zip_member` 219-229 [1]
- `_detect_managed_status` 232-243 [1]
- `_resolve_tl_scan_root` 246-306 [1]
- `_discover_tl_sources` 309-374 [1]
  - `_on_walk_error` 314-320 [1]
- `_normalize_zip_member_path` 377-409 [1]
- `_read_bounded_stream` 412-457 [1]
- `_read_bounded_text_file` 460-506 [1]
- `_extract_zip_txt_members` 509-585 [1]
- `_parse_text_source` 588-737 [2]
- `_invalid_utf8_spans` 740-757 [2]
- `_invalid_utf16_spans` 760-778 [2]
- `_decode_streamreader_text` 781-853 [2]
- `fingerprint_tl_root` 856-891 [2]
- `index_tl_root` 894-1148 [2]
- `_load_unmanaged_external_keys` 1151-1194 [3]
- `_load_unmanaged_regex_rules` 1197-1232 [3]
- `_load_existing_active_mimi_entries` 1235-1274 [3]
- `seed_from_external_keys` 1277-2050 [3-4]

### `class IndexSummary` (59-92) [1]
- `to_summary_dict` 77-92 [1]

### `class SeedSummary` (95-134) [1]
- `to_summary_dict` 116-134 [1]

### `class _UnmanagedExternalKey` (137-146) [1]

### `class _ActiveMimiEntry` (149-154) [1]

### `class _PlannedSeed` (157-165) [1]
