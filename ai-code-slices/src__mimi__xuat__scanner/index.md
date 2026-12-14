# `src/mimi/xuat/scanner.py` — 952L | 35.8 KB | `python_ast` (valid) | Base: `e3ea857` | sha256-lf:778815bffc0d
> Cite original lines (`orig_line = slice_start + local_line - 1`).

## Context
- **Imports:** `__future__`, `hashlib`, `os`, `stat`, `zipfile`, `zlib`, `bisect`, `collections`, `dataclasses`, `pathlib`, `typing`, `mimi`
- **Classes (2):**
  - `IndexSummary` L41-74 [1]
  - `Scan` L793-797 [2]

## Slices

| # | Slice | Orig Lines | KB | Span |
|---:|---|---:|---:|---|
| 1 | [`01_L1-482.py.txt`](01_L1-482.py.txt) | 1-482 | 18.2 | module: `to_summary_dict`..`_extract_zip_txt_members` (11) |
| 2 | [`02_L483-952.py.txt`](02_L483-952.py.txt) | 483-952 | 17.7 | module: `_parse_text_source`..`scan_tl_root` (7) |

## Symbols

### `module`
- `partition` 77-90 [1]
- `_should_ignore_filename` 93-102 [1]
- `_should_ignore_zip_member` 105-115 [1]
- `_detect_managed_status` 118-129 [1]
- `_resolve_tl_scan_root` 132-192 [1]
- `_discover_tl_sources` 195-268 [1]
  - `_on_walk_error` 202-208 [1]
- `_normalize_zip_member_path` 271-303 [1]
- `_read_bounded_stream` 306-351 [1]
- `_read_bounded_text_file` 354-400 [1]
- `_extract_zip_txt_members` 403-480 [1]
- `_parse_text_source` 483-636 [2]
- `_invalid_utf8_spans` 639-656 [2]
- `_invalid_utf16_spans` 659-677 [2]
- `_decode_streamreader_text` 680-752 [2]
- `fingerprint_tl_root` 755-790 [2]
- `_output_relative_path` 800-825 [2]
- `scan_tl_root` 828-952 [2]

### `class IndexSummary` (41-74) [1]
- `to_summary_dict` 59-74 [1]

### `class Scan` (793-797) [2]
