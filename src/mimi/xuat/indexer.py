"""Read-only PriconneRe-TL indexer, auditor, and conservative seeder (ADR-0006, ADR-0008)."""

from __future__ import annotations

import hashlib
import json
import sqlite3
from collections import defaultdict
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

from mimi.exit_codes import (
    CliUsageError,
    StateDBBusyError,
    XuatCodecError,
)
from mimi.state.db import is_busy_error
from mimi.state.transitions import (
    create_revision,
    record_state_event,
    transition_work_state,
    utc_now_iso,
)
from mimi.xuat.codec import (
    encode_xuat_segment,
    validate_xuat_literal_pair,
)
from mimi.xuat.lookup_forms import WhitespaceForms, compute_whitespace_forms
from mimi.xuat.regex_rules import (
    CompiledExternalRegex,
    compile_external_regex_rule,
    evaluate_external_regexes_detailed,
    parse_scope_json,
)
from mimi.xuat.scanner import IndexSummary, scan_tl_root
from mimi.xuat.scanner import fingerprint_tl_root as fingerprint_tl_root
from mimi.xuat.tags import validate_tags_and_placeholders

_INDEX_WRITE_CACHE_KIB = 128 * 1024


@dataclass(frozen=True)
class SeedSummary:
    """Structured result from conservative Stage 3 PRICONNERE_SEED seeding."""

    snapshot_id: int
    dry_run: bool
    eligible_entries: int
    matched_exact: int
    seeded_drafted: int
    skipped_already_translated: int
    skipped_ambiguous: int
    skipped_codec_hazard: int
    skipped_tag_mismatch: int
    skipped_collision: int
    warnings: list[dict[str, Any]]
    skipped_mechanical: int = 0
    regex_unverifiable_count: int = 0
    regex_timeout_count: int = 0
    seed_run_id: int | None = None
    reviewed_count: int = 0
    flagged_count: int = 0

    def to_summary_dict(self) -> dict[str, Any]:
        return {
            "snapshot_id": self.snapshot_id,
            "dry_run": self.dry_run,
            "eligible_entries": self.eligible_entries,
            "matched_exact": self.matched_exact,
            "seeded_drafted": self.seeded_drafted,
            "skipped_already_translated": self.skipped_already_translated,
            "skipped_ambiguous": self.skipped_ambiguous,
            "skipped_codec_hazard": self.skipped_codec_hazard,
            "skipped_tag_mismatch": self.skipped_tag_mismatch,
            "skipped_collision": self.skipped_collision,
            "skipped_mechanical": self.skipped_mechanical,
            "regex_unverifiable_count": self.regex_unverifiable_count,
            "regex_timeout_count": self.regex_timeout_count,
            "warning_count": len(self.warnings),
            "seed_run_id": self.seed_run_id,
            "reviewed_count": self.reviewed_count,
            "flagged_count": self.flagged_count,
        }


@dataclass(frozen=True)
class _UnmanagedExternalKey:
    rel_path: str
    line_no: int
    decoded_key: str
    decoded_value: str
    has_percent3d_hazard: bool
    has_encoding_hazard: bool
    scope_json: str | None
    forms: WhitespaceForms


@dataclass(frozen=True)
class _ActiveMimiEntry:
    entry_id: str
    key_text: str
    target_text: str
    forms: WhitespaceForms


@dataclass(frozen=True)
class _PlannedSeed:
    entry_id: str
    source_version_id: int
    key_text: str
    target_text: str
    source_rel: str
    source_line: int
    forms: WhitespaceForms


def resolve_complete_snapshot(
    conn: sqlite3.Connection,
    snapshot_id: int | None,
    *,
    action_label: str = "supported",
) -> int:
    """Resolve explicit or active COMPLETE snapshot_id, failing closed otherwise."""
    if snapshot_id is not None:
        row = conn.execute(
            "SELECT snapshot_id, status FROM master_snapshots WHERE snapshot_id = ?;",
            (snapshot_id,),
        ).fetchone()
        if row is None:
            raise CliUsageError(
                f"Snapshot {snapshot_id} does not exist.",
                error_code="SNAPSHOT_NOT_FOUND",
                detail={"snapshot_id": snapshot_id},
            )
        if str(row[1]) != "COMPLETE":
            raise CliUsageError(
                f"Snapshot {snapshot_id} has status `{row[1]}`; only COMPLETE snapshots "
                f"are {action_label}.",
                error_code="SNAPSHOT_NOT_COMPLETE",
                detail={"snapshot_id": snapshot_id, "status": str(row[1])},
            )
        return int(row[0])

    row = conn.execute("SELECT snapshot_id FROM v_current_snapshot;").fetchone()
    if row is None:
        raise CliUsageError(
            "No COMPLETE snapshot exists in State DB (run `mimi ingest` first).",
            error_code="NO_COMPLETE_SNAPSHOT",
        )
    return int(row[0])


