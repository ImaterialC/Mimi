"""Adversarial inventory cases for the offline M1 scanner."""

import os
import subprocess
import zipfile
from dataclasses import replace

import pytest

from mimi.exit_codes import CliUsageError, PathSafetyError
from mimi.xuat.lookup_forms import compute_whitespace_forms
from mimi.xuat.regex_rules import compile_external_regex_rule, evaluate_external_regexes_detailed
from mimi.xuat.scanner import scan_tl_root


def test_splitter_validation_and_worker_isolation():
    def splitter(number, body):
        return compile_external_regex_rule(
            rule_id=number,
            rel_path="rules.txt",
            line_no=number,
            rule_kind="SPLITTER_REGEX",
            decoded_key=f'sr:"{body}"',
            decoded_value="ok",
            scope_json=None,
        )

    bad = splitter(1, "(?i)foo")
    assert bad.pattern == "^(?i)foo$"
    assert not bad.verifiable and bad.compiled is None and bad.compile_error
    good = splitter(2, "foo|bar")
    assert good.verifiable and good.compile_error is None
    assert good.compiled.pattern == good.pattern == "^foo|bar$"
    # Simulate a stale record that bypassed validation at the worker boundary.
    stale = replace(good, rule_id=1, pattern=bad.pattern)
    result = evaluate_external_regexes_detailed(
        [stale, good],
        [compute_whitespace_forms(key) for key in ("foobarX", "Xbar", "XfooX")],
    )
    assert set(result.unverifiable) == {1}
    assert result.evaluated_count == 1 and result.timed_out_count == 0
    assert set(result.matches[2]) == {0, 1}


def test_output_containment_and_canonical_exclusion(tmp_path):
    root = tmp_path / "tl"
    root.mkdir()
    (root / "sub").mkdir()
    output = root / "sub" / "out.txt"
    output.write_text("a=b")
    (root / "keep.txt").write_text("c=d")
    for path in (
        "sub/../out.txt",
        r"sub\..\out.txt",
        root / "sub" / ".." / "out.txt",
        "../outside.txt",
        root / ".." / "outside.txt",
        tmp_path / "outside.txt",
        "sub",
        "keep.txt/invalid.txt",
        ".",
    ):
        with pytest.raises(CliUsageError, match="inside the TL root"):
            scan_tl_root(root, configured_output=path)
    for path in ("sub/out.txt", r"sub\out.txt", output, output.as_posix()):
        scan = scan_tl_root(root, configured_output=path)
        assert [item["rel_path"] for item in scan.files] == ["keep.txt"]
        assert scan.partitions["output"] == 1
    for path in ("new/file.txt", root / "sub" / "new.txt"):
        assert len(scan_tl_root(root, configured_output=path).files) == 2
    assert not (root / "new").exists()


def test_output_alias_rejected_before_discovery(tmp_path, monkeypatch):
    target = tmp_path / "target"
    target.mkdir()
    alias = tmp_path / "alias"
    if os.name == "nt":
        subprocess.run(["cmd", "/c", "mklink", "/J", str(alias), str(target)], check=True)
    else:
        alias.symlink_to(target, target_is_directory=True)
    monkeypatch.setattr(
        "mimi.xuat.scanner._discover_tl_sources", lambda *_: pytest.fail("unsafe scan")
    )
    with pytest.raises(PathSafetyError):
        scan_tl_root(tmp_path, configured_output=alias / "future.txt")


def test_archive_member_order_is_independent_of_source_order(tmp_path):
    for stem in ("a", "z"):
        (tmp_path / f"{stem}.txt").write_text("x=y")
        with zipfile.ZipFile(tmp_path / f"{stem}.zip", "w") as archive:
            archive.writestr("z.txt", "z=last")
            archive.writestr("a.txt", "a=first")
    assert [item["rel_path"] for item in scan_tl_root(tmp_path).files] == [
        "z.zip!/a.txt",
        "z.zip!/z.txt",
        "a.zip!/a.txt",
        "a.zip!/z.txt",
        "z.txt",
        "a.txt",
    ]
