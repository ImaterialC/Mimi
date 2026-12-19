"""Fail-closed folder orientation `.md` generator with byte-for-byte human note preservation."""

from __future__ import annotations

import hashlib
import os
import re
import stat
from collections import Counter, defaultdict
from pathlib import Path, PurePosixPath, PureWindowsPath
from typing import Any

from mimi.config import ensure_within_root, reject_link_components, write_atomic_bytes
from mimi.docs.release_check import verify_release_md_exclusion
from mimi.exit_codes import CliUsageError, WorkflowValidationError
from mimi.ledger.hygiene import assert_no_forbidden_jp_text
from mimi.state.db import open_state_readonly_checkpoint
from mimi.xuat.scanner import scan_tl_root

SCHEMA_TAG = "folder-doc.v1"
MARKER_TOKEN = b"mimi:generated"
SINGLE_MARKER_LINE = b"<!-- mimi:generated:end -->"
MAX_EXISTING_NOTE_BYTES = 2 * 1024 * 1024  # 2 MiB defensive cap

_HEADER_META_RE = re.compile(
    r"^> Managed by Leave it to Mimi \| Schema: (?P<schema>[^|]+) \| "
    r"Folder: (?P<folder>[^|]+) \| Generated-SHA256: (?P<sha>[0-9a-f]{64})$",
    re.MULTILINE,
)
_SHA_PLACEHOLDER = "<GENERATED_SHA256>"


def validate_note_filename(filename: str) -> str:
    """Require a safe single-segment `.md` filename."""
    cleaned = filename.strip()
    if (
        not cleaned
        or cleaned != filename
        or "/" in cleaned
        or "\\" in cleaned
        or "\x00" in cleaned
        or ":" in cleaned
        or cleaned in (".", "..")
        or cleaned.endswith((" ", "."))
        or not cleaned.casefold().endswith(".md")
        or PureWindowsPath(cleaned).is_reserved()
    ):
        raise CliUsageError(
            f"Invalid folder note filename (must be a safe single-segment `.md` name): "
            f"{filename!r}",
            error_code="INVALID_NOTE_FILENAME",
            detail={"filename": filename},
        )
    return cleaned


def _compute_generated_sha256(generated_lf: str) -> str:
    normalized = re.sub(
        r"(Generated-SHA256: )[0-9a-f]{64}",
        rf"\1{_SHA_PLACEHOLDER}",
        generated_lf,
        count=1,
    )
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def _has_bare_cr(raw: bytes) -> bool:
    idx = raw.find(b"\r")
    while idx != -1:
        if idx + 1 >= len(raw) or raw[idx + 1 : idx + 2] != b"\n":
            return True
        idx = raw.find(b"\r", idx + 2)
    return False


def _verify_generated_header(header_lf: str, *, expected_folder: str, path: Path) -> None:
    match = _HEADER_META_RE.search(header_lf)
    if match is None:
        raise WorkflowValidationError(
            f"Existing folder note failed structural header verification: {path}",
            error_code="FOLDER_DOC_STRUCTURAL_DRIFT",
            detail={"path": str(path), "reason": "missing_or_malformed_header"},
        )
    schema = match.group("schema").strip()
    folder = match.group("folder").strip()
    recorded_sha = match.group("sha").strip()
    if schema != SCHEMA_TAG or folder != expected_folder:
        raise WorkflowValidationError(
            f"Existing folder note metadata mismatch (schema={schema!r}, folder={folder!r}, "
            f"expected={expected_folder!r}): {path}",
            error_code="FOLDER_DOC_STRUCTURAL_DRIFT",
            detail={
                "path": str(path),
                "schema": schema,
                "folder": folder,
                "expected_folder": expected_folder,
            },
        )
    actual_sha = _compute_generated_sha256(header_lf)
    if actual_sha != recorded_sha:
        raise WorkflowValidationError(
            f"Generated section of `{path}` was manually modified or corrupted; "
            "refusing to overwrite fail-closed.",
            error_code="FOLDER_DOC_STRUCTURAL_DRIFT",
            detail={
                "path": str(path),
                "expected_sha256": recorded_sha,
                "actual_sha256": actual_sha,
            },
        )


