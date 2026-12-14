# Mimi CLI & Kyouka Subprocess Contract (v1)

## Invocation Pattern
`Kyouka-Asset-Explorer-Beta` invokes Mimi as a standalone Python 3.12 child process with zero shared Python imports (`ADR-0002`):

```powershell
py -3.12 -m mimi --json init --workspace "D:\Leave-it-to-Mimi\workspace"
py -3.12 -m mimi --json db inspect --master-db "D:\Kyouka-Asset-Explorer-Beta\master_cdb_derived.db"
py -3.12 -m mimi --json ingest --master-db "D:\Kyouka-Asset-Explorer-Beta\master_cdb_derived.db"
py -3.12 -m mimi --json status --workspace "D:\Leave-it-to-Mimi\workspace"
py -3.12 -m mimi --json export-jsonl --output "D:\Leave-it-to-Mimi\workspace\reports\snapshot.jsonl"
py -3.12 -m mimi --json index-tl --tl-root "D:\PriconneRe-TL"
py -3.12 -m mimi --json seed-tl --workspace "D:\Leave-it-to-Mimi\workspace"
py -3.12 -m mimi --json check-collisions --workspace "D:\Leave-it-to-Mimi\workspace"
py -3.12 -m mimi --json check-codec --workspace "D:\Leave-it-to-Mimi\workspace"
```

## Subcommands (Stages 1–3)
- `mimi init [--workspace <dir>] [--state-db <path>]` — Initialize or migrate State DB (`0001 through 0006`) and workspace directories.
- `mimi db inspect --master-db <path> [--profile derived-v1|master-v1] [--quick-check]` — Read-only structural verification and dynamic slot inspection.
- `mimi ingest --master-db <path> [--profile derived-v1|master-v1] [--allow-mass-removal] [--quick-check]` — Lease-coordinated, two-transaction `PREPARING -> COMPLETE` extraction and Delta publication.
- `mimi export-jsonl --output <path> [--snapshot-id <id>]` — Deterministic atomic UTF-8 JSONL export from a `COMPLETE` snapshot (refuses overwriting open State DB or SQLite sidecars).
- `mimi status` — Report schema version, snapshot counts, entry presence counts, and current workflow counts.
- `mimi index-tl --tl-root <dir> [--allow-empty]` — Read-only recursive scan of `PriconneRe-TL` `.txt`/`.zip` files (ignoring `*resizer.txt`, `*.bak*`, and dotfiles) with streaming size/member caps, strict CR/LF/CRLF line splitting, `#set`/`#unset` scope tracking, `%3D` provenance, and `r:`/`sr:` rule persistence in State DB. Fails closed on empty/non-TL roots unless `--allow-empty` is supplied.
- `mimi seed-tl [--snapshot-id <id>] [--dry-run]` — Conservatively seed clean exact-matched **`UNMANAGED`, unscoped** `PriconneRe-TL` translations as `PRICONNERE_SEED` in **`DRAFTED` state only** (never `REVIEWED` or `APPROVED`), skipping `EXCLUDE`-policy entries, `%3D`-sourced keys, codec hazards, tag/placeholder mismatches, and Class B/C/D (including `r:`/`sr:`) collision preflight conflicts (`ADR-0006`).
- `mimi check-collisions [--snapshot-id <id>]` — Run the 4-class global collision gate (`B -> C -> D -> A`) over active translated candidates (`DRAFTED`/`REVIEWED`/`APPROVED`) and unmanaged external keys + `r:`/`sr:` rules, persist `collision_reports`/`collision_items`, and exit `0` (clean/Class A only) or `5` (Class B/C/D blocked).
- `mimi check-codec [--snapshot-id <id>]` — Validate active translated candidates (`DRAFTED`/`REVIEWED`/`APPROVED`) against ADR-0007 XUAT codec round-trip safety and placeholder/tag parity, exiting `0` (clean) or `7` (`VALIDATION_OR_CODEC_BLOCKED`).

## M1 steward commands (schema 0006)

