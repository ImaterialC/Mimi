"""Small synthetic Stage 4 State DB fixtures shared by workflow tests."""

from __future__ import annotations

from pathlib import Path

from mimi.state.db import init_state_db, open_state_db


def make_workflow_db(tmp_path: Path, entries: list[dict[str, object]]):
    path = tmp_path / "state.sqlite3"
    init_state_db(path)
    conn = open_state_db(path, require_latest_schema=True)
    conn.execute(
        """INSERT INTO master_snapshots
           (snapshot_id,status,db_sha256,schema_fingerprint,adapter_profile,run_hash,created_at)
           VALUES(1,'COMPLETE','db','schema','derived-v1','run','2026-12-12T00:00:00Z')"""
    )
    conn.execute("UPDATE active_snapshot SET snapshot_id=1,generation=1")
    for index, item in enumerate(entries, start=1):
        eid = str(item.get("entry_id", f"e{index}"))
        key = str(item.get("key", f"key {index}"))
        state = str(item.get("state", "UNTRANSLATED"))
        table = str(item.get("source_table", "tips"))
        field = str(item.get("field_path", "text"))
        scope = str(item.get("routing_scope", "GLOBAL"))
        ctx = str(item.get("context", f"ctx{index}"))
        conn.execute(
            (
                "INSERT INTO entries(entry_id,source_table,record_key,field_p"
                "ath,presence,compile_policy) VALUES(?,?,?,?,?,?)"
            ),
            (
                eid,
                table,
                f"record={index}",
                field,
                str(item.get("presence", "ACTIVE")),
                str(item.get("policy", "AUTO")),
            ),
        )
        conn.execute(
            (
                "INSERT INTO source_versions(source_version_id,entry_id,raw_t"
                "ext,key_text,source_sha256,placeholder_sig,tag_sig) VALUES(?"
                ",?,?,?,?,?,?)"
            ),
            (index, eid, key, key, f"sha{index}", "[]", "[]"),
        )
        conn.execute(
            (
                "INSERT INTO snapshot_entries(snapshot_id,entry_id,source_ver"
                "sion_id,raw_text,routing_scope,context_sha256,context_json) "
                "VALUES(1,?,?,?,?,?,?)"
            ),
            (eid, index, key, scope, ctx, "{}"),
        )
        conn.execute(
            (
                "INSERT INTO entry_work(entry_id,source_version_id,workflow_s"
                "tate,selected_revision_id,context_sha256,updated_at) VALUES("
                "?,?,?,NULL,?,?)"
            ),
            (eid, index, state, ctx, "2026-12-12T00:00:00Z"),
        )
        if table in ("skill_data", "skill_action") and item.get("mechanics", True):
            conn.execute(
                """INSERT INTO source_bindings(snapshot_id,native_table,native_pk_json,
                native_field,entry_id,rule_version,binding_status,mechanics_json,
                mechanics_sha256,mechanics_status)
                VALUES(1,?,?,?,?,'v1','EXACT_TYPED_PK_FIELD','{}',?,'OBSERVED')""",
                (table, f"[{index}]", field, eid, "a" * 64),
            )
    conn.commit()
    return conn
