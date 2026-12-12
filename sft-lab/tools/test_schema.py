"""src/schema.py 的验收测试。写完后运行：

    python tools/test_schema.py

它不检查你的实现细节，只检查**契约**：三处消费者（训练 / 评测 / 服务端）
依赖的那些性质是否成立。红色就是不能往下走，别急着写 dataset.py。
"""
from __future__ import annotations

import inspect
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

DATA = ROOT / "data" / "raw" / "route-eval-v1.jsonl"

passed: list[str] = []
failed: list[str] = []


def check(name: str, condition: bool, detail: str = "") -> None:
    if condition:
        passed.append(name)
        print(f"  ✅ {name}")
    else:
        failed.append(f"{name}{(' — ' + detail) if detail else ''}")
        print(f"  ❌ {name}{(' — ' + detail) if detail else ''}")


def main() -> int:
    try:
        from src import schema
    except ModuleNotFoundError as error:
        print(f"还没写 src/schema.py（{error}）。先写它，再跑这个测试。")
        return 2

    rows = [json.loads(line) for line in open(DATA, encoding="utf-8") if line.strip()]
    single = next(row for row in rows if not row.get("history"))
    multi = next(row for row in rows if row.get("history"))

    print("\n[1] 常量")
    labels = getattr(schema, "LABELS", None)
    check("LABELS 是 4 个元素的序列", isinstance(labels, (list, tuple)) and len(labels) == 4, f"实际 {labels}")
    if labels:
        check("LABELS 无重复", len(set(labels)) == len(labels))
        check("LABELS 全大写且非空", all(isinstance(item, str) and item and item == item.upper() for item in labels))
        expected = {"RECOMMEND", "CONSULT", "KNOWLEDGE", "BUY"}
        check("LABELS 正好是那四类", set(labels) == expected, f"实际 {sorted(labels)}")
    check("TEMPLATE_VERSION 非空字符串", isinstance(getattr(schema, "TEMPLATE_VERSION", None), str) and schema.TEMPLATE_VERSION.strip() != "")
    check("SYSTEM_PROMPT 非空且包含四个标签名", isinstance(getattr(schema, "SYSTEM_PROMPT", None), str)
          and all(label in schema.SYSTEM_PROMPT for label in (labels or [])))

    print("\n[2] build_messages(record)")
    messages = schema.build_messages(single)
    check("返回 list", isinstance(messages, list))
    check("至少 2 条（system + 当前问题）", len(messages) >= 2, f"实际 {len(messages)}")
    check("第一条是 system", messages[0].get("role") == "system")
    check("最后一条是 user", messages[-1].get("role") == "user")
    check("最后一条内容就是当前问题", messages[-1].get("content") == single["question"], f"实际 {messages[-1].get('content')!r}")
    check("消息只有 role/content 两个键", all(set(item) == {"role", "content"} for item in messages))

    messages_multi = schema.build_messages(multi)
    check("多轮样本把历史放进了中间",
          len(messages_multi) == len(multi["history"]) + 2, f"实际 {len(messages_multi)} 条，历史 {len(multi['history'])} 条")
    check("历史顺序未被改动",
          [item["content"] for item in messages_multi[1:-1]] == [turn["content"] for turn in multi["history"]])
    check("历史里的 role 被保留",
          [item["role"] for item in messages_multi[1:-1]] == [turn["role"] for turn in multi["history"]])

    snapshot = json.dumps(single, ensure_ascii=False, sort_keys=True)
    schema.build_messages(single)
    check("不修改传入的 record", json.dumps(single, ensure_ascii=False, sort_keys=True) == snapshot)

    print("\n[3] target_text(record)")
    for row in (single, multi):
        target = schema.target_text(row)
        check(f"target_text 返回原标签（{row['expectedAgent']}）", target == row["expectedAgent"], f"实际 {target!r}")
        check("target_text 无首尾空白", target == target.strip())
        check("target_text 不加标点", target.strip("，。,.!！?？\"' ") == target, f"实际 {target!r}")

    print("\n[4] parse_output(text)")
    first = single["expectedAgent"]
    check("精确匹配", schema.parse_output(first) == first)
    check("容忍首尾空白与换行", schema.parse_output(f"  {first}\n") == first)
    for bad in (f"{first}。", f"{first}.", f"答案是{first}", f'"{first}"', "", "推荐"):
        check(f"非协议输出判为 None：{bad!r}", schema.parse_output(bad) is None, f"实际 {schema.parse_output(bad)!r}")

    print("\n[5] 全量 413 条都能被解释")
    bad_rows = []
    for row in rows:
        try:
            messages = schema.build_messages(row)
            target = schema.target_text(row)
            if not messages or messages[-1].get("content") != row["question"]:
                bad_rows.append(row["id"])
            elif target not in labels:
                bad_rows.append(row["id"])
        except Exception as error:  # noqa: BLE001 - 任何异常都算这条数据无法解释
            bad_rows.append(f"{row['id']}({type(error).__name__})")
    check(f"全部可解释（失败 {len(bad_rows)} 条）", not bad_rows, ", ".join(map(str, bad_rows[:5])))

    print("\n[6] 保持纯净（schema 不碰 tokenizer / torch / 文件）")
    source = inspect.getsource(schema)
    for forbidden in ("import torch", "from torch", "tokenizer", "open("):
        check(f"源码不含 {forbidden!r}", forbidden not in source)

    print(f"\n{'=' * 46}")
    print(f"通过 {len(passed)} 项，失败 {len(failed)} 项")
    if failed:
        for item in failed:
            print(f"  - {item}")
        return 1
    print("契约成立，可以开始写 dataset.py。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
