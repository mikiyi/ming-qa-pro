"""回归测试：atomic-commit 只提交本次指定路径。

历史缺陷：只对指定 paths 做 git add，却执行无 pathspec 的 git commit，
把用户预先暂存的其他文件一起带进提交。
"""

from __future__ import annotations

import argparse
import subprocess


def _git(repo, *args):
    return subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True,
                          text=True, encoding="utf-8", errors="replace")


def _init_repo(repo):
    _git(repo, "init")
    _git(repo, "config", "user.email", "qa@example.com")
    _git(repo, "config", "user.name", "QA")


def test_atomic_commit_excludes_pre_staged_files(qa, tmp_path):
    repo = tmp_path
    _init_repo(repo)
    (repo / "a.txt").write_text("a", encoding="utf-8")
    (repo / "b.txt").write_text("b", encoding="utf-8")
    _git(repo, "add", "b.txt")  # 用户自己预暂存的文件

    qa.atomic_commit(argparse.Namespace(
        repo=str(repo), paths=["a.txt"], message="qa fix", body=None, config=None,
    ))

    committed = _git(repo, "show", "--name-only", "--pretty=format:", "HEAD").stdout.split()
    assert committed == ["a.txt"], f"提交混入了本次之外的文件：{committed}"
    staged = _git(repo, "diff", "--cached", "--name-only").stdout.split()
    assert "b.txt" in staged, "用户预暂存的文件必须留在暂存区"
