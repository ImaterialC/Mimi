"""M1 synthetic upgrade, rollback and read-only inventory contracts."""

import hashlib
import json
import sqlite3
from contextlib import closing
from pathlib import Path

import pytest

from mimi.cli import _detect_command_label, main
from mimi.delta.activation import activate_snapshot, selection
from mimi.delta.engine import get_state_status, ingest_master_snapshot
from mimi.exit_codes import (
    CliUsageError,
    SchemaDriftError,
    StateDBBusyError,
    WorkflowValidationError,
)
from mimi.extract.entry_id import compute_entry_id
from mimi.extract.export_jsonl import export_snapshot_jsonl
from mimi.extract.master_v1 import adapter_spec, verify_release
from mimi.state.db import init_state_db, list_packaged_migrations, open_state_db
from mimi.state.transitions import create_revision, transition_work_state
from mimi.workflow.batch_builder import create_batches, import_batch
from mimi.workflow.glossary_matcher import load_workflow_configs
from mimi.workflow.review import approve_entry
from mimi.xuat.auditor import audit, audit_connection
from mimi.xuat.collision import run_codec_validation_gate, run_global_collision_gate
from mimi.xuat.indexer import index_tl_root, seed_from_external_keys
from tests.fixtures.synthetic_master import add_mechanics, build_stage2_derived_db
from tests.unit.workflow_fixtures import make_workflow_db


@pytest.mark.parametrize("version", range(1, 6))
def test_upgrade_from_each_version(tmp_path, version):
    db = tmp_path / "legacy.sqlite"
    migrations = list_packaged_migrations()
    with closing(sqlite3.connect(db)) as c:
        for _, sql in migrations[:version]:
            c.executescript(sql)
        if version >= 2:
            c.executemany(
                "INSERT INTO schema_migrations VALUES(?,'then')",
                [(v,) for v, _ in migrations[:version]],
            )
        c.execute("INSERT INTO schema_meta VALUES('schema_version',?)", (f"{version:04d}",))
        c.executemany(
            """INSERT INTO master_snapshots(status,db_sha256,schema_fingerprint,
                    adapter_profile,run_hash,created_at)
                    VALUES(?,'db','s','derived-v1',?,'then')""",
            [("COMPLETE", "a"), ("COMPLETE", "b"), ("FAILED", "c")],
        )
        c.commit()
    assert init_state_db(db)["migrations_applied"] == [v for v, _ in migrations[version:]]
    with closing(open_state_db(db)) as c:
        assert selection(c) == (2, 1)
        assert activate_snapshot(c, 1, "legacy restore")["active_generation"] == 2
        assert c.execute(
            "SELECT verification_tri_state,capability_inventory_json FROM v_current_snapshot"
        ).fetchone() == ("UNKNOWN", "{}")
        assert c.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
        assert not c.execute("PRAGMA foreign_key_check").fetchall()
    assert init_state_db(db)["migrations_applied"] == []
    with closing(open_state_db(db)) as c:
        assert selection(c) == (1, 2)