```text
mimi db inspect --profile master-v1 --master-db PATH
mimi ingest --profile master-v1 --master-db PATH
mimi snapshot activate --snapshot-id ID --reason TEXT [--expected-generation N]
mimi tl audit --tl-root DIR [--snapshot-id ID] [--configured-output PATH]
```

These commands accept the shared workspace, State DB and JSON flags.

### Source identity and capability

The default stays `derived-v1`. Bootstrap `master-v1` accepts only the pinned digest for release
`10071800` and its packaged profile or an identical override. A different release or schema
fails with Exit 4. Both adapters require a standalone, link-free input without WAL, SHM or
journal sidecars (Exit 3). The extra Master graph pass has an 8 million instruction budget.
Derived extraction retains the 2 million default.

Native bindings preserve physical keys and field names. The two room keys use canonical derived
order. The four mapped JP fields are the only source for their logical fields. An absent source
cannot be filled from an observed display. The ingest summary adds `handoff` with matched field
instances, context changes, additional unchanged-context losses of nonzero action values 4 to 7,
and all entries marked `NOT_OBSERVED_IN_D`. The latter is a capability count and overlaps the
other cohorts. Cross-version stability remains unproven.

### Active selection and restore

Schema 0006 supersedes the RFC 3.4 chronological selector and the 3.5 removal baseline.
Migration selects the newest COMPLETE once. A fresh database starts at null and generation 0.
`status` adds `active_snapshot_id` and `active_generation`. The compatibility field
`latest_complete_snapshot` describes the selection. Existing snapshot and presence counts remain
inventory totals. Current work counts, actionable batches and compiled rows use the selection.

New publication selects its snapshot atomically. Repeating a known run returns the original ID
and `noop=true`, leaving the active selection unchanged. Activation requires a nonblank reason
and a COMPLETE target. Omit the generation to capture it immediately before locking. A stale
generation or live ingest lease returns Exit 8. Every successful activation increments the
generation, including a return to a previous ID. The summary includes previous and active IDs
and generations, restored, removed, unknown and rechecked counts. A stale batch cannot be
imported, reviewed, approved or regenerated. Recreate work predating generation pins.

The selected snapshot supplies membership, raw source, versions and links. Restore preserves
manual archives, revisions and curated slugs. Only a complete common field can prove removal.
Unobserved scope retains the previous presence record but cannot participate in current work
without membership. Pre-0006 snapshots can be restored with unknown capability and held skill
eligibility. Explicit snapshot IDs on export, collision, codec and audit reads select the requested
COMPLETE source. Editorial state remains current. This is not an event-time ledger.

### Read-only inventory

Audit reads a quiescent schema 0006 checkpoint in query-only mode. A nonempty WAL or rollback
journal returns `AUDIT_UNSAFE_SIDECAR` (Exit 2). Close writers and provide a clean checkpoint.
The auditor cannot checkpoint, migrate, quarantine, index or seed. It emits aggregate JSON only.
A missing Git blob digest is null. Checkout stream and decoded stream manifests hash sorted
path/digest pairs separately. ZIP entries are logical streams.

The scanner separates the plugin prefix, configured output (default
`_AutoGeneratedTranslations.txt`), settings sidecars, resizers and backups. A custom output
is relative to the resolved text root or an absolute path beneath it. Ordinary Settings folder
and font text remain visible in inventory. ZIP precedes loose text in the audit approximation.
The summary distinguishes physical lines, distinct DB strings and field instances. Each DB
probe records its first signal in literal, whitespace, `r_fallback`, `sr_candidate`, no-signal
order. A splitter candidate never certifies translation coverage. Python rule probes do not
establish runtime parity. No signal does not imply an obsolete or untranslated entry.

### Category policy v1

`skill_action.level_up_disp` uses SKILL display rules. Both skill tables require documented
human mechanical review. Supply a nonblank review item `note` with `review import --role human`
or a documented applicable waiver. Missing capability blocks review, automatic routing and
approval. Seed skips mechanical candidates with `MECHANIC_AUDIT_REQUIRED`. A changed reviewed
digest invalidates eligibility without deleting historical revisions.

