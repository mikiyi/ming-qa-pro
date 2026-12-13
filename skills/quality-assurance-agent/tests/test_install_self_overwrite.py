"""回归测试：安装源与目标相同时必须拒绝，而不是先删源再复制。

历史缺陷
--------
在已安装副本里执行 `install-skill --force` 时 source_root 与 destination_root
是同一份目录：`_install_skills_from` 先 `rmtree(dst)`（= 删掉源），再
`copytree(src, dst)` 必然失败——一次「升级安装」就把现有安装清空。
"""

from __future__ import annotations

import pytest


def test_install_from_same_root_is_rejected(qa, tmp_path):
    root = tmp_path / "skills"
    skill = root / "quality-assurance-agent"
    skill.mkdir(parents=True)
    (skill / "SKILL.md").write_text("keep me", encoding="utf-8")

    with pytest.raises(qa.QaAgentError, match="安装源与目标相同"):
        qa._install_skills_from(root, root, force=True)

    assert (skill / "SKILL.md").read_text(encoding="utf-8") == "keep me"


def test_same_path_handles_case_and_dot_segments(qa, tmp_path):
    """Windows 大小写不敏感、`.`/`..` 段也必须判成同一路径。"""
    target = tmp_path / "skills" / "demo"
    target.mkdir(parents=True)

    assert qa._same_path(target, target / "." / ".." / "demo")
    assert qa._same_path(tmp_path / "a", tmp_path / "b") is False