def index_tl_root(
    conn: sqlite3.Connection,
    tl_root: str | Path,
    *,
    root_kind: str = "priconnere_tl",
    allow_empty: bool = False,
) -> IndexSummary:
    """Scan *tl_root* read-only and atomically index all XUAT keys & regex rules into State DB."""
    scan = scan_tl_root(tl_root, root_kind=root_kind, allow_empty=allow_empty)
    parsed_files = scan.files
    report = scan.summary
    total_keys = report.keys_indexed
    total_regex = report.regex_lines
    anomalies = report.anomalies
    now_utc = utc_now_iso()
    prior_cache_size = int(conn.execute("PRAGMA cache_size;").fetchone()[0])
    conn.execute(f"PRAGMA cache_size = -{_INDEX_WRITE_CACHE_KIB};")
    try:
        conn.execute("BEGIN IMMEDIATE;")
        conn.execute("DELETE FROM external_files WHERE root_kind = ?;", (root_kind,))
        for pf in parsed_files:
            cur = conn.execute(
                "INSERT INTO external_files("
                "root_kind, rel_path, file_sha256, line_count, indexed_at, "
                "encoding_hazards_json"
                ") VALUES (?, ?, ?, ?, ?, ?);",
                (
                    root_kind,
                    pf["rel_path"],
                    pf["file_sha256"],
                    pf["line_count"],
                    now_utc,
                    json.dumps(pf["encoding_hazards"], ensure_ascii=True, separators=(",", ":")),
                ),
            )
            if cur.lastrowid is None:
                raise RuntimeError("Failed to insert external_files row.")
            file_id = int(cur.lastrowid)
            if pf["entries"]:
                conn.executemany(
                    "INSERT INTO external_keys("
                    "file_id, line_no, raw_key, decoded_key, decoded_value, key_sha256, "
                    "form_exact, form_trimmed, form_ws_collapsed, form_trimmed_ws_collapsed, "
                    "managed_status, owner_tag, has_percent3d_hazard, scope_json, "
                    "has_encoding_hazard"
                    ") VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);",
                    [
                        (
                            file_id,
                            e["line_no"],
                            e["raw_key"],
                            e["decoded_key"],
                            e["decoded_value"],
                            e["key_sha256"],
                            e["form_exact"],
                            e["form_trimmed"],
                            e["form_ws_collapsed"],
                            e["form_trimmed_ws_collapsed"],
                            e["managed_status"],
                            e["owner_tag"],
                            e["has_percent3d_hazard"],
                            e["scope_json"],
                            e["has_encoding_hazard"],
                        )
                        for e in pf["entries"]
                    ],
                )
            if pf["regex_rules"]:
                conn.executemany(
                    "INSERT INTO external_regex_rules("
                    "file_id, line_no, rule_kind, raw_key, decoded_key, decoded_value, "
                    "managed_status, owner_tag, scope_json, has_encoding_hazard"
                    ") VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?);",
                    [
                        (
                            file_id,
                            r["line_no"],
                            r["rule_kind"],
                            r["raw_key"],
                            r["decoded_key"],
                            r["decoded_value"],
                            r["managed_status"],
                            r["owner_tag"],
                            r["scope_json"],
                            r["has_encoding_hazard"],
                        )
                        for r in pf["regex_rules"]
                    ],
                )

        record_state_event(
            conn,
            entity_type="external_index",
            entity_id=root_kind,
            from_state=None,
            to_state="INDEXED",
            actor="xuat_indexer",
            reason="TL_ROOT_INDEXED",
            detail={
                "files_indexed": len(parsed_files),
                "keys_indexed": total_keys,
                "regex_lines": total_regex,
                "anomaly_count": len(anomalies),
                "encoding_hazard_count": sum(len(pf["encoding_hazards"]) for pf in parsed_files),
            },
            created_at=now_utc,
        )
        conn.execute("COMMIT;")
    except sqlite3.OperationalError as exc:
        if conn.in_transaction:
            conn.execute("ROLLBACK;")
        if is_busy_error(exc):
            raise StateDBBusyError(f"State DB locked during index-tl: {exc}") from exc
        raise
    except Exception:
        if conn.in_transaction:
            conn.execute("ROLLBACK;")
        raise
    finally:
        conn.execute(f"PRAGMA cache_size = {prior_cache_size};")

    return report


def _load_unmanaged_external_keys(
    conn: sqlite3.Connection, *, root_kind: str | None = None
) -> list[_UnmanagedExternalKey]:
    rows = conn.execute(
        """
        SELECT
            ef.rel_path,
            ek.line_no,
            ek.decoded_key,
            ek.decoded_value,
            ek.has_percent3d_hazard,
            ek.has_encoding_hazard,
            ek.scope_json,
            ek.form_exact,
            ek.form_trimmed,
            ek.form_ws_collapsed,
            ek.form_trimmed_ws_collapsed
        FROM external_keys AS ek
        JOIN external_files AS ef
            ON ef.file_id = ek.file_id
        WHERE ek.managed_status = 'UNMANAGED'
          AND (? IS NULL OR ef.root_kind = ?)
        ORDER BY ef.rel_path ASC, ek.line_no ASC;
        """,
        (root_kind, root_kind),
    ).fetchall()
    return [
        _UnmanagedExternalKey(
            rel_path=str(row[0]),
            line_no=int(row[1]),
            decoded_key=str(row[2]),
            decoded_value=str(row[3]),
            has_percent3d_hazard=bool(row[4]),
            has_encoding_hazard=bool(row[5]),
            scope_json=str(row[6]) if row[6] is not None else None,
            forms=WhitespaceForms(
                exact=str(row[7]),
                trimmed=str(row[8]),
                ws_collapsed=str(row[9]),
                trimmed_ws_collapsed=str(row[10]),
            ),
        )
        for row in rows
    ]