Gate 5 composes one omitted single target with ordinal differences. Other numeric and unit
differences remain subject to the configured policy. Guessed UI budgets produce
`BUDGET_NOT_TESTED` and `LEGACY_HEURISTIC` warnings on overflow. Hard Gate 6 enforcement requires
a rule with `ui_evidence.verified=true`, a matching numeric `limit`, and nonblank string values
for `build`, `component`, `font`, `scale`, `resolution`, `resizer_state`, `reviewer`,
`evidence_ref` and `effective_version`. Output naming and folder metadata do not affect the
validator digest.

## Stage 4A Workflow Commands

All Stage 4A commands accept `--json`, `--workspace`, `--state-db`, and `--config-dir`.

```text
mimi batch create [--snapshot-id ID] [--unit-id ID] [--category NAME] [--max-batches N] [--clipboard]
mimi batch import --batch-id ID --input PATH [--retry] [--origin ai|human] [--waive-gates G5,G6,G7 --waive-reason TEXT]
mimi batch status [--batch-id ID] [--regenerate-artifacts]
mimi batch cancel --batch-id ID --reason TEXT
mimi review import --input PATH --role chatgpt|qwen|human [--batch-id ID] [--waive-gates G5,G6,G7 --waive-reason TEXT]
mimi approve (--entry-id ID --source-version-id ID | --batch-id ID | --import-run ID --clean-only --spot-check-note TEXT) [--approved-by TEXT]
mimi entry archive ENTRY_ID --reason TEXT
mimi entry unarchive ENTRY_ID --reason TEXT
mimi tl seed [--snapshot-id ID] [--dry-run] [--recheck-drafted-seeds] [--tl-root PATH]
```

AI batch response JSON is an array of objects with exactly `entry_id` and `translation`,
plus optional `review_note`. Review response JSON is an array of objects with exactly
`entry_id` and `decision`, optional `note`, and `translation` only for `FIX`.
Review decisions are `PASS`, `FIX`, `ESCALATE`, and `FLAG`; `APPROVE` is never a
review-import decision. Gate 1 and stale-pin errors write no import revisions. Gate
2–7 partial failures return Exit 7 with per-item summary and repair artifact metadata.

Workflow error codes include `BATCH_NOT_IMPORTABLE`, `BATCH_SNAPSHOT_SUPERSEDED`,
`BATCH_PIN_STALE`, `RETRY_FLAG_REQUIRED`, `RETRY_CAP_EXCEEDED`,
`REVIEW_STATE_INVALID`, `REVIEW_VALIDATION_FAILED`, `VALIDATION_WAIVER_INVALID`,
`APPROVAL_ENTRY_NOT_CURRENT`, `VALIDATOR_POLICY_STALE`,
`ENTRY_ABSENT_IN_CURRENT_SNAPSHOT`, `EXTERNAL_INDEX_EMPTY`, `TL_INDEX_STALE`,
`GATE_1_FAILED`, `GATE_2_FAILED`, `GATE_3_FAILED`, `GATE_4_FAILED`,
`GATE_5_FAILED`, `GATE_6_FAILED`, `GATE_7_FAILED`, `PAYLOAD_TOO_LARGE`,
`WORKFLOW_INPUT_UNREADABLE`, `BATCH_PARTIAL_VALIDATION_FAILED`,
`OVERSIZED_ENTRY_MANUAL_REQUIRED`, `UNENCODABLE_KEY_SKIPPED`,
`BATCH_ITEM_BECAME_INELIGIBLE`, `HUMAN_RESOLUTION_REQUIRED`,
`BATCH_ARTIFACT_REPLACE_FAILED`, `BATCH_CONFIG_DRIFT`,
`CLIPBOARD_PACKS_SKIPPED`, `CLIPBOARD_NO_BATCH`, `BATCH_APPROVAL_STALE`,
`BATCH_NOT_APPROVABLE`, `BATCH_NOT_CANCELLABLE`, `BATCH_NOT_REVIEWABLE`,
`SEED_RUN_NOT_FOUND`, `REVIEW_CONTEXT_STALE`, `REVISION_NOT_VALIDATED`,
`PLATFORM_UNSUPPORTED`, `STATE_DB_BUSY`, and `INVALID_EXTERNAL_REL_PATH`.
The existing `status` summary keys remain stable; Stage 4 workflow and `v_compiled`
counts are additive.