def test_a_b_a_reader_consistency_and_rollback(tmp_path, capsys):
    db = tmp_path / "state.sqlite"
    init_state_db(db)
    a = build_stage2_derived_db(tmp_path / "a.db")
    b = build_stage2_derived_db(tmp_path / "b.db", drop_unit2_comment=True)
    with closing(open_state_db(db)) as c:
        first = ingest_master_snapshot(c, a)
        c.execute("UPDATE units SET folder_slug='Curated',slug_curated=1 WHERE unit_id=100101")
        c.execute("UPDATE entries SET presence='ARCHIVED' WHERE source_table='unit_profile'")
        second = ingest_master_snapshot(c, b)
        assert second.removed_count == 1
        assert ingest_master_snapshot(c, a).noop
        assert selection(c) == (second.snapshot_id, 2)
        with pytest.raises(StateDBBusyError):
            activate_snapshot(c, 1, "stale", 1)
        with pytest.raises(CliUsageError):
            activate_snapshot(c, 1, " ")
        with pytest.raises(CliUsageError):
            activate_snapshot(c, 999, "missing")
        c.execute("""CREATE TEMP TRIGGER inject BEFORE UPDATE ON active_snapshot
                     BEGIN SELECT RAISE(ABORT,'simulated'); END""")
        with pytest.raises(sqlite3.IntegrityError):
            activate_snapshot(c, 1, "must roll back")
        assert selection(c) == (2, 2)
        assert get_state_status(c)["entries_by_presence"]["REMOVED"] == 1
        c.execute("DROP TRIGGER inject")
        args = ["--json", "--state-db", str(db)]
        assert (
            main(
                [
                    *args,
                    "snapshot",
                    "activate",
                    "--snapshot-id",
                    "1",
                    "--reason",
                    "restore",
                    "--expected-generation",
                    "2",
                ]
            )
            == 0
        )
        assert json.loads(capsys.readouterr().out)["summary"]["restored"] == 1
        assert main([*args, "status"]) == 0
        status = json.loads(capsys.readouterr().out)["summary"]
        assert status["active_generation"] == 3 and "stage4" in status
        assert (
            status["latest_complete_snapshot"]["snapshot_id"] == status["active_snapshot_id"] == 1
        )
        assert status["entries_by_presence"]["ARCHIVED"] > 0
        assert c.execute("SELECT folder_slug FROM units WHERE unit_id=100101").fetchone() == (
            "Curated",
        )
        assert c.execute("SELECT run_hash FROM v_current_snapshot").fetchone() == (first.run_hash,)
        assert c.execute(
            "SELECT COUNT(*) FROM state_events WHERE entity_type='active_snapshot' "
            "AND reason='restore'"
        ).fetchone() == (1,)
        with pytest.raises(sqlite3.IntegrityError):
            c.execute("DELETE FROM state_events WHERE entity_type='active_snapshot'")
        for requested, expected in ((None, 1), (2, 2)):
            assert run_codec_validation_gate(c, snapshot_id=requested).snapshot_id == expected
            assert run_global_collision_gate(c, snapshot_id=requested).snapshot_id == expected
            assert (
                export_snapshot_jsonl(c, tmp_path / "test.jsonl", snapshot_id=requested)[
                    "snapshot_id"
                ]
                == expected
            )
        assert activate_snapshot(c, 2, "back")["removed"] == 1
        assert c.execute(
            "SELECT reason FROM state_events WHERE reason='DELETED_IN_SOURCE'"
        ).fetchone()
    assert (
        _detect_command_label(["--reason", "test", "snapshot", "activate"]) == "snapshot activate"
    )


def test_unknown_scope_never_deletes(tmp_path):
    db = tmp_path / "state.sqlite"
    init_state_db(db)
    with closing(open_state_db(db)) as c:
        ingest_master_snapshot(c, build_stage2_derived_db(tmp_path / "a.db"))
        path = build_stage2_derived_db(tmp_path / "b.db")
        with closing(sqlite3.connect(path)) as source:
            source.execute("DROP TABLE item_data")
        assert ingest_master_snapshot(c, path).removed_count == 0
        assert not c.execute("SELECT 1 FROM entries WHERE presence='REMOVED'").fetchone()
        activate_snapshot(c, 1, "a")
        assert activate_snapshot(c, 2, "b")["unknown"] > 0


def test_stale_batch_after_round_trip(tmp_path):
    with closing(make_workflow_db(tmp_path, [{"key": "plain"}])) as c:
        config = load_workflow_configs()
        params = dict(workspace=tmp_path, config=config)
        result, _, _ = create_batches(c, snapshot_id=None, **params)
        bid = result["batches_created"][0]["batch_id"]
        c.execute("""INSERT INTO master_snapshots(status,db_sha256,schema_fingerprint,
                  adapter_profile,run_hash,created_at) VALUES('COMPLETE','d','s','d','b','now')""")
        activate_snapshot(c, 2, "visit B")
        activate_snapshot(c, 1, "return A")
        with pytest.raises(CliUsageError, match="superseded"):
            import_batch(
                c,
                batch_id=bid,
                payload='[{"entry_id":"e1","translation":"ok"}]',
                origin="ai",
                retry=False,
                **params,
            )


