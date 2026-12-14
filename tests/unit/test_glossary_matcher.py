"""Workflow config validation, policy digest, and substring matching tests."""

from __future__ import annotations

import importlib.resources
import json
import shutil
from pathlib import Path

import pytest

from mimi.exit_codes import CorruptConfigError
from mimi.workflow.glossary_matcher import (
    load_workflow_configs,
    routing_for,
    terms_present,
    validator_policy_sha256,
)


def test_table_defaults_precede_global_catch_all_fields():
    rules = load_workflow_configs()["routing_rules"]
    assert routing_for(rules, "unit_profile", "catch_copy", "SINGLE_UNIT")["category"] == "PROFILE"
    rules["tables"]["tips"]["min_ui_char_budget"] = 222
    assert routing_for(rules, "tips", "catch_copy", "GLOBAL")["min_ui_char_budget"] == 222


def test_terms_present_masks_all_longest_first_occurrences():
    glossary = {
        "locked_terms": [
            {"source_jp": "AB", "target_en": "Alpha Beta"},
            {"source_jp": "B", "target_en": "Bravo"},
        ],
        "advisory_terms": [],
    }
    found = terms_present("AB ... B", glossary)
    assert {term["source_jp"] for term in found} == {"AB", "B"}


def test_policy_digest_uses_code_version_and_ignores_aliases():
    configs = load_workflow_configs()
    before = validator_policy_sha256(configs)
    configs["aliases"]["voice_cards"] = [{"text": "changed advisory wording"}]
    assert validator_policy_sha256(configs) == before
    configs["routing_rules"]["validator_code_version"] = "mutated-validator"
    assert validator_policy_sha256(configs) != before


def test_custom_config_corrupt_or_wrong_type_is_exit6_without_quarantine_in_override(
    tmp_path: Path,
):
    source = Path(__file__).resolve().parents[2] / "config"
    for filename in ("routing_rules.json", "glossary.json", "aliases.json"):
        shutil.copyfile(source / filename, tmp_path / filename)
    (tmp_path / "glossary.json").write_text("[]", encoding="ascii")
    with pytest.raises(CorruptConfigError):
        load_workflow_configs(tmp_path, quarantine_dir=tmp_path / "workspace" / "quarantine")
    assert not list(tmp_path.glob("*.bak"))
    assert not (tmp_path / "quarantine").exists()


def test_packaged_configs_load_through_resources_and_match_mirrors():
    package = importlib.resources.files("mimi.workflow.config")
    root = Path(__file__).resolve().parents[2] / "config"
    for name in ("routing_rules.json", "glossary.json", "aliases.json"):
        assert package.joinpath(name).read_bytes() == (root / name).read_bytes()
        assert all(byte < 0x80 for byte in package.joinpath(name).read_bytes())
        json.loads(package.joinpath(name).read_text(encoding="ascii"))


def test_hash_projects_rules_and_tables():
    cfg = load_workflow_configs()
    rules = cfg["routing_rules"]
    before = validator_policy_sha256(cfg)
    rules["rules"][0].update(category="changed", output_path="temp")
    rules["tables"]["tips"]["folder_slug"] = "zzz"
    assert validator_policy_sha256(cfg) == before
    rules["rules"][0]["numeric_policy"] = "WARN"
    assert validator_policy_sha256(cfg) != before


@pytest.mark.parametrize("bad_budget", [True, False, 120.5, 120.0, "120", 0, -1, None])
@pytest.mark.parametrize("level", ["default", "table", "rule"])
def test_f02b_budget_rejects_non_exact_or_non_positive_int(
    tmp_path: Path, bad_budget: object, level: str
):
    source = Path(__file__).resolve().parents[2] / "config"
    for filename in ("routing_rules.json", "glossary.json", "aliases.json"):
        shutil.copyfile(source / filename, tmp_path / filename)

    raw_rules = json.loads((tmp_path / "routing_rules.json").read_text(encoding="ascii"))
    if level == "default":
        raw_rules["default_min_ui_char_budget"] = bad_budget
    elif level == "table":
        raw_rules["tables"]["tips"]["min_ui_char_budget"] = bad_budget
    else:
        raw_rules["rules"][0]["min_ui_char_budget"] = bad_budget
    (tmp_path / "routing_rules.json").write_text(json.dumps(raw_rules), encoding="ascii")

    with pytest.raises(CorruptConfigError):
        load_workflow_configs(tmp_path)

    cfg = load_workflow_configs()
    if level == "default":
        cfg["routing_rules"]["default_min_ui_char_budget"] = bad_budget
    elif level == "table":
        cfg["routing_rules"]["tables"]["tips"]["min_ui_char_budget"] = bad_budget
    else:
        cfg["routing_rules"]["rules"][0]["min_ui_char_budget"] = bad_budget

    with pytest.raises(CorruptConfigError):
        validator_policy_sha256(cfg)
    with pytest.raises(CorruptConfigError):
        routing_for(cfg["routing_rules"], "tips", "text", "GLOBAL")
