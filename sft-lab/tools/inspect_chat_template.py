"""看一眼「一条样本经过模板后到底变成什么 token」。

模板与标签一律从 src.schema 取，**不在这里另写一份**——否则量出来的尺寸
和真正训练用的不是同一个任务。

用来确认三件会毁掉训练的事：
  1. 完整对话的 token 是否**以 prompt 的 token 为前缀**（不成立就没法用 -100 遮 prompt 段）
  2. 标签「CONSULT」被切成几个 token（决定 loss 只覆盖几个位置）
  3. 加上 system 提示词后，一条样本总共多长（决定 max_seq_len）

用法：
    python tools/inspect_chat_template.py data/raw/route-eval-v1.jsonl [--limit 50]
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src import schema  # noqa: E402

MODEL = "E:/learning/DeepLearning/LoRA/models/Qwen2.5-0.5B-Instruct"
LABELS = schema.LABELS
SYSTEM_PROMPT = schema.SYSTEM_PROMPT


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("path")
    parser.add_argument("--limit", type=int, default=50)
    args = parser.parse_args()

    from transformers import AutoTokenizer

    tok = AutoTokenizer.from_pretrained(MODEL)
    rows = [json.loads(line) for line in open(args.path, encoding="utf-8") if line.strip()][: args.limit]

    print(f"system prompt 本身：{len(tok(SYSTEM_PROMPT, add_special_tokens=False)['input_ids'])} token\n")

    lengths, prefix_ok, target_lengths = [], 0, []
    for row in rows:
        messages = schema.build_messages(row)
        target = schema.target_text(row)

        prompt_ids = tok.apply_chat_template(messages, tokenize=True, add_generation_prompt=True)
        full_ids = tok.apply_chat_template(
            messages + [{"role": "assistant", "content": target}],
            tokenize=True,
            add_generation_prompt=False,
        )
        prefix_ok += 1 if full_ids[: len(prompt_ids)] == prompt_ids else 0
        lengths.append(len(full_ids))
        target_lengths.append(len(full_ids) - len(prompt_ids))

        if len(lengths) == 1:
            print("=== 第一条样本渲染后的完整文本 ===")
            print(tok.apply_chat_template(
                messages + [{"role": "assistant", "content": target}],
                tokenize=False,
                add_generation_prompt=False,
            ))
            print("=== token 边界 ===")
            print(f"prompt 长度 {len(prompt_ids)}；总长 {len(full_ids)}；标签占 {len(full_ids) - len(prompt_ids)} token")
            print("标签部分的 token：" + repr(tok.convert_ids_to_tokens(full_ids[-(len(full_ids) - len(prompt_ids)):])))

    lengths.sort()
    p = lambda q: lengths[min(len(lengths) - 1, int(len(lengths) * q))]
    print(f"\n样本数 {len(rows)}")
    print(f"完整对话 token：min {lengths[0]}  p50 {int(p(0.5))}  p90 {p(0.9)}  max {lengths[-1]}")
    print(f"标签段 token：min {min(target_lengths)}  max {max(target_lengths)}")
    print(f"完整对话以 prompt 为前缀：{prefix_ok}/{len(rows)} {'✅' if prefix_ok == len(rows) else '❌ 遮蔽会错位'}")
    # 按 max 而不是 p90 取：按 p90 取会静默截断最长的那几条，而截断发生在
    # 答案段就等于那条样本没有梯度——损失一条样本比多花 32 个 token 更贵。
    suggested = max(128, -(-lengths[-1] // 128) * 128)
    print(f"\n建议 max_seq_len：{suggested}（max {lengths[-1]} 向上取到 128 的倍数）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
