"""回归测试：无 pyyaml 时的 YAML 子集解析器必须能读常见手写写法。

历史缺陷
--------
① 不剥行尾注释：`unit: ["mvn test"]  # 注释` 整段变成字符串，该 gate 的命令静默丢失；
② 列表项只要含冒号就当映射：`- curl http://127.0.0.1:8080/health` 被解析成
   {"curl -s http": "//127.0.0.1:8080/health"}，随后传给 subprocess 直接 TypeError；
③ flow 列表（`['a', 'b']`）不被识别为列表。
"""

from __future__ import annotations


def test_inline_comment_after_flow_list(qa):
    data = qa.parse_simple_yaml('commands:\n  unit: ["mvn test"]  # 单元测试\n')

    assert data["commands"]["unit"] == ["mvn test"]


def test_url_in_block_sequence_stays_string(qa):
    data = qa.parse_simple_yaml(
        "commands:\n  api:\n    - curl -s http://127.0.0.1:8080/health\n"
    )

    assert data["commands"]["api"] == ["curl -s http://127.0.0.1:8080/health"]


def test_trailing_comment_on_block_item_is_stripped(qa):
    text = 'commands:\n  unit:\n    - "echo ok"  # 说明\n'
    data = qa.parse_simple_yaml(text)

    assert data["commands"]["unit"] == ["echo ok"]


def test_hash_inside_quotes_is_preserved(qa):
    text = "commands:\n  unit:\n    - echo '#not-a-comment'\n"
    data = qa.parse_simple_yaml(text)

    assert data["commands"]["unit"] == ["echo '#not-a-comment'"]


def test_anchor_hash_without_space_is_preserved(qa):
    data = qa.parse_simple_yaml("base: http://host/#anchor\n")

    assert data["base"] == "http://host/#anchor"


def test_flow_list_with_single_quotes(qa):
    data = qa.parse_simple_yaml("commands:\n  unit: ['mvn test', \"gradle test\"]\n")

    assert data["commands"]["unit"] == ["mvn test", "gradle test"]


def test_colon_without_space_is_not_a_mapping(qa):
    """YAML 里 `a:b` 是普通标量，不能拆成映射。"""
    data = qa.parse_simple_yaml("commands:\n  unit:\n    - a:b\n")

    assert data["commands"]["unit"] == ["a:b"]


def test_list_item_mapping_still_supported(qa):
    """`- name: value` 仍要解析成映射，不能因修 URL 而回退。"""
    data = qa.parse_simple_yaml("services:\n  - id: api\n    url: http://127.0.0.1:8080\n")

    assert data["services"] == [{"id": "api", "url": "http://127.0.0.1:8080"}]
