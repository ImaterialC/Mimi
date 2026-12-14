"""Workflow config loading, filtered glossary matching, and policy digesting."""

from __future__ import annotations

import hashlib
import importlib.resources
import json
import re
from pathlib import Path
from typing import Any

from mimi.config import load_json_config, reject_link_components
from mimi.exit_codes import CorruptConfigError

CONFIG_NAMES = ("routing_rules.json", "glossary.json", "aliases.json")
VALIDATOR_CODE_VERSION = "m1-validator-2"


def _reject_pairs(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate JSON key: {key}")
        result[key] = value
    return result


def _reject_constant(value: str) -> None:
    raise ValueError(f"Non-finite JSON constant: {value}")


def require_positive_int(value: Any, *, field_name: str) -> int:
    """Require an exact positive integer (excluding bool, float, and str)."""
    if type(value) is not int or value <= 0:
        raise CorruptConfigError(
            f"Workflow config field `{field_name}` must be a positive integer.",
            error_code="WORKFLOW_CONFIG_SCHEMA_INVALID",
            detail={"field": field_name, "value_type": type(value).__name__},
        )
    return value


UI_CONTEXT_FIELDS = (
    "build",
    "component",
    "font",
    "scale",
    "resolution",
    "resizer_state",
    "effective_version",
)
UI_EVIDENCE_FIELDS = (
    *UI_CONTEXT_FIELDS,
    "evidence_ref",
    "reviewer",
    "verified",
    "limit",
)
_UI_EVIDENCE_ALLOWED_KEYS = frozenset(UI_EVIDENCE_FIELDS)
_UI_EVIDENCE_STRING_FIELDS = frozenset(
    key for key in UI_EVIDENCE_FIELDS if key not in ("verified", "limit")
)


def _validate_ui_evidence(evidence: Any, *, field_prefix: str) -> None:
    """Fail closed on malformed `ui_evidence` objects, unknown keys, or wrong field types."""
    if not isinstance(evidence, dict):
        raise CorruptConfigError(
            f"Workflow config field `{field_prefix}` must be an object.",
            error_code="WORKFLOW_CONFIG_SCHEMA_INVALID",
            detail={"field": field_prefix, "value_type": type(evidence).__name__},
        )
    unknown_keys = sorted(set(evidence) - _UI_EVIDENCE_ALLOWED_KEYS)
    if unknown_keys:
        raise CorruptConfigError(
            f"Workflow config field `{field_prefix}` contains unknown key(s): "
            f"{', '.join(unknown_keys)}.",
            error_code="WORKFLOW_CONFIG_SCHEMA_INVALID",
            detail={"field": field_prefix, "unknown_keys": unknown_keys},
        )
    if "limit" in evidence:
        require_positive_int(evidence["limit"], field_name=f"{field_prefix}.limit")
    if "verified" in evidence and type(evidence["verified"]) is not bool:
        raise CorruptConfigError(
            f"Workflow config field `{field_prefix}.verified` must be a boolean.",
            error_code="WORKFLOW_CONFIG_SCHEMA_INVALID",
            detail={
                "field": f"{field_prefix}.verified",
                "value_type": type(evidence["verified"]).__name__,
            },
        )
    for key in sorted(_UI_EVIDENCE_STRING_FIELDS):
        if key in evidence and not isinstance(evidence[key], str):
            raise CorruptConfigError(
                f"Workflow config field `{field_prefix}.{key}` must be a string.",
                error_code="WORKFLOW_CONFIG_SCHEMA_INVALID",
                detail={
                    "field": f"{field_prefix}.{key}",
                    "value_type": type(evidence[key]).__name__,
                },
            )


def validate_routing_budgets(rules: dict[str, Any]) -> None:
    """Validate default, table-level, and rule-level budgets and `ui_evidence` schemas."""
    if "default_min_ui_char_budget" in rules:
        require_positive_int(
            rules["default_min_ui_char_budget"],
            field_name="default_min_ui_char_budget",
        )
    tables = rules.get("tables", {})
    if not isinstance(tables, dict):
        raise CorruptConfigError(
            "Workflow config field `tables` must be an object.",
            error_code="WORKFLOW_CONFIG_SCHEMA_INVALID",
            detail={"field": "tables"},
        )
    for table_name, table_cfg in tables.items():
        if not isinstance(table_cfg, dict):
            raise CorruptConfigError(
                f"Workflow config table entry `{table_name}` must be an object.",
                error_code="WORKFLOW_CONFIG_SCHEMA_INVALID",
                detail={"field": f"tables.{table_name}"},
            )
        if "min_ui_char_budget" in table_cfg:
            require_positive_int(
                table_cfg["min_ui_char_budget"],
                field_name=f"tables.{table_name}.min_ui_char_budget",
            )
        if "ui_evidence" in table_cfg:
            _validate_ui_evidence(
                table_cfg["ui_evidence"],
                field_prefix=f"tables.{table_name}.ui_evidence",
            )
    rule_list = rules.get("rules", [])
    if not isinstance(rule_list, list):
        raise CorruptConfigError(
            "Workflow config field `rules` must be an array.",
            error_code="WORKFLOW_CONFIG_SCHEMA_INVALID",
            detail={"field": "rules"},
        )
    for idx, rule in enumerate(rule_list):
        if not isinstance(rule, dict):
            raise CorruptConfigError(
                f"Workflow config rule at index {idx} must be an object.",
                error_code="WORKFLOW_CONFIG_SCHEMA_INVALID",
                detail={"field": f"rules[{idx}]"},
            )
        if "min_ui_char_budget" in rule:
            require_positive_int(
                rule["min_ui_char_budget"],
                field_name=f"rules[{idx}].min_ui_char_budget",
            )
        if "ui_evidence" in rule:
            _validate_ui_evidence(
                rule["ui_evidence"],
                field_prefix=f"rules[{idx}].ui_evidence",
            )


def load_workflow_configs(
    config_dir: Path | None = None, *, quarantine_dir: Path | None = None
) -> dict[str, dict[str, Any]]:
    """Load validated workflow JSON from an override directory or package resources."""
    configs: dict[str, dict[str, Any]] = {}
    for filename in CONFIG_NAMES:
        if config_dir is not None:
            root = reject_link_components(config_dir)
            path = reject_link_components(root / filename)
            value = load_json_config(path, quarantine_dir=quarantine_dir, in_place_quarantine=False)
        else:
            resource = importlib.resources.files("mimi.workflow.config").joinpath(filename)
            try:
                raw = resource.read_text(encoding="utf-8")
                value = json.loads(
                    raw,
                    object_pairs_hook=_reject_pairs,
                    parse_constant=_reject_constant,
                )
            except (OSError, UnicodeError, json.JSONDecodeError, ValueError) as exc:
                raise CorruptConfigError(
                    f"Invalid packaged workflow config {filename}: {exc}",
                    error_code="WORKFLOW_CONFIG_INVALID",
                    detail={"config": filename},
                ) from exc
            if not isinstance(value, dict):
                raise CorruptConfigError(
                    f"Workflow config root must be an object: {filename}",
                    error_code="WORKFLOW_CONFIG_TYPE",
                )
        if not isinstance(value, dict):
            raise CorruptConfigError(
                f"Workflow config root must be an object: {filename}",
                error_code="WORKFLOW_CONFIG_TYPE",
            )
        expected_types = {
            "routing_rules.json": dict,
            "glossary.json": dict,
            "aliases.json": dict,
        }
        if not isinstance(value, expected_types[filename]):
            raise CorruptConfigError(
                f"Workflow config has an invalid top-level type: {filename}",
                error_code="WORKFLOW_CONFIG_TYPE",
            )
        required = {
            "routing_rules.json": {
                "policy_version": str,
                "default_min_ui_char_budget": int,
                "tables": dict,
                "rules": list,
                "gate4_allowlist": dict,
            },
            "glossary.json": {
                "locked_terms": list,
                "advisory_terms": list,
                "magnitude_tiers": list,
                "unit_synonyms": dict,
            },
            "aliases.json": {"voice_cards": list, "sibling_mappings": list},
        }[filename]
        if any(
            key not in value
            or (type(value[key]) is not int if kind is int else not isinstance(value[key], kind))
            for key, kind in required.items()
        ):
            raise CorruptConfigError(
                f"Workflow config is missing required properties: {filename}",
                error_code="WORKFLOW_CONFIG_SCHEMA_INVALID",
            )
        if filename == "routing_rules.json":
            validate_routing_budgets(value)
        configs[filename.removesuffix(".json")] = value
    return configs


def validator_policy_sha256(configs: dict[str, dict[str, Any]]) -> str:
    """Hash only deterministic gate-affecting policy fields."""
    rules = configs["routing_rules"]
    validate_routing_budgets(rules)
    glossary = configs["glossary"]

    def project(row, fields):
        return {key: row[key] for key in fields if key in row}

    def gate_rule(rule):
        selected = project(
            rule,
            (
                "source_table",
                "field_path",
                "routing_scope",
                "numeric_policy",
                "magnitude_policy",
                "min_ui_char_budget",
            ),
        )
        evidence = rule.get("ui_evidence")
        if isinstance(evidence, dict):
            selected["ui_evidence"] = project(evidence, UI_EVIDENCE_FIELDS)
        return selected

    defaults = project(
        rules,
        ("default_numeric_policy", "default_magnitude_policy", "default_min_ui_char_budget"),
    )
    defaults.setdefault("default_min_ui_char_budget", 120)
    policy = {
        "validator_code_version": rules.get("validator_code_version", VALIDATOR_CODE_VERSION),
        "gate4_allowlist": project(rules.get("gate4_allowlist", {}), ("codepoints", "tokens")),
        "defaults": defaults,
        "tables": {k: gate_rule(v) for k, v in rules["tables"].items()},
        "rules": [gate_rule(rule) for rule in rules["rules"]],
        "tiers": [
            project(
                t,
                ("tier", "source_jp", "target_en", "excluded_jp_compounds", "allowed_jp_compounds"),
            )
            for t in glossary["magnitude_tiers"]
        ],
        "markers": glossary.get("magnitude_markers", []),
        "units": project(
            glossary["unit_synonyms"], ("seconds", "turns", "percent", "multipliers", "counts")
        ),
        "locked": [
            project(t, ("source_jp", "target_en", "accepted_targets", "allow_plural"))
            for t in glossary["locked_terms"]
        ],
        "advisory_sources": [t.get("source_jp") for t in glossary["advisory_terms"]],
    }
    raw = json.dumps(
        policy,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=True,
        allow_nan=False,
    ).encode("ascii")
    return hashlib.sha256(raw).hexdigest()


def terms_present(source_text: str, glossary: dict[str, Any]) -> list[dict[str, Any]]:
    """Return locked/advisory terms whose source string occurs, longest first."""
    candidates: list[dict[str, Any]] = []
    for locked, key in ((True, "locked_terms"), (False, "advisory_terms")):
        for term in glossary.get(key, []):
            jp = str(term.get("source_jp", ""))
            if jp and jp in source_text:
                candidates.append({**term, "locked": locked})
    candidates.sort(
        key=lambda item: (-len(str(item.get("source_jp", ""))), str(item.get("source_jp", "")))
    )
    selected: list[dict[str, Any]] = []
    masked: list[tuple[int, int]] = []
    for term in candidates:
        jp = str(term["source_jp"])
        matches = list(re.finditer(re.escape(jp), source_text))
        fresh: list[tuple[int, int]] = []
        for match in matches:
            span = (match.start(), match.end())
            if not any(span[0] < end and span[1] > begin for begin, end in masked):
                fresh.append(span)
        if fresh:
            selected.append(term)
            masked.extend(fresh)
    return selected


def filtered_glossary(source_texts: list[str], glossary: dict[str, Any]) -> list[dict[str, Any]]:
    """Deterministically return only glossary entries mentioned by a batch source."""
    result: dict[str, dict[str, Any]] = {}
    for source in source_texts:
        for term in terms_present(source, glossary):
            result[str(term.get("source_jp", ""))] = term
    return [result[key] for key in sorted(result, key=lambda item: (-len(item), item))]


def routing_for(
    rules: dict[str, Any], source_table: str, field_path: str, routing_scope: str
) -> dict[str, Any]:
    """Resolve routing metadata with exact, wildcard, table-default, then global fallback."""
    validate_routing_budgets(rules)
    tables = rules.get("tables", {})
    table_default = dict(tables.get(source_table, {}))
    fallback = {
        "category": rules.get("default_category", "GENERAL"),
        "min_ui_char_budget": rules.get("default_min_ui_char_budget", 120),
        "numeric_policy": rules.get("default_numeric_policy", "WARN"),
        "magnitude_policy": rules.get("default_magnitude_policy", "WARN"),
    }
    for rule in rules.get("rules", []):
        if (rule.get("source_table"), rule.get("field_path"), rule.get("routing_scope")) == (
            "*",
            "*",
            "*",
        ):
            fallback.update(rule)
            break
    fallback.update(table_default)
    # Only the winning field rule can supply evidence for its own limit.
    fallback.pop("ui_evidence", None)
    keys = (
        (source_table, field_path, routing_scope),
        (source_table, field_path, "*"),
        (source_table, "*", routing_scope),
        (source_table, "*", "*"),
    )
    for key in keys:
        for rule in rules.get("rules", []):
            if (rule.get("source_table"), rule.get("field_path"), rule.get("routing_scope")) == key:
                fallback.update(rule)
                if key[1] == "*" or "min_ui_char_budget" not in rule:
                    fallback.pop("ui_evidence", None)
                require_positive_int(
                    fallback["min_ui_char_budget"], field_name="min_ui_char_budget"
                )
                return fallback
    require_positive_int(fallback["min_ui_char_budget"], field_name="min_ui_char_budget")
    return fallback
