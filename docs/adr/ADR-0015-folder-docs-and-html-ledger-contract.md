# ADR-0015: Folder Documentation and HTML Ledger Contract

- Status: Accepted by Architecture Recovery ratification, 2026-12-14
- Decision records: DR-05, DR-06

## Decision
Folder orientation notes use fail-closed `.md` handling. A note must be a companion human-owned file or use a single-marker preservation zone. Notes are excluded from shipped `release.yml` packages. The packaging rule must be verified before release.

The ledger is a deterministic, versioned, HTML-ready JSON export using an explicit `as-of` event-time cutoff. It supports the shared `text | texture` asset envelope and emits IDs, paths, hashes, status axes, and provenance metadata without translation dialogue payloads. Re-exporting the same historical cutoff must produce byte-identical output from immutable historical events or snapshots, not mutable current state.

Legacy lines use `original_author = "unknown"` when attribution is unproven. Track `last_content_change_commit` independently from `last_path_move_commit`; a byte-preserving move does not alter content provenance. Preserve many-to-many candidate bindings.

## Consequences
HTML rendering remains an external consumer responsibility. Historical reproducibility requires event-time reconstruction. Path moves and content edits remain distinct provenance events.
