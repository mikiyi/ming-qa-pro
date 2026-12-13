"""回归测试：端口占用检测必须精确匹配，终止进程必须显式确认。

历史缺陷
--------
① `f":{port}" in line` 做子串匹配：查 3000 会命中 30001 的监听行，
   紧接着 taskkill 掉一个完全无关的进程。
② doctor --auto-start 在非交互环境直接 kill，没有确认环节。
"""

from __future__ import annotations

NETSTAT = """
活动连接

  协议  本地地址          外部地址        状态           PID
  TCP    0.0.0.0:3000           0.0.0.0:0              LISTENING       4488
  TCP    0.0.0.0:30001          0.0.0.0:0              LISTENING       9001
  TCP    [::]:3000              [::]:0                 LISTENING       4488
  TCP    127.0.0.1:8080         127.0.0.1:51234        ESTABLISHED     1234
"""


def _patch_netstat(monkeypatch):
    import subprocess

    monkeypatch.setattr(subprocess, "check_output", lambda *a, **k: NETSTAT)


def test_port_matching_is_exact(qa, monkeypatch):
    """查 3000 只能返回 3000 的 PID，不能被 30001 前缀命中。"""
    _patch_netstat(monkeypatch)

    assert qa._port_listening(3000, platform="nt") == 4488


def test_longer_port_still_detected(qa, monkeypatch):
    """30001 自身要被正确识别。"""
    _patch_netstat(monkeypatch)

    assert qa._port_listening(30001, platform="nt") == 9001


def test_unlistened_port_returns_none(qa, monkeypatch):
    """只监听 8080 的连接不应被当成 5432。"""
    _patch_netstat(monkeypatch)

    assert qa._port_listening(5432, platform="nt") is None


def test_non_listening_state_is_ignored(qa, monkeypatch):
    """ESTABLISHED 行的端口不应算作「被监听」。"""
    _patch_netstat(monkeypatch)

    assert qa._port_listening(8080, platform="nt") is None


def test_kill_requires_confirmation_in_non_interactive_mode(qa, capsys):
    """非交互环境默认不杀——这是修复的核心语义。"""
    assert qa._confirm_kill(3000, 4488, interactive=False) is False
    assert "默认不杀" in capsys.readouterr().out


def test_kill_proceeds_when_user_confirms(qa):
    """交互模式下回答 y 才允许终止。"""
    assert qa._confirm_kill(3000, 4488, interactive=True, confirm=lambda _: "y") is True
    assert qa._confirm_kill(3000, 4488, interactive=True, confirm=lambda _: "yes") is True


def test_kill_aborts_on_default_answer(qa):
    """回车（默认 N）必须放弃终止。"""
    assert qa._confirm_kill(3000, 4488, interactive=True, confirm=lambda _: "") is False
    assert qa._confirm_kill(3000, 4488, interactive=True, confirm=lambda _: "n") is False


def test_kill_command_is_printed(qa, monkeypatch, capsys):
    """执行终止前要打印实际命令，便于用户审计。"""
    import subprocess

    calls = []
    monkeypatch.setattr(subprocess, "run", lambda cmd, **k: calls.append(cmd))
    monkeypatch.setattr(qa.time, "sleep", lambda _: None)

    assert qa._kill_pid(4488) is True
    out = capsys.readouterr().out
    assert "执行终止命令" in out
    assert "4488" in out
    assert calls and str(4488) in calls[0]
