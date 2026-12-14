# Architecture Decision Records (ADRs)

All foundational design forks locked prior to Stage 1 implementation for `ImaterialC/Leave-it-to-Mimi` (updated for PR #1 red-team audit findings).

| ID | Title | Status | Summary |
| :--- | :--- | :--- | :--- |
| [ADR-0001](ADR-0001-sqlite-ssot.md) | Canonical State Storage & Fail-Closed Quarantine | Updated (Rev 2) | Single local SQLite DB (`WAL`, `busy_timeout=5000`, Exit `8` contention); `?mode=rw` open; Windows-safe close + atomic main+sidecar `.corrupt.<UTC>.bak` quarantine |
| [ADR-0002](ADR-0002-vendor-with-provenance.md) | Upstream Code Reuse | Updated (Rev 2) | Vendor thin adapted slices from Kyouka (`86e58796`) & Misora (`29dc964`) with `VENDOR.md` provenance; zero runtime cross-repo imports |
| [ADR-0003](ADR-0003-identity-and-versioning.md) | Identity, Versioning & `raw_text`/`key_text` | Amended by ADR-0012 | Byte-identical Kyouka `entry_id`; `source_sha256 = SHA-256(key_text)`; `UNIQUE(entry_id, key_text)`; composite FKs; explicit `CONTEXT_CHANGED` demotion |
| [ADR-0004](ADR-0004-derived-v1-first.md) | Master DB Adapter Ordering | Superseded by ADR-0012 | Implement and verify `derived_v1` (`master_cdb_derived.db`) first; add `master_v1` as a separate verified adapter |
| [ADR-0005](ADR-0005-compiled-derived-view.md) | `COMPILED` as Derived SQL View | Amended by ADR-0011 | Keep stored `APPROVED` state intact; compute `v_compiled` joining latest `OK` `compile_items` pinned to exact `selected_revision_id` + `source_version_id` + `context_sha256` |
| [ADR-0006](ADR-0006-priconnere-seeding-policy.md) | `PriconneRe-TL` Seeding Policy | Amended by ADR-0013 | Clean seeds must pass full 7-Gate validator to enter `REVIEWED`; explicit human `--clean-only` promotes `REVIEWED -> APPROVED` with spot-check; anomalies seed `FLAGGED` |
| [ADR-0007](ADR-0007-xuat-codec-and-double-slash.md) | XUAT Codec Parity, `\uXXXX`, `%3D` & `//` Guard | Amended by ADR-0014 | Fork-pinned `ReadTranslationLineAndDecode` (`utf-8-sig`, `\uXXXX`, inline `//`); hard-block `//`, `%3D`, `r:`/`sr:` at compile (Exit `7`) |
| [ADR-0008](ADR-0008-global-collision-gate.md) | Four-Class Global Collision Gate | Amended by ADR-0011, ADR-0014 | Loader-faithful `.txt`/`.zip` discovery (excl. `*resizer.txt`, `*.bak2`); 4-form whitespace Class C over `Mimi ∪ external_keys`; deterministic order `B -> C -> D -> A`; zero `--force` |
| [ADR-0009](ADR-0009-ai-batch-repair-and-tiered-qa.md) | AI Batch Repair & Tiered QA | Amended by ADR-0013 | Strip at most one outer ```` ```json ```` fence; surgical micro-repair for failed entries; Gemini -> ChatGPT -> Qwen on escalation only |
| [ADR-0010](ADR-0010-stdlib-and-hygiene.md) | Stdlib-Only Core & Repo Hygiene | Amended by ADR-0011 (DR-09) | Python 3.12 stdlib-only core; DR-09 scopes zero copyrighted JP dialogue to public Mimi artifacts, with canonical XUAT keys separately governed |
| [ADR-0011](ADR-0011-steward-mission-and-canonical-repo.md) | Steward Mission and Canonical Repository | Accepted | Canonical PriconneRe-TL stewardship and copyright boundary |
| [ADR-0012](ADR-0012-master-v1-bootstrap-and-crosswalk.md) | Master-v1 Bootstrap and Crosswalk | Accepted | Version-pinned master-v1 plus preserved derived-v1; C1 mechanics evidence and C2 audited restore |
| [ADR-0013](ADR-0013-orthogonal-statuses-and-category-policy.md) | Orthogonal Statuses and Category Policy | Accepted | Five independent status axes and category-policy-v1 |
| [ADR-0014](ADR-0014-shipped-xuat-parity-and-cutover-contracts.md) | Shipped XUAT Parity and Cutover Contracts | Accepted | C3 shipped loader oracle and C4 whole-generation cutover |
| [ADR-0015](ADR-0015-folder-docs-and-html-ledger-contract.md) | Folder Documentation and HTML Ledger Contract | Accepted | Fail-closed folder notes and reproducible zero-payload as-of ledger |
