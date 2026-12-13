"""回归测试：run-commands 校验 gate 配置类型。

历史缺陷：run-commands 直接把配置里的 gate 值当命令列表遍历，
手写 YAML 被解析成映射时会把 mapping 的键当命令执行；run-gate 已有保护。
"""

from __future__ import annotations

import argparse

import pytest


def test_run_commands_rejects_mapping_gate_config(qa, tmp_path, monkeypatch):
    executed = []

    def fake_run_cmd(command, cwd, **kwargs):
        executed.append(command)
        return {"command": str(command), "cwd": str(cwd), "exitCode": 0,
                "durationSeconds": 0.0, "stdout": "", "stderr": ""}

    monkeypatch.setattr(qa, "load_config", lambda path: {"commands": {"api": {"unit": "echo hi"}}})
    monkeypatch.setattr(qa, "run_cmd", fake_run_cmd)

    args = argparse.Namespace(repo=str(tmp_path), config=str(tmp_path / "cfg.yaml"), gate="api",
                              timeout=10, continue_on_failure=False,
                              output=str(tmp_path / "out.json"))

    with pytest.raises(qa.QaAgentError):
        qa.run_commands(args)
    assert executed == [], "映射配置的键被当成命令执行了"
