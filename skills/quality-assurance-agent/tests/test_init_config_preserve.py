"""回归测试：初始化不再覆盖用户手写配置与 .gitignore 自定义规则。

历史缺陷
--------
① init-config / init-project 无条件重写 qa-agent.config.yaml，用户手写的
   commands / maxRepairLoops / repair 被整份覆盖。
② init-project 固定传 write_gitignore=True，每次重写 .qa-agent/.gitignore。
"""

from __future__ import annotations

import argparse

import pytest

USER_CONFIG = "commands:\n  api:\n    - echo custom\nmaxRepairLoops: 9\n"


def test_init_config_keeps_existing_file(qa, tmp_path):
    """已存在的配置默认不覆盖——用户手写内容必须保留。"""
    config = tmp_path / ".qa-agent" / "config" / "qa-agent.config.yaml"
    config.parent.mkdir(parents=True)
    config.write_text(USER_CONFIG, encoding="utf-8")

    qa.init_config(argparse.Namespace(
        output=str(config),
        repo=str(tmp_path / "no-such-repo"),  # 不存在 → 只做写入分支，不触发后续集成
        agent="claude",
    ))

    assert config.read_text(encoding="utf-8") == USER_CONFIG


def test_init_config_force_overwrites(qa, tmp_path):
    """显式 --force 时才允许覆盖。"""
    config = tmp_path / ".qa-agent" / "config" / "qa-agent.config.yaml"
    config.parent.mkdir(parents=True)
    config.write_text(USER_CONFIG, encoding="utf-8")

    qa.init_config(argparse.Namespace(
        output=str(config),
        repo=str(tmp_path / "no-such-repo"),
        agent="claude",
        force=True,
    ))

    assert config.read_text(encoding="utf-8") != USER_CONFIG


def test_init_layout_merges_missing_gitignore_entries(qa, tmp_path):
    """已有 .gitignore 只补齐缺失条目，不删除自定义行。"""
    gitignore = tmp_path / ".qa-agent" / ".gitignore"
    gitignore.parent.mkdir(parents=True)
    gitignore.write_text("# 自定义\n/my-custom-dir/\n", encoding="utf-8")

    qa.init_layout(argparse.Namespace(repo=str(tmp_path), write_gitignore=False,
                                      root_gitignore=False, json=None))

    content = gitignore.read_text(encoding="utf-8")
    assert "/my-custom-dir/" in content, "自定义规则被删了"
    assert "/runs/" in content, "缺失的默认条目没有补齐"


def test_init_project_does_not_force_gitignore_rewrite(qa, tmp_path, monkeypatch):
    """init-project 不得再硬编码 write_gitignore=True。"""
    captured = {}

    def fake_layout(args):
        captured.update(vars(args))
        raise qa.QaAgentError("stop")

    monkeypatch.setattr(qa, "init_layout", fake_layout)

    with pytest.raises(qa.QaAgentError, match="stop"):
        qa.init_project(argparse.Namespace(repo=str(tmp_path), force=False, agent="claude"))

    assert captured["write_gitignore"] is False
