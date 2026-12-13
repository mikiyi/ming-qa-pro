"""回归测试：JSON 根节点类型校验，避免 AttributeError 裸崩。

历史缺陷：coverage_balance / assert_completion / check_evidence_integrity /
assert_code_review / update_results 直接对读入数据调 .get，根节点是 list/str
时抛的是 AttributeError，使用者看到的是堆栈而不是可读的输入错误。
"""

from __future__ import annotations

import argparse
import json

import pytest


def _write(tmp_path, name, data):
    path = tmp_path / name
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return path


def test_coverage_balance_rejects_non_object_root(qa):
    with pytest.raises(qa.QaAgentError):
        qa.coverage_balance_data([])


def test_assert_completion_rejects_non_object_roots(qa):
    with pytest.raises(qa.QaAgentError):
        qa.assert_completion_data([], {})
    with pytest.raises(qa.QaAgentError):
        qa.assert_completion_data({"cases": []}, [])


def test_check_evidence_integrity_rejects_non_object_roots(qa):
    with pytest.raises(qa.QaAgentError):
        qa.check_evidence_integrity([], {}, {})


def test_assert_code_review_rejects_non_object_root(qa):
    with pytest.raises(qa.QaAgentError):
        qa.assert_code_review_data([])


def test_update_results_rejects_non_object_run(qa, tmp_path):
    cases = _write(tmp_path, "cases.json", {"cases": []})
    run = _write(tmp_path, "latest-run.json", [])

    with pytest.raises(qa.QaAgentError):
        qa.update_results(argparse.Namespace(cases=str(cases), run=str(run)))
