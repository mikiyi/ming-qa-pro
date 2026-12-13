"""回归测试：QA 衍生文件的测试根可配置（S1 路径配置化）。

目标：配置 `paths.testsRoot` 后，测试脚本、E2E fixture、Playwright 检测
统一收敛到该目录（如 .qa-agent/tests）；未配置时保持旧的 tests/ 布局。
"""

from __future__ import annotations

import json

CASE = {"id": "TC-P0-001", "module": "order", "title": "下单"}


def _write_config(repo, body: str):
    config = repo / ".qa-agent" / "config" / "qa-agent.config.yaml"
    config.parent.mkdir(parents=True, exist_ok=True)
    config.write_text(body, encoding="utf-8")
    return config


def test_default_tests_root_is_tests(qa, tmp_path):
    """未配置时保持旧行为，老项目零感知。"""
    assert qa.get_tests_root(tmp_path) == (tmp_path / "tests").resolve()


def test_configured_tests_root_is_used(qa, tmp_path):
    _write_config(tmp_path, 'paths:\n  testsRoot: ".qa-agent/tests"\n')

    assert qa.get_tests_root(tmp_path) == (tmp_path / ".qa-agent" / "tests").resolve()


def test_playwright_dir_falls_back_to_tests_root(qa, tmp_path):
    """只配 testsRoot 时，Playwright 运行时也跟着收敛。"""
    _write_config(tmp_path, 'paths:\n  testsRoot: ".qa-agent/tests"\n')

    assert qa.get_playwright_dir(tmp_path) == (tmp_path / ".qa-agent" / "tests").resolve()


def test_playwright_dir_prefers_legacy_key(qa, tmp_path):
    """历史 playwright.dir 优先级更高，避免破坏已有项目。"""
    _write_config(tmp_path, 'playwright:\n  dir: "e2e"\npaths:\n  testsRoot: ".qa-agent/tests"\n')

    assert qa.get_playwright_dir(tmp_path) == (tmp_path / "e2e").resolve()


def test_target_file_uses_tests_root_when_configured(qa):
    api = qa.target_file_for_task(CASE, "api", ".", 1, "node", tests_root=".qa-agent/tests")
    e2e = qa.target_file_for_task(CASE, "e2e", ".", 1, "node", tests_root=".qa-agent/tests")
    unit = qa.target_file_for_task(CASE, "unit", ".", 1, "node", tests_root=".qa-agent/tests")

    assert api == ".qa-agent/tests/api/order/tc-p0-001.sh"
    assert e2e == ".qa-agent/tests/e2e/order/tc-p0-001.spec.ts"
    assert unit == ".qa-agent/tests/unit/order.test.mjs"


def test_target_file_keeps_legacy_layout_by_default(qa):
    api = qa.target_file_for_task(CASE, "api", "frontend", 1, "node")
    unit = qa.target_file_for_task(CASE, "unit", "frontend", 1, "node")

    assert api == "tests/api/order/tc-p0-001.sh"
    assert unit == "frontend/tests/order.test.mjs"


def test_target_file_maven_layout_not_affected(qa):
    target = qa.target_file_for_task(CASE, "api", "backend", 1, "maven", tests_root=".qa-agent/tests")

    assert target == "backend/src/test/java/qa/OrderApiTest.java"


def test_seed_e2e_lib_follows_tests_root(qa, tmp_path):
    _write_config(tmp_path, 'paths:\n  testsRoot: ".qa-agent/tests"\n')

    target = qa.seed_e2e_lib(tmp_path)

    expected = (tmp_path / ".qa-agent" / "tests" / "e2e" / "lib" / "e2e-fixture.js").resolve()
    assert target == str(expected)
    assert expected.exists()


def test_detect_playwright_assets_sees_converged_dir(qa, tmp_path):
    """收敛目录在 .qa-agent 下，默认扫描会跳过，检测逻辑必须显式补上。"""
    _write_config(tmp_path, 'paths:\n  testsRoot: ".qa-agent/tests"\n')
    tests_root = tmp_path / ".qa-agent" / "tests"
    tests_root.mkdir(parents=True)
    (tests_root / "playwright.config.js").write_text(
        "module.exports = { testDir: './e2e' };", encoding="utf-8"
    )
    (tests_root / "package.json").write_text(
        json.dumps({"devDependencies": {"@playwright/test": "^1.0.0"}}), encoding="utf-8"
    )

    assets = qa.detect_playwright_assets(tmp_path)

    assert assets["available"] is True
    assert any(item["path"].endswith("playwright.config.js") for item in assets["configs"])
    assert assets["runtime"]["declared"] is True


def test_config_template_defaults_to_converged_tests_root(qa):
    """新项目默认写到 .qa-agent/tests，实现「衍生文件集中一个目录」。"""
    text = qa.render_config_yaml("main", {})

    assert "paths:" in text
    assert ".qa-agent/tests" in text


def test_relocate_playwright_scaffolding(qa, tmp_path):
    """init-agents 写在根的 seed/specs 应收敛，agent 协议目录保持原位。"""
    (tmp_path / "seed.spec.ts").write_text("seed", encoding="utf-8")
    (tmp_path / "specs").mkdir()
    (tmp_path / "specs" / "README.md").write_text("readme", encoding="utf-8")
    (tmp_path / ".claude" / "agents").mkdir(parents=True)
    (tmp_path / ".claude" / "agents" / "planner.md").write_text("agent", encoding="utf-8")

    moved = qa._relocate_playwright_scaffolding(tmp_path, had_seed=False, had_specs=False)

    assert not (tmp_path / "seed.spec.ts").exists()
    assert not (tmp_path / "specs").exists()
    assert (tmp_path / "tests" / "seed.spec.ts").is_file()
    assert (tmp_path / "tests" / "specs" / "README.md").is_file()
    assert (tmp_path / ".claude" / "agents" / "planner.md").is_file()
    assert moved["seed"].endswith("seed.spec.ts")


def test_relocate_keeps_user_specs(qa, tmp_path):
    """调用前已存在的 specs/ 属于用户资产，不能动。"""
    (tmp_path / "specs").mkdir()
    (tmp_path / "specs" / "README.md").write_text("user", encoding="utf-8")

    qa._relocate_playwright_scaffolding(tmp_path, had_seed=True, had_specs=True)

    assert (tmp_path / "specs" / "README.md").is_file()
    assert not (tmp_path / "tests" / "specs").exists()


def test_seed_playwright_templates_rewrites_seed_path(qa, tmp_path):
    """Test Agents 模板里的 seed 引用必须跟随 testsRoot，否则指向不存在的文件。"""
    _write_config(tmp_path, 'paths:\n  testsRoot: ".qa-agent/tests"\n')

    written = qa.seed_playwright_templates(tmp_path)

    toml_path = tmp_path / ".codex" / "agents" / "playwright_test_generator.toml"
    text = toml_path.read_text(encoding="utf-8")
    assert ".qa-agent/tests/seed.spec.ts" in text
    assert ".qa-agent/tests/specs/plan.md" in text
    assert written
