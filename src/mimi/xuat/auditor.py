"""Read-only inventory. Lookup signals cannot certify rendered output."""

import hashlib
import json
import sqlite3
from collections import Counter, defaultdict
from contextlib import closing, contextmanager
from dataclasses import replace
from pathlib import Path

from mimi.config import reject_link_components
from mimi.exit_codes import CliUsageError
from mimi.state.db import LATEST_SCHEMA_VERSION
from mimi.xuat.indexer import resolve_complete_snapshot
from mimi.xuat.lookup_forms import compute_whitespace_forms
from mimi.xuat.regex_rules import compile_external_regex_rule, evaluate_external_regexes_detailed
from mimi.xuat.scanner import scan_tl_root


def _checkpoint(path):
    stamp = []
    for suffix in ("-wal", "-journal", "-shm", ""):
        file = reject_link_components(Path(str(path) + suffix))
        try:
            st = file.stat()
        except FileNotFoundError:
            if not suffix:
                raise CliUsageError(
                    "State DB is missing.", error_code="AUDIT_STATE_MISSING"
                ) from None
            stamp.append(None)
            continue
        if not file.is_file() or (suffix in ("-wal", "-journal") and st.st_size):
            raise CliUsageError(
                "Audit needs a checkpointed State DB. Close writers first. "
                "WAL or journal may contain committed data.",
                error_code="AUDIT_UNSAFE_SIDECAR",
            )
        stamp.append((st.st_ino, st.st_size, st.st_mtime_ns))
    return stamp


@contextmanager
def audit_connection(db):
    """Only read quiescent checkpoints. Ordinary SQLite mode=ro may create WAL sidecars."""
    path = reject_link_components(Path(db))
    before = _checkpoint(path)
    try:
        with closing(
            sqlite3.connect(
                path.resolve(strict=True).as_uri() + "?mode=ro&immutable=1",
                uri=True,
                isolation_level=None,
            )
        ) as conn:
            conn.execute("PRAGMA query_only=ON")
            conn.execute("BEGIN")
            if conn.execute(
                "SELECT value FROM schema_meta WHERE key='schema_version'"
            ).fetchone() != (LATEST_SCHEMA_VERSION,):
                raise CliUsageError(
                    "Upgrade State DB separately.", error_code="STATE_DB_MIGRATION_REQUIRED"
                )
            yield conn
    except sqlite3.DatabaseError as exc:
        raise CliUsageError(
            "Cannot read checkpointed State DB.", error_code="AUDIT_STATE_INVALID"
        ) from exc
    if before != _checkpoint(path):
        raise CliUsageError("State DB changed during audit.", error_code="AUDIT_STATE_CHANGED")


def _manifest(files, key):
    pairs = sorted((f["rel_path"], f[key]) for f in files)
    return hashlib.sha256(json.dumps(pairs, separators=(",", ":")).encode()).hexdigest()


