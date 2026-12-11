#!/usr/bin/env python3
"""回归测试：内部标识扫描必须抓住变体写法，且不回显命中词。

两个历史缺陷
------------
① CI 原先用 grep 只匹配连字符写法，同一标识的驼峰写法一个都抓不到。
   我按原规则把仓库扫了一遍，结果是 NO MATCH，而驼峰写法仍留在 argparse
   帮助文本、CLI 文档与 4 个测试文件里。
② 规则词表直接写在公开的 ci.yml 里，blocklist 本身成了泄漏源。

本文件自身不得把词写回去：探测词一律用片段拼接，私网 IP 也用列表 join。
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

TESTS_DIR = Path(__file__).resolve().parent
REPO_ROOT = TESTS_DIR.parents[2]
QA = TESTS_DIR.parent / "scripts" / "qa_agent.py"

# 探针词：拼出来是为了让「仓库自检」用例不会扫到自己。
PROBE = "open" + "box"
PROBE2 = "blind" + "box"


def _scan(tmp_path: Path, text: str, sentinels: list[str] | None = None) -> dict:
    from qa_core.internal_refs import scan_paths

    target = tmp_path / "sample.py"
    target.write_text(text, encoding="utf-8")
    return scan_paths([target], [PROBE] if sentinels is None else sentinels, repo_root=tmp_path)


def test_camel_case_variant_is_detected(tmp_path):
    """驼峰写法必须命中——这正是旧 grep 规则漏掉的那一类。"""
    text = "class Open" + "Box" + "ServiceImpl:\n    pass\n"

    result = _scan(tmp_path, text)

    assert result["status"] == "failed"
    assert result["findings"][0]["rule"] == "sentinel"


def test_separator_variants_are_detected(tmp_path):
    """连字符、下划线、全大写三种写法都要命中，不能只认一种。"""
    joined = PROBE.upper()
    text = "\n".join([
        "host: " + PROBE[0:4] + "-" + PROBE[4:],
        "path: " + PROBE[0:4] + "_" + PROBE[4:],
        "name: " + joined,
    ])

    result = _scan(tmp_path, text)

    assert len(result["findings"]) == 3, result["findings"]


def test_findings_do_not_echo_the_matched_word(tmp_path):
    """CI 日志是公开的：命中结果只能回显位置，不能回显词本身。"""
    text = "class Open" + "Box" + "ServiceImpl:\n    pass\n"

    dump = json.dumps(_scan(tmp_path, text), ensure_ascii=False)

    assert PROBE not in dump
    assert PROBE.upper() not in dump


def test_private_ip_rule_still_runs(tmp_path):
    """没有词表时通用规则依旧生效：私有网段 IP 不允许进公开仓库。"""
    text = "host = " + ".".join(["192", "168", "1", "20"]) + "\n"

    result = _scan(tmp_path, text, sentinels=[])

    assert result["status"] == "failed"
    assert result["findings"][0]["rule"] == "private-ip"


def test_clean_file_passes(tmp_path):
    result = _scan(tmp_path, "host = 127.0.0.1\nname = demo-service\n")

    assert result["status"] == "passed"
    assert result["findings"] == []


def test_cli_refuses_to_run_without_sentinels_when_required(tmp_path):
    """主干分支上词表缺失必须直接失败，否则保护会静默消失。"""
    env = dict(os.environ, INTERNAL_SENTINELS="", PYTHONIOENCODING="utf-8")

    proc = subprocess.run(
        [sys.executable, str(QA), "check-internal-refs", str(tmp_path), "--require-sentinels"],
        cwd=str(tmp_path),
        capture_output=True,
        text=True,
        errors="replace",
        env=env,
    )

    assert proc.returncode != 0
    assert "未配置哨兵词表" in (proc.stdout + proc.stderr)


def test_repository_itself_has_no_internal_identifiers():
    """仓库自检：清理前这条会红，清理后必须绿。"""
    from qa_core.internal_refs import scan_paths

    result = scan_paths([REPO_ROOT], [PROBE, PROBE2], repo_root=REPO_ROOT)

    assert result["findings"] == [], f"仍有内部标识：{result['findings']}"
