"""回归测试：运行态收敛到 current/ 单目录（S2）。

目标：执行日志、报告都落在 .qa-agent/current/；旧布局 runs/、reports/ 仍可读；
current/ 可一键归档为 archive/ 下的单个 zip。
"""

from __future__ import annotations

import argparse
import json


def _write_config(repo, body: str) -> None:
    config = repo / ".qa-agent" / "config" / "qa-agent.config.yaml"
    config.parent.mkdir(parents=True, exist_ok=True)
    config.write_text(body, encoding="utf-8")


def test_runs_dir_defaults_to_current(qa, tmp_path):
    assert qa.get_runs_dir(tmp_path) == (tmp_path / ".qa-agent" / "current" / "runs").resolve()


def test_runs_dir_configurable(qa, tmp_path):
    _write_config(tmp_path, 'paths:\n  runsRoot: ".qa-agent/logs"\n')

    assert qa.get_runs_dir(tmp_path) == (tmp_path / ".qa-agent" / "logs").resolve()


def test_reports_dir_defaults_to_current(qa, tmp_path):
    assert qa.get_reports_dir(tmp_path) == (tmp_path / ".qa-agent" / "current").resolve()


def test_reports_dir_configurable(qa, tmp_path):
    _write_config(tmp_path, 'paths:\n  reportsRoot: ".qa-agent/reports"\n')

    assert qa.get_reports_dir(tmp_path) == (tmp_path / ".qa-agent" / "reports").resolve()


def test_record_run_sidecar_writes_into_current_runs(qa, tmp_path):
    qa._record_run_sidecar(tmp_path, "TC-P0-001", "T-1", "run-api.sh", 0, "ok", "")

    runs_dir = tmp_path / ".qa-agent" / "current" / "runs"
    logs = list(runs_dir.glob("*.log"))
    metas = list(runs_dir.glob("*.meta.json"))
    assert len(logs) == 1
    assert len(metas) == 1
    assert not (tmp_path / ".qa-agent" / "runs").exists()


def test_resolve_runs_dir_falls_back_to_legacy(qa, tmp_path):
    legacy = tmp_path / ".qa-agent" / "runs"
    legacy.mkdir(parents=True)
    (legacy / "run-old.log").write_text("old", encoding="utf-8")

    assert qa.resolve_runs_dir(tmp_path) == legacy.resolve()


def test_run_commands_default_output_in_current_runs(qa, tmp_path):
    _write_config(tmp_path, 'commands:\n  unit:\n    - "echo ok"\n')
    config = tmp_path / ".qa-agent" / "config" / "qa-agent.config.yaml"
    args = argparse.Namespace(
        repo=str(tmp_path), config=str(config), gate="unit",
        output=None, timeout=60, continue_on_failure=False,
    )

    qa.run_commands(args)

    assert (tmp_path / ".qa-agent" / "current" / "runs" / "run.json").is_file()


def test_init_layout_creates_single_runtime_dir(qa, tmp_path):
    qa.init_layout(argparse.Namespace(
        repo=str(tmp_path), write_gitignore=True, root_gitignore=False,
        track_reports=False, json=None,
    ))

    assert (tmp_path / ".qa-agent" / "current" / "runs").is_dir()
    assert not (tmp_path / ".qa-agent" / "runs").exists()
    assert not (tmp_path / ".qa-agent" / "reports").exists()
    ignore = (tmp_path / ".qa-agent" / ".gitignore").read_text(encoding="utf-8")
    assert "/current/" in ignore


def test_archive_run_bundles_current(qa, tmp_path):
    current = tmp_path / ".qa-agent" / "current"
    (current / "runs").mkdir(parents=True)
    (current / "manifest.json").write_text(json.dumps({"runId": "r1"}), encoding="utf-8")
    (current / "runs" / "run-a.log").write_text("log", encoding="utf-8")

    qa.archive_run(argparse.Namespace(repo=str(tmp_path), clear=False))

    archives = list((tmp_path / ".qa-agent" / "archive").glob("run-*.zip"))
    assert len(archives) == 1
    pointer = json.loads((tmp_path / ".qa-agent" / "archive" / "latest.json").read_text(encoding="utf-8"))
    assert pointer["fileCount"] == 2
    assert current.joinpath("manifest.json").is_file()


def test_archive_run_clear_keeps_runs(qa, tmp_path):
    current = tmp_path / ".qa-agent" / "current"
    (current / "runs").mkdir(parents=True)
    (current / "manifest.json").write_text("{}", encoding="utf-8")
    (current / "runs" / "run-a.log").write_text("log", encoding="utf-8")

    qa.archive_run(argparse.Namespace(repo=str(tmp_path), clear=True))

    assert not (current / "manifest.json").exists()
    assert (current / "runs" / "run-a.log").is_file()
