"""回归测试：finding 解决标记与 deferred 过期判定。

历史缺陷
--------
① `bool(finding.get("resolved"))` 把字符串 "false"/"no"/"0" 判成已解决，
   P0/P1 finding 被静默放行。
② 用字符串比较 ISO 时间判断 deferred 是否过期：纯日期当天就判过期、
   带 Z 的 UTC 时间提前 8 小时过期、数字 expiresAt 直接 TypeError。
"""

from __future__ import annotations

import datetime as dt

import pytest


def _finding(**extra):
    finding = {
        "id": "CR-001",
        "severity": "P1",
        "file": "src/X.java",
        "evidence": "读代码确认",
        "summary": "问题",
    }
    finding.update(extra)
    return finding


def _review(finding, deferred=None):
    review = {"status": "passed", "findings": [finding]}
    if deferred is not None:
        review["deferredFindings"] = deferred
    return review


def test_string_false_resolved_is_not_resolved(qa):
    """"false" 不是已解决——必须继续 blocking。"""
    result = qa.assert_code_review_data(_review(_finding(resolved="false")))
    assert result["status"] == "failed"

    result = qa.assert_code_review_data(_review(_finding(resolved="0")))
    assert result["status"] == "failed"

    result = qa.assert_code_review_data(_review(_finding(resolved="no")))
    assert result["status"] == "failed"


def test_string_true_resolved_is_resolved(qa):
    result = qa.assert_code_review_data(_review(_finding(resolved="true")))
    assert result["status"] == "passed"


def test_deferred_today_date_still_active(qa):
    """纯日期表示当天结束前有效，当天不应判过期。"""
    today = dt.datetime.now().date().isoformat()
    result = qa.assert_code_review_data(
        _review(_finding(), deferred=[{"id": "CR-001", "expiresAt": today}])
    )
    assert result["status"] == "passed", "当天到期的 deferred 被提前判过期"


def test_deferred_expired_date_blocks(qa):
    result = qa.assert_code_review_data(
        _review(_finding(), deferred=[{"id": "CR-001", "expiresAt": "2000-01-01"}])
    )
    assert result["status"] == "failed"


def test_deferred_utc_z_suffix_not_expired_early(qa):
    """带 Z 的 UTC 时间不能被当成东八区提前 8 小时过期。"""
    result = qa.assert_code_review_data(
        _review(_finding(), deferred=[{"id": "CR-001", "expiresAt": "2999-01-01T00:00:00Z"}])
    )
    assert result["status"] == "passed"


def test_deferred_numeric_expiry_supported(qa):
    """数字 expiresAt（epoch 毫秒）不能再抛 TypeError。"""
    future_ms = int((dt.datetime.now(dt.timezone.utc) + dt.timedelta(days=1)).timestamp() * 1000)
    result = qa.assert_code_review_data(
        _review(_finding(), deferred=[{"id": "CR-001", "expiresAt": future_ms}])
    )
    assert result["status"] == "passed"


def test_deferred_invalid_expiry_raises(qa):
    with pytest.raises(qa.QaAgentError):
        qa.assert_code_review_data(
            _review(_finding(), deferred=[{"id": "CR-001", "expiresAt": "not-a-date"}])
        )
