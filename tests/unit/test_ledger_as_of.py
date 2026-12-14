"""Synthetic event-time ledger tests using temporary state databases only."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from mimi.exit_codes import CliUsageError, WorkflowValidationError
from mimi.ledger.exporter import export_ledger_as_of
from mimi.ledger.recorder import import_texture_records
from mimi.state.db import init_state_db, open_state_db

SHA1_A = "a" * 40
SHA1_B = "b" * 40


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
