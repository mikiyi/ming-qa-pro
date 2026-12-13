"""回归测试：manifest 的读-改-写必须串行，锁文件不能永久锁死。

历史缺陷
--------
`update_manifest` 直接读-改-写：两个 skill 同时更新时，后写的一方会把先写的
阶段状态整段覆盖。CI / run-loop 并发跑阶段时会随机丢键。
"""

from __future__ import annotations

import json
import os
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest


def _manifest(tmp_path: Path) -> Path:
    return tmp_path / ".qa-agent" / "current" / "manifest.json"


def test_live_lock_blocks_and_times_out(qa, tmp_path, monkeypatch):
    manifest = _manifest(tmp_path)
    manifest.parent.mkdir(parents=True)
    lock = manifest.with_suffix(".lock")
    lock.write_text("", encoding="utf-8")
    monkeypatch.setattr(qa, "_MANIFEST_LOCK_TIMEOUT", 0.2)

    with pytest.raises(qa.QaAgentError, match="锁"):
        qa.update_manifest(tmp_path, stage="risk-analyzer")

    assert not manifest.exists(), "拿不到锁时不能写 manifest"


def test_stale_lock_is_reclaimed(qa, tmp_path):
    manifest = _manifest(tmp_path)
    manifest.parent.mkdir(parents=True)
    lock = manifest.with_suffix(".lock")
    lock.write_text("", encoding="utf-8")
    stale = time.time() - 3600
    os.utime(lock, (stale, stale))

    qa.update_manifest(tmp_path, stage="risk-analyzer")

    data = json.loads(manifest.read_text(encoding="utf-8"))
    assert data["currentStage"] == "risk-analyzer"
    assert not lock.exists(), "写完必须释放锁"


def test_concurrent_updates_keep_every_key(qa, tmp_path):
    def worker(index: int) -> None:
        qa.update_manifest(tmp_path, status={f"key{index}": "done"})

    with ThreadPoolExecutor(max_workers=8) as pool:
        list(pool.map(worker, range(8)))

    data = json.loads(_manifest(tmp_path).read_text(encoding="utf-8"))
    assert set(data["status"]) == {f"key{i}" for i in range(8)}
