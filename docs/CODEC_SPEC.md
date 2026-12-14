# XUAT Runtime Parity Specification

## Pinned evidence

The pinned community repository is `PriconneRe-TL` commit `5ec159e2c37ce1f2b887054f58f98de4b5bff32b`. The shipped Kevga `XUnity.AutoTranslator.Plugin.Core.dll` is version `5.6.1.0`, informational version `5.6.1+588e7516ad782f238131da32202d5a6b49e0fb4c`, SHA-256 `f64f0d2d1708faa2426201d1c7e894f484922ea0ede61d10a88441fb06d7dcb6`.

`AutoTranslatorConfig.ini` Git blob (LF) SHA-256 is `9bc149f3a364c23774b0d645c3369ad8e8dbf8082546cc19adefe42605a3961e`. Its Windows checkout (CRLF) SHA-256 is `a226297159bcea94eb9c3c9552ab8b85286c0b60b65e2185ef76315b1ae0ce13`. These are distinct hash layers. Line-ending conversion explains the digest difference. The pinned settings are `IgnoreWhitespaceInDialogue=True`, `MinDialogueChars=0`, `HandleRichText=False`, `MaxCharactersPerTranslation=2000`, `MaxTextParserRecursion=6`, `EnableUIResizing=True`, and `ForceUIResizing=True`. Scoping directives are disabled.

The `codec.py` reader matched the reconstructed DLL reader across 1,827 files and 223,228 pairs. Hashes identify their byte layer: Git blob bytes, checkout bytes, or decoded stream.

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