def _inspect_existing_note(
    note_path: Path,
    *,
    expected_folder: str,
    mode: str,
) -> tuple[bytes, bytes]:
    """Validate an existing `.md` note in raw binary mode and return `(marker_eol, human_tail)`."""
    try:
        st = os.lstat(note_path)
    except FileNotFoundError:
        return (SINGLE_MARKER_LINE + b"\n" if mode == "single-marker" else b""), b""
    if not stat.S_ISREG(st.st_mode):
        raise CliUsageError(
            f"Folder note path is not a regular file: {note_path}",
            error_code="FOLDER_DOC_NOT_REGULAR_FILE",
            detail={"path": str(note_path)},
        )
    if st.st_size > MAX_EXISTING_NOTE_BYTES:
        raise WorkflowValidationError(
            f"Existing folder note exceeds {MAX_EXISTING_NOTE_BYTES} bytes: {note_path}",
            error_code="FOLDER_DOC_TOO_LARGE",
            detail={"path": str(note_path), "size_bytes": st.st_size},
        )

    raw = note_path.read_bytes()
    if raw.startswith(b"\xef\xbb\xbf"):
        raise WorkflowValidationError(
            f"UTF-8 BOM is forbidden in managed folder note: {note_path}",
            error_code="FOLDER_DOC_UNSUPPORTED_BOM",
            detail={"path": str(note_path)},
        )
    if b"\x00" in raw:
        raise WorkflowValidationError(
            f"NUL byte is forbidden in managed folder note: {note_path}",
            error_code="FOLDER_DOC_FORBIDDEN_BYTES",
            detail={"path": str(note_path)},
        )
    if _has_bare_cr(raw):
        raise WorkflowValidationError(
            f"Bare CR line ending is forbidden in managed folder note: {note_path}",
            error_code="FOLDER_DOC_BARE_CR",
            detail={"path": str(note_path)},
        )
    try:
        raw.decode("utf-8", errors="strict")
    except UnicodeDecodeError as exc:
        raise WorkflowValidationError(
            f"Invalid UTF-8 in existing folder note: {note_path}",
            error_code="FOLDER_DOC_INVALID_UTF8",
            detail={"path": str(note_path), "error": str(exc)},
        ) from exc

    if mode == "companion":
        header_lf = raw.replace(b"\r\n", b"\n").decode("utf-8")
        _verify_generated_header(header_lf, expected_folder=expected_folder, path=note_path)
        return b"", b""

    # single-marker mode:
    marker_count = raw.count(MARKER_TOKEN)
    if marker_count == 0:
        raise WorkflowValidationError(
            f"Existing folder note lacks single preservation marker `{SINGLE_MARKER_LINE.decode()}`"
            f": {note_path}",
            error_code="FOLDER_DOC_MARKER_MISSING",
            detail={"path": str(note_path)},
        )
    if marker_count > 1:
        raise WorkflowValidationError(
            f"Ambiguous duplicate `{MARKER_TOKEN.decode()}` marker ({marker_count} occurrences) "
            f"in folder note: {note_path}",
            error_code="FOLDER_DOC_MARKER_AMBIGUOUS",
            detail={"path": str(note_path), "marker_count": marker_count},
        )

    token_pos = raw.find(MARKER_TOKEN)
    line_start = raw.rfind(b"\n", 0, token_pos)
    line_start = 0 if line_start == -1 else line_start + 1
    lf_pos = raw.find(b"\n", token_pos)
    if lf_pos == -1:
        line_end = len(raw)
        eol = b""
    elif lf_pos > 0 and raw[lf_pos - 1 : lf_pos] == b"\r":
        line_end = lf_pos - 1
        eol = b"\r\n"
    else:
        line_end = lf_pos
        eol = b"\n"

    marker_line_bytes = raw[line_start:line_end]
    if marker_line_bytes != SINGLE_MARKER_LINE:
        raise WorkflowValidationError(
            f"Malformed preservation marker line in folder note: {note_path}",
            error_code="FOLDER_DOC_MARKER_MALFORMED",
            detail={"path": str(note_path)},
        )

    header_raw = raw[:line_start]
    marker_and_eol = raw[line_start : line_end + len(eol)]
    human_tail = raw[line_end + len(eol) :]

    # Normalize CRLF -> LF strictly on the generated section above the marker so
    # Windows Git core.autocrlf=true does not false-fail drift checks.
    header_lf = header_raw.replace(b"\r\n", b"\n").decode("utf-8")
    _verify_generated_header(header_lf, expected_folder=expected_folder, path=note_path)
    return marker_and_eol, human_tail


