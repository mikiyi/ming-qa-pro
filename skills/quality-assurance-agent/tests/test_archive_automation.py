"""回归测试：S3 归档自动化。

覆盖：完成标志判断、自动归档并清空 current、autoArchive 开关、
archiveKeep 清理策略、同秒归档不覆盖。
"""

from __future__ import annotations

import argparse
import json

import pytest


def _write_config(repo, body: str) -> None:
    config = repo / ".qa-agent" / "config" / "qa-agent.config.yaml"
    config.parent.mkdir(parents=True, exist_ok=True)
    config.write_text(body, encoding="utf-8")


def _current(repo):
    current = repo / ".qa-agent" / "current"
    (current / "runs").mkdir(parents=True, exist_ok=True)
    return current


def test_no_completion_marker_means_no_archive(qa, tmp_path):
    current = _current(tmp_path)
    (current / "test-cases.json").write_text("{}", encoding="utf-8")

    assert qa._archive_completed_run(tmp_path) is None
    assert not (tmp_path / ".qa-agent" / "archive").exists()
    assert (current / "test-cases.json").is_file(), "半成品不能被清掉"


def test_completed_run_is_archived_and_cleared(qa, tmp_path):
    current = _current(tmp_path)
    (current / "report.html").write_text("<html>ok</html>", encoding="utf-8")
    (current / "completion-check.json").write_text("{}", encoding="utf-8")
    (current / "runs" / "run-a.log").write_text("log", encoding="utf-8")

    info = qa._archive_completed_run(tmp_path)

    assert info is not None and info["cleared"] is True
    assert info["fileCount"] == 3
    archive = tmp_path / info["archive"]
    assert archive.is_file()
    assert not (current / "report.html").exists()
    assert (current / "runs").is_dir(), "清空后仍保留空的 runs 目录"
    assert not list((current / "runs").iterdir())


def test_auto_archive_can_be_disabled(qa, tmp_path):
    _write_config(tmp_path, 'paths:\n  autoArchive: false\n')
    current = _current(tmp_path)
    (current / "report.html").write_text("ok", encoding="utf-8")

    assert qa._archive_completed_run(tmp_path) is None
    assert (current / "report.html").is_file()


def test_prune_keeps_latest_n(qa, tmp_path):
    archive_dir = tmp_path / ".qa-agent" / "archive"
    archive_dir.mkdir(parents=True)
    for index in range(12):
        (archive_dir / f"run-20260101-0000{index:02d}.zip").write_bytes(b"x")

    removed = qa._prune_archives(tmp_path, 10)

    remaining = sorted(path.name for path in archive_dir.glob("*.zip"))
    assert len(remaining) == 10
    assert len(removed) == 2


def test_prune_zero_keeps_only_newest(qa, tmp_path):
    archive_dir = tmp_path / ".qa-agent" / "archive"
    archive_dir.mkdir(parents=True)
    for index in range(3):
        (archive_dir / f"run-20260101-0000{index:02d}.zip").write_bytes(b"x")

    qa._prune_archives(tmp_path, 0)

    assert len(list(archive_dir.glob("*.zip"))) == 1


def test_prune_negative_keeps_all(qa, tmp_path):
    archive_dir = tmp_path / ".qa-agent" / "archive"
    archive_dir.mkdir(parents=True)
    for index in range(3):
        (archive_dir / f"run-20260101-0000{index:02d}.zip").write_bytes(b"x")

    assert qa._prune_archives(tmp_path, -1) == []
    assert len(list((tmp_path / ".qa-agent" / "archive").glob("*.zip"))) == 3


def test_same_second_archive_does_not_overwrite(qa, tmp_path):
    current = _current(tmp_path)
    (current / "report.html").write_text("ok", encoding="utf-8")

    first = qa._archive_current(tmp_path)
    second = qa._archive_current(tmp_path)

    assert first["archive"] != second["archive"]
    assert len(list((tmp_path / ".qa-agent" / "archive").glob("*.zip"))) == 2


def test_archive_run_rejects_empty_current(qa, tmp_path):
    _current(tmp_path)

    with pytest.raises(qa.QaAgentError):
        qa.archive_run(argparse.Namespace(repo=str(tmp_path), keep=None, clear=False))


def test_archive_run_updates_pointer(qa, tmp_path):
    current = _current(tmp_path)
    (current / "manifest.json").write_text(json.dumps({"runId": "r1"}), encoding="utf-8")

    qa.archive_run(argparse.Namespace(repo=str(tmp_path), keep=None, clear=False))

    pointer = json.loads((tmp_path / ".qa-agent" / "archive" / "latest.json").read_text(encoding="utf-8"))
    assert pointer["fileCount"] == 1
    assert pointer["archive"].startswith(".qa-agent/archive/")
