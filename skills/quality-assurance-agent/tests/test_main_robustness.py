"""回归测试：CLI 入口的版本开关位置与异常出口。

历史缺陷
--------
① `--version` / `-V` 在 argv 任意位置都被拦截：`run-with-env --extra K=--version`
   这类合法取值会被当成版本请求，直接打印版本号并以 0 退出，脚本根本没跑。
② main 只捕 QaAgentError，权限不足、文件被占用等 OSError 直接裸抛 traceback；
   子进程超时同样无人接管。
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

TESTS_DIR = Path(__file__).resolve().parent
QA = TESTS_DIR.parent / "scripts" / "qa_agent.py"


def _run(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(QA), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )


def test_version_as_first_argument_works():
    proc = _run("--version")

    assert proc.returncode == 0, proc.stderr
    assert proc.stdout.strip(), "版本号不应为空"


def test_version_like_value_is_not_intercepted():
    """`show-knowledge --version` 不是版本请求：应报参数错误，而不是打印版本号退出。"""
    proc = _run("show-knowledge", "--version")

    assert proc.returncode != 0, proc.stdout + proc.stderr
    assert proc.stdout.strip() == "", f"不应把版本号当输出：{proc.stdout!r}"


def test_oserror_becomes_chinese_error(qa, monkeypatch, capsys):
    def boom(_path):
        raise OSError("拒绝访问")

    monkeypatch.setattr(qa, "load_local_env", boom)

    assert qa.main(["version"]) == 2
    captured = capsys.readouterr()
    assert "文件或系统操作失败" in captured.err
    assert "Traceback" not in captured.err


def test_timeout_expired_becomes_exit_code_2(qa, monkeypatch, capsys):
    def boom(_path):
        raise qa.subprocess.TimeoutExpired(cmd=["git", "status"], timeout=5)

    monkeypatch.setattr(qa, "load_local_env", boom)

    assert qa.main(["version"]) == 2
    assert "超时" in capsys.readouterr().err
