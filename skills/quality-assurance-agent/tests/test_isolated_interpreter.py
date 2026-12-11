#!/usr/bin/env python3
"""回归测试：脚本目录不在 sys.path 时（嵌入式解释器 / -I / PYTHONSAFEPATH）也必须能跑。

历史缺陷
--------
`qa_agent.py` 里的 `qa_core` 是函数内导入，依赖「脚本目录自动进 sys.path[0]」这个
标准 CPython 行为。下面三种解释器会关掉它：

  ① Windows 嵌入式分发包（`python3xx._pth`）—— 企业机器与 agent 的便携解释器常见；
  ② `python -I`（隔离模式，3.11 起隐含 -P，且 -E 会忽略 PYTHON* 环境变量）；
  ③ `PYTHONSAFEPATH=1`。

表现为使用者跑的第一条命令 `doctor` 直接抛裸 traceback：
`ModuleNotFoundError: No module named 'qa_core'`，`generate-spec-tasks` 同样崩。
CI 用的是 setup-python 的标准 CPython，这条路径永远走不到，所以必须显式用 -I 复现。
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
QA = SCRIPTS / "qa_agent.py"

pytestmark = pytest.mark.skipif(
    sys.version_info < (3, 11),
    reason="-P / PYTHONSAFEPATH 自 Python 3.11 起才生效，3.9/3.10 复现不出该缺陷",
)


def test_qa_core_importable_without_script_dir_on_path(tmp_path):
    """直接命中根因：脚本目录不在 sys.path 时，qa_core 仍必须可导入。"""
    code = (
        "import importlib.util;"
        f"spec = importlib.util.spec_from_file_location('qa_agent', {str(QA)!r});"
        "mod = importlib.util.module_from_spec(spec);"
        "spec.loader.exec_module(mod);"
        "import qa_core.project_manifest as m;"
        "print('QA_CORE_OK', callable(m.discover_projects))"
    )
    proc = subprocess.run(
        [sys.executable, "-I", "-c", code],
        cwd=str(tmp_path),
        capture_output=True,
        text=True,
        errors="replace",
        env=dict(os.environ, PYTHONIOENCODING="utf-8"),
    )
    assert proc.returncode == 0, f"stdout={proc.stdout}\nstderr={proc.stderr}"
    assert "QA_CORE_OK True" in proc.stdout


def test_doctor_does_not_crash_on_isolated_interpreter(tmp_path):
    """doctor 是使用者跑的第一条命令，隔离解释器下不允许裸崩。"""
    proc = subprocess.run(
        [sys.executable, "-I", str(QA), "doctor", "--repo", str(tmp_path)],
        cwd=str(tmp_path),
        capture_output=True,
        text=True,
        errors="replace",
        env=dict(os.environ, PYTHONIOENCODING="utf-8"),
        timeout=120,
    )
    combined = (proc.stdout or "") + (proc.stderr or "")
    assert "ModuleNotFoundError" not in combined, combined[-2000:]
    assert "Traceback" not in combined, combined[-2000:]
