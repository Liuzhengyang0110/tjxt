"""检查独立测试集：能不能用、跟已有集合有没有重叠。

用法：
    python tools/check_independent.py data/eval/independent-v1.jsonl
"""
from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src import dataset, schema  # noqa: E402

MODEL = "E:/learning/DeepLearning/LoRA/models/Qwen2.5-0.5B-Instruct"
OTHER_SETS = {
    "train": ROOT / "data/splits/train.jsonl",
    "val": ROOT / "data/splits/val.jsonl",
    "holdout": ROOT / "data/splits/holdout.jsonl",
}


def load(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def bigrams(text: str) -> set[str]:
    cleaned = "".join(ch for ch in text if ch.strip())
    return {cleaned[i:i + 2] for i in range(len(cleaned) - 1)}


def main() -> int:
    path = Path(sys.argv[1])
    rows = load(path)
    problems = [p for row in rows for p in schema.validate_record(row)]

    print(f"文件 {path}  记录 {len(rows)}")
    print(f"schema 体检问题：{len(problems)}")
    for problem in problems[:8]:
        print("  " + problem)

    counts = Counter(row["expectedAgent"] for row in rows)
    print("\n标签分布")
    for label in schema.LABELS:
        print(f"  {label:<10} {counts.get(label, 0):>3}")

    tags = Counter(tag for row in rows for tag in (row.get("tags") or []))
    print("\n切片分布   " + "  ".join(f"{tag}={n}" for tag, n in sorted(tags.items(), key=lambda kv: -kv[1])))

    print("\n与已有集合的重叠")
    for name, other_path in OTHER_SETS.items():
        if not other_path.exists():
            print(f"  {name}: 文件不存在，跳过")
            continue
        others = load(other_path)
        other_questions = {row["question"].strip() for row in others}
        other_pairs = {(row["question"].strip(), json.dumps(row.get("history") or [], ensure_ascii=False)) for row in others}
        same_q = [row["id"] for row in rows if row["question"].strip() in other_questions]
        same_p = [row["id"] for row in rows
                  if (row["question"].strip(), json.dumps(row.get("history") or [], ensure_ascii=False)) in other_pairs]
        print(f"  {name:<8} 问题原文重复 {len(same_q)} 条；问题+历史重复 {len(same_p)} 条"
              + (f"  例：{same_q[:3]}" if same_q else ""))

    train = load(OTHER_SETS["train"]) if OTHER_SETS["train"].exists() else []
    if train:
        train_grams = [(row["question"], bigrams(row["question"])) for row in train]
        similarities = []
        for row in rows:
            grams = bigrams(row["question"])
            if grams:
                similarities.append(max(len(grams & other) / len(grams | other) for _, other in train_grams if other))
        similarities.sort()
        pick = lambda q: similarities[min(len(similarities) - 1, int(len(similarities) * q))]
        print(f"\n与 train 最相似问法的相似度：min {similarities[0]:.2f}  p50 {pick(0.5):.2f}  "
              f"p90 {pick(0.9):.2f}  max {similarities[-1]:.2f}")

    try:
        from transformers import AutoTokenizer

        tokenizer = AutoTokenizer.from_pretrained(MODEL)
        lengths = []
        for row in rows:
            ids = tokenizer.apply_chat_template(schema.build_messages(row), tokenize=True, add_generation_prompt=False)
            lengths.append(len(ids))
        lengths.sort()
        print(f"\n完整对话 token：min {lengths[0]}  p50 {lengths[len(lengths) // 2]}  max {lengths[-1]}")
        print(f"超过 max_seq_len=256 的样本：{sum(1 for n in lengths if n > 256)} 条")
    except Exception as error:  # noqa: BLE001
        print(f"\n[!] 长度测量失败：{type(error).__name__}: {error}")

    missing = [label for label in schema.LABELS if counts.get(label, 0) == 0]
    print("\n结论：" + ("可用于对照测试" if not problems and not missing else f"有问题——缺类 {missing}，体检问题 {len(problems)} 条"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
