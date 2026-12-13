"""回归测试：doctor 是体检命令，不得产生安装副作用。

历史缺陷
--------
doctor 检测到缺 Playwright Test Agents 时会直接执行
`npx playwright init-agents`：在空仓库跑一次体检，就会向用户仓库写入
.claude/agents / .codex/agents 并联网下载。体检应该是只读的。
现在只报告缺失并给出显式安装命令。
"""

from __future__ import annotations


def test_doctor_never_auto_installs_agents(qa, tmp_path, monkeypatch):
    """doctor 全程不得调用安装函数（调用即抛 AssertionError）。"""
    args = qa.build_parser().parse_args(["doctor", "--repo", str(tmp_path)])

    def boom(*_args, **_kwargs):
        raise AssertionError("doctor 不得自动安装 Playwright Test Agents")

    monkeypatch.setattr(qa, "install_playwright_agents_in_repo", boom)

    # 不抛异常即说明没有触发安装
    qa.doctor(args)


def test_doctor_points_to_explicit_install_command(qa, tmp_path, capsys):
    """缺失时要给出可直接执行的下一步，而不是替用户做主。"""
    args = qa.build_parser().parse_args(["doctor", "--repo", str(tmp_path)])

    qa.doctor(args)

    out = capsys.readouterr().out
    assert "install-playwright-agents" in out
