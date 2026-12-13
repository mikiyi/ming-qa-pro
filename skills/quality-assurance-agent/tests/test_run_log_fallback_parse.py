"""回归测试：sidecar 缺失时，aggregate-runs 仍应通过日志头回退解析。

历史缺陷
--------
写入端 `_record_run_sidecar` 写的是 `# run <script>`，回退解析正则却只认
`# run-with-env`。sidecar 一旦不存在（旧版本产物、被清理），日志全部进
`unmatchedLogs`，`summary.totalCases` 变成 0——下游证据完整性门禁把整份报告
判成「无执行证据」。
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

TESTS_DIR = Path(__file__).resolve().parent
QA = TESTS_DIR.parent / "scripts" / "qa_agent.py"

HEADER = (
    "# run {script}\n"
    "# executed: 2026-09-17T10:00:00+08:00\n"
    "# exit_code: {exit_code}\n\n"
    "=== STDOUT ===\n\n\n=== STDERR ===\n"
)


def _write_log(runs_dir: Path, name: str, script: str, exit_code: int = 0) -> Path:
    log_path = runs_dir / name
    log_path.write_text(HEADER.format(script=script, exit_code=exit_code), encoding="utf-8")
    return log_path


def _aggregate(tmp_path: Path) -> dict:
    output = tmp_path / ".qa-agent" / "current" / "latest-run.json"
    proc = subprocess.run(
        [sys.executable, str(QA), "aggregate-runs", "--repo", str(tmp_path), "--output", str(output)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
    return json.loads(output.read_text(encoding="utf-8"))


def test_run_header_is_parsed_without_sidecar(tmp_path):
    runs_dir = tmp_path / ".qa-agent" / "runs"
    runs_dir.mkdir(parents=True)
    _write_log(runs_dir, "run-tc-p0-001-order-flow-1800000000.log", "tc-p0-001-order-flow.sh")

    data = _aggregate(tmp_path)

    assert data["summary"]["totalCases"] == 1
    assert data["unmatchedLogs"] == []
    assert data["cases"][0]["finalOutcome"] == "PASS"


def test_run_with_env_header_still_parsed(tmp_path):
    """历史日志用的是 `# run-with-env` 头，兼容不能只做单边。"""
    runs_dir = tmp_path / ".qa-agent" / "runs"
    runs_dir.mkdir(parents=True)
    log_path = runs_dir / "run-tc-p0-002-login-1800000001.log"
    log_path.write_text(
        HEADER.format(script="tc-p0-002-login.sh", exit_code=0).replace("# run ", "# run-with-env "),
        encoding="utf-8",
    )

    data = _aggregate(tmp_path)

    assert data["summary"]["totalCases"] == 1
    assert data["unmatchedLogs"] == []


def test_failure_exit_code_survives_fallback(tmp_path):
    runs_dir = tmp_path / ".qa-agent" / "runs"
    runs_dir.mkdir(parents=True)
    _write_log(runs_dir, "run-tc-p1-003-refund-1800000002.log", "tc-p1-003-refund.sh", exit_code=1)

    data = _aggregate(tmp_path)

    assert data["cases"][0]["finalOutcome"] == "FAIL"
