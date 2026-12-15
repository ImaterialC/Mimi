"""Synthetic event-time ledger tests using temporary state databases only."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from mimi.delta.engine import ingest_master_snapshot
from mimi.exit_codes import CliUsageError, WorkflowValidationError
from mimi.ledger.exporter import export_ledger_as_of
from mimi.ledger.recorder import import_texture_records, record_ledger_observation
from mimi.state.db import init_state_db, open_state_db
from mimi.state.transitions import create_revision, transition_work_state
from tests.fixtures.synthetic_master import build_stage2_derived_db

SHA1_A = "a" * 40
SHA1_B = "b" * 40


def _observe(conn, root: Path | None, *, when: str | None, commit: str = SHA1_A):
    return record_ledger_observation(
        conn, tl_root=root, tl_commit=commit, no_git=True, observed_at=when
    )


def _text_asset(db: Path, out: Path, *, cutoff: int | None = None):
    export_ledger_as_of(db, out, as_of_event_id=cutoff)
    assets = json.loads(out.read_text(encoding="ascii"))["assets"]
    return next(asset for asset in assets if asset["asset_kind"] == "text")


def _tl_file(root: Path, rel: str, data: str) -> None:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(data, encoding="ascii", newline="")


def _texture_payload(*, file_sha: str, path: str = "Texture/a.png") -> bytes:
    return json.dumps(
        [
            {
                "asset_id": "texture:asset-1",
                "file_path": path,
                "unit_id": None,
                "display_label_policy": "ascii-label-v1",
                "status_axes": {
                    "mapping_status": "EXACT_UNIQUE",
                    "migration_status": "LEGACY_ANCHORED",
                    "quality_status": "PASS",
                    "runtime_status": "NOT_TESTED",
                    "provenance_status": "UNVERIFIED_LEGACY",
                },
                "kind_payload": {
                    "file_sha256": file_sha,
                    "png_profile": "original",
                    "texture_hash_strategy": "source-sha256",
                    "original_hash": "original-hash",
                },
            }
        ],
        separators=(",", ":"),
    ).encode("ascii")


def _import(db: Path, *, sha: str, path: str, when: str, commit: str = SHA1_A) -> int:
    conn = open_state_db(db, require_latest_schema=True)
    try:
        result = import_texture_records(
            conn,
            payload=_texture_payload(file_sha=sha, path=path),
            tl_commit=commit,
            observed_at=when,
        )
        return int(result["event_id"])
    finally:
        conn.close()


def test_event_id_cutoff_is_byte_stable_across_value_edits_and_moves(tmp_path: Path):
    db = tmp_path / "state.sqlite3"
    init_state_db(db)
    first = _import(
        db,
        sha=hashlib.sha256(b"one").hexdigest(),
        path="Texture/a.png",
        when="2026-12-15T00:00:01Z",
    )
    _import(
        db,
        sha=hashlib.sha256(b"two").hexdigest(),
        path="Texture/a.png",
        when="2026-12-15T00:00:01Z",
        commit=SHA1_B,
    )
    _import(
        db,
        sha=hashlib.sha256(b"two").hexdigest(),
        path="Texture/moved.png",
        when="2026-12-15T00:00:02Z",
        commit=SHA1_B,
    )

    a = tmp_path / "a.json"
    a_again = tmp_path / "a-again.json"
    b = tmp_path / "b.json"
    export_ledger_as_of(db, a, as_of_event_id=first)
    export_ledger_as_of(db, a_again, as_of_event_id=first)
    export_ledger_as_of(db, b, as_of_event_id=first + 1)
    assert a.read_bytes() == a_again.read_bytes()
    before = json.loads(a.read_text(encoding="ascii"))["assets"][0]
    after = json.loads(b.read_text(encoding="ascii"))["assets"][0]
    assert before["kind_payload"]["file_sha256"] != after["kind_payload"]["file_sha256"]
    assert before["provenance"]["last_content_change_commit"] is None or (
        before["provenance"]["last_content_change_commit"] == SHA1_A
    )
    assert after["provenance"]["last_content_change_commit"] == SHA1_B
    moved = tmp_path / "moved.json"
    export_ledger_as_of(db, moved)
    final = json.loads(moved.read_text(encoding="ascii"))["assets"][0]
    assert final["file_path"] == "Texture/moved.png"
    assert final["status_axes"]["quality_status"] == "PASS"
    assert final["provenance"]["last_path_move_commit"] == SHA1_B


def test_same_second_sequential_writes_and_backdated_observation_rules(tmp_path: Path):
    db = tmp_path / "state.sqlite3"
    init_state_db(db)
    first = _import(
        db,
        sha=hashlib.sha256(b"one").hexdigest(),
        path="Texture/a.png",
        when="2026-12-15T00:00:01Z",
    )
    second = _import(
        db,
        sha=hashlib.sha256(b"one").hexdigest(),
        path="Texture/a.png",
        when="2026-12-15T00:00:01Z",
    )
    assert second > first
    with pytest.raises(CliUsageError) as exc_info:
        _import(
            db,
            sha=hashlib.sha256(b"one").hexdigest(),
            path="Texture/a.png",
            when="2026-12-14T23:59:59Z",
        )
    assert exc_info.value.error_code == "LEDGER_NON_MONOTONIC_TIMESTAMP"
    with pytest.raises(CliUsageError) as future:
        export_ledger_as_of(db, tmp_path / "future.json", as_of_utc="2099-01-01T00:00:00Z")
    assert future.value.error_code == "LEDGER_CUTOFF_NOT_FINALIZED"


def test_event_id_and_finalized_utc_exports_conform_to_html_ledger_schema(tmp_path: Path):
    db = tmp_path / "state.sqlite3"
    init_state_db(db)
    event_id = _import(
        db,
        sha=hashlib.sha256(b"one").hexdigest(),
        path="Texture/a.png",
        when="2020-01-01T00:00:01Z",
    )
    by_id = tmp_path / "by-id.json"
    by_utc = tmp_path / "by-utc.json"
    export_ledger_as_of(db, by_id, as_of_event_id=event_id)
    export_ledger_as_of(db, by_utc, as_of_utc="2020-01-01T00:00:01Z")
    assert by_id.read_bytes() == by_utc.read_bytes()

    schema_path = Path(__file__).resolve().parents[2] / "schemas" / "html_ledger.v1.schema.json"
    schema = json.loads(schema_path.read_text(encoding="ascii"))
    document = json.loads(by_id.read_text(encoding="ascii"))
    assert set(document) == set(schema["required"])
    assert document["ledger_contract_version"] == 1
    assert set(document["assets"][0]) == set(schema["properties"]["assets"]["items"]["required"])
    assert document["assets"][0]["unit_id"] is None
    assert document["assets"][0]["display_label_policy"] == "ascii-label-v1"
    texture_schema = json.loads(
        (schema_path.parent / "texture_records.v1.schema.json").read_text(encoding="ascii")
    )
    assert texture_schema["$defs"]["textureRecord"]["properties"]["asset_id"]["pattern"] == (
        "^texture:.+$"
    )


@pytest.mark.parametrize(
    "payload",
    [
        b'{"translation":"' + chr(0x30C6).encode() + b'"}',
        b'{"translation":"\\u30c6"}',
    ],
)
def test_texture_import_rejects_raw_and_escaped_japanese(tmp_path: Path, payload: bytes):
    db = tmp_path / "state.sqlite3"
    init_state_db(db)
    conn = open_state_db(db, require_latest_schema=True)
    try:
        with pytest.raises(WorkflowValidationError) as exc_info:
            import_texture_records(conn, payload=payload)
        assert exc_info.value.error_code == "DR09_FORBIDDEN_PAYLOAD"
    finally:
        conn.close()


def test_as_of_export_fails_closed_when_wal_sidecar_is_present(tmp_path: Path):
    db = tmp_path / "state.sqlite3"
    init_state_db(db)
    Path(f"{db}-wal").write_bytes(b"unsafe wal")
    with pytest.raises(CliUsageError) as exc_info:
        export_ledger_as_of(db, tmp_path / "ledger.json")
    assert exc_info.value.error_code == "AUDIT_UNSAFE_SIDECAR"


def test_text_ledger_tracks_value_move_line_shift_removal_and_unchanged_scan(tmp_path: Path):
    db = tmp_path / "state.sqlite3"
    init_state_db(db)
    root = tmp_path / "tl"
    root.mkdir()
    file_a = root / "a.txt"
    file_a.write_text("key=value-a\n", encoding="ascii")
    conn = open_state_db(db, require_latest_schema=True)
    try:
        _observe(conn, root, when="2026-12-15T00:00:01Z")
        unchanged = _observe(conn, root, when="2026-12-15T00:00:02Z")
        assert unchanged["unchanged_skipped"] > 0
        assert conn.execute("SELECT COUNT(*) FROM legacy_decisions").fetchone()[0] == 0

        file_a.write_text("key=value-b\n", encoding="ascii")
        edited = _observe(conn, root, when="2026-12-15T00:00:03Z", commit=SHA1_B)
        assert edited["content_edits"] == 1

        file_a.write_text("# comment\nkey=value-b\n", encoding="ascii")
        shifted = _observe(conn, root, when="2026-12-15T00:00:04Z")
        assert shifted["line_shifts"] == 1

        (root / "moved.txt").write_bytes(file_a.read_bytes())
        file_a.unlink()
        moved = _observe(conn, root, when="2026-12-15T00:00:05Z", commit=SHA1_A)
        assert moved["path_moves"] == 1

        before_remove = moved["event_id"]
        (root / "moved.txt").unlink()
        removed = _observe(conn, root, when="2026-12-15T00:00:06Z")

        conn.execute(
            "INSERT INTO master_snapshots(snapshot_id,status,db_sha256,schema_fingerprint,"
            "adapter_profile,run_hash,created_at) VALUES(1,'COMPLETE','e','schema',"
            "'derived-v1','run','2026-12-15T00:00:07Z')"
        )
        conn.execute("UPDATE active_snapshot SET snapshot_id=1,generation=1")
        incomplete = _observe(conn, None, when="2026-12-15T00:00:07Z")
        assert incomplete["removals"] == 0
        assert not any(
            row[0] == "REMOVED"
            for row in conn.execute(
                "SELECT event_kind FROM ledger_asset_events WHERE event_id=?",
                (incomplete["event_id"],),
            )
        )
    finally:
        conn.close()
    asset = _text_asset(db, tmp_path / "edited.json", cutoff=edited["event_id"])
    assert asset["provenance"]["last_content_change_commit"] == SHA1_B
    assert asset["provenance"]["original_author"] == "unknown"
    assert asset["provenance"]["original_translated_at"] is None
    asset = _text_asset(db, tmp_path / "shifted.json", cutoff=shifted["event_id"])
    assert asset["kind_payload"]["occurrence_refs"][0]["line"] == 2
    assert asset["provenance"]["last_content_change_commit"] == SHA1_B
    assert asset["provenance"]["last_path_move_commit"] is None
    asset = _text_asset(db, tmp_path / "moved.json", cutoff=moved["event_id"])
    assert asset["file_path"] == "moved.txt"
    assert asset["provenance"]["last_path_move_commit"] == SHA1_A
    present = _text_asset(db, tmp_path / "present.json", cutoff=before_remove)
    assert present["presence_state"] == "PRESENT"
    removed_asset = _text_asset(db, tmp_path / "removed.json", cutoff=removed["event_id"])
    assert removed_asset["presence_state"] == "REMOVED"
    valid_axes = {
        "EXACT_UNIQUE", "EXACT_SHARED", "CANDIDATE_AMBIGUOUS", "UNRESOLVED", "OUT_OF_PROFILE",
        "LEGACY_ANCHORED", "HOLD", "ELIGIBLE", "STAGED", "PARITY_VERIFIED", "MERGED",
        "DEPLOYED_VERIFIED", "RECONCILED", "ROLLED_BACK", "UNAUDITED", "NEEDS_REVIEW",
        "MECHANIC_AUDIT_REQUIRED", "PASS", "FLAGGED", "NOT_TESTED", "UNVERIFIED_LEGACY",
        "GIT_COMMIT_ATTRIBUTED", "PRESENT", "REMOVED",
    }
    assert all(value in valid_axes for value in removed_asset["status_axes"].values())


def test_text_ledger_dr09_export_redacts_synthetic_dialogue_payloads(tmp_path: Path):
    db = tmp_path / "state.sqlite3"
    init_state_db(db)
    root = tmp_path / "tl"
    root.mkdir()
    sentinel = "SYNTHETIC_DIALOGUE_SENTINEL_\u30c6"
    (root / "dialogue.txt").write_text(f"{sentinel}=TL_{sentinel}\n", encoding="utf-8")
    conn = open_state_db(db, require_latest_schema=True)
    try:
        _observe(conn, root, when="2026-12-15T00:00:01Z")
    finally:
        conn.close()
    output = tmp_path / "ledger.json"
    export_ledger_as_of(db, output)
    payload = output.read_bytes()
    assert sentinel.encode("utf-8") not in payload
    assert b"TL_SYNTHETIC_DIALOGUE_SENTINEL" not in payload


def test_text_ledger_ambiguous_multi_path_move_is_not_attributed(tmp_path: Path):
    db = tmp_path / "state.sqlite3"
    init_state_db(db)
    root = tmp_path / "tl"
    root.mkdir()
    _tl_file(root, "one/a.txt", "unbound=value\n")
    _tl_file(root, "two/b.txt", "unbound=value\n")
    conn = open_state_db(db, require_latest_schema=True)
    try:
        first = _observe(conn, root, when="2026-12-15T00:00:01Z")
        (root / "one/a.txt").replace(root / "one/c.txt")
        (root / "two/b.txt").replace(root / "two/d.txt")
        second = _observe(conn, root, when="2026-12-15T00:00:02Z", commit=SHA1_B)
        assert second["ambiguous_moves"] == 1
    finally:
        conn.close()
    before = _text_asset(db, tmp_path / "before.json", cutoff=first["event_id"])
    after = _text_asset(db, tmp_path / "after.json", cutoff=second["event_id"])
    assert before["asset_id"] == after["asset_id"]
    assert after["kind_payload"]["move_attribution"] == "AMBIGUOUS"
    assert after["provenance"]["last_path_move_commit"] is None


def test_approved_text_path_move_preserves_approval_and_quality_at_both_cutoffs(
    tmp_path: Path,
):
    db = tmp_path / "state.sqlite3"
    init_state_db(db)
    master = build_stage2_derived_db(tmp_path / "master.db")
    root = tmp_path / "tl"
    root.mkdir()
    conn = open_state_db(db, require_latest_schema=True)
    try:
        snapshot = ingest_master_snapshot(conn, master)
        entry_id, source_version_id, context_sha256, key_text = conn.execute(
            "SELECT se.entry_id,se.source_version_id,se.context_sha256,sv.key_text "
            "FROM snapshot_entries se JOIN entries e USING(entry_id) "
            "JOIN source_versions sv ON sv.entry_id=se.entry_id "
            "AND sv.source_version_id=se.source_version_id "
            "WHERE se.snapshot_id=? AND e.source_table='unit_profile' "
            "AND e.field_path='age' LIMIT 1",
            (snapshot.snapshot_id,),
        ).fetchone()
        _tl_file(root, "a.txt", f"{key_text}=translated\n")
        policy_sha = "f" * 64
        revision_id = create_revision(
            conn,
            entry_id=entry_id,
            source_version_id=source_version_id,
            target_text="Age value",
            origin="HUMAN",
            validator_verdict="PASS",
            validator_policy_sha256=policy_sha,
            created_at="2026-12-15T00:00:00Z",
        )
        transition_work_state(
            conn,
            entry_id=entry_id,
            source_version_id=source_version_id,
            to_state="REVIEWED",
            actor="human",
            reason="synthetic review",
            selected_revision_id=revision_id,
            context_sha256=context_sha256,
            now_utc="2026-12-15T00:00:00Z",
        )
        transition_work_state(
            conn,
            entry_id=entry_id,
            source_version_id=source_version_id,
            to_state="APPROVED",
            actor="human",
            reason="synthetic approval",
            selected_revision_id=revision_id,
            expected_context_sha256=context_sha256,
            expected_policy_sha256=policy_sha,
            approved_by="maintainer",
            approved_at="2026-12-15T00:00:01Z",
            now_utc="2026-12-15T00:00:01Z",
        )
        first = _observe(conn, root, when=None)
        (root / "a.txt").replace(root / "moved.txt")
        second = _observe(conn, root, when=None, commit=SHA1_B)
        assert second["path_moves"] == 1
    finally:
        conn.close()

    before_path = tmp_path / "before-move.json"
    after_path = tmp_path / "after-move.json"
    export_ledger_as_of(db, before_path, as_of_event_id=first["event_id"])
    export_ledger_as_of(db, after_path, as_of_event_id=second["event_id"])
    asset_id = f"text:entry:{entry_id}"
    before = next(
        asset for asset in json.loads(before_path.read_text(encoding="ascii"))["assets"]
        if asset["asset_id"] == asset_id
    )
    after = next(
        asset for asset in json.loads(after_path.read_text(encoding="ascii"))["assets"]
        if asset["asset_id"] == asset_id
    )
    for asset in (before, after):
        assert asset["status_axes"]["quality_status"] == "PASS"
        assert asset["provenance"]["mimi_approved_by"] == "maintainer"
        assert asset["provenance"]["mimi_approved_at"] == "2026-12-15T00:00:01Z"
    assert before["provenance"]["last_content_change_commit"] == SHA1_A
    assert after["provenance"]["last_content_change_commit"] == SHA1_A
    assert before["provenance"]["last_path_move_commit"] is None
    assert after["provenance"]["last_path_move_commit"] == SHA1_B
