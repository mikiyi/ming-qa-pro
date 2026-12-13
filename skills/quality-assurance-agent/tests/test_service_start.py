"""回归测试：自动起服务的日志句柄必须及时关闭。

历史缺陷
--------
`stdout=open(str(log_file), "w")` 把文件对象内联传进 Popen，既没赋值也没关闭，
句柄一直留到解释器退出；Windows 上日志文件因此长期被锁，用户想删除/查看会被拒。
"""

from __future__ import annotations

import subprocess


def _target():
    return {"name": "backend", "url": "http://127.0.0.1:18080", "projectPath": "."}


def _services():
    return [{"id": "backend", "startCmd": "echo start-backend", "dir": ""}]


def _prepare(qa, tmp_path, monkeypatch):
    monkeypatch.setattr(qa, "probe_http_url", lambda *a, **k: {"ok": False})
    monkeypatch.setattr(qa, "_port_listening", lambda *a, **k: None)
    captured = {}

    def fake_popen(*args, **kwargs):
        captured["stdout"] = kwargs.get("stdout")
        return object()

    monkeypatch.setattr(subprocess, "Popen", fake_popen)
    return captured


def test_log_handle_closed_after_spawn(qa, tmp_path, monkeypatch, capsys):
    """Popen 返回后句柄必须关闭，且启动前打印命令。"""
    captured = _prepare(qa, tmp_path, monkeypatch)

    result = qa._auto_start_one(_target(), _services(), tmp_path, 0, False)

    assert result["started"] is True  # 超时未就绪，但进程已拉起
    assert captured["stdout"] is not None
    assert captured["stdout"].closed is True
    out = capsys.readouterr().out
    assert "启动 backend" in out
    assert "echo start-backend" in out


def test_log_handle_closed_when_spawn_raises(qa, tmp_path, monkeypatch):
    """Popen 抛异常时也不能泄漏句柄。"""
    captured = _prepare(qa, tmp_path, monkeypatch)

    def boom(*args, **kwargs):
        captured["stdout"] = kwargs.get("stdout")
        raise OSError("spawn failed")

    monkeypatch.setattr(subprocess, "Popen", boom)

    result = qa._auto_start_one(_target(), _services(), tmp_path, 0, False)

    assert result["ok"] is False
    assert "启动失败" in result["detail"]
    assert captured["stdout"].closed is True


def test_dead_process_fails_fast(qa, tmp_path, monkeypatch):
    """启动命令秒退时不能空等满 --start-timeout。"""
    import time

    monkeypatch.setattr(qa, "probe_http_url", lambda *a, **k: {"ok": False})
    monkeypatch.setattr(qa, "_port_listening", lambda *a, **k: None)

    class DeadProc:
        returncode = 3

        def poll(self):
            return 3

    monkeypatch.setattr(subprocess, "Popen", lambda *a, **k: DeadProc())

    started = time.time()
    result = qa._auto_start_one(_target(), _services(), tmp_path, 30, False)
    elapsed = time.time() - started

    assert result["ok"] is False
    assert "进程已退出" in result["detail"]
    assert elapsed < 5, f"应快速失败，实际等待 {elapsed:.1f}s"
