"""回归测试：知识库与 manifest 不得静默吞掉损坏内容，模块名不得穿越目录。

历史缺陷
--------
① 读取端把 JSONDecodeError 吞成 `{}`，紧接着的写入把损坏文件（或带 BOM 的文件）
   整份替换成空数据——只读命令也会静默丢数据。
② `save_knowledge` 直接拼 `f"{module}.json"`，`--module ../evil` 能写到
   `.qa-agent/` 之外。
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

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


def test_knowledge_file_with_bom_is_readable(tmp_path):
    knowledge_dir = tmp_path / ".qa-agent" / "knowledge"
    knowledge_dir.mkdir(parents=True)
    entries = [{"category": "bug-pattern", "summary": "带 BOM 的历史文件"}]
    (knowledge_dir / "order.json").write_text(
        "\ufeff" + json.dumps(entries, ensure_ascii=False), encoding="utf-8"
    )

    proc = _run("show-knowledge", "--repo", str(tmp_path), "--module", "order")

    assert proc.returncode == 0, proc.stdout + proc.stderr
    data = json.loads(proc.stdout)
    assert data["order"][0]["summary"] == "带 BOM 的历史文件"


def test_corrupt_knowledge_is_reported_and_not_overwritten(tmp_path):
    knowledge_dir = tmp_path / ".qa-agent" / "knowledge"
    knowledge_dir.mkdir(parents=True)
    path = knowledge_dir / "order.json"
    path.write_text("{ 这不是 JSON", encoding="utf-8")

    proc = _run(
        "save-knowledge", "--repo", str(tmp_path),
        "--module", "order", "--category", "bug-pattern", "--summary", "新经验",
    )

    assert proc.returncode == 1, proc.stdout + proc.stderr
    assert "损坏" in proc.stderr
    assert "Traceback" not in proc.stderr
    assert path.read_text(encoding="utf-8") == "{ 这不是 JSON", "损坏文件不能被静默覆盖"


def test_module_name_with_path_traversal_is_rejected(tmp_path):
    proc = _run(
        "save-knowledge", "--repo", str(tmp_path),
        "--module", "../evil", "--category", "bug-pattern", "--summary", "逃逸",
    )

    assert proc.returncode == 1, proc.stdout + proc.stderr
    assert not (tmp_path / ".qa-agent" / "evil.json").exists()
    assert not (tmp_path / "evil.json").exists()


def test_safe_name_slug_rejects_unsafe_values(qa):
    for bad in ("", "..", ".", "../x", "a/b", "a\\b", "bad:name"):
        with pytest.raises(qa.QaAgentError):
            qa.safe_name_slug(bad, label="模块名")
    assert qa.safe_name_slug(" order-flow ", label="模块名") == "order-flow"


def test_corrupt_manifest_raises_and_stays_untouched(qa, tmp_path):
    manifest = tmp_path / ".qa-agent" / "current" / "manifest.json"
    manifest.parent.mkdir(parents=True)
    manifest.write_text("{ 坏掉的 manifest", encoding="utf-8")

    with pytest.raises(qa.QaAgentError, match="manifest"):
        qa.update_manifest(tmp_path, stage="risk-analyzer")

    assert manifest.read_text(encoding="utf-8") == "{ 坏掉的 manifest"


def test_manifest_with_bom_can_be_updated(qa, tmp_path):
    manifest = tmp_path / ".qa-agent" / "current" / "manifest.json"
    manifest.parent.mkdir(parents=True)
    manifest.write_text('\ufeff{"version": "1.0", "artifacts": {}}', encoding="utf-8")

    qa.update_manifest(tmp_path, stage="risk-analyzer")

    data = json.loads(manifest.read_text(encoding="utf-8-sig"))
    assert data["currentStage"] == "risk-analyzer"
