"""Read-only PriconneRe-TL release.yml 7-Zip `.md` exclusion verifier (ADR-0015 / DR-05)."""

from __future__ import annotations

import fnmatch
import hashlib
import os
import re
import stat
from pathlib import Path, PurePosixPath
from typing import Any

from mimi.config import reject_link_components
from mimi.exit_codes import CliUsageError, WorkflowValidationError

MAX_WORKFLOW_BYTES = 1_048_576  # 1 MiB defensive cap

_PUSH_LOC_RE = re.compile(
    r"Push-Location\s+(?:-LiteralPath\s+|-Path\s+)?(?:'([^']+)'|\"([^\"]+)\"|([^\s;]+))",
    re.IGNORECASE,
)
_ARRAY_ASSIGN_RE = re.compile(
    r"\$([A-Za-z_][A-Za-z0-9_]*)\s*=\s*@\((.*?)\)",
    re.DOTALL,
)
_FUNCTION_DEF_RE = re.compile(
    r"function\s+([A-Za-z_][A-Za-z0-9_-]*)\s*\{(.*?)\n\s*\}",
    re.IGNORECASE | re.DOTALL,
)
_QUOTED_OR_BARE_TOKEN_RE = re.compile(r"'([^']*)'|\"([^\"]*)\"|([^\s,;]+)")
_SEVEN_Z_ADD_RE = re.compile(r"(?:&\s*)?7z(?:\.exe)?\s+a\b([^\n]*)", re.IGNORECASE)


def _strip_ps_comments(text: str) -> str:
    """Strip PowerShell `# ...` comments outside single/double quotes."""
    cleaned_lines: list[str] = []
    for line in text.splitlines():
        in_single = False
        in_double = False
        out: list[str] = []
        i = 0
        while i < len(line):
            ch = line[i]
            if ch == "`" and in_double and i + 1 < len(line):
                out.append(ch)
                out.append(line[i + 1])
                i += 2
                continue
            if ch == "'" and not in_double:
                in_single = not in_single
                out.append(ch)
            elif ch == '"' and not in_single:
                in_double = not in_double
                out.append(ch)
            elif ch == "#" and not in_single and not in_double:
                break
            else:
                out.append(ch)
            i += 1
        cleaned_lines.append("".join(out))
    return "\n".join(cleaned_lines)


def _resolve_workflow_path(
    tl_root: str | Path | None,
    release_workflow: str | Path | None,
) -> Path:
    if release_workflow is not None:
        return reject_link_components(Path(release_workflow))
    if tl_root is None:
        raise CliUsageError(
            "Either --tl-root or --release-workflow is required.",
            error_code="RELEASE_WORKFLOW_NOT_FOUND",
        )
    safe_root = reject_link_components(Path(tl_root))
    candidates = [safe_root / ".github" / "workflows" / "release.yml"]
    # Also support passing src/BepInEx/Translation/en/Text directly.
    for parent in safe_root.parents:
        candidate = parent / ".github" / "workflows" / "release.yml"
        if candidate not in candidates:
            candidates.append(candidate)
        if len(candidates) >= 7:
            break
    for candidate in candidates:
        safe_cand = reject_link_components(candidate)
        if safe_cand.exists():
            return safe_cand
    raise CliUsageError(
        f"release.yml workflow not found under {safe_root}.",
        error_code="RELEASE_WORKFLOW_NOT_FOUND",
        detail={"tl_root": str(safe_root)},
    )


def _extract_array_vars(stripped_ps: str) -> dict[str, list[str]]:
    arrays: dict[str, list[str]] = {}
    for match in _ARRAY_ASSIGN_RE.finditer(stripped_ps):
        var_name = match.group(1).casefold()
        body = match.group(2)
        items: list[str] = []
        for tok in _QUOTED_OR_BARE_TOKEN_RE.finditer(body):
            val = tok.group(1) if tok.group(1) is not None else (
                tok.group(2) if tok.group(2) is not None else tok.group(3)
            )
            if val is not None and val.strip():
                items.append(val.strip())
        arrays[var_name] = items
    return arrays


def _extract_7z_excludes(tokens: list[str]) -> list[str]:
    found: list[str] = []
    for token in tokens:
        low = token.casefold()
        if low.startswith(("-xr!", "-x!")):
            found.append(token)
    return found


