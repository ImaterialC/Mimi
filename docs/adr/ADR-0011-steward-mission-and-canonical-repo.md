# ADR-0011: Steward Mission and Canonical Repository

- Status: Accepted by Architecture Recovery ratification, 2026-12-14
- Amends: RFC-0001, ADR-0005, ADR-0008, ADR-0010
- Decision records: DR-07, DR-09

## Context
The earlier pipeline framing suggests Mimi owns translation production and a separate active workspace. The ratified mission centers on stewarding the community's canonical repository directly while keeping each change reviewable and auditable.

## Decision
Mimi is a deterministic Translation Repository Steward, Workspace Manager, and Documentation System for Princess Connect! Re:Dive. `ImaterialC/PriconneRe-TL` is the sole active translation repository. Mimi prepares contextual work, audits repository state, manages local workspaces and provenance, and exports documentation and ledger data. It does not maintain a competing active translation copy.

The operational sequence is `Prepare -> Agent Work -> PR Audit -> Merge -> Reconcile`. Translation changes flow through pull requests to the canonical repository. Mimi's state and workspaces support stewardship and do not become an alternate source of active translations.

DR-09 scopes the copyright rule to zero copyrighted Japanese dialogue in public Mimi code, tests, docs, CI logs, recovery reports, and exported HTML ledger JSON. Existing canonical XUAT keys in `PriconneRe-TL` remain separately governed as repository content. Mimi must not duplicate those keys into its repository or metadata exports. Existing read-only database safeguards and Python 3.12 standard-library runtime limits remain in force.

## Consequences
RFC-0001 and earlier ADRs remain historical records. This ADR sets the current mission interpretation. Documentation, audits, and exported records must respect the canonical repository boundary and copyright scope above.
