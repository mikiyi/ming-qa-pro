"""回归测试：运行态与报告默认不能被 git 跟踪。

历史缺陷
--------
`.qa-agent/reports/` 被放进 tracked 目录并在 .gitignore 里用 `!/reports/`
反向放行。报告里含执行日志、内网地址、账号等运行痕迹，默认提交进用户仓库
既污染 diff 也可能泄漏。需要留档时用显式开关 --track-reports。

S2 起运行态统一收敛到 `.qa-agent/current/`（含 runs/ 与 report.html），
默认整体忽略；--track-reports 只放行 current/report*.html。
"""

from __future__ import annotations

import argparse


def _layout(qa, repo, *, track_reports: bool, root_gitignore: bool = False):
    return qa.init_layout(
        argparse.Namespace(
            repo=str(repo),
            write_gitignore=True,
            root_gitignore=root_gitignore,
            track_reports=track_reports,
            json=None,
        )
    )


def test_reports_not_tracked_by_default(qa, tmp_path):
    """默认：current 整个运行态目录（含报告）都被忽略。"""
    _layout(qa, tmp_path, track_reports=False)

    lines = (tmp_path / ".qa-agent" / ".gitignore").read_text(encoding="utf-8").splitlines()
    assert "/current/" in lines
    assert "!/current/report.html" not in lines
    assert "current" in qa.QA_LAYOUT_RUNTIME_DIRS
    assert "reports" not in qa.QA_LAYOUT_TRACKED_DIRS


def test_reports_can_be_opted_in(qa, tmp_path):
    """显式开关：--track-reports 只放行 current/report*.html。"""
    _layout(qa, tmp_path, track_reports=True)

    lines = (tmp_path / ".qa-agent" / ".gitignore").read_text(encoding="utf-8").splitlines()
    assert "/current/*" in lines
    assert "!/current/report.html" in lines
    assert "current" in qa.QA_LAYOUT_RUNTIME_DIRS


def test_root_gitignore_snippet_does_not_unignore_reports_by_default(qa, tmp_path):
    """根 .gitignore 片段不能再带报告的反向放行。"""
    _layout(qa, tmp_path, track_reports=False, root_gitignore=True)

    root = (tmp_path / ".gitignore").read_text(encoding="utf-8")
    assert "!.qa-agent/current/report.html" not in root
    assert "!.qa-agent/config/" in root


def test_root_gitignore_snippet_opt_in(qa, tmp_path):
    """显式开关打开时，根片段才放行报告。"""
    _layout(qa, tmp_path, track_reports=True, root_gitignore=True)

    root = (tmp_path / ".gitignore").read_text(encoding="utf-8")
    assert "!.qa-agent/current/report.html" in root


def test_reports_dir_still_created(qa, tmp_path):
    """不跟踪不等于不创建：流程仍需要 current/ 与 current/runs/ 落盘。"""
    _layout(qa, tmp_path, track_reports=False)

    assert (tmp_path / ".qa-agent" / "current").is_dir()
    assert (tmp_path / ".qa-agent" / "current" / "runs").is_dir()
    assert not (tmp_path / ".qa-agent" / "current" / ".gitkeep").exists()
