"""回归测试：case_id 未清洗就拼运行日志文件名。

历史缺陷：`--case-id a/b` 会让 runs/run-a/b-... 落到不存在的子目录，
抛 FileNotFoundError 并被误报成 exit 2。
"""

from __future__ import annotations


def test_case_id_with_slash_stays_inside_runs_dir(qa, tmp_path):
    qa._record_run_sidecar(tmp_path, "a/b", "task-1", "case.sh", 0, "ok", "")

    runs_dir = tmp_path / ".qa-agent" / "current" / "runs"
    logs = list(runs_dir.glob("run-*.log"))
    metas = list(runs_dir.glob("run-*.meta.json"))
    assert len(logs) == 1, f"日志没有落在 runs/ 下：{list(runs_dir.rglob('*'))}"
    assert len(metas) == 1


def test_case_id_payload_keeps_original_value(qa, tmp_path):
    """文件名清洗不能改 sidecar 里的 caseId（聚合按原值匹配）。"""
    import json

    qa._record_run_sidecar(tmp_path, "a/b", "task-1", "case.sh", 0, "ok", "")

    meta = next((tmp_path / ".qa-agent" / "current" / "runs").glob("run-*.meta.json"))
    data = json.loads(meta.read_text(encoding="utf-8"))
    assert data["caseId"] == "A/B"
