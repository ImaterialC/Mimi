## AI Code Audit — Start Here (ai-code-slices/00_MAP.md)
**STOP before reading large source files or scanning the full tree.** Pre-built symbol jump-maps and byte-exact slices for this repository are indexed in [`ai-code-slices/00_MAP.md`](ai-code-slices/00_MAP.md).

- **Step 1:** Open [`ai-code-slices/00_MAP.md`](ai-code-slices/00_MAP.md) first for the file inventory, split monolith folders, and unsplit symbol index.
- **Chat / MCP / Bounded-fetch AI:** Follow `00_MAP.md` → `<folder>/index.md` → read ONLY the targeted `.txt` slices (2 hops max; do not fetch monoliths whole).
- **Shell / Local-clone AI:** Use `<folder>/index.md` and the unsplit symbol index as your symbol-to-`Orig Lines` jump table, then read exact line ranges from canonical files (skip `.txt` mirrors and exclude `ai-code-slices/` from grep).
- **Audit rules:** Always cite **original repository line numbers** (`Orig Lines`), never slice-local line `1`. Canonical source files are authoritative; inspect `docs/` and `tests/` directly when relevant.

> **Architecture Recovery status (2026-12-14):** See [ADR-0011](docs/adr/ADR-0011-steward-mission-and-canonical-repo.md), [ADR-0012](docs/adr/ADR-0012-master-v1-bootstrap-and-crosswalk.md), [ADR-0013](docs/adr/ADR-0013-orthogonal-statuses-and-category-policy.md), [ADR-0014](docs/adr/ADR-0014-shipped-xuat-parity-and-cutover-contracts.md), [ADR-0015](docs/adr/ADR-0015-folder-docs-and-html-ledger-contract.md), and [CODEC_SPEC.md](docs/CODEC_SPEC.md) for the ratified current contracts. Historical sections remain as recorded.


# Leave it to Mimi (`mimi`)

Standalone, deterministic Python 3.12 localization pipeline for *Princess Connect! Re:Dive* (JP) Master Database translation, bridging `Kyouka-Asset-Explorer-Beta` and `PriconneRe-TL`.

## Core Principles
- **Deterministic Python owns structure:** read-only Master DB extraction, stable `entry_id`s, relational grouping, Delta diffing, SQLite State DB, 7-Gate JSON validation, XUAT escaping, and 4-class global key-space collision blocking.
- **LLMs own language only:** zero paid API spend (`$0`), operating through official web/app interfaces (Gemini Pro primary translation, ChatGPT primary QA, Qwen targeted edge-case escalation) via strict JSON batch contracts.
- **Hard ecosystem boundaries:**
  - `Kyouka-Asset-Explorer-Beta` remains permanently read-only and invokes Mimi via CLI subprocess (`py -3.12 -m mimi --json ...`).
  - `Misora-Editor` owns `.unity3d` story bundles (out of scope for Mimi).
  - `PriconneRe-TL` receives strictly `APPROVED`, collision-free XUAT `.txt` outputs via human Pull Requests.

## Architecture & Governance
- **Master Synthesis RFC:** [`docs/RFC-0001-mimi-architecture.md`](docs/RFC-0001-mimi-architecture.md)
- **Architecture Decision Records:** [`docs/adr/README.md`](docs/adr/README.md) (`ADR-0001` through `ADR-0010`)
- **Upstream Reuse Provenance:** [`VENDOR.md`](VENDOR.md)
- **Pre-RFC Multi-AI Census Plans:** [`DraftPlan/`](DraftPlan/)

## Multi-AI Development & Review Roles
- **Neon:** Architecture planning & browser-assisted research/orchestration.
- **GPT:** Unbiased code & contract critic (reviews via GitHub Issues and PR comments).
- **Qwen:** Codec/linguistic edge-case reviewer (offline/chat review packs).
- **Google Antigravity:** Scoped local code execution inside isolated Git worktrees on Windows 64-bit (`Python 3.12`).

## Repository Hygiene Policy
Zero binary game assets (`.db`, `.sqlite*`, `.cdb`, `.unity3d`, `.sig`, `.exe`, `.dll`) and zero copyrighted Japanese dialogue literals may ever be committed to this repository. Runtime workspaces (`workspace/`) are gitignored; public CI tests use pure-Python synthetic fixtures with ASCII `\uXXXX` escapes only.
