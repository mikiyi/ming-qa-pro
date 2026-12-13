"""回归测试：run-loop 不能把「一条命令都没跑」判成通过。

历史缺陷
--------
run_gate 在门禁没有配置命令时返回 skipped，而 run_loop 只判断 failed，
于是零命令时 iteration 被记成 passed，整个 harness 输出 passed。
同时 maxRepairLoops 的判断写在恒真的 break 之后，max_loops_exhausted
是永远走不到的死代码。
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

QA = Path(__file__).resolve().parents[1] / "scripts" / "qa_agent.py"


def _write_config(tmp_path: Path, gate_commands: dict[str, list[str]]) -> Path:
    """按 load_config 认的 YAML 子集生成配置。"""
    lines = ["qualityGates:", "  maxRepairLoops: 3"]
    if gate_commands:
        lines.append("commands:")
        for gate, commands in gate_commands.items():
            lines.append(f"  {gate}:")
            lines.extend(f"    - {json.dumps(command)}" for command in commands)
    else:
        lines.append("commands: {}")
    path = tmp_path / "qa-agent.config.yaml"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def _run_loop(tmp_path: Path, config: Path) -> tuple[subprocess.CompletedProcess, dict | None]:
    output = tmp_path / "runs" / "latest-run.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    proc = subprocess.run(
        [
            sys.executable,
            str(QA),
            "run-loop",
            "--repo",
            str(tmp_path),
            "--config",
            str(config),
            "--output",
            str(output),
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    data = json.loads(output.read_text("utf-8")) if output.exists() else None
    return proc, data


def test_no_commands_is_not_passed(tmp_path):
    """零命令必须判 skipped 并非零退出，不能输出 passed。"""
    proc, data = _run_loop(tmp_path, _write_config(tmp_path, {}))

    assert data is not None, proc.stderr
    assert data["status"] == "skipped", data["status"]
    assert data["iterations"][0]["status"] == "skipped"
    assert data["reason"] == "no commands configured for any gate"
    assert all(gate["status"] == "skipped" for gate in data["iterations"][0]["gates"])
    assert proc.returncode != 0


def test_passing_gate_is_passed(tmp_path):
    """有命令实际执行且通过时才算通过。"""
    proc, data = _run_loop(tmp_path, _write_config(tmp_path, {"unit": ["echo ok"]}))

    assert data is not None, proc.stderr
    assert data["status"] == "passed"
    assert data["iterations"][0]["status"] == "passed"
    assert proc.returncode == 0


def test_simple_yaml_parses_empty_mapping():
    """没有 pyyaml 时的子集解析器必须把 `{}` 认成空映射，而不是字符串。"""
    from qa_agent import parse_simple_yaml

    assert parse_simple_yaml("commands: {}\n")["commands"] == {}


def test_config_mapping_tolerates_wrong_type():
    """配置段被解析成字符串时返回空字典，不能让 AttributeError 冒出来。"""
    from qa_agent import config_mapping

    assert config_mapping({"commands": "{}"}, "commands") == {}
    assert config_mapping({}, "commands") == {}


def test_failing_gate_marks_failed(tmp_path):
    """失败门禁要记录 failedGate 并要求修复，且非零退出。"""
    proc, data = _run_loop(tmp_path, _write_config(tmp_path, {"unit": ["exit 1"]}))

    assert data is not None, proc.stderr
    assert data["status"] == "failed"
    assert data["iterations"][0]["failedGate"] == "unit"
    assert data["iterations"][0]["repairRequired"] is True
    assert proc.returncode != 0


def test_explicit_gate_without_commands_is_partial(tmp_path):
    """显式 --gates 点名了 api 却没配命令：不能静默按 passed 收工。"""
    config = _write_config(tmp_path, {"unit": ["echo ok"]})
    output = tmp_path / "runs" / "partial.json"
    output.parent.mkdir(parents=True, exist_ok=True)

    proc = subprocess.run(
        [
            sys.executable, str(QA), "run-loop", "--repo", str(tmp_path),
            "--config", str(config), "--gates", "unit,api", "--output", str(output),
        ],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    data = json.loads(output.read_text("utf-8"))

    assert data["status"] == "partial", data
    assert data["iterations"][0]["status"] == "partial"
    assert data["gateCoverage"]["skipped"] == ["api"]
    assert "api" in data["reason"]
    assert proc.returncode != 0


def test_default_gates_allow_partial_configuration(tmp_path):
    """默认 gate 列表允许只配置一部分，仍判 passed（不误伤常规用法）。"""
    proc, data = _run_loop(tmp_path, _write_config(tmp_path, {"unit": ["echo ok"]}))

    assert data is not None, proc.stderr
    assert data["status"] == "passed"
    assert data["gateCoverage"]["skipped"] == ["api", "integration", "e2e", "review"]
    assert proc.returncode == 0
