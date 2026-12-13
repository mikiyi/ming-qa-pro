"""回归测试：未实现的 task 不能靠「声称执行通过」通过门禁。

历史缺陷
--------
implementationStatus=pending + executionStatus=passed（带 evidence/command）
时，用例层 verified 只看执行状态，于是被判成「业务已验证」，
completion 输出 status=passed / decision=complete，只留一条 warn。
两个字段语义互斥：没实现不可能真跑过，必须判 fail。
"""

from __future__ import annotations


def _cases():
    return {
        "version": "1.0",
        "cases": [{
            "id": "TC-P0-001", "priority": "P0", "title": "下单", "module": "order",
            "type": "business", "layer": "api", "automation": "automated", "status": "confirmed",
        }],
    }


def _task(impl: str, exec_status: str, evidence: list[str] | None = None):
    return {"tasks": [{
        "id": "SPEC-1", "sourceCaseId": "TC-P0-001", "priority": "P0", "layer": "api",
        "targetFile": "tests/api/order.sh", "testName": "下单", "command": "bash order.sh",
        "assertions": ["code=200"],
        "implementationStatus": impl,
        "executionStatus": exec_status,
        "evidence": evidence if evidence is not None else ["PASS [code]: 200"],
    }]}


def _run(qa, task):
    return qa.assert_completion_data(
        _cases(), task, priorities={"P0"}, min_specs_override="P0=1"
    )


def test_pending_but_passed_is_failed(qa):
    result = _run(qa, _task("pending", "passed"))

    types = [f["type"] for f in result["findings"]]
    assert "execution-without-implementation" in types
    assert "case-not-verified" in types
    assert result["status"] == "failed"
    assert result["decision"] == "incomplete"


def test_pending_but_failed_is_also_inconsistent(qa):
    """声称执行失败同样不成立：任务根本没实现。"""
    result = _run(qa, _task("pending", "failed"))

    assert "execution-without-implementation" in [f["type"] for f in result["findings"]]
    assert result["status"] == "failed"


def test_implemented_and_passed_still_passes(qa):
    """正常路径不能被误伤。"""
    result = _run(qa, _task("implemented", "passed"))

    assert result["status"] == "passed", result["findings"]
    assert result["decision"] == "complete"


def test_unimplemented_and_unrun_is_not_flagged_as_inconsistent(qa):
    """未实现 + 未执行是正常的积压状态，不该报「执行无实现」。"""
    result = _run(qa, _task("not-implemented", "not-run", evidence=[]))

    assert "execution-without-implementation" not in [f["type"] for f in result["findings"]]


def test_unimplemented_with_evidence_does_not_verify_case(qa):
    """没有实现状态时，即使有 evidence 也不能把用例算作已验证。"""
    result = _run(qa, _task("pending", "passed"))

    assert "case-not-verified" in [f["type"] for f in result["findings"]]