def _parse_pack_invocations(stripped_ps: str) -> tuple[str | None, list[dict[str, Any]]]:
    arrays = _extract_array_vars(stripped_ps)
    push_match = _PUSH_LOC_RE.search(stripped_ps)
    archive_root: str | None = None
    if push_match is not None:
        raw_root = next(g for g in push_match.groups() if g is not None)
        archive_root = raw_root.replace("\\", "/").lstrip("./").rstrip("/") or "."

    # Identify helper functions that wrap `7z a` (e.g. Invoke-PackSrc).
    helper_funcs: dict[str, str] = {}
    for fn_match in _FUNCTION_DEF_RE.finditer(stripped_ps):
        fn_name = fn_match.group(1)
        fn_body = fn_match.group(2)
        if _SEVEN_Z_ADD_RE.search(fn_body):
            helper_funcs[fn_name] = fn_body

    invocations: list[dict[str, Any]] = []

    for fn_name, fn_body in helper_funcs.items():
        fn_inline_tokens = [
            tok.group(1) or tok.group(2) or tok.group(3) or ""
            for tok in _QUOTED_OR_BARE_TOKEN_RE.finditer(fn_body)
        ]
        fn_inline_excludes = _extract_7z_excludes(fn_inline_tokens)
        fn_uses_param_excludes = bool(
            re.search(r"[@$](?:Excludes|excludeArgs)\b", fn_body, re.IGNORECASE)
        )
        call_re = re.compile(
            rf"(?<!function\s)\b{re.escape(fn_name)}\b([^\n]*)",
            re.IGNORECASE,
        )
        for call_match in call_re.finditer(stripped_ps):
            args_str = call_match.group(1)
            excludes = list(fn_inline_excludes)
            if fn_uses_param_excludes:
                var_match = re.search(
                    r"-Excludes\s+\$([A-Za-z_][A-Za-z0-9_]*)", args_str, re.IGNORECASE
                )
                if var_match is not None:
                    variable = var_match.group(1).casefold()
                    excludes.extend(_extract_7z_excludes(arrays.get(variable, [])))
            invocations.append(
                {
                    "kind": f"function:{fn_name}",
                    "excludes": excludes,
                }
            )

    # Also check direct `7z a` calls outside helper function bodies.
    without_funcs = _FUNCTION_DEF_RE.sub("", stripped_ps)
    for direct_match in _SEVEN_Z_ADD_RE.finditer(without_funcs):
        args_str = direct_match.group(1)
        tokens = [
            tok.group(1) or tok.group(2) or tok.group(3) or ""
            for tok in _QUOTED_OR_BARE_TOKEN_RE.finditer(args_str)
        ]
        excludes = _extract_7z_excludes(tokens)
        for var_ref in re.findall(r"[@$]([A-Za-z_][A-Za-z0-9_]*)", args_str):
            excludes.extend(_extract_7z_excludes(arrays.get(var_ref.casefold(), [])))
        invocations.append(
            {
                "kind": "direct:7z",
                "excludes": excludes,
            }
        )

    return archive_root, invocations


def _rule_matches_path(rule: str, rel_posix: str) -> bool:
    """Evaluate 7-Zip `-xr!<pattern>` (recursive) vs `-x!<pattern>` (root-anchored)."""
    low = rule.casefold()
    if low.startswith("-xr!"):
        recursive = True
        pattern = rule[4:]
    elif low.startswith("-x!"):
        recursive = False
        pattern = rule[3:]
    else:
        return False

    norm_pat = pattern.replace("\\", "/").lstrip("./").strip()
    if not norm_pat:
        return False
    norm_rel = rel_posix.replace("\\", "/").lstrip("./")
    pat_cf = norm_pat.casefold()
    rel_cf = norm_rel.casefold()

    if not recursive:
        # Root-level / exact relative path match only: `-x!*.md` does NOT match subdirs.
        if "/" not in pat_cf and "/" in rel_cf:
            return False
        return fnmatch.fnmatchcase(rel_cf, pat_cf)

    # Recursive `-xr!<pattern>`:
    if "/" not in pat_cf:
        parts = PurePosixPath(rel_cf).parts
        return any(fnmatch.fnmatchcase(part, pat_cf) for part in parts)

    # Path-scoped recursive pattern (e.g. `BepInEx/Translation/en/*.md`):
    if fnmatch.fnmatchcase(rel_cf, pat_cf):
        return True
    parts = PurePosixPath(rel_cf).parts
    # Allow matching nested subdirectories under the pattern's parent prefix
    # (7z `-xr!dir/*.md` recursively excludes `*.md` under `dir/`).
    pat_parent = str(PurePosixPath(pat_cf).parent)
    pat_leaf = PurePosixPath(pat_cf).name
    if pat_parent not in ("", ".") and rel_cf.startswith(pat_parent + "/"):
        if fnmatch.fnmatchcase(parts[-1], pat_leaf):
            return True
    return False


def _default_target_paths(note_filename: str, companion_filename: str | None) -> list[str]:
    names = [note_filename]
    if companion_filename and companion_filename not in names:
        names.append(companion_filename)
    targets: list[str] = []
    for name in names:
        targets.append(f"BepInEx/Translation/en/Text/{name}")
        targets.append(f"BepInEx/Translation/en/Text/Home Screen/{name}")
    return sorted(set(targets))