def _prepare_master(path):
    build_stage2_derived_db(path)
    add_mechanics(path)
    with closing(sqlite3.connect(path)) as db:
        for table in ("room_unit_comments", "room_item_detail"):
            old = db.execute("SELECT sql FROM sqlite_master WHERE name=?", (table,)).fetchone()[0]
            db.execute(f"ALTER TABLE {table} RENAME TO old")
            db.execute(
                old.replace(
                    "(unit_id, trigger, voice_id, time)", "(voice_id, time, trigger, unit_id)"
                ).replace("(room_item_id, level)", "(level, room_item_id)")
            )
            db.execute(f"INSERT INTO {table} SELECT * FROM old")
            db.execute("DROP TABLE old")
        db.executescript("""
            ALTER TABLE unit_profile ADD COLUMN unit_name TEXT DEFAULT 'display';
            ALTER TABLE unit_profile ADD COLUMN unit_name_jp TEXT DEFAULT 'profile';
            UPDATE unit_profile SET unit_name_jp=NULL WHERE unit_id=100201;
            ALTER TABLE unit_skill_data ADD COLUMN sp_skill_revolution_2 INTEGER DEFAULT 1001001;
            UPDATE skill_data SET action_1=12345 WHERE skill_id=9000002;
        """)
        for table, field in [
            ("unit_data", "unit_name"),
            ("skill_data", "name"),
            ("skill_data", "description"),
        ]:
            db.execute(f"ALTER TABLE {table} ADD COLUMN {field}_jp TEXT")
            db.execute(f"UPDATE {table} SET {field}_jp={field},{field}='display'")
        db.commit()


def test_crosswalk_and_hold(tmp_path, monkeypatch):
    m = tmp_path / "master.db"
    _prepare_master(m)
    d = build_stage2_derived_db(tmp_path / "derived.db")
    spec = adapter_spec("master-v1")
    with pytest.raises(SchemaDriftError):
        verify_release(spec, "unverified")
    spec["db_sha256"] = hashlib.sha256(m.read_bytes()).hexdigest()
    monkeypatch.setattr("mimi.extract.master_v1._load_packaged_profile_spec", lambda _: spec)
    path = tmp_path / "state.sqlite"
    init_state_db(path)
    with closing(open_state_db(path)) as c:
        ingest_master_snapshot(c, m, profile="master-v1")
        assert not c.execute("SELECT 1 FROM source_versions WHERE raw_text='display'").fetchone()
        assert c.execute(
            "SELECT count(DISTINCT native_table||native_field) FROM source_bindings "
            "WHERE display_status='OBSERVED_PROVIDER_UNAUTHENTICATED'"
        ).fetchone() == (4,)
        assert c.execute(
            "SELECT entry_id FROM source_bindings WHERE binding_status='MISSING_JP'"
        ).fetchall() == [(None,)]
        skill = compute_entry_id("skill_data", "skill_id=1001001", "name")
        broken = compute_entry_id("skill_data", "skill_id=9000002", "description")

        def evidence(eid):
            return json.loads(
                c.execute(
                    "SELECT mechanics_json FROM source_bindings WHERE entry_id=?", (eid,)
                ).fetchone()[0]
            )

        assert [100101, "sp_skill_revolution_2"] in evidence(skill)["owners"]
        assert evidence(skill)["rf"][0]["max_lv"] == -1
        assert evidence(broken)["missing_refs"] == [12345]
        eid = compute_entry_id("skill_action", "action_id=100100101", "description")
        sv, ctx = c.execute(
            "SELECT source_version_id,context_sha256 FROM snapshot_entries WHERE entry_id=?", (eid,)
        ).fetchone()
        revision = create_revision(
            c,
            entry_id=eid,
            source_version_id=sv,
            target_text="ok",
            origin="HUMAN",
            validator_verdict="PASS",
            validator_policy_sha256="policy",
        )
        transition_work_state(
            c,
            entry_id=eid,
            source_version_id=sv,
            to_state="REVIEWED",
            actor="human",
            reason="verified",
            selected_revision_id=revision,
            detail={"mechanic_note": "checked values"},
        )
        approve_entry(c, eid, sv, approved_by="lead", policy_hash="policy")
        result = ingest_master_snapshot(c, d)
        assert result.handoff["silent_mechanics_loss"] == 2
        assert result.removed_count == 0
        assert (
            c.execute(
                "SELECT count(*) FROM snapshot_entries a JOIN snapshot_entries b "
                "USING(entry_id,source_version_id) JOIN entries e USING(entry_id) WHERE "
                "a.snapshot_id=1 AND b.snapshot_id=2 AND e.source_table IN "
                "('room_item_detail','room_unit_comments')"
            ).fetchone()[0]
            > 1
        )
        assert c.execute(
            "SELECT mechanics_status FROM source_bindings WHERE snapshot_id=2 AND entry_id=?",
            (eid,),
        ).fetchone() == ("NOT_OBSERVED_IN_D",)
        assert c.execute(
            "SELECT workflow_state,selected_revision_id,context_sha256 FROM entry_work "
            "WHERE entry_id=?",
            (eid,),
        ).fetchone() == ("DRAFTED", revision, ctx)
        c.execute(
            "UPDATE entry_work SET workflow_state='REVIEWED',reviewed_context_sha256=? "
            "WHERE entry_id=?",
            (ctx, eid),
        )
        with pytest.raises(WorkflowValidationError, match="mechanics"):
            approve_entry(c, eid, sv, approved_by="lead", policy_hash="policy")


