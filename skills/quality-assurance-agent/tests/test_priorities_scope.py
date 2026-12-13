"""回归测试：默认只强制 P0/P1 时，P2/P3 不能静默消失。

历史缺陷
--------
assert-completion 的 --priorities 默认 P0,P1，P2/P3 用例被过滤后既不计数也不提示；
report/readiness 于是照常判「Ready」。使用者以为全量用例都过了，实际有一批
根本没被检查。修复后：
  ① completion-check.json 的 scope 里要给出 enforced/excluded 数量；
  ② 存在未纳入范围用例时，就绪判定最高只能是「有条件就绪」。
"""

from __future__ import annotations


def _cases():
    return {
        "version": "1.0",
        "cases": [
            {"id": "TC-P0-001", "priority": "P0", "title": "核心用例", "module": "order",
             "type": "business", "layer": "api", "automation": "automated", "status": "confirmed"},
            {"id": "TC-P2-001", "priority": "P2", "title": "边缘用例", "module": "order",
             "type": "business", "layer": "api", "automation": "automated", "status": "confirmed"},
        ],
    }


def _task(case_id: str, priority: str) -> dict:
    return {
        "id": f"SPEC-{case_id}-API-001",
        "sourceCaseId": case_id,
        "priority": priority,
        "layer": "api",
        "targetFile": f"tests/api/{case_id.lower()}.sh",
        "testName": f"{case_id} 测试",
        "command": "bash test.sh",
        "assertions": ["code=200"],
        "implementationStatus": "implemented",
        "executionStatus": "passed",
        "evidence": ["PASS [code]: 200"],
    }


def test_scope_reports_excluded_cases(qa):
    """被优先级过滤的用例必须出现在 scope 里，而不是静默消失。"""
    result = qa.assert_completion_data(
        _cases(),
        {"tasks": [_task("TC-P0-001", "P0"), _task("TC-P2-001", "P2")]},
        priorities={"P0"},
        min_specs_override="P0=1,P1=1,P2=1,P3=1",
    )

    assert result["status"] == "passed", result["findings"]
    scope = result["scope"]
    assert scope["priorities"] == ["P0"]
    assert scope["enforcedCases"] == 1
    assert scope["totalCases"] == 2
    assert scope["excludedCases"] == 1
    assert scope["excludedPriorities"] == ["P2"]


def test_no_excluded_cases_when_all_priorities_enforced(qa):
    """全量优先级都在范围内时 excludedCases 为 0。"""
    result = qa.assert_completion_data(
        _cases(),
        {"tasks": [_task("TC-P0-001", "P0"), _task("TC-P2-001", "P2")]},
        priorities={"P0", "P1", "P2", "P3"},
        min_specs_override="P0=1,P1=1,P2=1,P3=1",
    )

    assert result["scope"]["excludedCases"] == 0
    assert result["scope"]["enforcedCases"] == 2


def _readiness(qa, completion_data):
    return qa.assert_readiness_data(
        completion_data,
        {"status": "passed", "summary": {"findings": 0, "blockingFindings": 0}, "findings": []},
        report_freshness_data={"status": "passed"},
        evidence_integrity_data={"status": "passed", "findings": []},
    )


def test_readiness_capped_when_scope_is_partial(qa):
    """存在未纳入范围的用例时，即使 completion 通过也只能「有条件就绪」。"""
    result = _readiness(
        qa,
        {
            "status": "passed",
            "decision": "complete",
            "scope": {"priorities": ["P0", "P1"], "enforcedCases": 5, "totalCases": 8,
                      "excludedCases": 3, "excludedPriorities": ["P2"]},
        },
    )

    assert result["status"] == "warn"
    assert result["decision"] == "Conditionally Ready"
    assert any(f.get("type") == "completion-scope-incomplete" for f in result["findings"])


def test_readiness_ready_when_scope_is_complete(qa):
    """scope 全覆盖时不影响原有 Ready 判定。"""
    result = _readiness(
        qa,
        {
            "status": "passed",
            "decision": "complete",
            "scope": {"priorities": ["P0", "P1", "P2", "P3"], "enforcedCases": 8,
                      "totalCases": 8, "excludedCases": 0, "excludedPriorities": []},
        },
    )

    assert result["status"] == "passed"
    assert result["decision"] == "Ready"


def test_readiness_not_upgraded_when_already_failed(qa):
    """已失败的判定不能被 scope 逻辑抬成「有条件就绪」。"""
    result = _readiness(qa, {"status": "failed", "decision": "incomplete",
                             "scope": {"excludedCases": 2, "excludedPriorities": ["P3"]}})

    assert result["status"] == "failed"
    assert result["decision"] in {"Not Ready", "Incomplete"}