def verify_release_md_exclusion(
    tl_root: str | Path | None = None,
    *,
    release_workflow: str | Path | None = None,
    note_filename: str = "README.md",
    companion_filename: str | None = None,
    target_paths: list[str] | None = None,
    raise_on_failure: bool = True,
) -> dict[str, Any]:
    """Read-only verification that `release.yml` excludes `.md` notes from all shipped ZIPs."""
    wf_path = _resolve_workflow_path(tl_root, release_workflow)
    try:
        st = os.lstat(wf_path)
    except FileNotFoundError as exc:
        raise CliUsageError(
            f"release.yml workflow not found: {wf_path}",
            error_code="RELEASE_WORKFLOW_NOT_FOUND",
            detail={"workflow_path": str(wf_path)},
        ) from exc
    if not stat.S_ISREG(st.st_mode):
        raise CliUsageError(
            f"release.yml workflow is not a regular file: {wf_path}",
            error_code="RELEASE_WORKFLOW_NOT_REGULAR_FILE",
            detail={"workflow_path": str(wf_path)},
        )
    if st.st_size > MAX_WORKFLOW_BYTES:
        raise WorkflowValidationError(
            f"release.yml exceeds {MAX_WORKFLOW_BYTES} bytes cap: {wf_path}",
            error_code="RELEASE_WORKFLOW_TOO_LARGE",
            detail={"workflow_path": str(wf_path), "size_bytes": st.st_size},
        )
    try:
        raw_bytes = wf_path.read_bytes()
        text = raw_bytes.decode("utf-8", errors="strict")
    except (OSError, UnicodeDecodeError) as exc:
        raise WorkflowValidationError(
            f"Cannot read release.yml as UTF-8: {exc}",
            error_code="RELEASE_WORKFLOW_UNREADABLE",
            detail={"workflow_path": str(wf_path)},
        ) from exc

    workflow_sha256 = hashlib.sha256(raw_bytes).hexdigest()
    stripped = _strip_ps_comments(text)
    archive_root, invocations = _parse_pack_invocations(stripped)
    checked_targets = (
        sorted(set(p.replace("\\", "/").lstrip("./") for p in target_paths))
        if target_paths
        else _default_target_paths(note_filename, companion_filename)
    )

    if not invocations:
        summary = {
            "workflow_path": str(wf_path.resolve()),
            "workflow_sha256": workflow_sha256,
            "archive_root": archive_root,
            "pack_invocations_checked": 0,
            "extracted_excludes": [],
            "target_paths_checked": checked_targets,
            "excluded_paths": [],
            "unexcluded_paths": checked_targets,
            "all_excluded": False,
        }
        if raise_on_failure:
            raise WorkflowValidationError(
                "Could not verify any 7z archive packaging step in release.yml.",
                error_code="RELEASE_WORKFLOW_UNVERIFIABLE",
                summary=summary,
            )
        return summary

    missing_excludes = [inv["kind"] for inv in invocations if not inv["excludes"]]
    if missing_excludes:
        summary = {
            "workflow_path": str(wf_path.resolve()),
            "workflow_sha256": workflow_sha256,
            "archive_root": archive_root,
            "pack_invocations_checked": len(invocations),
            "extracted_excludes": sorted({e for inv in invocations for e in inv["excludes"]}),
            "target_paths_checked": checked_targets,
            "excluded_paths": [],
            "unexcluded_paths": checked_targets,
            "all_excluded": False,
            "invocations_missing_excludes": missing_excludes,
        }
        if raise_on_failure:
            raise WorkflowValidationError(
                "One or more 7z archive packaging steps in release.yml omit exclusion flags.",
                error_code="RELEASE_PACK_MISSING_EXCLUDES",
                summary=summary,
            )
        return summary

    excluded_paths: list[str] = []
    unexcluded_paths: list[str] = []
    for target in checked_targets:
        # Target must be excluded by EVERY archive packaging invocation.
        covered_by_all = all(
            any(_rule_matches_path(rule, target) for rule in inv["excludes"])
            for inv in invocations
        )
        if covered_by_all:
            excluded_paths.append(target)
        else:
            unexcluded_paths.append(target)

    all_excluded = len(unexcluded_paths) == 0
    summary = {
        "workflow_path": str(wf_path.resolve()),
        "workflow_sha256": workflow_sha256,
        "archive_root": archive_root,
        "pack_invocations_checked": len(invocations),
        "extracted_excludes": sorted({e for inv in invocations for e in inv["excludes"]}),
        "target_paths_checked": checked_targets,
        "excluded_paths": excluded_paths,
        "unexcluded_paths": unexcluded_paths,
        "all_excluded": all_excluded,
    }
    if not all_excluded and raise_on_failure:
        raise WorkflowValidationError(
            "release.yml does not exclude generated `.md` folder notes from shipped game archives.",
            error_code="RELEASE_MD_EXCLUSION_MISSING",
            detail={
                "workflow_path": str(wf_path.resolve()),
                "unexcluded_paths": unexcluded_paths,
                "recommended_exclude": "-xr!*.md",
            },
            summary=summary,
        )
    return summary