def test_no_mechanical_auto_seed_or_routing(tmp_path):
    with closing(
        make_workflow_db(
            tmp_path,
            [
                {
                    "key": "plain",
                    "source_table": "skill_action",
                    "field_path": "level_up_disp",
                    "mechanics": False,
                }
            ],
        )
    ) as c:
        tl = tmp_path / "tl"
        tl.mkdir()
        (tl / "direct.txt").write_text("plain=translated", encoding="utf8")
        index_tl_root(c, tl)
        cfg = load_workflow_configs()
        report = seed_from_external_keys(c, stage4=True, workflow_configs=cfg)
        assert report.skipped_mechanical == 1 and report.reviewed_count == 0
        assert c.execute("SELECT COUNT(*) FROM revisions").fetchone() == (0,)
        result, warnings, _ = create_batches(c, workspace=tmp_path, snapshot_id=None, config=cfg)
        assert not result["batches_created"]
        assert warnings[0]["code"] == "MECHANIC_AUDIT_REQUIRED"


def _files(root):
    return {p.name: (p.read_bytes(), p.stat().st_mtime_ns) for p in root.rglob("*") if p.is_file()}


def test_readonly_audit_layers_and_wal(tmp_path):
    db = tmp_path / "state.sqlite3"
    tl = tmp_path / "tl"
    tl.mkdir()
    for special in ["Plugins.txt", "out.txt", "_Substitutions.txt", "a.resizer.txt"]:
        (tl / special).write_text("excluded=x", encoding="ascii")
    (tl / "ordinary.txt").write_bytes(
        b"one=1\r\none=other\r\n two =2\r\nr:^three$=3\r\nsr:four=4\r\n"
    )
    with closing(
        make_workflow_db(
            tmp_path, [{"key": k} for k in ["one", "one", "two", "three", "four", "missing"]]
        )
    ) as writer:
        writer.execute("UPDATE schema_meta SET value='new' WHERE key='initialized_at_utc'")
        writer.commit()
        assert Path(str(db) + "-wal").stat().st_size > 0
        before = _files(tmp_path)
        with pytest.raises(CliUsageError, match="checkpointed"):
            audit(db, tl)
        assert before == _files(tmp_path)
    before = _files(tmp_path)
    with audit_connection(db) as c:
        assert c.execute("PRAGMA query_only").fetchone() == (1,)
        with pytest.raises(sqlite3.OperationalError):
            c.execute("DELETE FROM entries")
    result = audit(db, tl, configured_output=Path("out.txt"))
    assert result["lines"]["total"] == 5
    assert result["distinct_db_strings"] == dict(
        literal=1, whitespace=1, r_fallback=1, sr_candidate=1, no_signal=1, total=5
    )
    assert result["field_instances"]["literal"] == 2
    assert result["anomalies"]["DUPLICATE_CONFLICT"] == 1
    assert result["hashes"]["git_blob"] is None
    assert before == _files(tmp_path)
    db.write_bytes(b"bad header")
    before = _files(tmp_path)
    with pytest.raises(CliUsageError):
        audit(db, tl)
    assert before == _files(tmp_path)


def test_profile_mirror():
    root = Path(__file__).resolve().parents[2]
    name = "adapters_master_v1.json"
    assert (root / "config" / name).read_bytes() == (
        root / "src/mimi/masterio/profiles" / name
    ).read_bytes()