def _load_unmanaged_regex_rules(
    conn: sqlite3.Connection, *, root_kind: str | None = None
) -> list[CompiledExternalRegex]:
    rows = conn.execute(
        """
        SELECT
            er.rule_id,
            ef.rel_path,
            er.line_no,
            er.rule_kind,
            er.decoded_key,
            er.decoded_value,
            er.scope_json,
            er.has_encoding_hazard
        FROM external_regex_rules AS er
        JOIN external_files AS ef
            ON ef.file_id = er.file_id
        WHERE er.managed_status = 'UNMANAGED'
          AND (? IS NULL OR ef.root_kind = ?)
        ORDER BY ef.rel_path ASC, er.line_no ASC, er.rule_id ASC;
        """,
        (root_kind, root_kind),
    ).fetchall()
    return [
        compile_external_regex_rule(
            rule_id=int(row[0]),
            rel_path=str(row[1]),
            line_no=int(row[2]),
            rule_kind=str(row[3]),
            decoded_key=str(row[4]),
            decoded_value=str(row[5]),
            scope_json=str(row[6]) if row[6] is not None else None,
            has_encoding_hazard=bool(row[7]),
        )
        for row in rows
    ]


def _load_existing_active_mimi_entries(
    conn: sqlite3.Connection,
    snapshot_id: int,
) -> list[_ActiveMimiEntry]:
    rows = conn.execute(
        """
        SELECT
            e.entry_id,
            sv.key_text,
            r.target_text
        FROM snapshot_entries AS se
        JOIN entries AS e
            ON e.entry_id = se.entry_id
        JOIN source_versions AS sv
            ON sv.source_version_id = se.source_version_id
           AND sv.entry_id = se.entry_id
        JOIN entry_work AS ew
            ON ew.entry_id = se.entry_id
           AND ew.source_version_id = se.source_version_id
        JOIN revisions AS r
            ON r.revision_id = ew.selected_revision_id
           AND r.entry_id = ew.entry_id
           AND r.source_version_id = ew.source_version_id
        WHERE se.snapshot_id = ?
          AND e.presence = 'ACTIVE'
          AND e.compile_policy != 'EXCLUDE'
          AND ew.workflow_state IN ('DRAFTED', 'REVIEWED', 'APPROVED')
        ORDER BY e.entry_id ASC;
        """,
        (snapshot_id,),
    ).fetchall()
    return [
        _ActiveMimiEntry(
            entry_id=str(row[0]),
            key_text=str(row[1]),
            target_text=str(row[2]),
            forms=compute_whitespace_forms(str(row[1])),
        )
        for row in rows
    ]


