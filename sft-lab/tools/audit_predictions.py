"""对已经产生的预测做一次"能不能信"的检查 + 切片分析。

不是评测本身（那是 evaluate.py），而是事后审计：
  1. train / holdout 之间有没有**文本级**重复（组切分只能挡住同场景改写，
     挡不住"不同场景但一模一样的问法"）
  2. 预测原文是不是干净的单标签（长度、是否含多余文本）
  3. 按 tags 切片看准确率，找出错在哪类
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src import schema  # noqa: E402


def load_predictions(path: Path) -> dict[str, dict]:
    return {item["id"]: item for item in map(json.loads, path.read_text(encoding="utf-8").splitlines())}


def main() -> int:
    parser = argparse.ArgumentParser(description="事后审计：泄漏 + 切片 + 输出干净度")
    parser.add_argument("--data", default="data/splits/holdout.jsonl", help="被评的集合")
    parser.add_argument("--base", default="reports/base-holdout/predictions.jsonl")
    parser.add_argument("--lora", default="reports/lora-r8/predictions.jsonl")
    parser.add_argument("--train", default="data/splits/train.jsonl", help="对照组，用于泄漏检查")
    args = parser.parse_args()

    train = [json.loads(line) for line in (ROOT / args.train).read_text(encoding="utf-8").splitlines()]
    holdout = [json.loads(line) for line in (ROOT / args.data).read_text(encoding="utf-8").splitlines()]
    base = load_predictions(ROOT / args.base)
    lora = load_predictions(ROOT / args.lora)

    print(f"被评集合 {args.data}（{len(holdout)} 条）")

    print("=== 1. 文本级重复检查（组切分挡不住的部分）===")
    train_questions = Counter(row["question"].strip() for row in train)
    train_pairs = Counter((row["question"].strip(), json.dumps(row.get("history") or [], ensure_ascii=False)) for row in train)
    dup_q = [row["id"] for row in holdout if train_questions[row["question"].strip()]]
    dup_pair = [row["id"] for row in holdout
                if train_pairs[(row["question"].strip(), json.dumps(row.get("history") or [], ensure_ascii=False))]]
    print(f"holdout 60 条中，问题原文在 train 里出现过的：{len(dup_q)} 条 {dup_q[:5]}")
    print(f"holdout 60 条中，(问题+历史) 与 train 完全相同的：{len(dup_pair)} 条 {dup_pair[:5]}")
    train_texts = {row["question"].strip() for row in train}
    overlap = sum(1 for row in holdout if row["question"].strip() in train_texts)
    print(f"不同问题文本数：train {len(train_texts)}，holdout {len({r['question'].strip() for r in holdout})}")

    print("\n=== 2. 预测原文是否干净 ===")
    for name, preds in (("base", base), ("lora", lora)):
        raws = [item["raw"] for item in preds.values()]
        lengths = [len(text) for text in raws]
        weird = [text for text in raws if text.strip() and text.strip() not in schema.LABELS]
        print(f"{name}: 输出长度 min {min(lengths)} / max {max(lengths)}；"
              f"非四类枚举的输出 {len(weird)} 条，例：{weird[:3]}")
        print(f"      解析成功 {sum(1 for item in preds.values() if item['parsed'])}/{len(preds)}")

    print("\n=== 3. 按 tags 切片（只统计有 tag 的样本）===")
    slices = defaultdict(lambda: {"n": 0, "base": 0, "lora": 0})
    for row in holdout:
        tags = row.get("tags") or ["<none>"]
        for tag in tags:
            entry = slices[tag]
            entry["n"] += 1
            entry["base"] += int(base[row["id"]]["correct"])
            entry["lora"] += int(lora[row["id"]]["correct"])
    print(f"{'切片':<14}{'n':>4}{'基线':>8}{'LoRA':>8}")
    for tag, entry in sorted(slices.items(), key=lambda kv: -kv[1]["n"]):
        print(f"{tag:<14}{entry['n']:>4}{entry['base']:>8}{entry['lora']:>8}")

    print("\n=== 4. 基线错在哪（4 条无效输出的原文）===")
    for item in base.values():
        if item["parsed"] is None:
            print(f"  {item['id']:<14} 期望={item['expected']:<10} 原文={item['raw']!r}")

    print("\n=== 5. 泄漏检查（只查问题与历史，不查 system）===")
    # system 里必然列出四个标签名（那是任务定义），所以只能查"样本自身文本"。
    leak = 0
    for row in holdout:
        own_text = row["question"] + " " + " ".join(turn["content"] for turn in row.get("history") or [])
        if row["expectedAgent"] in own_text:
            leak += 1
    print(f"问题/历史里直接出现期望标签名的样本：{leak} 条（应为 0）")

    print("\n=== 6. holdout 的问法与 train 有多像（字符 bigram Jaccard）===")
    def bigrams(text: str) -> set[str]:
        cleaned = "".join(ch for ch in text if ch.strip())
        return {cleaned[i:i + 2] for i in range(len(cleaned) - 1)}

    train_grams = [(row["question"], bigrams(row["question"])) for row in train]
    similarities = []
    for row in holdout:
        grams = bigrams(row["question"])
        if not grams:
            continue
        best = max((len(grams & other) / len(grams | other)) for _, other in train_grams if other)
        similarities.append(best)
    similarities.sort()
    pick = lambda q: similarities[min(len(similarities) - 1, int(len(similarities) * q))]
    print(f"每条 holdout 与 train 中最相似问题的相似度："
          f"min {similarities[0]:.2f}  p50 {pick(0.5):.2f}  p90 {pick(0.9):.2f}  max {similarities[-1]:.2f}")
    print("  （1.00 = 与训练集某条问题逐字相同；0.8 以上通常意味着只换了实体/语气词）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
