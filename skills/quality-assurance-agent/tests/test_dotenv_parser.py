"""回归测试：dotenv 解析统一支持 export 前缀与行尾注释。

历史缺陷：parse_dotenv 与 _load_env 两份实现都只做 strip 引号，
`QA_B="v2" # 注释` 解析成 `v2" # 注释`，`export QA_A=1` 的键变成 `export QA_A`。
"""

from __future__ import annotations


def test_parse_dotenv_supports_export_and_inline_comment(qa, tmp_path):
    env = tmp_path / ".env"
    env.write_text(
        'export QA_A=1\n'
        'QA_B="v2" # 注释\n'
        'QA_C=3 # comment\n'
        'QA_D="has # inside"\n',
        encoding="utf-8",
    )

    values = qa.parse_dotenv(env)

    assert values["QA_A"] == "1"
    assert values["QA_B"] == "v2"
    assert values["QA_C"] == "3"
    assert values["QA_D"] == "has # inside"


def test_load_env_uses_same_parser(qa, tmp_path):
    shared = tmp_path / ".qa-agent" / "config" / "env.shared"
    shared.parent.mkdir(parents=True)
    shared.write_text("export QA_HOST=192.0.2.10\n", encoding="utf-8")
    local = tmp_path / ".qa-agent" / "local" / ".env"
    local.parent.mkdir(parents=True)
    local.write_text('QA_HOST="203.0.113.5" # local 覆盖\n', encoding="utf-8")

    values = qa._load_env(tmp_path)

    assert values["QA_HOST"] == "203.0.113.5"
