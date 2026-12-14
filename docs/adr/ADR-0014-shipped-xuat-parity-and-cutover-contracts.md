# ADR-0014: Shipped XUAT Parity and Cutover Contracts

- Status: Accepted by Architecture Recovery ratification, 2026-12-14
- Amends: ADR-0007, ADR-0008
- Decision records: DR-08

## Decision
Contract C3 uses shipped Kevga `XUnity.AutoTranslator.Plugin.Core.dll` version `5.6.1.0` as the ordered-loader parity oracle. The SHA-256 reported by the recovery evidence is `f64f0d2d...`; this abbreviated digest is a locator, not a complete verification hash. C3 covers forward and reverse maps, generated aliases, first-registration precedence for `r:` and `sr:`, reverse-probe precedence, implicit textual `^` and `$` splitter anchors, ZIP-before-TXT discovery, descending `OrdinalIgnoreCase` ordering, and special and ignored files.

The .NET oracle belongs only in an isolated conformance harness. Mimi's runtime remains Python 3.12 standard library only. Mimi must report `INDETERMINATE` whenever behavior is unsupported or not proven, including .NET regex semantics, replacement capture behavior, alias generation or precedence gaps, loader ordering, configured output and plugin partitioning, special-file handling, or runtime cache behavior. A Python approximation cannot establish parity.

Contract C4 requires installed-tree whole-generation cutover with stopped-client operation, stale-path removal, and crash-recoverable rollback. The DR-08 migration pilot remains held behind M3 and the required parity and cutover demonstrations.

## Consequences
Offline key checks alone do not establish shipped-runtime safety. Deployment requires both ordered parity evidence and whole-generation cutover/rollback proof.
