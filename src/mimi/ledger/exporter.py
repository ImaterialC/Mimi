"""Quiescent query-only `as-of` event-time HTML-ready JSON ledger exporter (ADR-0015 / DR-06)."""

from __future__ import annotations

import hashlib
import json
import sqlite3
from collections import defaultdict
from pathlib import Path
from typing import Any

from mimi.config import write_atomic_text
from mimi.exit_codes import CliUsageError, CorruptStateDBError
from mimi.extract.export_jsonl import ensure_safe_export_destination
from mimi.ledger.hygiene import assert_no_forbidden_jp_or_dialogue
from mimi.ledger.recorder import validate_iso_utc
from mimi.state.db import open_state_readonly_checkpoint
from mimi.state.transitions import utc_now_iso

LEDGER_CONTRACT_VERSION = 1


def _assert_monotonic_state_events(conn: sqlite3.Connection) -> None:
    """Fail closed if state_events has any timestamp inversion (`created_at` decreasing)."""
    inversion = conn.execute(
        """
        WITH ordered AS (
            SELECT
                event_id,
                created_at,
                LAG(created_at) OVER (ORDER BY event_id ASC) AS prev_created_at
            FROM state_events
        )
        SELECT event_id, prev_created_at, created_at
        FROM ordered
        WHERE prev_created_at IS NOT NULL AND created_at < prev_created_at
        LIMIT 1;
        """
    ).fetchone()
    if inversion is not None:
        raise CorruptStateDBError(
            f"Non-monotonic state_events history at event_id={inversion[0]} "
            f"({inversion[2]} < {inversion[1]}).",
            error_code="LEDGER_NON_MONOTONIC_HISTORY",
            detail={
                "event_id": int(inversion[0]),
                "prev_created_at": str(inversion[1]),
                "created_at": str(inversion[2]),
            },
        )


def _resolve_cutoff(
    conn: sqlite3.Connection,
    *,
    as_of_event_id: int | None,
    as_of_utc: str | None,
) -> tuple[int, str]:
    if as_of_event_id is not None and as_of_utc is not None:
        raise CliUsageError(
            "--as-of-event-id and --as-of-utc are mutually exclusive.",
            error_code="LEDGER_CUTOFF_CONFLICT",
        )
    max_row = conn.execute("SELECT COALESCE(MAX(event_id), 0) FROM state_events;").fetchone()
    max_event_id = int(max_row[0]) if max_row else 0

    if as_of_event_id is not None:
        if as_of_event_id <= 0 or as_of_event_id > max_event_id:
            raise CliUsageError(
                f"as_of_event_id {as_of_event_id} is out of range (1..{max_event_id}).",
                error_code="LEDGER_CUTOFF_OUT_OF_RANGE",
                detail={"as_of_event_id": as_of_event_id, "max_event_id": max_event_id},
            )
        ts_row = conn.execute(
            "SELECT created_at FROM state_events WHERE event_id = ?;",
            (as_of_event_id,),
        ).fetchone()
        assert ts_row is not None
        return as_of_event_id, str(ts_row[0])

    if as_of_utc is not None:
        cutoff_ts = validate_iso_utc(as_of_utc)
        now_sec = utc_now_iso()
        if cutoff_ts >= now_sec:
            raise CliUsageError(
                f"--as-of-utc `{cutoff_ts}` is at or after the current in-progress UTC second "
                f"(`{now_sec}`); pass a finalized past timestamp or use --as-of-event-id.",
                error_code="LEDGER_CUTOFF_NOT_FINALIZED",
                detail={"as_of_utc": cutoff_ts, "current_utc_second": now_sec},
            )
        _assert_monotonic_state_events(conn)
        ev_row = conn.execute(
            "SELECT COALESCE(MAX(event_id), 0) FROM state_events WHERE created_at <= ?;",
            (cutoff_ts,),
        ).fetchone()
        resolved_id = int(ev_row[0]) if ev_row else 0
        if resolved_id > 0:
            ts_row = conn.execute(
                "SELECT created_at FROM state_events WHERE event_id = ?;",
                (resolved_id,),
            ).fetchone()
            return resolved_id, str(ts_row[0]) if ts_row else cutoff_ts
        return 0, cutoff_ts

    # Default: latest committed event watermark.
    if max_event_id == 0:
        return 0, "1970-01-01T00:00:00Z"
    ts_row = conn.execute(
        "SELECT created_at FROM state_events WHERE event_id = ?;",
        (max_event_id,),
    ).fetchone()
    assert ts_row is not None
    return max_event_id, str(ts_row[0])