def _load_folder_status_counts(
    state_db_path: Path | None,
    *,
    as_of_event_id: int | None,
) -> tuple[dict[str, dict[str, Counter[str]]], dict[str, Any]]:
    if state_db_path is None or not state_db_path.exists():
        return {}, {}
    counts: dict[str, dict[str, Counter[str]]] = defaultdict(
        lambda: {
            "mapping_status": Counter(),
            "migration_status": Counter(),
            "quality_status": Counter(),
            "runtime_status": Counter(),
            "provenance_status": Counter(),
        }
    )
    meta: dict[str, Any] = {}
    with open_state_readonly_checkpoint(state_db_path) as conn:
        max_ev_row = conn.execute("SELECT COALESCE(MAX(event_id), 0) FROM state_events").fetchone()
        max_ev = int(max_ev_row[0]) if max_ev_row else 0
        cutoff = max_ev if as_of_event_id is None else as_of_event_id
        if cutoff < 0 or cutoff > max_ev:
            raise CliUsageError(
                f"as_of_event_id {cutoff} is out of range (max={max_ev}).",
                error_code="LEDGER_CUTOFF_OUT_OF_RANGE",
                detail={"as_of_event_id": cutoff, "max_event_id": max_ev},
            )
        meta["as_of_event_id"] = cutoff
        rows = conn.execute(
            """
            WITH ranked AS (
                SELECT
                    folder_path,
                    presence_state,
                    mapping_status,
                    migration_status,
                    quality_status,
                    runtime_status,
                    provenance_status,
                    ROW_NUMBER() OVER (
                        PARTITION BY asset_id
                        ORDER BY event_id DESC, asset_event_id DESC
                    ) AS rn
                FROM ledger_asset_events
                WHERE asset_kind = 'text' AND event_id <= ?
            )
            SELECT
                COALESCE(folder_path, '.'),
                mapping_status,
                migration_status,
                quality_status,
                runtime_status,
                provenance_status
            FROM ranked
            WHERE rn = 1 AND presence_state = 'PRESENT'
            """,
            (cutoff,),
        ).fetchall()
        for folder, m_st, mig_st, q_st, r_st, p_st in rows:
            bucket = counts[str(folder)]
            bucket["mapping_status"][str(m_st)] += 1
            bucket["migration_status"][str(mig_st)] += 1
            bucket["quality_status"][str(q_st)] += 1
            bucket["runtime_status"][str(r_st)] += 1
            bucket["provenance_status"][str(p_st)] += 1
    return counts, meta


