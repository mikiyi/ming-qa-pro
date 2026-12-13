"""回归测试：render-report 定位 .qa-agent 不再依赖 --output 的层级。

历史缺陷：用 output.parent.parent 硬推 .qa-agent，--output 不在
.qa-agent/<dir>/ 下时 scope-change-ledger / environment-checks / qa-fixes
区块被静默漏掉，git cwd 也可能指到错误目录。
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

QA = Path(__file__).resolve().parents[1] / "scripts" / "qa_agent.py"


def _seed_current(tmp_path):
    current = tmp_path / ".qa-agent" / "current"
    current.mkdir(parents=True)
    (current / "qa-fixes.json").write_text(json.dumps({
        "version": "1.0",
        "fixes": [{"message": "fix", "paths": ["src/Fixed.java"]}],
    }), encoding="utf-8")
    return current


def test_render_report_finds_qa_fixes_outside_qa_agent_dir(tmp_path):
    _seed_current(tmp_path)
    cases = tmp_path / "cases.json"
    cases.write_text(json.dumps({"cases": []}), encoding="utf-8")
    output = tmp_path / "build" / "latest-report.html"

    proc = subprocess.run(
        [
            sys.executable, str(QA), "render-report",
            "--cases", str(cases),
            "--output", str(output),
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )

    assert proc.returncode == 0, proc.stdout + proc.stderr
    html = output.read_text(encoding="utf-8")
    assert "src/Fixed.java" in html, "qa-fixes 区块被漏掉"


def test_render_report_repo_flag_points_at_qa_agent(tmp_path):
    """--repo 显式指定时以它为准。"""
    repo = tmp_path / "repo"
    current = repo / ".qa-agent" / "current"
    current.mkdir(parents=True)
    (current / "qa-fixes.json").write_text(json.dumps({
        "version": "1.0",
        "fixes": [{"message": "fix", "paths": ["src/Flagged.java"]}],
    }), encoding="utf-8")
    cases = tmp_path / "cases.json"
    cases.write_text(json.dumps({"cases": []}), encoding="utf-8")
    output = tmp_path / "elsewhere" / "report.html"

    proc = subprocess.run(
        [
            sys.executable, str(QA), "render-report",
            "--cases", str(cases),
            "--output", str(output),
            "--repo", str(repo),
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )

    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "src/Flagged.java" in output.read_text(encoding="utf-8")