def _reconstruct_snapshot_ref(
    conn: sqlite3.Connection,
    *,
    cutoff_event_id: int,
) -> dict[str, Any] | None:
    """Reconstruct active DB snapshot strictly from immutable state_events <= cutoff_event_id."""
    act_row = conn.execute(
        "SELECT to_state, detail_json FROM state_events "
        "WHERE entity_type = 'active_snapshot' AND event_id <= ? "
        "ORDER BY event_id DESC LIMIT 1;",
        (cutoff_event_id,),
    ).fetchone()
    snapshot_id: int | None = None
    active_gen: int | None = None
    if act_row is not None:
        snapshot_id = int(act_row[0])
        detail = json.loads(act_row[1]) if act_row[1] else {}
        raw_gen = detail.get("active_generation")
        active_gen = int(raw_gen) if isinstance(raw_gen, int) else 1
    else:
        # Pre-0006 fallback: strictly INGEST_PUBLISHED (ignores INGEST_IDEMPOTENT_NOOP!).
        pub_row = conn.execute(
            "SELECT entity_id FROM state_events "
            "WHERE entity_type = 'master_snapshot' "
            "  AND from_state = 'PREPARING' "
            "  AND to_state = 'COMPLETE' "
            "  AND reason = 'INGEST_PUBLISHED' "
            "  AND event_id <= ? "
            "ORDER BY event_id DESC LIMIT 1;",
            (cutoff_event_id,),
        ).fetchone()
        if pub_row is not None:
            snapshot_id = int(pub_row[0])
            active_gen = 1

    if snapshot_id is None:
        return None

    ms_row = conn.execute(
        "SELECT adapter_profile, db_sha256, provider, verification_tri_state, "
        "capability_inventory_json "
        "FROM master_snapshots WHERE snapshot_id = ? AND status = 'COMPLETE';",
        (snapshot_id,),
    ).fetchone()
    if ms_row is None:
        return None

    inv = json.loads(ms_row[4]) if ms_row[4] else {}
    provider = str(ms_row[2])
    ver_state = str(ms_row[3])
    if ver_state == "VERIFIED":
        prov_status = "AUTHENTICATED_OFFICIAL"
    elif provider != "UNKNOWN":
        prov_status = "OBSERVED_PROVIDER_UNAUTHENTICATED"
    else:
        prov_status = "UNVERIFIED_LEGACY"

    return {
        "snapshot_id": snapshot_id,
        "active_generation": active_gen,
        "adapter_profile": str(ms_row[0]),
        "db_version": str(inv["release"]) if inv.get("release") is not None else None,
        "db_sha256": str(ms_row[1]),
        "provenance_status": prov_status,
    }


