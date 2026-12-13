"""回归测试：clean 白名单与 migrate-layout 迁移。"""

from __future__ import annotations

import argparse
import json

import pytest


def _clean(repo, **flags):
    base = {"repo": str(repo), "tmp": False, "cache": False, "runtime": False,
            "legacy": False, "archive": False, "yes": False}
    base.update(flags)
    return argparse.Namespace(**base)


def _write_tests_root(repo) -> None:
    """写入统一测试根配置；未配置时默认仍是 tests/（兼容旧布局）。"""
    config = repo / ".qa-agent" / "config" / "qa-agent.config.yaml"
    config.parent.mkdir(parents=True, exist_ok=True)
    config.write_text('paths:\n  testsRoot: ".qa-agent/tests"\n', encoding="utf-8")


def test_clean_requires_a_target(qa, tmp_path):
    with pytest.raises(qa.QaAgentError):
        qa.clean_artifacts(_clean(tmp_path))


def test_clean_dry_run_keeps_files(qa, tmp_path):
    path = tmp_path / ".qa-agent" / "tmp"
    path.mkdir(parents=True)
    (path / "a.txt").write_text("x", encoding="utf-8")

    qa.clean_artifacts(_clean(tmp_path, tmp=True))

    assert (path / "a.txt").is_file(), "默认 dry-run 不能删文件"


def test_clean_yes_removes_tmp(qa, tmp_path):
    path = tmp_path / ".qa-agent" / "tmp"
    path.mkdir(parents=True)
    (path / "a.txt").write_text("x", encoding="utf-8")

    qa.clean_artifacts(_clean(tmp_path, tmp=True, yes=True))

    assert not path.exists()


def test_clean_never_touches_assets(qa, tmp_path):
    for name in ("config", "cases", "knowledge"):
        target = tmp_path / ".qa-agent" / name
        target.mkdir(parents=True)
        (target / "keep.json").write_text("{}", encoding="utf-8")
    (tmp_path / ".qa-agent" / "tmp").mkdir(parents=True)
    (tmp_path / ".qa-agent" / "tmp" / "a.txt").write_text("x", encoding="utf-8")

    qa.clean_artifacts(_clean(tmp_path, tmp=True, cache=True, legacy=True, yes=True))

    for name in ("config", "cases", "knowledge"):
        assert (tmp_path / ".qa-agent" / name / "keep.json").is_file(), f"{name} 属于持久化资产"


def test_clean_archive_empties_history(qa, tmp_path):
    archive = tmp_path / ".qa-agent" / "archive"
    archive.mkdir(parents=True)
    (archive / "r1.zip").write_bytes(b"x")
    (archive / "index.json").write_text("{}", encoding="utf-8")

    qa.clean_artifacts(_clean(tmp_path, archive=True, yes=True))

    assert not archive.exists()


def test_migrate_moves_legacy_runs(qa, tmp_path):
    legacy = tmp_path / ".qa-agent" / "runs"
    legacy.mkdir(parents=True)
    (legacy / "run-a.log").write_text("log", encoding="utf-8")

    qa.migrate_layout(argparse.Namespace(repo=str(tmp_path), yes=True))

    assert (tmp_path / ".qa-agent" / "current" / "runs" / "run-a.log").is_file()
    assert not legacy.exists()
    record = json.loads((tmp_path / ".qa-agent" / "layout-migration.json").read_text(encoding="utf-8"))
    assert record["actions"]


def test_migrate_dry_run_keeps_legacy(qa, tmp_path):
    legacy = tmp_path / ".qa-agent" / "runs"
    legacy.mkdir(parents=True)
    (legacy / "run-a.log").write_text("log", encoding="utf-8")

    qa.migrate_layout(argparse.Namespace(repo=str(tmp_path), yes=False))

    assert (legacy / "run-a.log").is_file(), "dry-run 不能移动文件"


def test_migrate_zips_legacy_reports(qa, tmp_path):
    reports = tmp_path / ".qa-agent" / "reports"
    reports.mkdir(parents=True)
    (reports / "latest-report.html").write_text("ok", encoding="utf-8")

    qa.migrate_layout(argparse.Namespace(repo=str(tmp_path), yes=True))

    assert not reports.exists()
    assert len(list((tmp_path / ".qa-agent" / "archive").glob("legacy-reports-*.zip"))) == 1


def test_migrate_skips_foreign_tests_dir(qa, tmp_path):
    _write_tests_root(tmp_path)
    tests = tmp_path / "tests"
    tests.mkdir()
    (tests / "own-test.js").write_text("x", encoding="utf-8")

    qa.migrate_layout(argparse.Namespace(repo=str(tmp_path), yes=True))

    assert (tests / "own-test.js").is_file(), "被测工程自己的 tests/ 不能动"


def test_migrate_moves_qa_tests_dir(qa, tmp_path):
    _write_tests_root(tmp_path)
    tests = tmp_path / "tests"
    (tests / "e2e" / "lib").mkdir(parents=True)
    (tests / "e2e" / "lib" / "e2e-fixture.js").write_text("x", encoding="utf-8")

    qa.migrate_layout(argparse.Namespace(repo=str(tmp_path), yes=True))

    assert (tmp_path / ".qa-agent" / "tests" / "e2e" / "lib" / "e2e-fixture.js").is_file()
    assert not tests.exists()


def test_migrate_is_idempotent(qa, tmp_path):
    legacy = tmp_path / ".qa-agent" / "runs"
    legacy.mkdir(parents=True)
    (legacy / "run-a.log").write_text("log", encoding="utf-8")

    qa.migrate_layout(argparse.Namespace(repo=str(tmp_path), yes=True))
    qa.migrate_layout(argparse.Namespace(repo=str(tmp_path), yes=True))

    assert (tmp_path / ".qa-agent" / "current" / "runs" / "run-a.log").is_file()
