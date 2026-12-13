"""回归测试：local/.env 存放密钥，POSIX 下必须是 600。

历史缺陷
--------
init-project 用 write_text 生成 .env（默认 umask 022 → 644），里面写着
LLM API Key 与测试账号密码，同机其它用户可直接读取。
"""

from __future__ import annotations

import os

import pytest


def test_restrict_secret_file_uses_600_on_posix(qa, tmp_path, monkeypatch):
    """POSIX 分支必须 chmod 0o600。"""
    calls = []
    monkeypatch.setattr(qa.os, "name", "posix")
    monkeypatch.setattr(qa.os, "chmod", lambda path, mode: calls.append((str(path), mode)))

    target = tmp_path / ".env"
    qa._restrict_secret_file(target)

    assert calls == [(str(target), 0o600)]


def test_set_env_key_tightens_permissions(qa, tmp_path, monkeypatch):
    """写 .env 的公共入口本身要负责收紧权限，而不是依赖调用方记得调。"""
    calls = []
    monkeypatch.setattr(qa.os, "name", "posix")
    monkeypatch.setattr(qa.os, "chmod", lambda path, mode: calls.append((str(path), mode)))

    env_path = tmp_path / ".env"
    env_path.write_text("QA_AGENT=claude-code\n", encoding="utf-8")
    qa._set_env_key(env_path, "QA_AGENT", "codex")

    assert calls and calls[-1] == (str(env_path), 0o600)
    assert "QA_AGENT=codex" in env_path.read_text(encoding="utf-8")


@pytest.mark.skipif(os.name == "nt", reason="Windows 权限模型走 ACL，非 POSIX mode")
def test_actual_file_mode_is_600(qa, tmp_path):
    """真实文件系统上确认落盘权限。"""
    env_path = tmp_path / ".env"
    env_path.write_text("QA_AGENT=claude-code\n", encoding="utf-8")

    qa._restrict_secret_file(env_path)

    assert env_path.stat().st_mode & 0o777 == 0o600
