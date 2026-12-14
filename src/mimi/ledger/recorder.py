"""Append-only event-time ledger recording for text corpora and external texture assets."""

from __future__ import annotations

import hashlib
import json
import re
import sqlite3
import subprocess
from collections import defaultdict
from datetime import datetime
from pathlib import Path, PurePosixPath
from typing import Any

from mimi.config import reject_link_components
from mimi.exit_codes import CliUsageError, WorkflowValidationError
from mimi.ledger.hygiene import RAW_JP_PATTERN, assert_no_forbidden_jp_or_dialogue
from mimi.state.db import begin_immediate
from mimi.state.transitions import record_state_event, utc_now_iso
from mimi.workflow.glossary_matcher import load_workflow_configs, routing_for
from mimi.workflow.validator import MAX_PAYLOAD_BYTES, _reject_constant, _reject_pairs
from mimi.xuat.indexer import resolve_complete_snapshot
from mimi.xuat.lookup_forms import compute_whitespace_forms
from mimi.xuat.scanner import scan_tl_root

_ISO_UTC_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")
_SHA1_40_RE = re.compile(r"^[0-9a-f]{40}$")
_SHA256_64_RE = re.compile(r"^[0-9a-f]{64}$")

MAPPING_STATUSES = frozenset(
    {"EXACT_UNIQUE", "EXACT_SHARED", "CANDIDATE_AMBIGUOUS", "UNRESOLVED", "OUT_OF_PROFILE"}
)
MIGRATION_STATUSES = frozenset(
    {
        "LEGACY_ANCHORED",
        "HOLD",
        "ELIGIBLE",
        "STAGED",
        "PARITY_VERIFIED",
        "MERGED",
        "DEPLOYED_VERIFIED",
        "RECONCILED",
        "ROLLED_BACK",
    }
)
QUALITY_STATUSES = frozenset(
    {"UNAUDITED", "NEEDS_REVIEW", "MECHANIC_AUDIT_REQUIRED", "PASS", "FLAGGED"}
)
RUNTIME_STATUSES = frozenset(
    {"NOT_TESTED", "OFFLINE_PARITY_PASS", "IN_GAME_PASS", "FAIL", "INDETERMINATE"}
)
PROVENANCE_STATUSES = frozenset(
    {
        "UNVERIFIED_LEGACY",
        "OBSERVED_PROVIDER_UNAUTHENTICATED",
        "GIT_COMMIT_ATTRIBUTED",
        "HUMAN_ATTESTED",
        "AUTHENTICATED_OFFICIAL",
    }
)
PNG_PROFILES = frozenset({"original", "compressed", "unknown"})


def validate_iso_utc(value: str, *, error_code: str = "LEDGER_INVALID_TIMESTAMP") -> str:
    """Validate strict `YYYY-MM-DDTHH:MM:SSZ` UTC timestamp format."""
    if not isinstance(value, str) or _ISO_UTC_RE.fullmatch(value) is None:
        raise CliUsageError(
            f"Invalid UTC timestamp (expected YYYY-MM-DDTHH:MM:SSZ): {value!r}",
            error_code=error_code,
            detail={"timestamp": value},
        )
    try:
        datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ")
    except ValueError as exc:
        raise CliUsageError(
            f"Invalid calendar UTC timestamp: {value!r}",
            error_code=error_code,
            detail={"timestamp": value},
        ) from exc
    return value


def validate_commit_sha(value: str | None) -> str | None:
    if value is None:
        return None
    cleaned = value.strip().lower()
    if _SHA1_40_RE.fullmatch(cleaned) is None:
        raise CliUsageError(
            f"Invalid 40-hex Git commit SHA: {value!r}",
            error_code="INVALID_TL_COMMIT",
            detail={"tl_commit": value},
        )
    return cleaned


