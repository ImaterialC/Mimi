# `src/mimi/xuat/regex_rules.py` — 855L | 32.6 KB | `python_ast` (valid) | Base: `05cb649` | sha256-lf:96765c1b790d
> Cite original lines (`orig_line = slice_start + local_line - 1`).

## Context
- **Imports:** `__future__`, `json`, `multiprocessing`, `re`, `time`, `unicodedata`, `zlib`, `dataclasses`, `typing`, `mimi`
- **Classes (4):**
  - `ScopeTracker` L121-190 [1]
  - `CompiledExternalRegex` L268-294 [1]
  - `ExternalRegexEvaluationError(RuntimeError)` L297-298 [1]
  - `RegexEvaluationResult` L301-308 [1]

## Slices

| # | Slice | Orig Lines | KB | Span |
|---:|---|---:|---:|---|
| 1 | [`01_L1-416.py.txt`](01_L1-416.py.txt) | 1-416 | 15.1 | module: `_unicode_category_ranges`..`_required_literal` (15) |
| 2 | [`02_L417-855.py.txt`](02_L417-855.py.txt) | 417-855 | 17.5 | module: `translate_dotnet_regex`..`compile_external_regex_rule` (6) |

## Symbols

### `module`
- `_unicode_category_ranges` 30-46 [1]
- `_dotnet_word_class` 49-52 [1]
- `_codepoint_range` 55-60 [1]
- `_translate_character_class` 63-110 [1]
- `_parse_int_list` 193-204 [1]
- `_parse_str_list` 207-215 [1]
- `parse_scope_json` 218-223 [1]
- `_unwrap_xuat_quotes` 226-234 [1]
- `extract_xuat_regex_body` 237-265 [1]
- `_longest_common_substring` 311-321 [1]
- `_required_literal` 324-414 [1]
  - `has_case_insensitive_subpattern` 335-360 [1]
  - `requirements` 362-406 [1]
    - `flush` 366-369 [1]
- `translate_dotnet_regex` 417-505 [2]
- `_has_nested_repeats` 508-544 [2]
  - `has_unbounded_repeat` 520-542 [2]
- `_evaluate_regex_batch` 547-573 [2]
- `evaluate_external_regexes` 576-595 [2]
- `evaluate_external_regexes_detailed` 598-744 [2]
- `compile_external_regex_rule` 747-855 [2]

### `class ScopeTracker` (121-190) [1]
- `apply_directive` 130-170 [1]
- `to_scope_dict` 172-183 [1]
- `to_scope_json` 185-190 [1]

### `class CompiledExternalRegex` (268-294) [1]
- `match_forms` 286-294 [1]

### `class ExternalRegexEvaluationError` (297-298) [1]

### `class RegexEvaluationResult` (301-308) [1]