def seed_from_external_keys(
    conn: sqlite3.Connection,
    *,
    snapshot_id: int | None = None,
    dry_run: bool = False,
    root_kind: str | None = None,
    stage4: bool = False,
    workflow_configs: dict[str, dict[str, Any]] | None = None,
    expected_fingerprint: str | None = None,
    recheck_drafted_seeds: bool = False,
) -> SeedSummary:
    """Conservatively seed exact-matched PriconneRe-TL translations as DRAFTED only (ADR-0006).

    Stage 3 contract:
    - Never promotes any entry to REVIEWED or APPROVED.
    - Reads UNMANAGED, unscoped `external_keys` only (never MANAGED or `#set`-scoped rows).
    - Skips `EXCLUDE`-policy entries, `%3D`-sourced entries, ambiguous exact duplicates,
      codec hazards, placeholder/tag mismatches, and Class B/C/D (including `r:`/`sr:`)
      collision preflight conflicts with structured warnings.
    """
    generation = conn.execute("SELECT generation FROM active_snapshot").fetchone()[0]
    target_sid = resolve_complete_snapshot(conn, snapshot_id, action_label="supported")
    if not dry_run or stage4:
        if not conn.execute(
            "SELECT 1 FROM v_current_snapshot WHERE snapshot_id=?", (target_sid,)
        ).fetchone():
            raise CliUsageError(
                "Seed writes require the active snapshot.", error_code="SNAPSHOT_NOT_CURRENT"
            )
    if stage4:
        if root_kind is None:
            root_kind = "priconnere_tl"
        if workflow_configs is None:
            from mimi.workflow.glossary_matcher import load_workflow_configs

            workflow_configs = load_workflow_configs()

    ext_all = _load_unmanaged_external_keys(conn, root_kind=root_kind)
    ext_regex_rules = _load_unmanaged_regex_rules(conn, root_kind=root_kind)
    fingerprint_rows = conn.execute(
        (
            "SELECT rel_path,file_sha256 FROM external_files WHERE (? IS "
            "NULL OR root_kind=?) ORDER BY rel_path,file_sha256"
        ),
        (root_kind, root_kind),
    ).fetchall()
    if stage4 and not fingerprint_rows:
        raise CliUsageError("PriconneRe-TL index is empty.", error_code="EXTERNAL_INDEX_EMPTY")
    if any("\t" in str(row[0]) or "\n" in str(row[0]) for row in fingerprint_rows):
        raise CliUsageError(
            "Indexed external file paths cannot contain tabs or newlines.",
            error_code="INVALID_EXTERNAL_REL_PATH",
        )
    fingerprint_sha256 = hashlib.sha256(
        b"".join(
            str(row[0]).encode("utf-8") + b"\t" + str(row[1]).encode("ascii") + b"\n"
            for row in fingerprint_rows
        )
    ).hexdigest()
    if expected_fingerprint is not None and expected_fingerprint != fingerprint_sha256:
        raise CliUsageError(
            "On-disk PriconneRe-TL files differ from the indexed fingerprint.",
            error_code="TL_INDEX_STALE",
            detail={"indexed_fingerprint_sha256": fingerprint_sha256},
        )
    existing_mimi = _load_existing_active_mimi_entries(conn, target_sid)

    ext_all_by_exact: dict[str, list[_UnmanagedExternalKey]] = defaultdict(list)
    ext_unscoped_by_exact: dict[str, list[_UnmanagedExternalKey]] = defaultdict(list)
    ext_all_by_norm: dict[str, list[_UnmanagedExternalKey]] = defaultdict(list)
    for item in ext_all:
        ext_all_by_exact[item.decoded_key].append(item)
        if item.scope_json is None:
            ext_unscoped_by_exact[item.decoded_key].append(item)
        ext_all_by_norm[item.forms.trimmed_ws_collapsed].append(item)

    mimi_by_exact: dict[str, list[_ActiveMimiEntry]] = defaultdict(list)
    mimi_by_norm: dict[str, list[_ActiveMimiEntry]] = defaultdict(list)
    for mimi_row in existing_mimi:
        mimi_by_exact[mimi_row.key_text].append(mimi_row)
        mimi_by_norm[mimi_row.forms.trimmed_ws_collapsed].append(mimi_row)

    snap_rows = conn.execute(
        """
        SELECT
            se.entry_id,
            se.source_version_id,
            sv.key_text,
            ew.workflow_state
        FROM snapshot_entries AS se
        JOIN entries AS e
            ON e.entry_id = se.entry_id
        JOIN source_versions AS sv
            ON sv.source_version_id = se.source_version_id
           AND sv.entry_id = se.entry_id
        JOIN entry_work AS ew
            ON ew.entry_id = se.entry_id
           AND ew.source_version_id = se.source_version_id
        WHERE se.snapshot_id = ?
          AND e.presence = 'ACTIVE'
          AND e.compile_policy != 'EXCLUDE'
        ORDER BY se.entry_id ASC;
        """,
        (target_sid,),
    ).fetchall()
    recheck_targets: dict[str, str] = {}
    if stage4 and recheck_drafted_seeds:
        recheck_targets = {
            str(row[0]): str(row[1])
            for row in conn.execute(
                (
                    "SELECT ew.entry_id,r.target_text FROM entry_work ew\n        "
                    "           JOIN revisions r ON r.revision_id=ew.selected_rev"
                    "ision_id\n                    AND r.entry_id=ew.entry_id AND "
                    "r.source_version_id=ew.source_version_id\n                   "
                    "JOIN snapshot_entries se ON se.entry_id=ew.entry_id AND se.s"
                    "ource_version_id=ew.source_version_id\n                   WHE"
                    "RE se.snapshot_id=? AND ew.workflow_state='DRAFTED'\n        "
                    "             AND r.origin='PRICONNERE_SEED' AND r.validator_"
                    "verdict IS NULL\n                     AND r.seed_run_id IS NU"
                    "LL"
                ),
                (target_sid,),
            ).fetchall()
        }

    regex_candidate_indexes: dict[str, int] = {}
    regex_candidate_forms: list[WhitespaceForms] = []
    for _entry_id, _sv_id, key_text, _wf_state in snap_rows:
        ktext = str(key_text)
        if ktext in ext_all_by_exact and ktext not in regex_candidate_indexes:
            regex_candidate_indexes[ktext] = len(regex_candidate_forms)
            regex_candidate_forms.append(compute_whitespace_forms(ktext))

    regex_matches: dict[int, list[list[str]]] = {}
    regex_unverifiable: dict[int, str] = {}
    regex_timeout_count = 0
    if regex_candidate_forms and ext_regex_rules:
        regex_result = evaluate_external_regexes_detailed(ext_regex_rules, regex_candidate_forms)
        regex_matches = regex_result.matches
        regex_unverifiable = regex_result.unverifiable
        regex_timeout_count = regex_result.timed_out_count
        if regex_unverifiable:
            ext_regex_rules = [
                replace(
                    rule,
                    verifiable=False,
                    compile_error=regex_unverifiable[rule.rule_id],
                )
                if rule.rule_id in regex_unverifiable
                else rule
                for rule in ext_regex_rules
            ]
    unverifiable_regexes = [r for r in ext_regex_rules if not r.verifiable]
    verifiable_regexes = [r for r in ext_regex_rules if r.verifiable]

    matched_exact = 0
    seeded_drafted = 0
    skipped_already_translated = 0
    skipped_ambiguous = 0
    skipped_codec_hazard = 0
    skipped_tag_mismatch = 0
    skipped_collision = 0
    skipped_mechanical = 0
    warnings: list[dict[str, Any]] = []
    candidate_plan: list[_PlannedSeed] = []
    preflight_states: dict[str, tuple[Any, ...]] = {}

    mechanical = {
        r[0]
        for r in conn.execute(
            "SELECT entry_id FROM entries WHERE source_table IN ('skill_data','skill_action')"
        )
    }
    for entry_id, sv_id, key_text, wf_state in snap_rows:
        eid = str(entry_id)
        sv = int(sv_id)
        ktext = str(key_text)
        state = str(wf_state)
        if stage4 and recheck_drafted_seeds and eid not in recheck_targets:
            continue
        all_candidates = ext_all_by_exact.get(ktext)
        if not all_candidates:
            if eid in recheck_targets:
                warnings.append(
                    {
                        "code": "SEED_RECHECK_EXTERNAL_MATCH_MISSING",
                        "message": "No exact external match; drafted seed was left unchanged.",
                        "detail": {"entry_id": eid},
                    }
                )
            continue
        matched_exact += 1
        if stage4:
            preflight_states[eid] = conn.execute(
                "SELECT e.presence,e.compile_policy,ew.workflow_state,"
                "ew.selected_revision_id,r.target_text FROM entries e "
                "JOIN entry_work ew ON ew.entry_id=e.entry_id "
                "LEFT JOIN revisions r ON r.revision_id=ew.selected_revision_id "
                "AND r.entry_id=ew.entry_id AND r.source_version_id=ew.source_version_id "
                "WHERE e.entry_id=? AND ew.source_version_id=?",
                (eid, sv),
            ).fetchone()

        if state not in ("UNTRANSLATED", "NEEDS_RETRANSLATION") and eid not in recheck_targets:
            skipped_already_translated += 1
            continue

        unscoped_candidates = ext_unscoped_by_exact.get(ktext)
        if not unscoped_candidates:
            skipped_collision += 1
            warnings.append(
                {
                    "code": "SEED_SKIPPED_SCOPED_EXTERNAL",
                    "message": (
                        f"Skipped seeding {eid}: external key exists only under #set scope."
                    ),
                    "detail": {
                        "entry_id": eid,
                        "source_file": all_candidates[0].rel_path,
                        "line_no": all_candidates[0].line_no,
                        "scope": parse_scope_json(all_candidates[0].scope_json),
                    },
                }
            )
            continue

        distinct_vals = sorted({c.decoded_value for c in all_candidates})
        if len(distinct_vals) > 1:
            skipped_ambiguous += 1
            warnings.append(
                {
                    "code": "SEED_SKIPPED_AMBIGUOUS_EXTERNAL",
                    "message": (
                        f"Skipped seeding {eid}: {len(distinct_vals)} conflicting external values."
                    ),
                    "detail": {"entry_id": eid, "distinct_values": len(distinct_vals)},
                }
            )
            continue

        chosen = unscoped_candidates[0]
        if any(c.has_encoding_hazard for c in all_candidates):
            skipped_codec_hazard += 1
            warnings.append(
                {
                    "code": "SEED_SKIPPED_ENCODING_HAZARD",
                    "message": f"Skipped seeding {eid}: source line required replacement decoding.",
                    "detail": {
                        "entry_id": eid,
                        "source_file": chosen.rel_path,
                        "line_no": chosen.line_no,
                    },
                }
            )
            continue

        if any(c.has_percent3d_hazard for c in all_candidates):
            skipped_codec_hazard += 1
            warnings.append(
                {
                    "code": "SEED_SKIPPED_CODEC_HAZARD",
                    "message": f"Skipped seeding {eid}: XUAT_LEGACY_PERCENT3D_HAZARD",
                    "detail": {
                        "entry_id": eid,
                        "source_file": chosen.rel_path,
                        "line_no": chosen.line_no,
                        "codec_error": "XUAT_LEGACY_PERCENT3D_HAZARD",
                    },
                }
            )
            continue

        chosen_val = chosen.decoded_value
        effective_target = recheck_targets.get(eid, chosen_val)
        if stage4 and not recheck_drafted_seeds:
            try:
                encode_xuat_segment(ktext, field_name="key")
            except (XuatCodecError, ValueError, UnicodeError) as exc:
                skipped_codec_hazard += 1
                warnings.append(
                    {
                        "code": "SEED_SKIPPED_CODEC_HAZARD",
                        "message": "Source key is not safely encodable for XUAT.",
                        "detail": {
                            "entry_id": eid,
                            "codec_error": getattr(exc, "error_code", type(exc).__name__),
                        },
                    }
                )
                continue
        if stage4 and eid in recheck_targets and effective_target != chosen_val:
            warnings.append(
                {
                    "code": "SEED_RECHECK_CLASS_D_DRIFT",
                    "message": (
                        "Drafted seed differs from the current external literal; "
                        "it was left unchanged."
                    ),
                    "detail": {"entry_id": eid},
                }
            )
            continue
        try:
            if not stage4:
                validate_xuat_literal_pair(ktext, chosen_val)
        except XuatCodecError as exc:
            skipped_codec_hazard += 1
            warnings.append(
                {
                    "code": "SEED_SKIPPED_CODEC_HAZARD",
                    "message": f"Skipped seeding {eid}: {exc.error_code}",
                    "detail": {
                        "entry_id": eid,
                        "source_file": chosen.rel_path,
                        "line_no": chosen.line_no,
                        "codec_error": exc.error_code,
                    },
                }
            )
            continue

        tag_check = validate_tags_and_placeholders(ktext, chosen_val)
        if not stage4 and not tag_check.ok:
            skipped_tag_mismatch += 1
            warnings.append(
                {
                    "code": "SEED_SKIPPED_TAG_MISMATCH",
                    "message": f"Skipped seeding {eid}: {', '.join(tag_check.errors)}",
                    "detail": {
                        "entry_id": eid,
                        "source_file": chosen.rel_path,
                        "line_no": chosen.line_no,
                        "tag_errors": list(tag_check.errors),
                    },
                }
            )
            continue

        if eid in mechanical:
            warnings.append(
                {
                    "code": "MECHANIC_AUDIT_REQUIRED",
                    "message": "Skill seeds require explicit mechanical review.",
                    "detail": {"entry_id": eid},
                }
            )
            skipped_mechanical += 1
            continue

        forms = compute_whitespace_forms(ktext)

        # Preflight 1: Class B exact-key conflict against already translated Mimi entries
        conflicting_mimi_exact = [
            m
            for m in mimi_by_exact.get(ktext, [])
            if (m.entry_id != eid or eid not in recheck_targets)
            and m.target_text != effective_target
        ]
        if conflicting_mimi_exact:
            skipped_collision += 1
            warnings.append(
                {
                    "code": "SEED_SKIPPED_COLLISION_PREFLIGHT",
                    "message": f"Skipped seeding {eid}: Class B conflict with active Mimi entry.",
                    "detail": {
                        "entry_id": eid,
                        "collision_class": "B",
                        "conflicting_entry_ids": [m.entry_id for m in conflicting_mimi_exact[:10]],
                    },
                }
            )
            continue

        # Preflight 2: Class C 4-form whitespace collision against unmanaged external or active Mimi
        conflicting_ext_ws = [
            e
            for e in ext_all_by_norm.get(forms.trimmed_ws_collapsed, [])
            if e.forms.exact != forms.exact and e.decoded_value != effective_target
        ]
        conflicting_mimi_ws = [
            m
            for m in mimi_by_norm.get(forms.trimmed_ws_collapsed, [])
            if (m.entry_id != eid or eid not in recheck_targets)
            and m.forms.exact != forms.exact
            and m.target_text != effective_target
        ]
        if conflicting_ext_ws or conflicting_mimi_ws:
            skipped_collision += 1
            warnings.append(
                {
                    "code": "SEED_SKIPPED_COLLISION_PREFLIGHT",
                    "message": (
                        f"Skipped seeding {eid}: Class C 4-form whitespace collision detected."
                    ),
                    "detail": {
                        "entry_id": eid,
                        "collision_class": "C",
                        "conflicting_mimi_ids": [m.entry_id for m in conflicting_mimi_ws[:10]],
                        "conflicting_external_refs": [
                            {"rel_path": e.rel_path, "line_no": e.line_no}
                            for e in conflicting_ext_ws[:10]
                        ],
                    },
                }
            )
            continue

        # Preflight 3: Class D unmanaged r:/sr: override (fail-closed if unverifiable)
        if unverifiable_regexes:
            first_bad = unverifiable_regexes[0]
            skipped_collision += 1
            warnings.append(
                {
                    "code": "SEED_SKIPPED_COLLISION_PREFLIGHT",
                    "message": (
                        f"Skipped seeding {eid}: unverifiable unmanaged external "
                        f"{first_bad.rule_kind} rule blocks safe seeding."
                    ),
                    "detail": {
                        "entry_id": eid,
                        "collision_class": "D",
                        "conflict_kind": "UNVERIFIABLE_EXTERNAL_REGEX",
                        "source_file": first_bad.rel_path,
                        "line_no": first_bad.line_no,
                        "compile_error": first_bad.compile_error,
                    },
                }
            )
            continue

        matched_regex: tuple[CompiledExternalRegex, list[str]] | None = None
        for rule in verifiable_regexes:
            candidate_index = regex_candidate_indexes.get(ktext)
            hit_forms = (
                regex_matches.get(rule.rule_id, {}).get(candidate_index, [])
                if candidate_index is not None
                else []
            )
            if hit_forms:
                matched_regex = (rule, hit_forms)
                break
        if matched_regex is not None:
            hit_rule, hit_forms = matched_regex
            skipped_collision += 1
            warnings.append(
                {
                    "code": "SEED_SKIPPED_COLLISION_PREFLIGHT",
                    "message": (
                        f"Skipped seeding {eid}: matched by unmanaged external "
                        f"{hit_rule.rule_kind} rule."
                    ),
                    "detail": {
                        "entry_id": eid,
                        "collision_class": "D",
                        "conflict_kind": (
                            "SPLITTER_REGEX_OVERRIDE"
                            if hit_rule.rule_kind == "SPLITTER_REGEX"
                            else "REGEX_OVERRIDE"
                        ),
                        "source_file": hit_rule.rel_path,
                        "line_no": hit_rule.line_no,
                        "matched_forms": hit_forms,
                    },
                }
            )
            continue

        candidate_plan.append(
            _PlannedSeed(
                entry_id=eid,
                source_version_id=sv,
                key_text=ktext,
                target_text=effective_target,
                source_rel=chosen.rel_path,
                source_line=chosen.line_no,
                forms=forms,
            )
        )

    # Preflight 4: Intra-batch Class B / Class C self-consistency check
    by_norm_plan: dict[str, list[_PlannedSeed]] = defaultdict(list)
    for item in candidate_plan:
        by_norm_plan[item.forms.trimmed_ws_collapsed].append(item)

    blocked_batch_eids: set[str] = set()
    for _norm_key, group in sorted(by_norm_plan.items()):
        distinct_targets = {item.target_text for item in group}
        if len(distinct_targets) > 1:
            distinct_exact = {item.forms.exact for item in group}
            c_class = "C" if len(distinct_exact) > 1 else "B"
            for item in group:
                blocked_batch_eids.add(item.entry_id)
                skipped_collision += 1
                warnings.append(
                    {
                        "code": "SEED_SKIPPED_COLLISION_PREFLIGHT",
                        "message": (
                            f"Skipped seeding {item.entry_id}: intra-batch Class {c_class} "
                            "collision across candidate seeds."
                        ),
                        "detail": {
                            "entry_id": item.entry_id,
                            "collision_class": c_class,
                            "cluster_entry_ids": [g.entry_id for g in group[:10]],
                        },
                    }
                )

    seed_plan = [item for item in candidate_plan if item.entry_id not in blocked_batch_eids]

    seed_run_id: int | None = None
    reviewed_count = 0
    flagged_count = 0
    if dry_run and stage4:
        from mimi.workflow.validator import validate_candidate

        for item in seed_plan:
            source = conn.execute(
                """SELECT se.routing_scope,e.source_table,e.field_path FROM snapshot_entries se
                   JOIN entries e ON e.entry_id=se.entry_id
                   WHERE se.snapshot_id=? AND se.entry_id=? AND se.source_version_id=?
                     AND e.presence='ACTIVE' AND e.compile_policy!='EXCLUDE'""",
                (target_sid, item.entry_id, item.source_version_id),
            ).fetchone()
            if source is None:
                continue
            result = validate_candidate(
                entry_id=item.entry_id,
                source_key_text=item.key_text,
                translation=item.target_text,
                source_table=str(source[1]),
                field_path=str(source[2]),
                routing_scope=str(source[0]),
                configs=workflow_configs or {},
            )
            if result.ok:
                reviewed_count += 1
            else:
                flagged_count += 1
                warnings.append(
                    {
                        "code": "SEED_GATES_FAILED",
                        "message": "Matched seed would fail deterministic gates.",
                        "detail": {"entry_id": item.entry_id, "gate_errors": result.errors},
                    }
                )
    if not dry_run and (seed_plan or stage4):
        now_utc = utc_now_iso()
        try:
            conn.execute("BEGIN IMMEDIATE;")
            if not conn.execute(
                "SELECT 1 FROM v_current_snapshot WHERE snapshot_id=? AND generation=?",
                (target_sid, generation),
            ).fetchone():
                raise CliUsageError(
                    "Snapshot changed during seed preflight.", error_code="SNAPSHOT_NOT_CURRENT"
                )
            if stage4:
                inside_fingerprint = conn.execute(
                    "SELECT rel_path,file_sha256 FROM external_files "
                    "WHERE root_kind=? ORDER BY rel_path,file_sha256",
                    (root_kind,),
                ).fetchall()
                if any("\t" in str(row[0]) or "\n" in str(row[0]) for row in inside_fingerprint):
                    raise CliUsageError(
                        "Indexed external file paths cannot contain tabs or newlines.",
                        error_code="INVALID_EXTERNAL_REL_PATH",
                    )
                digest_inside = hashlib.sha256(
                    b"".join(
                        str(row[0]).encode("utf-8") + b"\t" + str(row[1]).encode("ascii") + b"\n"
                        for row in inside_fingerprint
                    )
                ).hexdigest()
                if digest_inside != fingerprint_sha256:
                    raise CliUsageError(
                        "External index changed during seed preflight.", error_code="TL_INDEX_STALE"
                    )
                cur = conn.execute(
                    (
                        "INSERT INTO seed_runs(snapshot_id,tl_fingerprint_sha256,mode"
                        ",created_at,summary_json) VALUES(?,?,?,?,?)"
                    ),
                    (
                        target_sid,
                        fingerprint_sha256,
                        "RECHECK_APPLY" if recheck_drafted_seeds else "APPLY",
                        now_utc,
                        json.dumps(
                            {"candidate_count": len(seed_plan)},
                            sort_keys=True,
                            separators=(",", ":"),
                        ),
                    ),
                )
                seed_run_id = int(cur.lastrowid)
            for item in seed_plan:
                if stage4:
                    from mimi.workflow.glossary_matcher import validator_policy_sha256
                    from mimi.workflow.validator import validate_candidate

                    source = conn.execute(
                        (
                            "SELECT se.context_sha256,se.routing_scope,e.source_table,e.f"
                            "ield_path,\n                                  ew.workflow_sta"
                            "te,ew.selected_revision_id,e.presence,e.compile_policy,r.tar"
                            "get_text\n                           FROM snapshot_entries se"
                            " JOIN entries e ON e.entry_id=se.entry_id\n                  "
                            "         JOIN entry_work ew ON ew.entry_id=se.entry_id AND e"
                            "w.source_version_id=se.source_version_id\n                   "
                            "        LEFT JOIN revisions r ON r.revision_id=ew.selected_r"
                            "evision_id\n                            AND r.entry_id=ew.ent"
                            "ry_id AND r.source_version_id=ew.source_version_id\n         "
                            "                  WHERE se.snapshot_id=? AND se.entry_id=? A"
                            "ND se.source_version_id=?\n                             AND e"
                            ".presence='ACTIVE' AND e.compile_policy!='EXCLUDE'"
                        ),
                        (target_sid, item.entry_id, item.source_version_id),
                    ).fetchone()
                    expected_state = preflight_states.get(item.entry_id)
                    actual_state = (
                        (source[6], source[7], source[4], source[5], source[8])
                        if source is not None
                        else None
                    )
                    if (
                        actual_state is None
                        or expected_state is None
                        or actual_state != tuple(expected_state)
                    ):
                        raise CliUsageError(
                            "Candidate changed during seed preflight.",
                            error_code="TL_INDEX_STALE",
                            detail={"entry_id": item.entry_id},
                        )
                    if item.entry_id in recheck_targets:
                        selected = conn.execute(
                            "SELECT origin,validator_verdict,seed_run_id FROM revisions "
                            "WHERE revision_id=?",
                            (source[5],),
                        ).fetchone()
                        if source[4] != "DRAFTED" or selected != ("PRICONNERE_SEED", None, None):
                            continue
                    elif source[4] not in ("UNTRANSLATED", "NEEDS_RETRANSLATION"):
                        raise CliUsageError(
                            "Candidate state changed during seed preflight.",
                            error_code="TL_INDEX_STALE",
                            detail={"entry_id": item.entry_id},
                        )
                    result = validate_candidate(
                        entry_id=item.entry_id,
                        source_key_text=item.key_text,
                        translation=item.target_text,
                        source_table=str(source[2]),
                        field_path=str(source[3]),
                        routing_scope=str(source[1]),
                        configs=workflow_configs or {},
                    )
                    policy_hash = validator_policy_sha256(workflow_configs or {})
                    verdict = "PASS" if result.ok else "FAIL"
                    report_json = json.dumps(
                        result.report,
                        sort_keys=True,
                        separators=(",", ":"),
                        ensure_ascii=True,
                        allow_nan=False,
                    )
                    rev_id = create_revision(
                        conn,
                        entry_id=item.entry_id,
                        source_version_id=item.source_version_id,
                        target_text=item.target_text,
                        origin="PRICONNERE_SEED",
                        notes=f"seeded from {item.source_rel}:{item.source_line}",
                        validator_verdict=verdict,
                        validator_report_json=report_json,
                        validator_policy_sha256=policy_hash,
                        agent_role="SEEDER",
                        seed_run_id=seed_run_id,
                        created_at=now_utc,
                    )
                    next_state = "REVIEWED" if result.ok else "FLAGGED"
                    transition_work_state(
                        conn,
                        entry_id=item.entry_id,
                        source_version_id=item.source_version_id,
                        to_state=next_state,
                        actor="priconnere_seeder",
                        reason="STAGE4_TL_SEED_PASS"
                        if result.ok
                        else "STAGE4_TL_SEED_VALIDATION_FAIL",
                        selected_revision_id=rev_id,
                        context_sha256=str(source[0]),
                        detail={
                            "source_file": item.source_rel,
                            "line_no": item.source_line,
                            "gate_errors": result.errors,
                        },
                        now_utc=now_utc,
                    )
                    if result.ok:
                        reviewed_count += 1
                    else:
                        flagged_count += 1
                        warnings.append(
                            {
                                "code": "SEED_GATES_FAILED",
                                "message": "Matched seed failed deterministic gates.",
                                "detail": {
                                    "entry_id": item.entry_id,
                                    "revision_id": rev_id,
                                    "gate_errors": result.errors,
                                },
                            }
                        )
                    continue
                rev_id = create_revision(
                    conn,
                    entry_id=item.entry_id,
                    source_version_id=item.source_version_id,
                    target_text=item.target_text,
                    origin="PRICONNERE_SEED",
                    notes=f"seeded from {item.source_rel}:{item.source_line}",
                    created_at=now_utc,
                )
                transition_work_state(
                    conn,
                    entry_id=item.entry_id,
                    source_version_id=item.source_version_id,
                    to_state="DRAFTED",
                    actor="priconnere_seeder",
                    reason="PRICONNERE_SEED_IMPORT",
                    selected_revision_id=rev_id,
                    detail={"source_file": item.source_rel, "line_no": item.source_line},
                    now_utc=now_utc,
                )
                seeded_drafted += 1
            if stage4 and seed_run_id is not None:
                conn.execute(
                    "UPDATE seed_runs SET summary_json=? WHERE seed_run_id=?",
                    (
                        json.dumps(
                            {
                                "candidate_count": len(seed_plan),
                                "reviewed_count": reviewed_count,
                                "flagged_count": flagged_count,
                                "warning_count": len(warnings),
                            },
                            sort_keys=True,
                            separators=(",", ":"),
                            ensure_ascii=True,
                        ),
                        seed_run_id,
                    ),
                )
            conn.execute("COMMIT;")
        except sqlite3.OperationalError as exc:
            if conn.in_transaction:
                conn.execute("ROLLBACK;")
            if is_busy_error(exc):
                raise StateDBBusyError(f"State DB locked during seed-tl: {exc}") from exc
            raise
        except Exception:
            if conn.in_transaction:
                conn.execute("ROLLBACK;")
            raise
    else:
        seeded_drafted = 0 if stage4 else len(seed_plan)

    return SeedSummary(
        snapshot_id=target_sid,
        dry_run=dry_run,
        eligible_entries=len(snap_rows),
        matched_exact=matched_exact,
        seeded_drafted=seeded_drafted,
        skipped_already_translated=skipped_already_translated,
        skipped_ambiguous=skipped_ambiguous,
        skipped_codec_hazard=skipped_codec_hazard,
        skipped_tag_mismatch=skipped_tag_mismatch,
        skipped_collision=skipped_collision,
        skipped_mechanical=skipped_mechanical,
        warnings=warnings,
        regex_unverifiable_count=len(unverifiable_regexes),
        regex_timeout_count=regex_timeout_count,
        seed_run_id=seed_run_id,
        reviewed_count=reviewed_count,
        flagged_count=flagged_count,
    )
