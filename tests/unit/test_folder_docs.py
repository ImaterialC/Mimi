"""Fail-closed folder orientation generation and release archive guards."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import pytest

from mimi.docs.folder_notes import generate_folder_docs
from mimi.docs.release_check import verify_release_md_exclusion
from mimi.exit_codes import PathSafetyError, WorkflowValidationError


def _roots(tmp_path: Path) -> tuple[Path, Path]:
    tl = tmp_path / "tl"
    tl.mkdir(parents=True)
    (tl / "items.txt").write_text("item=translated\n", encoding="ascii")
    out = tmp_path / "docs"
    return tl, out


def test_single_marker_preserves_human_tail_bytes_for_line_endings_and_unicode(tmp_path: Path):
    for eol in (b"\n", b"\r\n"):
        tl, out = _roots(tmp_path / eol.hex())
        generate_folder_docs(tl_root=tl, output_dir=out)
        note = out / "README.md"
        raw = note.read_bytes()
        marker = b"<!-- mimi:generated:end -->\n".replace(b"\n", eol)
        raw = raw.replace(b"<!-- mimi:generated:end -->\n", marker)
        note.write_bytes(raw)
        assert raw.endswith(marker)
        tail = b"Human note  \nUnicode: \xe2\x98\x83\r\n"
        note.write_bytes(raw + tail)
        generate_folder_docs(tl_root=tl, output_dir=out)
        assert note.read_bytes().endswith(marker + tail)


def test_crlf_generated_header_is_tolerated_without_false_drift(tmp_path: Path):
    tl, out = _roots(tmp_path)
    generate_folder_docs(tl_root=tl, output_dir=out)
    note = out / "README.md"
    raw = note.read_bytes()
    marker_at = raw.index(b"<!-- mimi:generated:end -->")
    header = raw[:marker_at].replace(b"\n", b"\r\n")
    note.write_bytes(header + raw[marker_at:])
    generate_folder_docs(tl_root=tl, output_dir=out)
    assert note.read_bytes().startswith(b"# Folder Orientation")


@pytest.mark.parametrize(
    ("payload", "error_code"),
    [
        (b"\xef\xbb\xbf", "FOLDER_DOC_UNSUPPORTED_BOM"),
        (b"\x00", "FOLDER_DOC_FORBIDDEN_BYTES"),
        (b"bare\rcr", "FOLDER_DOC_BARE_CR"),
        (b"\xff", "FOLDER_DOC_INVALID_UTF8"),
        (b"no marker", "FOLDER_DOC_MARKER_MISSING"),
        (
            b"<!-- mimi:generated:end -->\n<!-- mimi:generated:end -->",
            "FOLDER_DOC_MARKER_AMBIGUOUS",
        ),
    ],
)
def test_existing_notes_fail_closed_on_unsafe_bytes_or_markers(
    tmp_path: Path, payload: bytes, error_code: str
):
    tl, out = _roots(tmp_path)
    out.mkdir()
    (out / "README.md").write_bytes(payload)
    with pytest.raises(WorkflowValidationError) as exc_info:
        generate_folder_docs(tl_root=tl, output_dir=out)
    assert exc_info.value.error_code == error_code


def test_tampered_header_and_moved_folder_fail_closed(tmp_path: Path):
    tl, out = _roots(tmp_path)
    generate_folder_docs(tl_root=tl, output_dir=out)
    note = out / "README.md"
    note.write_bytes(note.read_bytes().replace(b"Inventory Summary", b"Changed Summary", 1))
    with pytest.raises(WorkflowValidationError, match="manually modified"):
        generate_folder_docs(tl_root=tl, output_dir=out)

    note.unlink()
    generate_folder_docs(tl_root=tl, output_dir=out)
    moved = out / "nested"
    moved.mkdir()
    (moved / "README.md").write_bytes(note.read_bytes())
    (tl / "nested").mkdir()
    (tl / "nested" / "more.txt").write_text("x=y\n", encoding="ascii")
    with pytest.raises(WorkflowValidationError):
        generate_folder_docs(tl_root=tl, output_dir=out)

    note.unlink(missing_ok=True)


def test_symlink_readme_fails_closed_with_path_safety_error(tmp_path: Path):
    tl, out = _roots(tmp_path)
    out.mkdir()
    target = tmp_path / "target.md"
    target.write_bytes(b"safe")
    link = out / "README.md"
    try:
        link.symlink_to(target)
    except OSError as exc:
        pytest.skip(f"symlinks are unavailable: {exc}")
    with pytest.raises(PathSafetyError) as exc_info:
        generate_folder_docs(tl_root=tl, output_dir=out)
    assert exc_info.value.error_code == "REPARSE_OR_SYMLINK_FORBIDDEN"


def test_companion_mode_keeps_human_owned_companion_untouched(tmp_path: Path):
    tl, out = _roots(tmp_path)
    out.mkdir()
    notes = out / "NOTES.md"
    original = b"Human owned\r\n  tail  \n"
    notes.write_bytes(original)
    generate_folder_docs(tl_root=tl, output_dir=out, mode="companion")
    assert notes.read_bytes() == original
    assert (out / "README.md").is_file()


@pytest.mark.parametrize("path_fragment", [chr(0x30C6), r"\u30c6"])
def test_dr09_zero_jp_guard_rejects_raw_and_escaped_payload(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, path_fragment: str
):
    tl = tmp_path / "tl"
    tl.mkdir()
    synthetic = {
        "rel_path": f"{path_fragment}.txt",
        "line_count": 1,
        "entries": [],
        "regex_rules": [],
        "file_sha256": "a" * 64,
    }
    monkeypatch.setattr(
        "mimi.docs.folder_notes.scan_tl_root",
        lambda *_args, **_kwargs: SimpleNamespace(files=[synthetic]),
    )
    with pytest.raises(WorkflowValidationError) as exc_info:
        generate_folder_docs(tl_root=tl, output_dir=tmp_path / "docs")
    assert exc_info.value.error_code == "DR09_FORBIDDEN_PAYLOAD"


@pytest.mark.parametrize(
    ("calls", "expected"),
    [
        ("7z a one.7z .", False),
        ("7z a one.7z . -xr!*.md", True),
        ("7z a one.7z . -xr!BepInEx/Translation/en/Text/*.md", True),
        ("7z a one.7z . -x!*.md", False),
        ("7z a one.7z . -xr!*.md\n7z a two.7z .", False),
        ("# 7z a one.7z . -xr!*.md\n7z a one.7z .", False),
    ],
)
def test_release_verifier_requires_every_recursive_7zip_call_to_exclude_markdown(
    tmp_path: Path, calls: str, expected: bool
):
    workflow = tmp_path / "release.yml"
    workflow.write_text(
        "Push-Location 'BepInEx/Translation/en/Text'\n" + calls + "\n",
        encoding="ascii",
    )
    report = verify_release_md_exclusion(
        release_workflow=workflow,
        raise_on_failure=False,
    )
    assert report["all_excluded"] is expected