def audit(db, tl_root, snapshot_id=None, configured_output=None):
    with audit_connection(db) as conn:
        sid = resolve_complete_snapshot(conn, snapshot_id, action_label="audited")
        keys = defaultdict(list)
        for key, table in conn.execute(
            """
             SELECT sv.key_text,e.source_table FROM snapshot_entries se
             JOIN source_versions sv USING(entry_id,source_version_id)
             JOIN entries e USING(entry_id) WHERE se.snapshot_id=?""",
            (sid,),
        ):
            keys[key].append(table)
    scan = scan_tl_root(tl_root, configured_output=configured_output, allow_empty=True)
    issues = Counter(a["code"] for a in scan.summary.anomalies if a["code"] != "REGEX_DIRECTIVE")
    db_forms = {key: compute_whitespace_forms(key) for key in keys}
    tokens = {
        value
        for form in db_forms.values()
        for value in (form.exact, form.trimmed, form.ws_collapsed, form.trimmed_ws_collapsed)
    }
    literals = set()
    aliases = set()
    trimmed = defaultdict(set)
    rules = []
    seen = set()
    lines = Counter()
    for file in scan.files:
        path = file["rel_path"]
        lines["total"] += file["line_count"]
        lines["blank"] += file["blank_lines"]
        if path.casefold().endswith(".font.txt"):
            issues["ANCHORED_FONT_STREAM"] += 1
        tables = set()
        for entry in file["entries"]:
            key = entry["decoded_key"]
            lines["literal"] += 1
            lookup = (key, entry["form_trimmed"], entry["form_trimmed_ws_collapsed"])
            if entry["scope_json"] or entry["has_encoding_hazard"]:
                issues["INDETERMINATE_LITERAL"] += 1
            else:
                literals.add(key)
                aliases.update(lookup)
            trimmed[entry["form_trimmed_ws_collapsed"]].add((key, entry["decoded_value"]))
            if key in keys:
                tables.update(keys[key])
                lines["exact_unique" if len(keys[key]) == 1 else "exact_shared"] += 1
            elif any(token in tokens for token in lookup):
                lines["whitespace_only"] += 1
            else:
                lines["no_literal_link"] += 1
        if len(tables) > 1:
            issues["MIXED_TABLE_STREAM"] += 1
        for raw in file["regex_rules"]:
            splitter = raw["rule_kind"] == "SPLITTER_REGEX"
            lines["sr" if splitter else "r"] += 1
            rule = compile_external_regex_rule(
                rule_id=len(rules),
                rel_path=path,
                **{
                    k: raw[k]
                    for k in (
                        "line_no",
                        "rule_kind",
                        "decoded_key",
                        "decoded_value",
                        "scope_json",
                        "has_encoding_hazard",
                    )
                },
            )
            if splitter and rule.pattern:
                # The shipped fork adds textual anchors, without grouping alternatives.
                pat = rule.pattern
                pat = pat if pat.startswith("^") else "^" + pat
                pat = pat if pat.endswith("$") else pat + "$"
                rule = replace(rule, pattern=pat)
            identity = (rule.rule_kind, rule.pattern, rule.scope_json)
            if not rule.verifiable or rule.has_encoding_hazard or rule.scope_json:
                issues["UNVERIFIED_RULE"] += 1
            elif identity in seen:
                issues["DUPLICATE_RULE"] += 1
            else:
                rules.append(rule)
                seen.add(identity)
    issues["TRIMMED_CONFLICT"] = sum(
        len({k for k, _ in group}) > 1 and len({v for _, v in group}) > 1
        for group in trimmed.values()
    )
    lines["directives"] = scan.summary.directive_lines
    lines["other"] = lines["total"] - sum(
        lines[k] for k in ("blank", "literal", "r", "sr", "directives")
    )
    channels = dict.fromkeys(
        ("literal", "whitespace", "r_fallback", "sr_candidate", "no_signal"), 0
    )
    distinct = Counter(channels)
    instances = Counter(channels)
    pending = []
    for key in sorted(keys):
        forms = db_forms[key]
        if key in literals:
            channel = "literal"
        elif any(
            x in aliases
            for x in (key, forms.trimmed, forms.ws_collapsed, forms.trimmed_ws_collapsed)
        ):
            channel = "whitespace"
        else:
            pending.append(forms)
            continue
        distinct[channel] += 1
        instances[channel] += len(keys[key])
    result = evaluate_external_regexes_detailed(rules, pending)
    issues["RULE_EVALUATION_INDETERMINATE"] += len(result.unverifiable)
    hits = defaultdict(Counter)
    for rule in rules:
        for i, matched in result.matches.get(rule.rule_id, {}).items():
            if "exact" in matched:
                hits[i][rule.rule_kind] += 1
    for i, forms in enumerate(pending):
        signals = hits.get(i, {})
        channel = (
            "r_fallback"
            if "REGEX" in signals
            else "sr_candidate"
            if "SPLITTER_REGEX" in signals
            else "no_signal"
        )
        distinct[channel] += 1
        instances[channel] += len(keys[forms.exact])
        if sum(signals.values()) > 1:
            issues["MULTIPLE_RULE_CANDIDATES"] += 1
    return {
        "snapshot_id": sid,
        "streams": len(scan.files),
        "lines": dict(lines),
        "distinct_db_strings": dict(distinct, total=sum(distinct.values())),
        "field_instances": dict(instances, total=sum(instances.values())),
        "anomalies": dict(issues),
        "partitions": scan.partitions,
        "ignored": scan.summary.files_ignored,
        "ordering": "ZIP before TXT, descending uppercase path approximation",
        "runtime_status": "NOT_TESTED",
        "hashes": {
            "git_blob": None,
            "checkout_stream_manifest_sha256": _manifest(scan.files, "file_sha256"),
            "decoded_stream_manifest_sha256": _manifest(scan.files, "decoded_sha256"),
        },
    }
