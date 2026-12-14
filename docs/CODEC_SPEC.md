# XUAT Runtime Parity Specification

## Pinned evidence

Architecture recovery identifies the shipped Kevga `XUnity.AutoTranslator.Plugin.Core.dll` as version `5.6.1.0`, with SHA-256 prefix `f64f0d2d...`. The supplied recovery record abbreviates this digest, so the complete DLL hash is not asserted here. It also reports `AutoTranslatorConfig.ini` Git blob SHA-256 `9bc149f3...` and Windows checkout SHA-256 `a2262971...`. These are distinct hash layers. Line-ending conversion (LF to CRLF) explains the reported config digest difference. A hash record must name its layer: Git blob bytes, checkout bytes, or decoded stream.

## Parity matrix

| Surface | Mimi implementation | Supported evidence | Gaps and required result |
| --- | --- | --- | --- |
| Text line decode | `codec.py` | UTF-8 BOM handling, escapes, uppercase `%3D`, inline `//`, CR/LF splitting, EOF trailing slash, surrogate pairs | Unsupported reader behavior or malformed syntax is anomaly/`INDETERMINATE` |
| Whitespace aliases | `lookup_forms.py` | Four exact/trimmed/collapsed forms and explicit .NET whitespace set | Any changed alias or probe precedence without oracle evidence is `INDETERMINATE` |
| File indexing | `indexer.py` | Read-only TXT and ZIP indexing with defensive size limits | Loader ordering differs from the shipped ZIP-first descending `OrdinalIgnoreCase` order. Configured output, `Plugins.txt`, and settings partitioning require parity evidence. A winner depending on these is `INDETERMINATE` |
| Regex and splitter rules | `regex_rules.py` | Conservative Python translation/evaluation, scopes, time limits, explicit unknowns | .NET regex, `Match.Result`, `r:`/`sr:` first-registration dedupe, reverse-probe precedence, and implicit textual `^`/`$` splitter anchors require oracle proof. Unsupported rules are `INDETERMINATE` |
| Collision precedence | `collision.py` | Four-class collision report and bounded regex evaluation | Generated aliases, ordered forward and reverse maps, first-registration effects, special/ignored files, or unknown loader behavior make the result `INDETERMINATE` |

## Gate

Contract C3 requires an isolated conformance harness against the pinned shipped DLL covering ordered forward and reverse maps, generated aliases, `r:` and `sr:` first-registration and reverse-probe precedence, implicit splitter anchors, ZIP-before-TXT descending `OrdinalIgnoreCase` order, and special/ignored files. Keep .NET outside Mimi's Python 3.12 standard-library runtime. Offline checks cannot claim shipped-runtime parity for unsupported behavior. Contract C4 separately requires installed-tree whole-generation cutover and crash-recoverable rollback before a migration pilot.