def _replay_entry_work_events(
    conn: sqlite3.Connection,
    *,
    cutoff_event_id: int,
    target_entity_ids: set[str],
) -> dict[str, dict[str, Any]]:
    """Replay ALL immutable `entry_work` state_events <= cutoff_event_id (PATH_MOVE-safe)."""
    if not target_entity_ids or cutoff_event_id <= 0:
        return {}

    replayed: dict[str, dict[str, Any]] = {}
    sorted_ids = sorted(target_entity_ids)
    for start in range(0, len(sorted_ids), 900):
        chunk = sorted_ids[start : start + 900]
        placeholders = ",".join("?" for _ in chunk)
        rows = conn.execute(
            f"SELECT entity_id, to_state, actor, reason, detail_json, created_at "
            f"FROM state_events "
            f"WHERE entity_type = 'entry_work' "
            f"  AND event_id <= ? "
            f"  AND entity_id IN ({placeholders}) "
            f"ORDER BY event_id ASC;",
            (cutoff_event_id, *chunk),
        ).fetchall()
        for entity_id, to_state, actor, reason, detail_raw, created_at in rows:
            eid_key = str(entity_id)
            st = replayed.setdefault(
                eid_key,
                {
                    "quality_status": None,
                    "mimi_reviewed_by": None,
                    "mimi_reviewed_at": None,
                    "mimi_approved_by": None,
                    "mimi_approved_at": None,
                },
            )
            detail = json.loads(detail_raw) if detail_raw else {}
            state_str = str(to_state)
            if state_str == "REVIEWED":
                st["quality_status"] = "NEEDS_REVIEW"
                st["mimi_reviewed_by"] = str(detail.get("reviewed_by") or actor)
                st["mimi_reviewed_at"] = str(detail.get("reviewed_at") or created_at)
                st["mimi_approved_by"] = None
                st["mimi_approved_at"] = None
            elif state_str == "APPROVED":
                st["quality_status"] = "PASS"
                st["mimi_approved_by"] = str(detail.get("approved_by") or actor)
                st["mimi_approved_at"] = str(detail.get("approved_at") or created_at)
            elif state_str == "FLAGGED":
                st["quality_status"] = "FLAGGED"
                st["mimi_approved_by"] = None
                st["mimi_approved_at"] = None
            elif state_str in ("DRAFTED", "NEEDS_RETRANSLATION"):
                st["quality_status"] = (
                    "MECHANIC_AUDIT_REQUIRED"
                    if str(reason) == "MECHANIC_AUDIT_REQUIRED"
                    else "NEEDS_REVIEW"
                )
                st["mimi_approved_by"] = None
                st["mimi_approved_at"] = None
    return replayed


