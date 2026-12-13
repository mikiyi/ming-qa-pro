"""回归测试：同一秒内的多次执行不能互相覆盖 sidecar / log。

历史缺陷
--------
`_record_run_sidecar` 用 `int(time.time())` 做文件名与 runId。run-loop 逐条执行、
一个套件连续跑多条用例时，同一秒内的第二次执行会生成同名文件，把前一次的
log 和 sidecar 直接覆盖掉——聚合结果里少了一次执行。
"""

from __future__ import annotations

import json
import subprocess
import sys
import types
from pathlib import Path

TESTS_DIR = Path(__file__).resolve().parent
QA = TESTS_DIR.parent / "scripts" / "qa_agent.py"


def test_two_runs_within_the_same_second_write_two_sidecars(qa, tmp_path, monkeypatch):
    frozen = types.SimpleNamespace(time=lambda: 1_800_000_000.0)
    monkeypatch.setattr(qa, "time", frozen)

    qa._record_run_sidecar(tmp_path, "TC-P0-001", "", "order.sh", 0, "ok", "")
    qa._record_run_sidecar(tmp_path, "TC-P0-001", "", "order.sh", 1, "boom", "")

    runs_dir = tmp_path / ".qa-agent" / "current" / "runs"
    metas = sorted(runs_dir.glob("*.meta.json"))
    logs = sorted(runs_dir.glob("*.log"))
    assert len(metas) == 2, f"两次执行应各有一份 sidecar：{metas}"
    assert len(logs) == 2, f"两次执行应各有一份日志：{logs}"

    run_ids = {json.loads(p.read_text(encoding="utf-8"))["runId"] for p in metas}
    assert len(run_ids) == 2, f"runId 不应重复：{run_ids}"


def test_aggregate_sees_both_runs(qa, tmp_path, monkeypatch):
    frozen = types.SimpleNamespace(time=lambda: 1_800_000_000.0)
    monkeypatch.setattr(qa, "time", frozen)
    qa._record_run_sidecar(tmp_path, "TC-P0-001", "", "order.sh", 0, "ok", "")
    qa._record_run_sidecar(tmp_path, "TC-P0-001", "", "order.sh", 0, "ok", "")
    monkeypatch.undo()

    output = tmp_path / ".qa-agent" / "current" / "latest-run.json"
    proc = subprocess.run(
        [sys.executable, str(QA), "aggregate-runs", "--repo", str(tmp_path), "--output", str(output)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr

    data = json.loads(output.read_text(encoding="utf-8"))
    assert data["summary"]["totalAttempts"] == 2
    assert data["cases"][0]["totalAttempts"] == 2
