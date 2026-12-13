"""回归测试：safe-write-json 必须先校验后落盘。

历史缺陷
--------
函数先 path.write_text(content)，再校验 JSON 与 U+FFFD。校验失败只返回
ok=False，但磁盘上的旧文件已经被坏内容覆盖——「安全写入」成了数据丢失入口。
"""

from __future__ import annotations


def _tmp_files(directory):
    return [p.name for p in directory.iterdir() if p.name.endswith(".tmp")]


def test_valid_json_is_written(qa, tmp_path):
    target = tmp_path / "out.json"

    result = qa.safe_write_json(target, '{"a": 1}')

    assert result["ok"] is True
    assert target.read_text("utf-8") == '{"a": 1}'
    assert _tmp_files(tmp_path) == []


def test_invalid_json_does_not_clobber_existing_file(qa, tmp_path):
    target = tmp_path / "out.json"
    target.write_text('{"keep": true}', encoding="utf-8")

    result = qa.safe_write_json(target, '{"broken": ')

    assert result["ok"] is False
    assert "JSON 解析失败" in result["error"]
    assert target.read_text("utf-8") == '{"keep": true}'
    assert _tmp_files(tmp_path) == []


def test_mojibake_does_not_clobber_existing_file(qa, tmp_path):
    target = tmp_path / "out.json"
    target.write_text('{"keep": true}', encoding="utf-8")

    result = qa.safe_write_json(target, '{"name": "bad\ufffdvalue"}')

    assert result["ok"] is False
    assert "U+FFFD" in result["error"]
    assert result["mojibake"]
    assert target.read_text("utf-8") == '{"keep": true}'
    assert _tmp_files(tmp_path) == []


def test_json_list_root_is_allowed(qa, tmp_path):
    target = tmp_path / "out.json"

    result = qa.safe_write_json(target, "[1, 2]")

    assert result["ok"] is True
    assert result["top_keys"] == ["<list>"]