def export_ledger_as_of(
    state_db_path: str | Path,
    output_path: str | Path,
    *,
    as_of_event_id: int | None = None,
    as_of_utc: str | None = None,
    asset_kind: str = "all",
    require_snapshot: bool = False,
) -> dict[str, Any]:
    """Export a deterministic, byte-identical `as-of` HTML-ready JSON ledger (query-only)."""
    if asset_kind not in ("all", "text", "texture"):
        raise CliUsageError(
            f"Unsupported asset_kind filter: {asset_kind!r}",
            error_code="INVALID_ASSET_KIND",
        )
    db_path = Path(state_db_path)
    out_path = Path(output_path)

    with open_state_readonly_checkpoint(db_path) as conn:
        safe_out = ensure_safe_export_destination(
            conn,
            out_path,
            protected_db_path=db_path,
        )
        cutoff_event_id, cutoff_utc = _resolve_cutoff(
            conn,
            as_of_event_id=as_of_event_id,
            as_of_utc=as_of_utc,
        )
        snapshot_ref = _reconstruct_snapshot_ref(conn, cutoff_event_id=cutoff_event_id)
        if require_snapshot and snapshot_ref is None:
            raise CliUsageError(
                f"No published COMPLETE snapshot existed at event_id <= {cutoff_event_id}.",
                error_code="NO_SNAPSHOT_AT_CUTOFF",
                detail={"as_of_event_id": cutoff_event_id},
            )

        obs_row = conn.execute(
            "SELECT tl_commit FROM ledger_corpus_observations "
            "WHERE event_id <= ? ORDER BY event_id DESC LIMIT 1;",
            (cutoff_event_id,),
        ).fetchone()
        tl_commit = str(obs_row[0]) if obs_row and obs_row[0] is not None else None

        kind_clause = "" if asset_kind == "all" else "AND asset_kind = ?"
        params: tuple[Any, ...] = (
            (cutoff_event_id,) if asset_kind == "all" else (cutoff_event_id, asset_kind)
        )
        asset_rows = conn.execute(
            f"""
            WITH ranked AS (
                SELECT
                    asset_event_id, event_id, asset_id, asset_kind, event_kind, presence_state,
                    category, category_tier, unit_id, display_label_policy,
                    folder_path, file_path,
                    mapping_status, migration_status, quality_status, runtime_status,
                    provenance_status,
                    original_author, original_translated_at,
                    first_seen_in_repo_commit, first_seen_at, observed_import_at,
                    last_content_change_commit, last_content_editor, last_content_changed_at,
                    last_path_move_commit, last_path_moved_at,
                    mimi_reviewed_by, mimi_reviewed_at, mimi_approved_by, mimi_approved_at,
                    content_sha256, kind_payload_json,
                    ROW_NUMBER() OVER (
                        PARTITION BY asset_id
                        ORDER BY event_id DESC, asset_event_id DESC
                    ) AS rn
                FROM ledger_asset_events
                WHERE event_id <= ? {kind_clause}
            )
            SELECT
                asset_event_id, event_id, asset_id, asset_kind, event_kind, presence_state,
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
            FROM ranked
            WHERE rn = 1
            ORDER BY asset_id ASC;
            """,
            params,
        ).fetchall()

        ae_ids = [int(r[0]) for r in asset_rows]
        bindings_by_ae: dict[int, list[dict[str, Any]]] = defaultdict(list)
        occs_by_ae: dict[int, list[dict[str, Any]]] = defaultdict(list)
        work_entity_ids: set[str] = set()

        for start in range(0, len(ae_ids), 900):
            chunk = ae_ids[start : start + 900]
            placeholders = ",".join("?" for _ in chunk)
            for ae_id, eid, sv_id, role in conn.execute(
                f"SELECT asset_event_id, entry_id, source_version_id, binding_role "
                f"FROM ledger_asset_bindings WHERE asset_event_id IN ({placeholders}) "
                f"ORDER BY entry_id ASC, source_version_id ASC, binding_role ASC;",
                chunk,
            ):
                bindings_by_ae[int(ae_id)].append(
                    {
                        "entry_id": str(eid),
                        "source_version_id": int(sv_id),
                        "binding_role": str(role),
                    }
                )
                work_entity_ids.add(f"{eid}:{sv_id}")

            for ae_id, path, member, line, ksha, vsha in conn.execute(
                f"SELECT asset_event_id, path, member, line, key_sha256, value_sha256 "
                f"FROM ledger_asset_occurrences WHERE asset_event_id IN ({placeholders}) "
                f"ORDER BY path ASC, member ASC, COALESCE(line, 0) ASC, "
                f"COALESCE(key_sha256, '') ASC;",
                chunk,
            ):
                occs_by_ae[int(ae_id)].append(
                    {
                        "path": str(path),
                        "member": str(member) if member else None,
                        "line": int(line) if line is not None else None,
                        "key_sha256": str(ksha) if ksha is not None else None,
                        "value_sha256": str(vsha) if vsha is not None else None,
                    }
                )

        replayed_work = _replay_entry_work_events(
            conn,
            cutoff_event_id=cutoff_event_id,
            target_entity_ids=work_entity_ids,
        )

    # Allowlisted projection only (zero mutable tables, zero raw JP/dialogue fields).
    exported_assets: list[dict[str, Any]] = []
    text_count = 0
    texture_count = 0

    for row in asset_rows:
        ae_id = int(row[0])
        a_id = str(row[2])
        a_kind = str(row[3])
        presence_state = str(row[5])
        q_status = str(row[14])
        rev_by = row[27]
        rev_at = row[28]
        app_by = row[29]
        app_at = row[30]
        raw_kp = json.loads(row[32]) if row[32] else {}

        if a_kind == "text":
            text_count += 1
            a_bindings = bindings_by_ae.get(ae_id, [])
            a_occs = occs_by_ae.get(ae_id, [])
            if a_id.startswith("text:entry:") and len(a_bindings) == 1:
                b0 = a_bindings[0]
                wf = replayed_work.get(f"{b0['entry_id']}:{b0['source_version_id']}")
                if wf is not None:
                    if wf["quality_status"] is not None:
                        q_status = wf["quality_status"]
                    if wf["mimi_reviewed_by"] is not None:
                        rev_by = wf["mimi_reviewed_by"]
                        rev_at = wf["mimi_reviewed_at"]
                    app_by = wf["mimi_approved_by"]
                    app_at = wf["mimi_approved_at"]

            kind_payload: dict[str, Any] = {
                "source_bindings": a_bindings,
                "occurrence_refs": a_occs,
                "content_sha256": row[31],
            }
            if raw_kp.get("source_table") is not None:
                kind_payload["source_table"] = str(raw_kp["source_table"])
            if raw_kp.get("field_path") is not None:
                kind_payload["field_path"] = str(raw_kp["field_path"])
            if raw_kp.get("move_attribution") is not None:
                kind_payload["move_attribution"] = str(raw_kp["move_attribution"])
        else:
            texture_count += 1
            kind_payload = {
                "texture_hash_strategy": str(raw_kp.get("texture_hash_strategy", "")),
                "original_hash": str(raw_kp.get("original_hash", "")),
                "variant": raw_kp.get("variant"),
                "file_sha256": str(raw_kp.get("file_sha256") or row[31] or ""),
                "png_profile": str(raw_kp.get("png_profile", "unknown")),
                "kyouka_asset_path": raw_kp.get("kyouka_asset_path"),
            }

        exported_assets.append(
            {
                "asset_id": a_id,
                "asset_kind": a_kind,
                "presence_state": presence_state,
                "category": str(row[6]),
                "category_tier": str(row[7]),
                "unit_id": row[8],
                "display_label_policy": row[9],
                "folder_path": row[10],
                "file_path": row[11],
                "status_axes": {
                    "mapping_status": str(row[12]),
                    "migration_status": str(row[13]),
                    "quality_status": q_status,
                    "runtime_status": str(row[15]),
                    "provenance_status": str(row[16]),
                },
                "provenance": {
                    "original_author": str(row[17]),
                    "original_translated_at": row[18],
                    "first_seen_in_repo_commit": row[19],
                    "first_seen_at": row[20],
                    "observed_import_at": row[21],
                    "last_content_change_commit": row[22],
                    "last_content_editor": row[23],
                    "last_content_changed_at": row[24],
                    "last_path_move_commit": row[25],
                    "last_path_moved_at": row[26],
                    "mimi_reviewed_by": rev_by,
                    "mimi_reviewed_at": rev_at,
                    "mimi_approved_by": app_by,
                    "mimi_approved_at": app_at,
                },
                "kind_payload": kind_payload,
            }
        )

    document = {
        "ledger_contract_version": LEDGER_CONTRACT_VERSION,
        "as_of_event_id": cutoff_event_id,
        "as_of_utc": cutoff_utc,
        "tl_commit": tl_commit,
        "db_snapshot_ref": snapshot_ref,
        "assets": exported_assets,
    }
    serialized = (
        json.dumps(document, sort_keys=True, indent=2, ensure_ascii=True, allow_nan=False) + "\n"
    )
    assert_no_forbidden_jp_or_dialogue(document, serialized_json=serialized, context="html_ledger")
    write_atomic_text(safe_out, serialized, encoding="utf-8", newline="\n")
    output_sha256 = hashlib.sha256(serialized.encode("ascii")).hexdigest()

    return {
        "ledger_contract_version": LEDGER_CONTRACT_VERSION,
        "as_of_event_id": cutoff_event_id,
        "as_of_utc": cutoff_utc,
        "tl_commit": tl_commit,
        "snapshot_id": snapshot_ref["snapshot_id"] if snapshot_ref else None,
        "asset_count": len(exported_assets),
        "text_asset_count": text_count,
        "texture_asset_count": texture_count,
        "output_sha256": output_sha256,
        "output_path": str(safe_out.resolve()),
    }