def _resolve_git_head(tl_root: Path) -> str | None:
    try:
        proc = subprocess.run(
            ["git", "-C", str(tl_root), "rev-parse", "HEAD"],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if proc.returncode != 0:
        return None
    candidate = proc.stdout.strip().lower()
    return candidate if _SHA1_40_RE.fullmatch(candidate) else None


def _resolve_monotonic_observed_at(conn: sqlite3.Connection, observed_at: str | None) -> str:
    row = conn.execute("SELECT MAX(created_at) FROM state_events;").fetchone()
    max_existing = str(row[0]) if row and row[0] is not None else None
    if observed_at is not None:
        ts = validate_iso_utc(observed_at)
        if max_existing is not None and ts < max_existing:
            raise CliUsageError(
                f"Observed timestamp `{ts}` precedes existing event history (`{max_existing}`).",
                error_code="LEDGER_NON_MONOTONIC_TIMESTAMP",
                detail={"observed_at": ts, "max_existing_created_at": max_existing},
            )
        return ts
    now = utc_now_iso()
    if max_existing is not None and now < max_existing:
        raise CliUsageError(
            f"System clock `{now}` precedes existing event history (`{max_existing}`).",
            error_code="LEDGER_NON_MONOTONIC_TIMESTAMP",
            detail={"system_utc": now, "max_existing_created_at": max_existing},
        )
    return now


def _manifest_sha256(files: list[dict[str, Any]], key: str) -> str:
    pairs = sorted((str(f["rel_path"]), str(f[key])) for f in files)
    raw = json.dumps(pairs, separators=(",", ":"), ensure_ascii=True).encode("ascii")
    return hashlib.sha256(raw).hexdigest()


def _category_tier_for(
    *,
    source_table: str | None,
    field_path: str | None,
    folder_path: str | None,
) -> str:
    if source_table == "skill_action" and field_path == "level_up_disp":
        return "SKILL_DISPLAY"
    if source_table in ("skill_data", "skill_action"):
        return "SKILL_MECHANIC"
    if source_table == "unit_comments" or (
        folder_path is not None and folder_path.casefold().startswith("home screen")
    ):
        return "HOMESCREEN_BIRTHDAY"
    if source_table in (
        "room_unit_comments",
        "chara_story_status",
        "story_detail",
        "dear_story_detail",
        "event_story_detail",
        "seven_story_data",
        "tower_story_detail",
        "character_love_rankup_text",
    ):
        return "BOND_ROOM_STORY"
    if source_table in ("unit_data", "unit_profile", "unit_background") or (
        folder_path is not None and folder_path.casefold().startswith("character")
    ):
        return "UNIT_PROFILE_CHARACTER"
    return "MENU_UI_GLOBAL"


def _ascii_policy_label(
    unit_id: int | None,
    units_map: dict[int, tuple[str | None, str]],
) -> str | None:
    """Resolve an immutable, ASCII-safe display label (never raw JP or observed_display)."""
    if unit_id is None:
        return None
    info = units_map.get(unit_id)
    if info is not None:
        unit_name_en, folder_slug = info
        for candidate in (unit_name_en, folder_slug):
            if (
                candidate
                and candidate.strip()
                and candidate.isascii()
                and RAW_JP_PATTERN.search(candidate) is None
            ):
                return candidate.strip()
    return f"unit_{unit_id}"


def _content_sha256_for_occurrences(
    occurrences: list[tuple[str, str, int | None, str | None, str | None]],
) -> str | None:
    if not occurrences:
        return None
    pairs = sorted((occ[3] or "", occ[4] or "") for occ in occurrences)
    raw = json.dumps(pairs, separators=(",", ":"), ensure_ascii=True).encode("ascii")
    return hashlib.sha256(raw).hexdigest()


def _split_rel_member(rel_path: str) -> tuple[str, str]:
    if "!/" in rel_path:
        outer, member = rel_path.split("!/", 1)
        return outer, member
    return rel_path, ""


def _folder_for_path(path: str | None) -> str | None:
    if not path:
        return None
    parent = str(PurePosixPath(path).parent)
    return "." if parent in ("", ".") else parent


def _load_prior_asset_states(
    conn: sqlite3.Connection,
    *,
    asset_kind: str,
) -> dict[str, dict[str, Any]]:
    rows = conn.execute(
        """
        WITH ranked AS (
            SELECT
                asset_event_id,
                event_id,
                asset_id,
                event_kind,
                presence_state,
                category,
                category_tier,
                unit_id,
                display_label_policy,
                folder_path,
                file_path,
                mapping_status,
                migration_status,
                quality_status,
                runtime_status,
                provenance_status,
                original_author,
                original_translated_at,
                first_seen_in_repo_commit,
                first_seen_at,
                observed_import_at,
                last_content_change_commit,
                last_content_editor,
                last_content_changed_at,
                last_path_move_commit,
                last_path_moved_at,
                mimi_reviewed_by,
                mimi_reviewed_at,
                mimi_approved_by,
                mimi_approved_at,
                content_sha256,
                kind_payload_json,
                ROW_NUMBER() OVER (
                    PARTITION BY asset_id
                    ORDER BY event_id DESC, asset_event_id DESC
                ) AS rn
            FROM ledger_asset_events
            WHERE asset_kind = ?
        )
        SELECT
            asset_event_id, event_id, asset_id, event_kind, presence_state,
            category, category_tier, unit_id, display_label_policy,
            folder_path, file_path,
            mapping_status, migration_status, quality_status, runtime_status, provenance_status,
            original_author, original_translated_at, first_seen_in_repo_commit, first_seen_at,
            observed_import_at, last_content_change_commit, last_content_editor,
            last_content_changed_at, last_path_move_commit, last_path_moved_at,
            mimi_reviewed_by, mimi_reviewed_at, mimi_approved_by, mimi_approved_at,
            content_sha256, kind_payload_json
        FROM ranked
        WHERE rn = 1;
        """,
        (asset_kind,),
    ).fetchall()

    prior: dict[str, dict[str, Any]] = {}
    event_ids: list[int] = []
    id_to_asset: dict[int, str] = {}
    for row in rows:
        ae_id = int(row[0])
        asset_id = str(row[2])
        event_ids.append(ae_id)
        id_to_asset[ae_id] = asset_id
        prior[asset_id] = {
            "asset_event_id": ae_id,
            "event_id": int(row[1]),
            "asset_id": asset_id,
            "event_kind": str(row[3]),
            "presence_state": str(row[4]),
            "category": str(row[5]),
            "category_tier": str(row[6]),
            "unit_id": row[7],
            "display_label_policy": row[8],
            "folder_path": row[9],
            "file_path": row[10],
            "mapping_status": str(row[11]),
            "migration_status": str(row[12]),
            "quality_status": str(row[13]),
            "runtime_status": str(row[14]),
            "provenance_status": str(row[15]),
            "original_author": str(row[16]),
            "original_translated_at": row[17],
            "first_seen_in_repo_commit": row[18],
            "first_seen_at": row[19],
            "observed_import_at": row[20],
            "last_content_change_commit": row[21],
            "last_content_editor": row[22],
            "last_content_changed_at": row[23],
            "last_path_move_commit": row[24],
            "last_path_moved_at": row[25],
            "mimi_reviewed_by": row[26],
            "mimi_reviewed_at": row[27],
            "mimi_approved_by": row[28],
            "mimi_approved_at": row[29],
            "content_sha256": row[30],
            "kind_payload_json": str(row[31]),
            "bindings": [],
            "occurrences": [],
        }

    if not event_ids:
        return prior

    # Batch fetch prior bindings & occurrences in chunks of 900 to respect SQLite variable cap.
    for start in range(0, len(event_ids), 900):
        chunk = event_ids[start : start + 900]
        placeholders = ",".join("?" for _ in chunk)
        for ae_id, eid, sv_id, role in conn.execute(
            f"SELECT asset_event_id, entry_id, source_version_id, binding_role "
            f"FROM ledger_asset_bindings WHERE asset_event_id IN ({placeholders}) "
            f"ORDER BY entry_id, source_version_id, binding_role;",
            chunk,
        ):
            prior[id_to_asset[int(ae_id)]]["bindings"].append((str(eid), int(sv_id), str(role)))
        for ae_id, path, member, line, ksha, vsha in conn.execute(
            f"SELECT asset_event_id, path, member, line, key_sha256, value_sha256 "
            f"FROM ledger_asset_occurrences WHERE asset_event_id IN ({placeholders}) "
            f"ORDER BY path, member, COALESCE(line, 0), COALESCE(key_sha256, '');",
            chunk,
        ):
            prior[id_to_asset[int(ae_id)]]["occurrences"].append(
                (str(path), str(member), line, ksha, vsha)
            )
    return prior


def _insert_fingerprint(
    conn: sqlite3.Connection,
    *,
    corpus_sha256: str,
    path: str,
    member: str,
    layer: str,
    sha256: str,
    observed_at: str,
) -> int:
    conn.execute(
        "INSERT OR IGNORE INTO legacy_corpus_fingerprints("
        "corpus_sha256, path, member, layer, sha256, observed_at"
        ") VALUES (?, ?, ?, ?, ?, ?);",
        (corpus_sha256, path, member, layer, sha256, observed_at),
    )
    row = conn.execute(
        "SELECT fingerprint_id FROM legacy_corpus_fingerprints "
        "WHERE corpus_sha256=? AND path=? AND member=? AND layer=?;",
        (corpus_sha256, path, member, layer),
    ).fetchone()
    assert row is not None
    return int(row[0])


def record_ledger_observation(
    conn: sqlite3.Connection,
    *,
    tl_root: str | Path | None = None,
    snapshot_id: int | None = None,
    tl_commit: str | None = None,
    editor: str | None = None,
    observed_at: str | None = None,
    configured_output: str | Path | None = None,
    no_git: bool = False,
    config_dir: Path | None = None,
    quarantine_dir: Path | None = None,
) -> dict[str, Any]:
    """Record an immutable, delta-only corpus & snapshot observation into the 0007 event log."""
    validated_commit = validate_commit_sha(tl_commit)
    configs = load_workflow_configs(config_dir, quarantine_dir=quarantine_dir)
    routing_rules = configs["routing_rules"]

    scan = None
    resolved_commit = validated_commit
    if tl_root is not None:
        safe_tl = reject_link_components(Path(tl_root))
        scan = scan_tl_root(safe_tl, allow_empty=True, configured_output=configured_output)
        if resolved_commit is None and not no_git:
            resolved_commit = _resolve_git_head(safe_tl)

    begin_immediate(conn, "ledger record")
    try:
        ts = _resolve_monotonic_observed_at(conn, observed_at)
        sid: int | None = None
        if snapshot_id is not None:
            sid = resolve_complete_snapshot(conn, snapshot_id, action_label="recorded")
        else:
            row = conn.execute("SELECT snapshot_id FROM v_current_snapshot;").fetchone()
            if row is not None:
                sid = int(row[0])

        if scan is None and sid is None:
            raise CliUsageError(
                "Either --tl-root or an active COMPLETE snapshot is required to record "
                "ledger state.",
                error_code="LEDGER_NOTHING_TO_RECORD",
            )

        corpus_sha = (
            _manifest_sha256(scan.files, "file_sha256")
            if scan is not None
            else hashlib.sha256(b"").hexdigest()
        )
        decoded_sha = (
            _manifest_sha256(scan.files, "decoded_sha256")
            if scan is not None
            else hashlib.sha256(b"").hexdigest()
        )
        scan_complete = 1 if scan is not None else 0

        record_state_event(
            conn,
            entity_type="ledger_observation",
            entity_id=corpus_sha[:16],
            from_state=None,
            to_state="RECORDED",
            actor=editor or "steward",
            reason="LEDGER_OBSERVATION_RECORDED",
            detail={
                "snapshot_id": sid,
                "tl_commit": resolved_commit,
                "corpus_sha256": corpus_sha,
                "scan_complete": bool(scan_complete),
            },
            created_at=ts,
        )
        ev_row = conn.execute("SELECT last_insert_rowid();").fetchone()
        assert ev_row is not None
        event_id = int(ev_row[0])

        obs_cur = conn.execute(
            "INSERT INTO ledger_corpus_observations("
            "event_id, snapshot_id, tl_commit, corpus_sha256, "
            "decoded_manifest_sha256, scan_complete, observed_at"
            ") VALUES (?, ?, ?, ?, ?, ?, ?);",
            (event_id, sid, resolved_commit, corpus_sha, decoded_sha, scan_complete, ts),
        )
        assert obs_cur.lastrowid is not None
        observation_id = int(obs_cur.lastrowid)

        file_fingerprints: dict[str, int] = {}
        if scan is not None:
            obs_file_rows: list[tuple[Any, ...]] = []
            for pf in scan.files:
                rel = str(pf["rel_path"])
                outer, member = _split_rel_member(rel)
                fp_checkout = _insert_fingerprint(
                    conn,
                    corpus_sha256=corpus_sha,
                    path=outer,
                    member=member,
                    layer="CHECKOUT",
                    sha256=str(pf["file_sha256"]),
                    observed_at=ts,
                )
                _insert_fingerprint(
                    conn,
                    corpus_sha256=corpus_sha,
                    path=outer,
                    member=member,
                    layer="DECODED",
                    sha256=str(pf["decoded_sha256"]),
                    observed_at=ts,
                )
                file_fingerprints[rel] = fp_checkout
                obs_file_rows.append(
                    (
                        observation_id,
                        outer,
                        member,
                        str(pf["file_sha256"]),
                        str(pf["decoded_sha256"]),
                        int(pf["line_count"]),
                        fp_checkout,
                    )
                )
            if obs_file_rows:
                conn.executemany(
                    "INSERT INTO ledger_observation_files("
                    "observation_id, path, member, file_sha256, decoded_sha256, "
                    "line_count, fingerprint_id"
                    ") VALUES (?, ?, ?, ?, ?, ?, ?);",
                    obs_file_rows,
                )

        # Load DB snapshot context if available.
        db_by_key: dict[str, list[dict[str, Any]]] = defaultdict(list)
        db_by_ws: dict[str, list[dict[str, Any]]] = defaultdict(list)
        db_entries: dict[str, dict[str, Any]] = {}
        units_map: dict[int, tuple[str | None, str]] = {}
        entry_units: dict[str, set[int]] = defaultdict(set)

        if sid is not None:
            for uid, uname_en, slug in conn.execute(
                "SELECT unit_id, unit_name_en, folder_slug FROM units;"
            ):
                units_map[int(uid)] = (uname_en, str(slug))
            for eid, uid in conn.execute(
                "SELECT entry_id, unit_id FROM entry_unit_links WHERE snapshot_id = ?;",
                (sid,),
            ):
                entry_units[str(eid)].add(int(uid))
            for eid, sv_id, src_table, field_path, scope, key_text in conn.execute(
                """
                SELECT se.entry_id, se.source_version_id, e.source_table,
                       e.field_path, se.routing_scope, sv.key_text
                FROM snapshot_entries se
                JOIN entries e ON e.entry_id = se.entry_id
                JOIN source_versions sv
                  ON sv.entry_id = se.entry_id AND sv.source_version_id = se.source_version_id
                WHERE se.snapshot_id = ?;
                """,
                (sid,),
            ):
                rec = {
                    "entry_id": str(eid),
                    "source_version_id": int(sv_id),
                    "source_table": str(src_table),
                    "field_path": str(field_path),
                    "routing_scope": str(scope),
                }
                db_entries[str(eid)] = rec
                db_by_key[str(key_text)].append(rec)
                ws_form = compute_whitespace_forms(str(key_text)).trimmed_ws_collapsed
                db_by_ws[ws_form].append(rec)

        # Build candidate asset map for this observation.
        observed_assets: dict[str, dict[str, Any]] = {}
        matched_db_entries: set[str] = set()

        if scan is not None:
            by_key: dict[str, list[dict[str, Any]]] = defaultdict(list)
            for pf in scan.files:
                rel = str(pf["rel_path"])
                outer, member = _split_rel_member(rel)
                fp_id = file_fingerprints.get(rel)
                for item in pf["entries"]:
                    v_sha = hashlib.sha256(str(item["decoded_value"]).encode("utf-8")).hexdigest()
                    by_key[str(item["decoded_key"])].append(
                        {
                            "path": outer,
                            "member": member,
                            "line": int(item["line_no"]),
                            "key_sha256": str(item["key_sha256"]),
                            "value_sha256": v_sha,
                            "ws_form": str(item["form_trimmed_ws_collapsed"]),
                            "fingerprint_id": fp_id,
                        }
                    )

            for decoded_key, occ_items in by_key.items():
                key_sha = occ_items[0]["key_sha256"]
                occ_tuples = sorted(
                    (
                        item["path"],
                        item["member"],
                        item["line"],
                        item["key_sha256"],
                        item["value_sha256"],
                    )
                    for item in occ_items
                )
                occ_fps = {
                    (item["path"], item["member"], item["line"], item["key_sha256"]): item[
                        "fingerprint_id"
                    ]
                    for item in occ_items
                }
                primary_path = occ_tuples[0][0]
                primary_folder = _folder_for_path(primary_path)
                exact_matches = db_by_key.get(decoded_key, [])

                if len(exact_matches) == 1:
                    m = exact_matches[0]
                    eid = m["entry_id"]
                    matched_db_entries.add(eid)
                    asset_id = f"text:entry:{eid}"
                    route = routing_for(
                        routing_rules, m["source_table"], m["field_path"], m["routing_scope"]
                    )
                    owners = entry_units.get(eid, set())
                    uid = next(iter(owners)) if len(owners) == 1 else None
                    observed_assets[asset_id] = {
                        "asset_id": asset_id,
                        "category": str(route.get("category", "GENERAL")),
                        "category_tier": _category_tier_for(
                            source_table=m["source_table"],
                            field_path=m["field_path"],
                            folder_path=primary_folder,
                        ),
                        "unit_id": uid,
                        "display_label_policy": _ascii_policy_label(uid, units_map),
                        "folder_path": primary_folder,
                        "file_path": primary_path,
                        "mapping_status": "EXACT_UNIQUE",
                        "migration_status": "LEGACY_ANCHORED",
                        "quality_status": (
                            "MECHANIC_AUDIT_REQUIRED"
                            if m["source_table"] in ("skill_data", "skill_action")
                            else "UNAUDITED"
                        ),
                        "runtime_status": "NOT_TESTED",
                        "provenance_status": (
                            "GIT_COMMIT_ATTRIBUTED" if resolved_commit else "UNVERIFIED_LEGACY"
                        ),
                        "bindings": [(eid, m["source_version_id"], "EXACT_UNIQUE")],
                        "occurrences": occ_tuples,
                        "occ_fps": occ_fps,
                        "kind_extra": {
                            "source_table": m["source_table"],
                            "field_path": m["field_path"],
                        },
                    }
                elif len(exact_matches) > 1:
                    asset_id = f"text:tl:{key_sha}"
                    for m in exact_matches:
                        matched_db_entries.add(m["entry_id"])
                    bindings = sorted(
                        (m["entry_id"], m["source_version_id"], "EXACT_SHARED")
                        for m in exact_matches
                    )
                    any_skill = any(
                        m["source_table"] in ("skill_data", "skill_action")
                        for m in exact_matches
                    )
                    observed_assets[asset_id] = {
                        "asset_id": asset_id,
                        "category": "SKILL" if any_skill else "GENERAL",
                        "category_tier": _category_tier_for(
                            source_table="skill_data" if any_skill else None,
                            field_path=None,
                            folder_path=primary_folder,
                        ),
                        "unit_id": None,
                        "display_label_policy": None,
                        "folder_path": primary_folder,
                        "file_path": primary_path,
                        "mapping_status": "EXACT_SHARED",
                        "migration_status": "LEGACY_ANCHORED",
                        "quality_status": "MECHANIC_AUDIT_REQUIRED" if any_skill else "UNAUDITED",
                        "runtime_status": "NOT_TESTED",
                        "provenance_status": (
                            "GIT_COMMIT_ATTRIBUTED" if resolved_commit else "UNVERIFIED_LEGACY"
                        ),
                        "bindings": bindings,
                        "occurrences": occ_tuples,
                        "occ_fps": occ_fps,
                        "kind_extra": {},
                    }
                else:
                    ws_matches = db_by_ws.get(occ_items[0]["ws_form"], [])
                    asset_id = f"text:tl:{key_sha}"
                    if ws_matches:
                        bindings = sorted(
                            (m["entry_id"], m["source_version_id"], "CANDIDATE_AMBIGUOUS")
                            for m in ws_matches
                        )
                        m_status = "CANDIDATE_AMBIGUOUS"
                    else:
                        bindings = []
                        m_status = "UNRESOLVED"
                    observed_assets[asset_id] = {
                        "asset_id": asset_id,
                        "category": "GENERAL",
                        "category_tier": _category_tier_for(
                            source_table=None,
                            field_path=None,
                            folder_path=primary_folder,
                        ),
                        "unit_id": None,
                        "display_label_policy": None,
                        "folder_path": primary_folder,
                        "file_path": primary_path,
                        "mapping_status": m_status,
                        "migration_status": "LEGACY_ANCHORED",
                        "quality_status": "UNAUDITED",
                        "runtime_status": "NOT_TESTED",
                        "provenance_status": (
                            "GIT_COMMIT_ATTRIBUTED" if resolved_commit else "UNVERIFIED_LEGACY"
                        ),
                        "bindings": bindings,
                        "occurrences": occ_tuples,
                        "occ_fps": occ_fps,
                        "kind_extra": {},
                    }

        # Add DB-backed entries with no TL occurrence yet.
        for eid, m in db_entries.items():
            if eid in matched_db_entries:
                continue
            asset_id = f"text:entry:{eid}"
            route = routing_for(
                routing_rules, m["source_table"], m["field_path"], m["routing_scope"]
            )
            owners = entry_units.get(eid, set())
            uid = next(iter(owners)) if len(owners) == 1 else None
            observed_assets[asset_id] = {
                "asset_id": asset_id,
                "category": str(route.get("category", "GENERAL")),
                "category_tier": _category_tier_for(
                    source_table=m["source_table"],
                    field_path=m["field_path"],
                    folder_path=None,
                ),
                "unit_id": uid,
                "display_label_policy": _ascii_policy_label(uid, units_map),
                "folder_path": None,
                "file_path": None,
                "mapping_status": "UNRESOLVED",
                "migration_status": "LEGACY_ANCHORED",
                "quality_status": (
                    "MECHANIC_AUDIT_REQUIRED"
                    if m["source_table"] in ("skill_data", "skill_action")
                    else "UNAUDITED"
                ),
                "runtime_status": "NOT_TESTED",
                "provenance_status": "UNVERIFIED_LEGACY",
                "bindings": [(eid, m["source_version_id"], "DB_ENTRY")],
                "occurrences": [],
                "occ_fps": {},
                "kind_extra": {
                    "source_table": m["source_table"],
                    "field_path": m["field_path"],
                },
            }

        prior_states = _load_prior_asset_states(conn, asset_kind="text")
        stats = {
            "assets_recorded": 0,
            "content_edits": 0,
            "path_moves": 0,
            "line_shifts": 0,
            "ambiguous_moves": 0,
            "removals": 0,
            "unchanged_skipped": 0,
            "bindings_recorded": 0,
            "occurrences_recorded": 0,
        }

        for asset_id in sorted(observed_assets):
            cur_asset = observed_assets[asset_id]
            content_sha = _content_sha256_for_occurrences(cur_asset["occurrences"])
            loc_set = sorted((occ[0], occ[1]) for occ in cur_asset["occurrences"])
            kind_extra = dict(cur_asset["kind_extra"])
            prior = prior_states.get(asset_id)

            if prior is None:
                event_kind = "OBSERVED"
                orig_author = "unknown"
                orig_ts = None
                first_commit = resolved_commit if cur_asset["occurrences"] else None
                first_at = ts if cur_asset["occurrences"] else None
                last_content_commit = resolved_commit if content_sha is not None else None
                last_content_editor = editor if content_sha is not None else None
                last_content_at = ts if content_sha is not None else None
                last_move_commit = None
                last_move_at = None
                q_status = cur_asset["quality_status"]
                rev_by = None
                rev_at = None
                app_by = None
                app_at = None
            else:
                prior_loc = sorted((occ[0], occ[1]) for occ in prior["occurrences"])
                prior_content = prior["content_sha256"]
                orig_author = prior["original_author"]
                orig_ts = prior["original_translated_at"]
                first_commit = prior["first_seen_in_repo_commit"] or (
                    resolved_commit if cur_asset["occurrences"] else None
                )
                first_at = prior["first_seen_at"] or (ts if cur_asset["occurrences"] else None)
                last_content_commit = prior["last_content_change_commit"]
                last_content_editor = prior["last_content_editor"]
                last_content_at = prior["last_content_changed_at"]
                last_move_commit = prior["last_path_move_commit"]
                last_move_at = prior["last_path_moved_at"]
                q_status = prior["quality_status"]
                rev_by = prior["mimi_reviewed_by"]
                rev_at = prior["mimi_reviewed_at"]
                app_by = prior["mimi_approved_by"]
                app_at = prior["mimi_approved_at"]

                same_exact = (
                    prior["presence_state"] == "PRESENT"
                    and prior["occurrences"] == cur_asset["occurrences"]
                    and prior["bindings"] == cur_asset["bindings"]
                    and prior_content == content_sha
                    and prior["folder_path"] == cur_asset["folder_path"]
                    and prior["file_path"] == cur_asset["file_path"]
                    and prior["category"] == cur_asset["category"]
                    and prior["category_tier"] == cur_asset["category_tier"]
                    and prior["unit_id"] == cur_asset["unit_id"]
                    and prior["display_label_policy"] == cur_asset["display_label_policy"]
                    and prior["mapping_status"] == cur_asset["mapping_status"]
                )
                if same_exact:
                    stats["unchanged_skipped"] += 1
                    continue

                if content_sha != prior_content:
                    event_kind = "CONTENT_EDIT"
                    stats["content_edits"] += 1
                    last_content_commit = resolved_commit
                    last_content_editor = editor
                    last_content_at = ts
                    if (
                        loc_set != prior_loc
                        and len(prior_loc) == 1
                        and len(loc_set) == 1
                        and len(prior["occurrences"]) == 1
                        and len(cur_asset["occurrences"]) == 1
                    ):
                        last_move_commit = resolved_commit
                        last_move_at = ts
                elif loc_set != prior_loc:
                    unambiguous_move = (
                        len(prior_loc) == 1
                        and len(loc_set) == 1
                        and len(prior["occurrences"]) == 1
                        and len(cur_asset["occurrences"]) == 1
                    )
                    if unambiguous_move:
                        event_kind = "PATH_MOVE"
                        stats["path_moves"] += 1
                        last_move_commit = resolved_commit
                        last_move_at = ts
                    else:
                        event_kind = "OBSERVED"
                        stats["ambiguous_moves"] += 1
                        kind_extra["move_attribution"] = "AMBIGUOUS"
                elif cur_asset["occurrences"] != prior["occurrences"]:
                    event_kind = "LINE_SHIFT"
                    stats["line_shifts"] += 1
                else:
                    event_kind = "STATUS_UPDATE"

            ae_cur = conn.execute(
                """
                INSERT INTO ledger_asset_events(
                    event_id, observation_id, asset_id, asset_kind, event_kind, presence_state,
                    category, category_tier, unit_id, display_label_policy,
                    folder_path, file_path,
                    mapping_status, migration_status, quality_status, runtime_status,
                    provenance_status,
                    original_author, original_translated_at,
                    first_seen_in_repo_commit, first_seen_at, observed_import_at,
                    last_content_change_commit, last_content_editor, last_content_changed_at,
                    last_path_move_commit, last_path_moved_at,
                    mimi_reviewed_by, mimi_reviewed_at, mimi_approved_by, mimi_approved_at,
                    content_sha256, kind_payload_json
                ) VALUES (
                    ?, ?, ?, 'text', ?, 'PRESENT',
                    ?, ?, ?, ?,
                    ?, ?,
                    ?, ?, ?, ?,
                    ?,
                    ?, ?,
                    ?, ?, ?,
                    ?, ?, ?,
                    ?, ?,
                    ?, ?, ?, ?,
                    ?, ?
                );
                """,
                (
                    event_id,
                    observation_id,
                    asset_id,
                    event_kind,
                    cur_asset["category"],
                    cur_asset["category_tier"],
                    cur_asset["unit_id"],
                    cur_asset["display_label_policy"],
                    cur_asset["folder_path"],
                    cur_asset["file_path"],
                    cur_asset["mapping_status"],
                    cur_asset["migration_status"],
                    q_status,
                    cur_asset["runtime_status"],
                    cur_asset["provenance_status"],
                    orig_author,
                    orig_ts,
                    first_commit,
                    first_at,
                    ts,
                    last_content_commit,
                    last_content_editor,
                    last_content_at,
                    last_move_commit,
                    last_move_at,
                    rev_by,
                    rev_at,
                    app_by,
                    app_at,
                    content_sha,
                    json.dumps(
                        kind_extra,
                        sort_keys=True,
                        separators=(",", ":"),
                        ensure_ascii=True,
                    ),
                ),
            )
            assert ae_cur.lastrowid is not None
            ae_id = int(ae_cur.lastrowid)
            stats["assets_recorded"] += 1

            if cur_asset["bindings"]:
                conn.executemany(
                    "INSERT INTO ledger_asset_bindings("
                    "asset_event_id, entry_id, source_version_id, binding_role"
                    ") VALUES (?, ?, ?, ?);",
                    [(ae_id, eid, sv_id, role) for eid, sv_id, role in cur_asset["bindings"]],
                )
                stats["bindings_recorded"] += len(cur_asset["bindings"])

            if cur_asset["occurrences"]:
                occ_fps = cur_asset["occ_fps"]
                conn.executemany(
                    "INSERT INTO ledger_asset_occurrences("
                    "asset_event_id, path, member, line, key_sha256, value_sha256, fingerprint_id"
                    ") VALUES (?, ?, ?, ?, ?, ?, ?);",
                    [
                        (
                            ae_id,
                            path,
                            member,
                            line,
                            ksha,
                            vsha,
                            occ_fps.get((path, member, line, ksha)),
                        )
                        for path, member, line, ksha, vsha in cur_asset["occurrences"]
                    ],
                )
                stats["occurrences_recorded"] += len(cur_asset["occurrences"])

        # Proven removals ONLY when scan_complete == 1.
        if scan_complete == 1:
            for asset_id, prior in sorted(prior_states.items()):
                if prior["presence_state"] != "PRESENT":
                    continue
                if asset_id in observed_assets:
                    continue
                conn.execute(
                    """
                    INSERT INTO ledger_asset_events(
                        event_id, observation_id, asset_id, asset_kind, event_kind, presence_state,
                        category, category_tier, unit_id, display_label_policy,
                        folder_path, file_path,
                        mapping_status, migration_status, quality_status, runtime_status,
                        provenance_status,
                        original_author, original_translated_at,
                        first_seen_in_repo_commit, first_seen_at, observed_import_at,
                        last_content_change_commit, last_content_editor, last_content_changed_at,
                        last_path_move_commit, last_path_moved_at,
                        mimi_reviewed_by, mimi_reviewed_at, mimi_approved_by, mimi_approved_at,
                        content_sha256, kind_payload_json
                    ) VALUES (
                        ?, ?, ?, 'text', 'REMOVED', 'REMOVED',
                        ?, ?, ?, ?,
                        ?, ?,
                        ?, ?, ?, ?,
                        ?,
                        ?, ?,
                        ?, ?, ?,
                        ?, ?, ?,
                        ?, ?,
                        ?, ?, ?, ?,
                        ?, ?
                    );
                    """,
                    (
                        event_id,
                        observation_id,
                        asset_id,
                        prior["category"],
                        prior["category_tier"],
                        prior["unit_id"],
                        prior["display_label_policy"],
                        prior["folder_path"],
                        prior["file_path"],
                        prior["mapping_status"],
                        prior["migration_status"],
                        prior["quality_status"],
                        prior["runtime_status"],
                        prior["provenance_status"],
                        prior["original_author"],
                        prior["original_translated_at"],
                        prior["first_seen_in_repo_commit"],
                        prior["first_seen_at"],
                        ts,
                        prior["last_content_change_commit"],
                        prior["last_content_editor"],
                        prior["last_content_changed_at"],
                        prior["last_path_move_commit"],
                        prior["last_path_moved_at"],
                        prior["mimi_reviewed_by"],
                        prior["mimi_reviewed_at"],
                        prior["mimi_approved_by"],
                        prior["mimi_approved_at"],
                        prior["content_sha256"],
                        prior["kind_payload_json"],
                    ),
                )
                stats["removals"] += 1
                stats["assets_recorded"] += 1

        conn.execute("COMMIT;")
        return {
            "event_id": event_id,
            "observation_id": observation_id,
            "snapshot_id": sid,
            "tl_commit": resolved_commit,
            "corpus_sha256": corpus_sha,
            "scan_complete": bool(scan_complete),
            "observed_at": ts,
            **stats,
        }
    except Exception:
        if conn.in_transaction:
            conn.execute("ROLLBACK;")
        raise


def _validate_texture_item(item: Any, *, index: int) -> dict[str, Any]:
    if not isinstance(item, dict):
        raise WorkflowValidationError(
            f"Texture record at index {index} must be a JSON object.",
            error_code="TEXTURE_RECORD_INVALID",
            detail={"index": index},
        )
    asset_id = item.get("asset_id")
    if (
        not isinstance(asset_id, str)
        or not asset_id.startswith("texture:")
        or len(asset_id) <= len("texture:")
    ):
        raise WorkflowValidationError(
            f"Texture record[{index}] requires asset_id starting with 'texture:'.",
            error_code="TEXTURE_RECORD_INVALID",
            detail={"index": index, "asset_id": asset_id},
        )
    if item.get("asset_kind", "texture") != "texture":
        raise WorkflowValidationError(
            f"Texture record[{index}] must have asset_kind == 'texture'.",
            error_code="TEXTURE_RECORD_INVALID",
            detail={"index": index},
        )
    axes = item.get("status_axes")
    if not isinstance(axes, dict):
        raise WorkflowValidationError(
            f"Texture record[{index}] requires status_axes object.",
            error_code="TEXTURE_RECORD_INVALID",
            detail={"index": index},
        )
    axis_checks = (
        ("mapping_status", MAPPING_STATUSES),
        ("migration_status", MIGRATION_STATUSES),
        ("quality_status", QUALITY_STATUSES),
        ("runtime_status", RUNTIME_STATUSES),
        ("provenance_status", PROVENANCE_STATUSES),
    )
    for axis_name, allowed in axis_checks:
        val = axes.get(axis_name)
        if not isinstance(val, str) or val not in allowed:
            raise WorkflowValidationError(
                f"Texture record[{index}] has invalid {axis_name}: {val!r}.",
                error_code="TEXTURE_RECORD_INVALID",
                detail={"index": index, "axis": axis_name, "value": val},
            )
    kp = item.get("kind_payload")
    if not isinstance(kp, dict):
        raise WorkflowValidationError(
            f"Texture record[{index}] requires kind_payload object.",
            error_code="TEXTURE_RECORD_INVALID",
            detail={"index": index},
        )
    file_sha = kp.get("file_sha256")
    if not isinstance(file_sha, str) or _SHA256_64_RE.fullmatch(file_sha.lower()) is None:
        raise WorkflowValidationError(
            f"Texture record[{index}].kind_payload.file_sha256 must be 64-hex.",
            error_code="TEXTURE_RECORD_INVALID",
            detail={"index": index},
        )
    png_profile = kp.get("png_profile", "unknown")
    if not isinstance(png_profile, str) or png_profile not in PNG_PROFILES:
        raise WorkflowValidationError(
            f"Texture record[{index}].kind_payload.png_profile invalid: {png_profile!r}.",
            error_code="TEXTURE_RECORD_INVALID",
            detail={"index": index},
        )
    strategy = kp.get("texture_hash_strategy")
    orig_hash = kp.get("original_hash")
    if not isinstance(strategy, str) or not strategy.strip():
        raise WorkflowValidationError(
            f"Texture record[{index}].kind_payload.texture_hash_strategy required.",
            error_code="TEXTURE_RECORD_INVALID",
            detail={"index": index},
        )
    if not isinstance(orig_hash, str) or not orig_hash.strip():
        raise WorkflowValidationError(
            f"Texture record[{index}].kind_payload.original_hash required.",
            error_code="TEXTURE_RECORD_INVALID",
            detail={"index": index},
        )

    prov = item.get("provenance") or {}
    if not isinstance(prov, dict):
        raise WorkflowValidationError(
            f"Texture record[{index}].provenance must be an object.",
            error_code="TEXTURE_RECORD_INVALID",
            detail={"index": index},
        )
    orig_author = prov.get("original_author")
    if not isinstance(orig_author, str) or not orig_author.strip():
        orig_author = "unknown"
    else:
        orig_author = orig_author.strip()

    unit_id = item.get("unit_id")
    if unit_id is not None and type(unit_id) is not int:
        raise WorkflowValidationError(
            f"Texture record[{index}].unit_id must be integer or null.",
            error_code="TEXTURE_RECORD_INVALID",
            detail={"index": index},
        )

    file_path = item.get("file_path")
    folder_path = item.get("folder_path")
    if file_path is not None:
        if not isinstance(file_path, str):
            raise WorkflowValidationError(
                f"Texture record[{index}].file_path must be string or null.",
                error_code="TEXTURE_RECORD_INVALID",
                detail={"index": index},
            )
        file_path = file_path.replace("\\", "/")
    if folder_path is not None:
        if not isinstance(folder_path, str):
            raise WorkflowValidationError(
                f"Texture record[{index}].folder_path must be string or null.",
                error_code="TEXTURE_RECORD_INVALID",
                detail={"index": index},
            )
        folder_path = folder_path.replace("\\", "/")
    elif file_path is not None:
        folder_path = _folder_for_path(file_path)

    return {
        "asset_id": asset_id,
        "category": str(item.get("category") or "TEXTURE"),
        "category_tier": str(item.get("category_tier") or "TEXTURES"),
        "unit_id": unit_id,
        "display_label_policy": item.get("display_label_policy"),
        "folder_path": folder_path,
        "file_path": file_path,
        "status_axes": {name: str(axes[name]) for name, _ in axis_checks},
        "original_author": orig_author,
        "original_translated_at": prov.get("original_translated_at"),
        "last_content_editor": prov.get("last_content_editor"),
        "file_sha256": file_sha.lower(),
        "kind_payload": {
            "texture_hash_strategy": strategy.strip(),
            "original_hash": orig_hash.strip(),
            "variant": kp.get("variant"),
            "file_sha256": file_sha.lower(),
            "png_profile": png_profile,
            "kyouka_asset_path": kp.get("kyouka_asset_path"),
        },
    }


def import_texture_records(
    conn: sqlite3.Connection,
    *,
    payload: bytes,
    tl_commit: str | None = None,
    observed_at: str | None = None,
) -> dict[str, Any]:
    """Import external `texture` ledger records into the append-only 0007 event log."""
    validated_commit = validate_commit_sha(tl_commit)
    if len(payload) > MAX_PAYLOAD_BYTES:
        raise WorkflowValidationError(
            "Texture payload exceeds 8 MiB.",
            error_code="PAYLOAD_TOO_LARGE",
            detail={"max_bytes": MAX_PAYLOAD_BYTES},
        )
    try:
        raw_text = payload.decode("utf-8", errors="strict")
        data = json.loads(
            raw_text,
            object_pairs_hook=_reject_pairs,
            parse_constant=_reject_constant,
        )
    except (UnicodeDecodeError, json.JSONDecodeError, ValueError) as exc:
        raise WorkflowValidationError(
            f"Texture input is not strict UTF-8 JSON: {exc}",
            error_code="TEXTURE_RECORD_INVALID",
        ) from exc

    assert_no_forbidden_jp_or_dialogue(data, serialized_json=raw_text, context="texture_import")

    if isinstance(data, list):
        items = data
    elif isinstance(data, dict) and isinstance(data.get("textures"), list):
        items = data["textures"]
    elif isinstance(data, dict) and isinstance(data.get("assets"), list):
        items = data["assets"]
    else:
        raise WorkflowValidationError(
            "Texture input must be a JSON array or an object with a `textures`/`assets` array.",
            error_code="TEXTURE_RECORD_INVALID",
        )

    validated = [_validate_texture_item(item, index=i) for i, item in enumerate(items)]
    seen_ids: set[str] = set()
    for rec in validated:
        if rec["asset_id"] in seen_ids:
            raise WorkflowValidationError(
                f"Duplicate texture asset_id in import batch: {rec['asset_id']}",
                error_code="TEXTURE_RECORD_DUPLICATE",
                detail={"asset_id": rec["asset_id"]},
            )
        seen_ids.add(rec["asset_id"])

    begin_immediate(conn, "ledger import-textures")
    try:
        ts = _resolve_monotonic_observed_at(conn, observed_at)
        record_state_event(
            conn,
            entity_type="ledger_texture",
            entity_id="texture_batch",
            from_state=None,
            to_state="IMPORTED",
            actor="steward",
            reason="TEXTURE_RECORDS_IMPORTED",
            detail={"count": len(validated), "tl_commit": validated_commit},
            created_at=ts,
        )
        ev_row = conn.execute("SELECT last_insert_rowid();").fetchone()
        assert ev_row is not None
        event_id = int(ev_row[0])

        prior_states = _load_prior_asset_states(conn, asset_kind="texture")
        imported = 0
        content_edits = 0
        path_moves = 0
        unchanged_skipped = 0

        for rec in sorted(validated, key=lambda r: r["asset_id"]):
            asset_id = rec["asset_id"]
            prior = prior_states.get(asset_id)
            kp_json = json.dumps(
                rec["kind_payload"], sort_keys=True, separators=(",", ":"), ensure_ascii=True
            )
            if prior is None:
                event_kind = "TEXTURE_IMPORT"
                orig_author = rec["original_author"]
                orig_ts = rec["original_translated_at"]
                first_commit = validated_commit
                first_at = ts
                last_content_commit = validated_commit
                last_content_editor = rec["last_content_editor"]
                last_content_at = ts
                last_move_commit = None
                last_move_at = None
            else:
                same = (
                    prior["presence_state"] == "PRESENT"
                    and prior["content_sha256"] == rec["file_sha256"]
                    and prior["file_path"] == rec["file_path"]
                    and prior["folder_path"] == rec["folder_path"]
                    and prior["kind_payload_json"] == kp_json
                    and prior["mapping_status"] == rec["status_axes"]["mapping_status"]
                    and prior["migration_status"] == rec["status_axes"]["migration_status"]
                    and prior["quality_status"] == rec["status_axes"]["quality_status"]
                    and prior["runtime_status"] == rec["status_axes"]["runtime_status"]
                    and prior["provenance_status"] == rec["status_axes"]["provenance_status"]
                )
                if same:
                    unchanged_skipped += 1
                    continue
                orig_author = prior["original_author"]
                orig_ts = prior["original_translated_at"]
                first_commit = prior["first_seen_in_repo_commit"] or validated_commit
                first_at = prior["first_seen_at"] or ts
                last_content_commit = prior["last_content_change_commit"]
                last_content_editor = prior["last_content_editor"]
                last_content_at = prior["last_content_changed_at"]
                last_move_commit = prior["last_path_move_commit"]
                last_move_at = prior["last_path_moved_at"]

                if rec["file_sha256"] != prior["content_sha256"]:
                    event_kind = "CONTENT_EDIT"
                    content_edits += 1
                    last_content_commit = validated_commit
                    last_content_editor = rec["last_content_editor"]
                    last_content_at = ts
                    if rec["file_path"] != prior["file_path"]:
                        last_move_commit = validated_commit
                        last_move_at = ts
                elif rec["file_path"] != prior["file_path"]:
                    event_kind = "PATH_MOVE"
                    path_moves += 1
                    last_move_commit = validated_commit
                    last_move_at = ts
                else:
                    event_kind = "STATUS_UPDATE"

            conn.execute(
                """
                INSERT INTO ledger_asset_events(
                    event_id, observation_id, asset_id, asset_kind, event_kind, presence_state,
                    category, category_tier, unit_id, display_label_policy,
                    folder_path, file_path,
                    mapping_status, migration_status, quality_status, runtime_status,
                    provenance_status,
                    original_author, original_translated_at,
                    first_seen_in_repo_commit, first_seen_at, observed_import_at,
                    last_content_change_commit, last_content_editor, last_content_changed_at,
                    last_path_move_commit, last_path_moved_at,
                    mimi_reviewed_by, mimi_reviewed_at, mimi_approved_by, mimi_approved_at,
                    content_sha256, kind_payload_json
                ) VALUES (
                    ?, NULL, ?, 'texture', ?, 'PRESENT',
                    ?, ?, ?, ?,
                    ?, ?,
                    ?, ?, ?, ?,
                    ?,
                    ?, ?,
                    ?, ?, ?,
                    ?, ?, ?,
                    ?, ?,
                    NULL, NULL, NULL, NULL,
                    ?, ?
                );
                """,
                (
                    event_id,
                    asset_id,
                    event_kind,
                    rec["category"],
                    rec["category_tier"],
                    rec["unit_id"],
                    rec["display_label_policy"],
                    rec["folder_path"],
                    rec["file_path"],
                    rec["status_axes"]["mapping_status"],
                    rec["status_axes"]["migration_status"],
                    rec["status_axes"]["quality_status"],
                    rec["status_axes"]["runtime_status"],
                    rec["status_axes"]["provenance_status"],
                    orig_author,
                    orig_ts,
                    first_commit,
                    first_at,
                    ts,
                    last_content_commit,
                    last_content_editor,
                    last_content_at,
                    last_move_commit,
                    last_move_at,
                    rec["file_sha256"],
                    kp_json,
                ),
            )
            imported += 1

        conn.execute("COMMIT;")
        return {
            "event_id": event_id,
            "tl_commit": validated_commit,
            "observed_at": ts,
            "textures_imported": imported,
            "content_edits": content_edits,
            "path_moves": path_moves,
            "unchanged_skipped": unchanged_skipped,
        }
    except Exception:
        if conn.in_transaction:
            conn.execute("ROLLBACK;")
        raise
