"""回归测试：通用 JSON IO 的失败语义与原子写。

历史缺陷
--------
read_json 直接抛 JSONDecodeError/OSError，main 只处理 QaAgentError，CLI 会裸栈；
write_json 直接覆盖写，进程中断会留下截断的 JSON，整份产物报废。
"""

from __future__ import annotations

import pytest


def test_read_json_missing_raises_qa_error(qa, tmp_path):
    with pytest.raises(qa.QaAgentError) as excinfo:
        qa.read_json(tmp_path / "nope.json")

    assert "读取 JSON 失败" in str(excinfo.value)


def test_read_json_corrupt_raises_qa_error(qa, tmp_path):
    target = tmp_path / "bad.json"
    target.write_text("{broken", encoding="utf-8")

    with pytest.raises(qa.QaAgentError) as excinfo:
        qa.read_json(target)

    assert "JSON 内容损坏" in str(excinfo.value)


def test_write_json_is_atomic_and_leaves_no_temp_files(qa, tmp_path):
    target = tmp_path / "out.json"

    qa.write_json(target, {"a": "中文"})

    assert target.read_text("utf-8") == '{\n  "a": "中文"\n}\n'
    assert [p.name for p in tmp_path.iterdir() if p.name.endswith(".tmp")] == []


def test_write_json_overwrites_existing_file(qa, tmp_path):
    target = tmp_path / "out.json"
    target.write_text('{"old": true}', encoding="utf-8")

    qa.write_json(target, {"new": True})

    assert qa.read_json(target) == {"new": True}
