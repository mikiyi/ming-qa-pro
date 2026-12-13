"""回归测试：qa-self-check 的字段检查必须基于产物，而不是扫自身源码。

历史缺陷
--------
SC-201/202 的实现是把 qa_agent.py 自己的源码读进来做正则匹配：
重构改变量名就误红，而 test-cases.json 里真的写着废弃字段却可能抓不到。
现在改为对 test-cases / latest-run / risk-analysis 做数据断言。
"""

from __future__ import annotations


def _cases(**overrides):
    case = {
        "id": "TC-001",
        "priority": "P0",
        "status": "confirmed",
        "title": "下单",
    }
    case.update(overrides)
    return {"version": "1.0", "cases": [case]}


def _findings(qa, cases, run=None, risk=None):
    return qa._check_sc201_202_field_mismatch(cases, run or {}, risk or {})


def test_deprecated_mapping_fields_are_detected(qa):
    """数据里出现 mappedToExistingCase / mappedRisk 必须报 SC-202。"""
    findings = _findings(qa, _cases(mappedToExistingCase=["TC-9"], mappedRisk="R-1"))

    assert findings and findings[0]["id"] == "SC-202"
    assert "废弃字段" in findings[0]["summary"]


def test_clean_data_has_no_finding(qa):
    cases = _cases(result={"outcome": "passed"})
    run = {"cases": [{"caseId": "TC-001", "finalOutcome": "PASS"}]}

    assert _findings(qa, cases, run) == []


def test_dangling_coverage_reference_is_detected(qa):
    """risk-analysis 的 coveredByCases 指向不存在的用例 → 覆盖数据失真。"""
    risk = {"risks": [{"id": "R-1", "coveredByCases": ["TC-001", "TC-404"]}]}

    findings = _findings(qa, _cases(), risk=risk)

    assert any(f["id"] == "SC-202" and "不存在" in f["summary"] for f in findings)


def test_execution_outcome_mismatch_is_detected(qa):
    """latest-run.finalOutcome 与 result.outcome 不一致 → SC-201。"""
    cases = _cases(result={"outcome": "passed"})
    run = {"cases": [{"caseId": "TC-001", "finalOutcome": "FAIL"}]}

    findings = _findings(qa, cases, run)

    assert any(f["id"] == "SC-201" and "不一致" in f["summary"] for f in findings)


def test_status_used_as_execution_result_is_flagged(qa):
    """status=passed 却无执行记录/结果字段 → 生命周期状态被当成执行结果。"""
    findings = _findings(qa, _cases(status="passed"), run={"cases": []})

    assert any(f["id"] == "SC-201" and "status" in f["check"] for f in findings)


def test_status_backed_by_run_is_not_flagged(qa):
    """status=passed 且 latest-run 有该用例记录时不算错位。"""
    cases = _cases(status="passed")
    run = {"cases": [{"caseId": "TC-001", "finalOutcome": "PASS"}]}

    assert _findings(qa, cases, run) == []


def test_check_no_longer_reads_source_file(qa, tmp_path):
    """自检不得依赖 qa_agent.py 源码文本：签名只接受产物数据。"""
    import inspect

    params = list(inspect.signature(qa._check_sc201_202_field_mismatch).parameters)
    assert params == ["cases_data", "latest_run", "risk_data"]
