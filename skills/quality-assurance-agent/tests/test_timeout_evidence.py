"""回归测试：子进程超时必须留下执行证据。

历史缺陷
--------
`subprocess.run(..., timeout=…)` 抛出的 TimeoutExpired 没有被捕获，直接裸冒泡：
runs/ 下既没有 log 也没有 sidecar，终端只有一段 traceback。聚合层看到的
是「这条用例从没跑过」，比一条明确的失败更难排查。
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

TESTS_DIR = Path(__file__).resolve().parent
QA = TESTS_DIR.parent / "scripts" / "qa_agent.py"


def test_run_with_env_timeout_records_exit_124(tmp_path):
    script = tmp_path / "scripts" / "tc-p0-001-slow.py"
    script.parent.mkdir(parents=True)
    script.write_text(
        "import time\nprint('started', flush=True)\ntime.sleep(30)\n",
        encoding="utf-8",
    )

    proc = subprocess.run(
        [
            sys.executable, str(QA), "run-with-env",
            "--repo", str(tmp_path),
            "--script", "scripts/tc-p0-001-slow.py",
            "--case-id", "TC-P0-001",
            "--timeout", "1",
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )

    assert proc.returncode == 124, proc.stdout + proc.stderr
    assert "Traceback" not in proc.stderr, proc.stderr
    assert "进程已被终止" in proc.stderr, proc.stderr
    assert "started" in proc.stdout, "超时前已产出的输出必须保留"

    runs_dir = tmp_path / ".qa-agent" / "current" / "runs"
    metas = sorted(runs_dir.glob("*.meta.json"))
    logs = sorted(runs_dir.glob("*.log"))
    assert len(metas) == 1, f"应写出 1 个 sidecar，实际 {metas}"
    assert len(logs) == 1, f"应写出 1 份日志，实际 {logs}"

    sidecar = json.loads(metas[0].read_text(encoding="utf-8"))
    assert sidecar["exitCode"] == 124
    assert sidecar["outcome"] == "FAIL"
    assert "进程已被终止" in logs[0].read_text(encoding="utf-8")


def test_timeout_evidence_is_aggregated_as_failure(tmp_path):
    """124 必须能被 aggregate-runs 聚合到，而不是落进 unmatchedLogs。"""
    script = tmp_path / "scripts" / "tc-p0-002-slow.py"
    script.parent.mkdir(parents=True)
    script.write_text("import time\ntime.sleep(30)\n", encoding="utf-8")

    subprocess.run(
        [
            sys.executable, str(QA), "run-with-env",
            "--repo", str(tmp_path),
            "--script", "scripts/tc-p0-002-slow.py",
            "--case-id", "TC-P0-002",
            "--timeout", "1",
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )

    output = tmp_path / ".qa-agent" / "current" / "latest-run.json"
    agg = subprocess.run(
        [sys.executable, str(QA), "aggregate-runs", "--repo", str(tmp_path), "--output", str(output)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    assert agg.returncode == 0, agg.stdout + agg.stderr
    data = json.loads(output.read_text(encoding="utf-8"))
    assert data["summary"]["totalCases"] == 1
    assert data["cases"][0]["finalOutcome"] == "FAIL"
