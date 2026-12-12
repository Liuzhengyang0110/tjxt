"""把 schema.py 的输入输出用真实数据打出来，用来对照读代码。

运行：
    python tools/demo_schema.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src import schema  # noqa: E402

DATA = ROOT / "data" / "raw" / "route-eval-v1.jsonl"
MODEL = "E:/learning/DeepLearning/LoRA/models/Qwen2.5-0.5B-Instruct"


def show(title: str) -> None:
    print(f"\n{'=' * 70}\n{title}\n{'=' * 70}")


def brief(record: dict) -> dict:
    """打印时把 history 压成一行，避免刷屏。"""
    return {
        "id": record["id"],
        "history": [f"{turn['role']}: {turn['content']}" for turn in record.get("history") or []],
        "question": record["question"],
        "expectedAgent": record["expectedAgent"],
        "tags": record.get("tags"),
    }


def describe_messages(messages: list[dict]) -> list[dict]:
    """system 内容太长，只留首句，并标出真实 token 数。"""
    described = []
    for message in messages:
        content = message["content"]
        if message["role"] == "system":
            described.append({"role": "system", "content": f"<{len(content)} 字符的标签定义，首句：{content.splitlines()[0]}…>"})
        else:
            described.append({"role": message["role"], "content": content})
    return described


def main() -> int:
    rows = [json.loads(line) for line in open(DATA, encoding="utf-8") if line.strip()]
    single = next(row for row in rows if not row.get("history"))
    multi = next(row for row in rows if row.get("history"))

    show("① 输入：一条单轮 record（data/raw/route-eval-v1.jsonl 里的一行）")
    print(json.dumps(brief(single), ensure_ascii=False, indent=2))

    show("② 输出 A：build_messages(record) —— 结构化消息列表")
    messages = schema.build_messages(single)
    print(json.dumps(describe_messages(messages), ensure_ascii=False, indent=2))
    print(f"\n消息条数：{len(messages)}（= 1 条 system + 0 条历史 + 1 条当前问题）")

    show("③ 输出 B：target_text(record) —— 模型该输出的答案")
    print(f'  {schema.target_text(single)!r}')

    show("④ 输入：一条多轮 record（有历史）")
    print(json.dumps(brief(multi), ensure_ascii=False, indent=2))

    show("⑤ 输出：多轮时历史被按序插到 system 与当前问题之间")
    messages_multi = schema.build_messages(multi)
    print(json.dumps(describe_messages(messages_multi), ensure_ascii=False, indent=2))
    print(f"\n消息条数：{len(messages_multi)}（= 1 条 system + {len(multi['history'])} 条历史 + 1 条当前问题）")

    show("⑥ 反向：parse_output(模型输出) —— 严格解析")
    for raw in ['CONSULT', ' CONSULT\n', 'CONSULT。', '答案是CONSULT', '"CONSULT"', '推荐', '']:
        print(f"  parse_output({raw!r:>16}) → {schema.parse_output(raw)!r}")

    show("⑦ 交接给 dataset.py：messages + target 如何变成张量")
    from transformers import AutoTokenizer

    tok = AutoTokenizer.from_pretrained(MODEL)
    prompt_ids = tok.apply_chat_template(messages, tokenize=True, add_generation_prompt=True)
    full_ids = tok.apply_chat_template(
        messages + [{"role": "assistant", "content": schema.target_text(single)}],
        tokenize=True, add_generation_prompt=False,
    )
    labels = [-100] * len(prompt_ids) + full_ids[len(prompt_ids):]
    print(f"  prompt_ids 长度：{len(prompt_ids)}")
    print(f"  full_ids   长度：{len(full_ids)}（前 {len(prompt_ids)} 个与 prompt_ids 相同？"
          f"{full_ids[:len(prompt_ids)] == prompt_ids}）")
    print(f"  labels     长度：{len(labels)}；-100 有 {labels.count(-100)} 个，只有最后 {len(labels) - labels.count(-100)} 个参与 loss")
    print(f"  标签 token：{tok.convert_ids_to_tokens(full_ids[len(prompt_ids):])}")

    show("⑧ 渲染成最终字符串（训练时模型真正看到的样子，system 折叠）")
    rendered = tok.apply_chat_template(
        messages + [{"role": "assistant", "content": schema.target_text(single)}],
        tokenize=False, add_generation_prompt=False,
    )
    lines = rendered.splitlines()
    print("\n".join(line if index < 1 or "- " not in line else "- …" for index, line in enumerate(lines)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