Operational notes:

- `--config-dir` changes the gate-affecting policy inputs. Imported revisions pin the
  resulting `validator_policy_sha256`; approval checks that pin against the active
  configuration.
- If an entry in a batch is reviewed outside its batch, cancel the batch before using
  single-entry approval so batch pins and membership remain consistent.
- An all-`SKIPPED` imported batch is a no-op for approval. Retire it with
  `mimi batch cancel --batch-id ID --reason TEXT`.

## Producer Handshake (Master DB Read-Only Safety)
Because Mimi opens Master DB inputs strictly via SQLite URI `?mode=ro&immutable=1` (`PRAGMA query_only = ON`), upstream producers (including Kyouka) MUST:
1. Cleanly close and checkpoint any SQLite connection writing `master_cdb_derived.db`.
2. Publish the finalized file atomically (write temp file -> close -> rename) with zero `-wal`, `-shm`, or `-journal` sidecars present.
3. Never mutate the input file while Mimi is running.
4. Provide `unit_data` in `derived-v1` snapshots (Mimi intentionally marks `unit_data` required—stricter than Kyouka's `optional=True` anchor—because RFC-0001 §3.2 relational unit ownership depends on it).

## Stream Discipline
- **`stdout` (with `--json`):** Emits **exclusively** one UTF-8 JSON object conforming to `schemas/cli_envelope.v1.schema.json`. Startup enforces `sys.stdout.reconfigure(encoding="utf-8")`.
- **Guaranteed JSON Envelopes (Including `--help`, `--version`, Exit `1`, Exit `2`):**
  - `--json --help` / `--json <subcommand> --help` emits a valid `ok: true`, `exit_code: 0` envelope with `summary.help`.
  - `--json --version` emits a valid `ok: true`, `exit_code: 0` envelope with `summary.version`.
  - Argument/usage errors (Exit `2`) and unexpected internal/OS errors (Exit `1`) always emit a valid v1 JSON error envelope on `stdout` whenever `--json` is passed.
- **`stderr`:** Human-readable progress and diagnostic logs only (never mixed into `stdout`).

## Envelope Schema (`contract_version = 1`)
```json
{
  "contract_version": 1,
  "ok": true,
  "command": "ingest",
  "exit_code": 0,
  "summary": {},
  "warnings": [],
  "errors": [],
  "artifacts": {}
}
```
A non-zero `exit_code` MUST NEVER be paired with `"ok": true`.

## Contractual Exit Codes (`src/mimi/exit_codes.py`)

| Code | Constant | Meaning |
| :-: | :--- | :--- |
| `0` | `OK` | Success (including `--help`, `--version`, and idempotent no-op re-ingest with `summary.noop = true`) |
| `1` | `INTERNAL_ERROR` | Unexpected internal or OS error |
| `2` | `CLI_USAGE_ERROR` | Invalid CLI arguments, non-regular State DB path (e.g. directory), missing State DB on non-`init`, outdated schema version, or illegal state transition |
| `3` | `MASTER_DB_ERROR` | Master DB read-only, sidecar, reparse/symlink, timeout, SQLite error, or immutability violation |
| `4` | `SCHEMA_DRIFT_OR_MASS_REMOVAL` | Blocking Master DB schema anchor mismatch or mass-removal circuit breaker abort |
| `5` | `GLOBAL_COLLISION_BLOCKED` | Global XUAT key-space collision hard-block (Classes B/C/D, including unmanaged `r:`/`sr:` overrides) |
| `6` | `CORRUPT_STATE_OR_CONFIG` | Corrupt or unreadable State DB / orphaned sidecars / config detected and quarantined fail-closed |
| `7` | `VALIDATION_OR_CODEC_BLOCKED` | Deterministic validation gate or XUAT codec hard-block (`//`, `%3D`, malformed `\uXXXX`, `r:`/`sr:` keys, tag/placeholder mismatch) |
| `8` | `STATE_DB_BUSY` | State DB lock contention (`SQLITE_BUSY` / `SQLITE_LOCKED`) persisting past `busy_timeout` |
