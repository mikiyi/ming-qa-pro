"""回归测试：配置语法错误不能被静默吞掉。

历史缺陷
--------
load_config 用 `except Exception` 包住 yaml.safe_load：配置缩进写错时
静默回退到手写子集解析器，门禁命令集合变成空 → run-loop 判 skipped，
使用者却看不出配置本身有问题。只有「pyyaml 未安装」才允许回退。
"""

from __future__ import annotations

import sys
import types

import pytest


def _fake_yaml(monkeypatch):
    """注入一个假的 yaml 模块，避免测试结果依赖环境里是否装了 pyyaml。"""

    class YAMLError(Exception):
        pass

    module = types.ModuleType("yaml")
    module.YAMLError = YAMLError  # type: ignore[attr-defined]
    module.safe_load = lambda text: {}  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "yaml", module)
    return module


def test_yaml_syntax_error_is_reported(qa, tmp_path, monkeypatch):
    """yaml 语法错误必须抛 QaAgentError，不能静默降级。"""
    module = _fake_yaml(monkeypatch)

    def boom(text):
        raise module.YAMLError("mapping values are not allowed here")

    module.safe_load = boom  # type: ignore[attr-defined]

    config = tmp_path / "bad.yaml"
    config.write_text("commands: [oops\n", encoding="utf-8")

    with pytest.raises(qa.QaAgentError) as excinfo:
        qa.load_config(config)

    assert "语法错误" in str(excinfo.value)


def test_missing_pyyaml_falls_back_to_subset_parser(qa, tmp_path, monkeypatch):
    """没装 pyyaml 是预期路径：必须回退到子集解析器，而不是报错。"""
    monkeypatch.setitem(sys.modules, "yaml", None)  # 让 import yaml 抛 ImportError

    config = tmp_path / "ok.yaml"
    config.write_text("commands: {}\nqualityGates:\n  maxRepairLoops: 3\n", encoding="utf-8")

    data = qa.load_config(config)

    assert data["commands"] == {}
    assert data["qualityGates"]["maxRepairLoops"] == 3


def test_yaml_module_success_path(qa, tmp_path, monkeypatch):
    """pyyaml 可用时正常解析。"""
    _fake_yaml(monkeypatch)

    config = tmp_path / "ok.yaml"
    config.write_text("commands: {}\n", encoding="utf-8")

    assert qa.load_config(config) == {}


def test_json_syntax_error_is_reported(qa, tmp_path):
    """JSON 配置写错也要明确报错（原来直接抛 json.JSONDecodeError，缺上下文）。"""
    config = tmp_path / "bad.json"
    config.write_text("{oops", encoding="utf-8")

    with pytest.raises(qa.QaAgentError) as excinfo:
        qa.load_config(config)

    assert "语法错误" in str(excinfo.value)


def test_json_array_root_is_rejected(qa, tmp_path):
    """配置根必须是 mapping；数组到下游会 AttributeError 裸栈。"""
    config = tmp_path / "list.json"
    config.write_text("[1, 2]", encoding="utf-8")

    with pytest.raises(qa.QaAgentError) as excinfo:
        qa.load_config(config)

    assert "必须是 mapping" in str(excinfo.value)


def test_yaml_non_mapping_root_is_rejected(qa, tmp_path, monkeypatch):
    """pyyaml 返回列表/字符串时同样要报错，而不是原样往下传。"""
    module = _fake_yaml(monkeypatch)
    module.safe_load = lambda text: ["a", "b"]  # type: ignore[attr-defined]

    config = tmp_path / "list.yaml"
    config.write_text("- a\n- b\n", encoding="utf-8")

    with pytest.raises(qa.QaAgentError) as excinfo:
        qa.load_config(config)

    assert "必须是 mapping" in str(excinfo.value)
