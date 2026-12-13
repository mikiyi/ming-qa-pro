"""回归测试：CI 工作流必须带上基础硬化项。

历史缺陷
--------
ci.yml 没有 permissions / concurrency / timeout-minutes，action 用浮动的
`@v4` 标签，也没有静态检查与覆盖率采集——权限过大、可被重复触发占满
runner、供应链风险全落在 tag 上。
"""

from __future__ import annotations

import re
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
CI = REPO_ROOT / ".github" / "workflows" / "ci.yml"


def _text() -> str:
    return CI.read_text(encoding="utf-8")


def test_minimal_permissions_declared():
    assert re.search(r"^permissions:\s*$", _text(), re.MULTILINE)
    assert "contents: read" in _text()


def test_concurrency_cancels_duplicate_runs():
    text = _text()
    assert re.search(r"^concurrency:\s*$", text, re.MULTILINE)
    assert "cancel-in-progress: true" in text


def test_every_job_has_a_timeout():
    text = _text()
    jobs_block = text.split("\njobs:", 1)[1]
    jobs = len(re.findall(r"^  [a-z][a-z0-9-]*:\s*$", jobs_block, re.MULTILINE))
    timeouts = len(re.findall(r"timeout-minutes:", text))
    assert jobs >= 4, f"解析到 {jobs} 个 job，可能匹配规则已失效"
    assert timeouts >= jobs, f"{jobs} 个 job 只有 {timeouts} 个 timeout-minutes"


def test_actions_are_pinned_to_commit_sha():
    """`uses:` 必须固定到 40 位 SHA，不能只写可移动的 tag。"""
    for line in _text().splitlines():
        stripped = line.strip()
        if not stripped.startswith("- uses:") and not stripped.startswith("uses:"):
            continue
        ref = stripped.split("uses:", 1)[1].strip().split()[0]
        name, _, version = ref.partition("@")
        assert re.fullmatch(r"[0-9a-f]{40}", version), f"{name} 未固定到 SHA：{ref}"


def test_ruff_and_coverage_are_wired():
    text = _text()
    assert "ruff check scripts tests" in text
    assert "--cov=scripts" in text
    # 覆盖率只采集、不设阈值（避免把尚未稳定的数字变成阻断项）
    assert "--cov-fail-under" not in text


def test_python39_is_not_scheduled_on_rolling_ubuntu():
    """ubuntu-latest 已滚到 24.04+（26.04）的工具缓存，不再提供 3.9。

    setup-python 会直接失败并报 "The version '3.9' ... was not found"，
    matrix 里必须把最低版本单独落到 ubuntu-22.04 上。
    """
    text = _text()
    assert re.search(
        r"exclude:\s*\n\s*-\s*os:\s*ubuntu-latest\s*\n\s*python:\s*[\"']3\.9[\"']", text
    ), "缺少 exclude：3.9 仍被安排在 ubuntu-latest"
    assert re.search(
        r"include:\s*\n\s*-\s*os:\s*ubuntu-22\.04\s*\n\s*python:\s*[\"']3\.9[\"']", text
    ), "缺少 include：3.9 没有落到 ubuntu-22.04"
