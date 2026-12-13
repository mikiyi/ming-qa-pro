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

import pytest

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
        encoding="utf-8",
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


def _run_cli(cwd: Path, *args: str) -> subprocess.CompletedProcess:
    env = dict(os.environ, INTERNAL_SENTINELS="", PYTHONIOENCODING="utf-8")
    return subprocess.run(
        [sys.executable, str(QA), "check-internal-refs", *args],
        cwd=str(cwd),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=env,
    )


def test_missing_path_fails_closed(tmp_path):
    """路径写错不能当成「扫过了、没问题」——CI 里拼错参数必须红。"""
    proc = _run_cli(tmp_path, str(tmp_path / "no-such-dir"), "--strict")

    combined = proc.stdout + proc.stderr
    assert proc.returncode != 0, combined
    assert "扫描路径不存在" in combined


def test_empty_scan_fails_under_strict(tmp_path):
    """一个文件都没扫到，--strict 下不能判通过，否则门禁等于空转。"""
    proc = _run_cli(tmp_path, str(tmp_path), "--strict")

    combined = proc.stdout + proc.stderr
    assert proc.returncode != 0, combined
    assert "未扫描到任何可检查文件" in combined


def test_superpowers_dir_is_skipped(tmp_path):
    """docs/superpowers 是 gitignored 的 AI 协作产物，可能合法含内部词，不得误报。"""
    from qa_core.internal_refs import scan_paths

    notes = tmp_path / "docs" / "superpowers"
    notes.mkdir(parents=True)
    (notes / "notes.md").write_text("内部代号 " + PROBE + "\n", encoding="utf-8")
    (tmp_path / "app.py").write_text("print('ok')\n", encoding="utf-8")

    result = scan_paths([tmp_path], [PROBE], repo_root=tmp_path)

    assert result["status"] == "passed", result["findings"]
    assert result["filesScanned"] == 1


def test_rule_file_can_be_excluded(tmp_path):
    """CI 自己的 workflow 里会出现内网 IP 示例，必须能显式排除，否则门禁自伤。"""
    private_ip = ".".join(["10", "1", "2", "3"])
    workflows = tmp_path / ".github" / "workflows"
    workflows.mkdir(parents=True)
    (workflows / "ci.yml").write_text(f"example: {private_ip}\n", encoding="utf-8")
    (tmp_path / "app.py").write_text("print('ok')\n", encoding="utf-8")

    hit = _run_cli(tmp_path, ".", "--strict")
    assert hit.returncode != 0, "未排除时应当命中内网 IP"

    ok = _run_cli(
        tmp_path, ".", "--strict", "--exclude-path", ".github/workflows/ci.yml"
    )
    assert ok.returncode == 0, ok.stdout + ok.stderr


def test_exclude_path_rejects_directory(tmp_path):
    """只支持排除文件：传目录必须报错，不能静默不生效。"""
    vendor = tmp_path / "vendor"
    vendor.mkdir()
    (vendor / "leak.py").write_text("print(1)\n", encoding="utf-8")
    (tmp_path / "app.py").write_text("print('ok')\n", encoding="utf-8")

    proc = _run_cli(tmp_path, ".", "--strict", "--exclude-path", "vendor")

    combined = proc.stdout + proc.stderr
    assert proc.returncode != 0, combined
    assert "只接受文件路径" in combined


def test_exclude_path_rejects_missing(tmp_path):
    """排除路径写错要报错，不能假装排除了。"""
    (tmp_path / "app.py").write_text("print('ok')\n", encoding="utf-8")

    proc = _run_cli(tmp_path, ".", "--strict", "--exclude-path", "no-such.py")

    combined = proc.stdout + proc.stderr
    assert proc.returncode != 0, combined
    assert "排除路径不存在" in combined


def _make_junction(link: Path, target: Path) -> bool:
    """Windows 下建 junction（无需管理员）；失败返回 False。"""
    proc = subprocess.run(
        ["cmd", "/c", "mklink", "/J", str(link), str(target)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    return proc.returncode == 0


@pytest.mark.skipif(os.name != "nt", reason="junction 仅 Windows")
def test_junction_loop_terminates_without_duplicates(tmp_path):
    """自指 junction 必须终止且不重复计数；指向仓库外的 junction 不参与扫描。"""
    from qa_core.internal_refs import scan_paths

    repo = tmp_path / "repo"
    (repo / "sub").mkdir(parents=True)
    (repo / "a.py").write_text("print(1)\n", encoding="utf-8")
    (repo / "sub" / "b.py").write_text("print(2)\n", encoding="utf-8")

    outside = tmp_path / "outside"
    outside.mkdir()
    private_ip = ".".join(["10", "1", "2", "3"])
    (outside / "c.py").write_text(f"host = '{private_ip}'\n", encoding="utf-8")

    if not _make_junction(repo / "loop", repo):
        pytest.skip("无法创建 junction")

    assert _make_junction(repo / "link_out", outside), "无法创建指向仓库外的 junction"

    result = scan_paths([repo], [], repo_root=repo)

    assert result["filesScanned"] == 2, result["filesScanned"]
    assert [item["file"] for item in result["findings"]] == []


def test_overlapping_roots_are_deduped(tmp_path):
    """重叠入参（. 与 ./sub）不能把同一文件算两次。"""
    from qa_core.internal_refs import scan_paths

    (tmp_path / "sub").mkdir()
    (tmp_path / "a.py").write_text("print(1)\n", encoding="utf-8")
    (tmp_path / "sub" / "b.py").write_text("print(2)\n", encoding="utf-8")

    result = scan_paths([tmp_path, tmp_path / "sub"], [], repo_root=tmp_path)

    assert result["filesScanned"] == 2


def test_dependency_dirs_are_pruned(tmp_path):
    """node_modules 等目录整枝跳过：里面即使有命中也既不算命中、也不算已扫描。"""
    from qa_core.internal_refs import scan_paths

    dep = tmp_path / "node_modules" / "pkg"
    dep.mkdir(parents=True)
    private_ip = ".".join(["10", "1", "2", "3"])
    (dep / "leak.py").write_text(f"host = '{private_ip}'\n", encoding="utf-8")
    (tmp_path / "app.py").write_text("print('ok')\n", encoding="utf-8")

    result = scan_paths([tmp_path], [PROBE], repo_root=tmp_path)

    assert result["status"] == "passed", result["findings"]
    assert result["filesScanned"] == 1
