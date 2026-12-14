"""One selection authority for publication, rollback and all current readers."""

import json
import sqlite3

from mimi.exit_codes import CliUsageError, StateDBBusyError
from mimi.state.db import begin_immediate
from mimi.state.transitions import (
    record_state_event,
    transition_entry_presence,
    transition_work_state,
    utc_now_iso,
)


def selection(conn: sqlite3.Connection) -> tuple[int | None, int]:
    return conn.execute("SELECT snapshot_id,generation FROM active_snapshot").fetchone()


def complete_fields(conn: sqlite3.Connection, sid: int | None) -> set[str]:
    row = conn.execute(
        "SELECT capability_inventory_json FROM master_snapshots WHERE snapshot_id=?", (sid,)
    ).fetchone()
    return set(json.loads(row[0]).get("complete_fields", [])) if row else set()


def select_complete(conn, sid, *, actor, reason, counts):
    """Called within the same write transaction that applies effective presence."""
    old, generation = selection(conn)
    now = utc_now_iso()
    # Source versions are shared across snapshots. An old review cannot vouch for
    # a different context, a changed graph or unavailable provider evidence.
    stale = conn.execute(
        """
        SELECT se.entry_id,se.source_version_id,se.context_sha256,
               ew.context_sha256!=se.context_sha256,ew.workflow_state
        FROM snapshot_entries se JOIN entries e USING(entry_id)
        JOIN entry_work ew USING(entry_id,source_version_id)
        LEFT JOIN source_bindings b USING(snapshot_id,entry_id)
        WHERE se.snapshot_id=? AND e.presence='ACTIVE' AND (
          ew.context_sha256!=se.context_sha256 OR
          (ew.workflow_state IN ('REVIEWED','APPROVED') AND (
             ew.reviewed_context_sha256 IS NOT se.context_sha256 OR
             (e.source_table IN ('skill_data','skill_action') AND
              (b.mechanics_status IS NOT 'OBSERVED' OR
               ew.reviewed_mechanics_sha256 IS NOT b.mechanics_sha256)))))
        """,
        (sid,),
    ).fetchall()
    for eid, sv, ctx, changed, state in stale:
        if state in ("APPROVED", "REVIEWED"):
            transition_work_state(
                conn,
                entry_id=eid,
                source_version_id=sv,
                to_state="DRAFTED",
                actor=actor,
                reason="CONTEXT_CHANGED" if changed else "MECHANIC_AUDIT_REQUIRED",
                keep_selected_revision=True,
                context_sha256=ctx,
                detail={"snapshot_id": sid},
            )
        else:
            conn.execute(
                "UPDATE entry_work SET context_sha256=?, updated_at=? "
                "WHERE entry_id=? AND source_version_id=?",
                (ctx, now, eid, sv),
            )
            record_state_event(
                conn,
                entity_type="entry_work",
                entity_id=f"{eid}:{sv}",
                from_state=state,
                to_state=state,
                actor=actor,
                reason="CONTEXT_CHANGED",
                detail={"snapshot_id": sid, "context_sha256": ctx},
                created_at=now,
            )
    details = dict(
        counts,
        previous_snapshot_id=old,
        previous_generation=generation,
        active_snapshot_id=sid,
        active_generation=generation + 1,
        rechecked=len(stale),
    )
    record_state_event(
        conn,
        entity_type="active_snapshot",
        entity_id="1",
        from_state=str(old) if old is not None else None,
        to_state=str(sid),
        actor=actor,
        reason=reason,
        detail=details,
        created_at=now,
    )
    conn.execute(
        "UPDATE active_snapshot SET snapshot_id=?,generation=generation+1,"
        "activated_at=?,event_id=last_insert_rowid()",
        (sid, now),
    )
    return details


def activate_snapshot(
    conn: sqlite3.Connection, snapshot_id: int, reason: str, expected_generation: int | None = None
):
    if not reason.strip():
        raise CliUsageError("Activation requires a reason.", error_code="REASON_REQUIRED")
    if expected_generation is None:
        expected_generation = selection(conn)[1]
    begin_immediate(conn, "snapshot activate")
    try:
        old, generation = selection(conn)
        if generation != expected_generation:
            raise StateDBBusyError("Stale snapshot generation.", error_code="STALE_GENERATION")
        if conn.execute(
            "SELECT 1 FROM ingest_leases WHERE expires_at>?", (utc_now_iso(),)
        ).fetchone():
            raise StateDBBusyError("Ingest in progress.", error_code="INGEST_IN_PROGRESS")
        if not conn.execute(
            "SELECT 1 FROM master_snapshots WHERE snapshot_id=? AND status='COMPLETE'",
            (snapshot_id,),
        ).fetchone():
            raise CliUsageError(
                "Activation requires a COMPLETE snapshot.", error_code="SNAPSHOT_NOT_COMPLETE"
            )
        common = complete_fields(conn, old) & complete_fields(conn, snapshot_id)
        counts = {"restored": 0, "removed": 0, "unknown": 0}
        changes = conn.execute(
            """
            SELECT e.entry_id,e.source_table||'.'||e.field_path,e.presence
            FROM entries e JOIN snapshot_entries se USING(entry_id)
            WHERE (se.snapshot_id=? AND e.presence='REMOVED')
               OR (se.snapshot_id=? AND e.presence='ACTIVE' AND NOT EXISTS
                (SELECT 1 FROM snapshot_entries t WHERE t.snapshot_id=? AND t.entry_id=e.entry_id))
            ORDER BY e.entry_id""",
            (snapshot_id, old, snapshot_id),
        ).fetchall()
        for eid, field, presence in changes:
            restore = presence == "REMOVED"
            if not restore and field not in common:
                counts["unknown"] += 1
                continue
            transition_entry_presence(
                conn,
                entry_id=eid,
                to_presence="ACTIVE" if restore else "REMOVED",
                actor="maintainer",
                reason="RESTORED" if restore else "DELETED_IN_SOURCE",
                detail={"snapshot_id": snapshot_id},
            )
            counts["restored" if restore else "removed"] += 1
        result = select_complete(
            conn, snapshot_id, actor="maintainer", reason=reason.strip(), counts=counts
        )
        conn.execute("COMMIT")
        return result
    except BaseException:
        conn.rollback()
        raise
