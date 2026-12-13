"""回归测试：测试代码里所有文本模式的子进程调用必须显式指定 UTF-8。

历史缺陷
--------
CLI 自己被 `configure_utf8_stdio()` 强制成 UTF-8 输出，而测试进程在 Windows
（cp1252 / cp936）上用 `text=True` 却不传 `encoding`，就会按本地代码页解码，
中文断言随机变乱码。GitHub 的 windows-latest 是 cp1252，四个 job 因此全红——
本地跑绿只是因为本机活动代码页刚好是 65001。

判别方式：AST 扫描 tests/ 下所有 `subprocess.*` 调用，凡是 `text=True` 或
`universal_newlines=True` 却缺少 `encoding=` 的都报出来。
"""

from __future__ import annotations

import ast
from pathlib import Path

TESTS_DIR = Path(__file__).resolve().parent
SUBPROCESS_CALLS = {"run", "Popen", "check_output", "check_call", "call"}


def _text_mode_calls(path: Path) -> list[tuple[int, bool]]:
    """返回 [(行号, 是否缺少 encoding)]，只针对文本模式调用。"""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    findings: list[tuple[int, bool]] = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        func = node.func
        if not isinstance(func, ast.Attribute) or func.attr not in SUBPROCESS_CALLS:
            continue
        if not isinstance(func.value, ast.Name) or func.value.id != "subprocess":
            continue
        keywords = {kw.arg: kw.value for kw in node.keywords if kw.arg}
        text_mode = any(
            isinstance(keywords.get(name), ast.Constant) and keywords[name].value is True
            for name in ("text", "universal_newlines")
        )
        if text_mode:
            findings.append((node.lineno, "encoding" not in keywords))
    return findings


def test_all_text_mode_subprocess_calls_pin_utf8():
    offenders: list[str] = []
    for path in sorted(TESTS_DIR.glob("*.py")):
        if path.name == Path(__file__).name:
            continue
        for lineno, missing in _text_mode_calls(path):
            if missing:
                offenders.append(f"{path.name}:{lineno}")

    assert not offenders, (
        "以下 text=True 的子进程调用缺少 encoding=\"utf-8\"，"
        "在 cp1252 的 CI runner 上会把中文断言解码成乱码：" + ", ".join(offenders)
    )


def test_scanner_detects_a_missing_encoding(tmp_path):
    """扫描器自身的判别测试：故意缺 encoding 的样例必须被抓到。"""
    sample = tmp_path / "sample.py"
    sample.write_text(
        "import subprocess\n"
        "subprocess.run(['echo'], capture_output=True, text=True)\n",
        encoding="utf-8",
    )

    assert _text_mode_calls(sample) == [(2, True)]
