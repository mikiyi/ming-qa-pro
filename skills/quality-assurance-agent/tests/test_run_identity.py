"""回归测试：轮次标识（runId）、current/run.json 与 archive/index.json。"""

from __future__ import annotations

import json
import re


def test_run_id_format(qa, tmp_path):
    run_id = qa.new_run_id(tmp_path, "order", "regression")

    assert re.fullmatch(r"order-regression-\d{8}-\d{6}-\d{2}", run_id)


def test_run_id_defaults_to_all_acceptance(qa, tmp_path):
    assert qa.new_run_id(tmp_path).startswith("all-acceptance-")


def test_ensure_run_metadata_writes_current_run_json(qa, tmp_path):
    meta = qa.ensure_run_metadata(tmp_path, module="order", run_type="验收")

    data = json.loads((tmp_path / ".qa-agent" / "current" / "run.json").read_text(encoding="utf-8"))
    assert data["runId"] == meta["runId"]
    assert data["module"] == "order"
    assert data["runType"] == "acceptance"
    assert data["status"] == "running"
    assert data["startedAt"]


def test_ensure_run_metadata_is_idempotent(qa, tmp_path):
    first = qa.ensure_run_metadata(tmp_path, module="order")
    second = qa.ensure_run_metadata(tmp_path, module="order")

    assert first["runId"] == second["runId"], "同一轮内不允许重新生成 runId"


def test_second_round_gets_a_distinct_run_id(qa, tmp_path):
    first = qa.ensure_run_metadata(tmp_path, module="order", run_type="acceptance")
    (tmp_path / ".qa-agent" / "current" / "report.html").write_text("ok", encoding="utf-8")
    qa._archive_completed_run(tmp_path)
    second = qa.ensure_run_metadata(tmp_path, module="order", run_type="regression")

    assert second["runId"] != first["runId"]
    assert second["runId"].startswith("order-regression-")


def test_archive_uses_run_id_and_updates_index(qa, tmp_path):
    meta = qa.ensure_run_metadata(tmp_path, module="order", run_type="acceptance")
    (tmp_path / ".qa-agent" / "current" / "report.html").write_text("ok", encoding="utf-8")

    info = qa._archive_completed_run(tmp_path)

    assert info["archive"] == f".qa-agent/archive/{meta['runId']}.zip"
    index = json.loads((tmp_path / ".qa-agent" / "archive" / "index.json").read_text(encoding="utf-8"))
    assert index["runs"][0]["runId"] == meta["runId"]
    assert index["runs"][0]["module"] == "order"
    assert index["runs"][0]["runType"] == "acceptance"


def test_complete_run_metadata_records_gates(qa, tmp_path):
    qa.ensure_run_metadata(tmp_path, module="order")

    qa.complete_run_metadata(tmp_path, {"readiness": "ready"})

    data = json.loads((tmp_path / ".qa-agent" / "current" / "run.json").read_text(encoding="utf-8"))
    assert data["status"] == "completed"
    assert data["gates"]["readiness"] == "ready"
    assert data["finishedAt"]


def test_corrupted_run_json_is_treated_as_missing(qa, tmp_path):
    path = tmp_path / ".qa-agent" / "current" / "run.json"
    path.parent.mkdir(parents=True)
    path.write_text("{not json", encoding="utf-8")

    assert qa.read_run_metadata(tmp_path) == {}
