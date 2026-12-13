"""回归测试：报告源指纹必须反映内容，且非 git 目录不污染 stderr。

历史缺陷
--------
① `_compute_hash_of_paths` 只用 `name + mtime`：同名文件换了目录、或内容变了
   但 mtime 没变（解压 / checkout / 容器拷贝都会重置 mtime）时指纹不变，
   「源指纹」就证明不了报告基于哪份数据。
② render-report 在非 git 目录把 `fatal: not a git repository` 直接打到 stderr，
   看起来像渲染失败。
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

TESTS_DIR = Path(__file__).resolve().parent
QA = TESTS_DIR.parent / "scripts" / "qa_agent.py"
FIXED_MTIME = 1_700_000_000


def test_fingerprint_changes_with_content(tmp_path, qa):
    path = tmp_path / "cases.json"
    path.write_text('{"cases": []}', encoding="utf-8")
    os.utime(path, (FIXED_MTIME, FIXED_MTIME))
    before = qa._compute_hash_of_paths([path])

    path.write_text('{"cases": [{"id": "TC-P0-001"}]}', encoding="utf-8")
    os.utime(path, (FIXED_MTIME, FIXED_MTIME))
    after = qa._compute_hash_of_paths([path])

    assert before != after, "mtime 相同但内容变了，指纹必须变"


def test_fingerprint_distinguishes_same_name_in_different_dirs(tmp_path, qa):
    first = tmp_path / "a" / "cases.json"
    second = tmp_path / "b" / "cases.json"
    for path in (first, second):
        path.parent.mkdir()
        path.write_text('{"cases": []}', encoding="utf-8")
        os.utime(path, (FIXED_MTIME, FIXED_MTIME))

    assert qa._compute_hash_of_paths([first]) != qa._compute_hash_of_paths([second])


def test_render_report_in_non_git_dir_keeps_stderr_clean(tmp_path):
    reports = tmp_path / "reports"
    reports.mkdir()
    cases = tmp_path / "cases.json"
    cases.write_text(json.dumps({"cases": []}, ensure_ascii=False), encoding="utf-8")

    proc = subprocess.run(
        [
            sys.executable, str(QA), "render-report",
            "--cases", str(cases),
            "--output", str(reports / "latest-report.html"),
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )

    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "not a git repository" not in proc.stderr, proc.stderr
    assert (reports / "latest-report.html").exists()