def _render_generated_section(
    *,
    folder_label: str,
    streams: list[dict[str, Any]],
    status_axes: dict[str, Counter[str]] | None,
    companion_link: str | None,
    release_excluded: bool | None,
    ledger_meta: dict[str, Any],
) -> str:
    total_lines = sum(int(s["line_count"]) for s in streams)
    total_entries = sum(len(s["entries"]) for s in streams)
    total_rules = sum(len(s["regex_rules"]) for s in streams)
    has_rules = total_rules > 0

    lines: list[str] = [
        f"# Folder Orientation: {folder_label}",
        "",
        f"> Managed by Leave it to Mimi | Schema: {SCHEMA_TAG} | Folder: {folder_label} | "
        f"Generated-SHA256: {_SHA_PLACEHOLDER}",
        "",
        "## Inventory Summary",
        "",
        f"- Streams: `{len(streams)}`",
        f"- Physical lines: `{total_lines}`",
        f"- Literal entries: `{total_entries}`",
        f"- Regex/splitter rules: `{total_rules}`",
    ]
    if ledger_meta.get("as_of_event_id") is not None:
        lines.append(f"- Ledger cutoff event_id: `{ledger_meta['as_of_event_id']}`")
    if release_excluded is True:
        lines.append("- Release archive exclusion (`release.yml`): `VERIFIED_EXCLUDED`")
    elif release_excluded is False:
        lines.append("- Release archive exclusion (`release.yml`): `NOT_EXCLUDED`")
    else:
        lines.append("- Release archive exclusion (`release.yml`): `UNVERIFIED`")
    if has_rules:
        lines.append(
            "- Stewardship note: contains `r:`/`sr:` rules; keep `LEGACY_ANCHORED` "
            "pending M3/C3 parity verification."
        )
    if companion_link is not None:
        lines.append(f"- Human-authored notes: [{companion_link}]({companion_link})")

    if status_axes and any(status_axes.values()):
        lines.extend(["", "## Orthogonal Status Axes", ""])
        for axis in (
            "mapping_status",
            "migration_status",
            "quality_status",
            "runtime_status",
            "provenance_status",
        ):
            axis_counts = status_axes.get(axis)
            if axis_counts:
                rendered = ", ".join(
                    f"`{k}`={v}" for k, v in sorted(axis_counts.items())
                )
                lines.append(f"- `{axis}`: {rendered}")

    lines.extend(
        [
            "",
            "## Tracked Streams",
            "",
            "| Stream | Lines | Entries | Rules | SHA-256 (12) |",
            "| :--- | ---: | ---: | ---: | :--- |",
        ]
    )
    for stream in sorted(streams, key=lambda item: str(item["rel_path"])):
        rel = str(stream["rel_path"])
        leaf = PurePosixPath(rel).name if "!/" not in rel else rel
        sha12 = str(stream["file_sha256"])[:12]
        lines.append(
            f"| `{leaf}` | {int(stream['line_count'])} | {len(stream['entries'])} | "
            f"{len(stream['regex_rules'])} | `{sha12}` |"
        )
    lines.append("")
    template = "\n".join(lines)
    digest = _compute_generated_sha256(template)
    return template.replace(_SHA_PLACEHOLDER, digest, 1)


