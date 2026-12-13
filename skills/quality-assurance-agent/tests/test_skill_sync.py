"""回归测试：skill 同步不能默认写入用户仓库。

历史缺陷
--------
_sync_skill_to_project 在「用户级安装」下会把全部 8 个 skill 复制到当前
仓库的 .claude/skills/。doctor/init 这类流程一旦接上它，就会在用户仓库里
凭空创建一大片未纳管目录，污染版本控制、绕过团队约定。
现在默认只提示不写，确需同步必须显式 allow_write=True。
"""

from __future__ import annotations


def _fake_install(tmp_path):
    """搭一个假的用户级安装目录。"""
    skill_root = tmp_path / "skills" / "quality-assurance-agent"
    skill_root.mkdir(parents=True)
    (skill_root / "SKILL.md").write_text("# qa\n", encoding="utf-8")
    other = tmp_path / "skills" / "qa-risk-analyzer"
    other.mkdir()
    (other / "SKILL.md").write_text("# risk\n", encoding="utf-8")
    return skill_root


def test_default_does_not_write_into_user_repo(qa, tmp_path, monkeypatch):
    """默认调用不得创建 .claude/skills。"""
    skill_root = _fake_install(tmp_path)
    monkeypatch.setattr(qa, "_detect_skill_source", lambda: (skill_root, "user"))
    repo = tmp_path / "project"
    repo.mkdir()

    qa._sync_skill_to_project(repo)

    assert not (repo / ".claude").exists()


def test_explicit_opt_in_syncs(qa, tmp_path, monkeypatch):
    """显式 allow_write=True 时才复制，能力本身仍可用。"""
    skill_root = _fake_install(tmp_path)
    monkeypatch.setattr(qa, "_detect_skill_source", lambda: (skill_root, "user"))
    repo = tmp_path / "project"
    repo.mkdir()

    qa._sync_skill_to_project(repo, allow_write=True, force=True)

    assert (repo / ".claude" / "skills" / "quality-assurance-agent" / "SKILL.md").exists()
    assert (repo / ".claude" / "skills" / "qa-risk-analyzer" / "SKILL.md").exists()


def test_project_mode_is_noop_even_with_opt_in(qa, tmp_path, monkeypatch):
    """项目级安装不需要同步，即使显式开启也不写。"""
    skill_root = _fake_install(tmp_path)
    monkeypatch.setattr(qa, "_detect_skill_source", lambda: (skill_root, "project"))
    repo = tmp_path / "project"
    repo.mkdir()

    qa._sync_skill_to_project(repo, allow_write=True, force=True)

    assert not (repo / ".claude").exists()