def generate_folder_docs(
    *,
    tl_root: str | Path,
    output_dir: str | Path,
    mode: str = "single-marker",
    note_filename: str = "README.md",
    companion_filename: str = "NOTES.md",
    state_db_path: str | Path | None = None,
    as_of_event_id: int | None = None,
    release_workflow: str | Path | None = None,
    require_release_exclusion: bool = False,
    dry_run: bool = False,
) -> tuple[dict[str, Any], list[dict[str, Any]], dict[str, Any]]:
    """Generate or update fail-closed folder orientation `.md` notes."""
    if mode not in ("single-marker", "companion"):
        raise CliUsageError(
            f"Unsupported folder docs mode: {mode!r}",
            error_code="INVALID_DOCS_MODE",
        )
    safe_note_name = validate_note_filename(note_filename)
    safe_companion_name = (
        validate_note_filename(companion_filename) if mode == "companion" else None
    )
    if safe_companion_name and safe_companion_name.casefold() == safe_note_name.casefold():
        raise CliUsageError(
            "companion_filename must differ from note_filename.",
            error_code="INVALID_NOTE_FILENAME",
        )

    safe_tl_root = reject_link_components(Path(tl_root)).resolve()
    safe_out_dir = reject_link_components(Path(output_dir))
    safe_out_resolved = safe_out_dir.resolve()
    writing_inside_tl = safe_out_resolved.is_relative_to(safe_tl_root)

    warnings: list[dict[str, Any]] = []
    release_excluded: bool | None = None
    release_report: dict[str, Any] | None = None
    enforce_release = bool(require_release_exclusion or writing_inside_tl)

    try:
        release_report = verify_release_md_exclusion(
            tl_root=safe_tl_root,
            release_workflow=release_workflow,
            note_filename=safe_note_name,
            companion_filename=safe_companion_name,
            raise_on_failure=enforce_release,
        )
        release_excluded = bool(release_report["all_excluded"])
        if not release_excluded:
            warnings.append(
                {
                    "code": "RELEASE_MD_EXCLUSION_MISSING",
                    "message": (
                        "release.yml does not exclude `.md` notes from shipped game archives "
                        "(allowed only for staging outside --tl-root)."
                    ),
                    "detail": {"unexcluded_paths": release_report["unexcluded_paths"]},
                }
            )
    except CliUsageError as exc:
        if enforce_release:
            raise
        warnings.append(
            {
                "code": "RELEASE_WORKFLOW_UNVERIFIED",
                "message": str(exc),
                "detail": exc.detail,
            }
        )

    scan = scan_tl_root(safe_tl_root, allow_empty=True)
    by_folder: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for pf in scan.files:
        rel = str(pf["rel_path"])
        outer_rel = rel.split("!/", 1)[0]
        parent = str(PurePosixPath(outer_rel).parent)
        folder_key = "." if parent in ("", ".") else parent
        by_folder[folder_key].append(pf)

    status_by_folder, ledger_meta = _load_folder_status_counts(
        Path(state_db_path) if state_db_path is not None else None,
        as_of_event_id=as_of_event_id,
    )

    written_files: list[dict[str, Any]] = []
    planned_writes: list[tuple[Path, bytes, dict[str, Any]]] = []

    for folder_key in sorted(by_folder):
        target_dir = safe_out_dir if folder_key == "." else (safe_out_dir / Path(folder_key))
        safe_target_dir = ensure_within_root(target_dir, safe_out_dir)
        note_path = ensure_within_root(safe_target_dir / safe_note_name, safe_out_dir)

        companion_link: str | None = None
        if safe_companion_name is not None:
            comp_path = ensure_within_root(safe_target_dir / safe_companion_name, safe_out_dir)
            if comp_path.exists():
                companion_link = safe_companion_name

        marker_and_eol, human_tail = _inspect_existing_note(
            note_path,
            expected_folder=folder_key,
            mode=mode,
        )
        generated_text = _render_generated_section(
            folder_label=folder_key,
            streams=by_folder[folder_key],
            status_axes=status_by_folder.get(folder_key),
            companion_link=companion_link,
            release_excluded=release_excluded,
            ledger_meta=ledger_meta,
        )
        assert_no_forbidden_jp_text(generated_text, context=f"folder_doc:{folder_key}")

        generated_bytes = generated_text.encode("utf-8")
        if mode == "single-marker":
            final_bytes = generated_bytes + marker_and_eol + human_tail
        else:
            final_bytes = generated_bytes

        rec = {
            "folder": folder_key,
            "path": str(note_path),
            "mode": mode,
            "human_tail_bytes": len(human_tail),
            "sha256": hashlib.sha256(final_bytes).hexdigest(),
        }
        planned_writes.append((note_path, final_bytes, rec))

    if not dry_run:
        for note_path, final_bytes, rec in planned_writes:
            write_atomic_bytes(note_path, final_bytes)
            written_files.append(rec)
    else:
        written_files = [rec for _, _, rec in planned_writes]

    summary = {
        "mode": mode,
        "dry_run": dry_run,
        "note_filename": safe_note_name,
        "companion_filename": safe_companion_name,
        "folders_processed": len(written_files),
        "release_excluded": release_excluded,
        "files": written_files,
    }
    artifacts = {
        "output_dir": str(safe_out_resolved),
    }
    if release_report is not None:
        artifacts["release_workflow"] = release_report["workflow_path"]
    return summary, warnings, artifacts
