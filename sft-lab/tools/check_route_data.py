"""route-eval 数据的审计工具：先看清数据，再动手写训练代码。

不假设字段名（原始 jsonl 的命名可能与计划文档不同），而是先把发现的字段打印出来，
再按别名做检查。输出四件事：
  1. 结构：共多少条、有哪些字段、一条样例长什么样
  2. 标签：五类枚举的分布，有没有枚举外的值、有没有缺标签
  3. 分组：场景组数量、每类覆盖多少组、组内是否跨标签（不算错，但要知道）
  4. 长度：用本地 Qwen tokenizer 实测 token 分布，给出能覆盖 p90 的序列长度

用法：
    python tools/check_route_data.py data/raw/route-eval-v1.jsonl [--seq 512]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import statistics
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from src import paths  # noqa: E402

LABELS = ["RECOMMEND", "CONSULT", "BUY", "KNOWLEDGE", "ABSTAIN"]

FIELD_ALIASES = {
    "label": ["expectedAgent", "expected_agent", "label", "intent", "route", "target", "category", "decision", "gold"],
    "group": ["group", "scenario", "scenario_id", "scenario_group", "case_id", "session_id", "session"],
    "input": ["question", "query", "input", "text", "user", "utterance", "content"],
    "history": ["history", "messages", "context", "turns", "conversation"],
    "id": ["id", "sample_id", "uid", "key"],
}

# 与标签无关、但决定「切片报告」的辅助字段（计划文档里明确要求按切片看指标）
SLICE_FIELDS = ["ambiguous", "multiIntent"]

# 模型目录在 main() 里由 src.paths 解析


def load(path: str):
    text = open(path, encoding="utf-8").read().strip()
    if text.startswith("["):
        data = json.loads(text)
        return data if isinstance(data, list) else []
    rows = []
    for index, line in enumerate(text.splitlines(), 1):
        if not line.strip():
            continue
        try:
            rows.append(json.loads(line))
        except json.JSONDecodeError as error:
            print(f"[!] 第 {index} 行不是合法 JSON：{error.msg}")
    return rows


def detect(records, kind):
    """字段名可能是别名，取第一个在多数记录里出现的。"""
    for candidate in FIELD_ALIASES[kind]:
        hits = sum(1 for record in records if candidate in record)
        if hits >= max(1, int(len(records) * 0.5)):
            return candidate
    return None


def preview(value, limit=80):
    text = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)
    text = text.replace("\n", "\\n")
    return text if len(text) <= limit else text[:limit] + "…"


def text_of(record, input_key, history_key):
    """把一条记录压成‘模型实际看到的文本’，用于估长度。"""
    parts = []
    if history_key:
        history = record.get(history_key)
        if isinstance(history, list):
            for turn in history:
                if isinstance(turn, dict):
                    parts.append(str(turn.get("content", turn.get("text", ""))))
                else:
                    parts.append(str(turn))
        elif isinstance(history, str):
            parts.append(history)
    if input_key:
        parts.append(str(record.get(input_key, "")))
    return "\n".join(part for part in parts if part)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("path")
    parser.add_argument("--seq", type=int, default=512)
    args = parser.parse_args()

    records = load(args.path)
    if not records:
        print("没有读到任何记录。")
        return 1

    digest = hashlib.sha256(open(args.path, "rb").read()).hexdigest()
    print(f"文件        {args.path}")
    print(f"SHA-256     {digest}")
    print(f"记录数      {len(records)}")

    keys = Counter()
    types = defaultdict(set)
    for record in records:
        for key, value in record.items():
            keys[key] += 1
            types[key].add(type(value).__name__)
    print("\n字段（出现次数 / 类型）")
    for key, count in keys.most_common():
        print(f"  {key:<22} {count:>5}  {'|'.join(sorted(types[key]))}")

    print("\n第一条样例")
    print("  " + preview(json.dumps(records[0], ensure_ascii=False), 400))

    label_key = detect(records, "label")
    group_key = detect(records, "group")
    input_key = detect(records, "input")
    history_key = detect(records, "history")
    id_key = detect(records, "id")
    print(f"\n识别为  label={label_key}  group={group_key}  input={input_key}  history={history_key}")
    if label_key is None or input_key is None:
        print("[!] 没识别出标签或输入字段：下面的检查会跳过，请手动确认字段名后在 FIELD_ALIASES 里补。")
        return 0

    # ---- 标签
    counts = Counter(str(record.get(label_key, "<缺失>")) for record in records)
    print("\n标签分布")
    for label, count in counts.most_common():
        flag = "" if label in LABELS else "   <! 不在五类枚举里"
        print(f"  {label:<14} {count:>5}{flag}")
    missing = [label for label in LABELS if counts.get(label, 0) == 0]
    if missing:
        print(f"\n[!] 完全没有样本的标签：{', '.join(missing)}（ABSTAIN 需要单独造）")

    # ---- 分组
    if group_key:
        groups = defaultdict(set)
        for record in records:
            groups[str(record.get(group_key))].add(str(record.get(label_key)))
        mixed = {gid: labels for gid, labels in groups.items() if len(labels) > 1}
        print(f"\n场景组     {len(groups)} 组（计划文档写的是 104）")
        print(f"  组内跨标签 {len(mixed)} 组（多轮场景可能正常，但切分时必须整组同进同出）")
        per_label_groups = Counter()
        for labels in groups.values():
            for label in labels:
                per_label_groups[label] += 1
        print("  每类覆盖组数：" + ", ".join(f"{label}={per_label_groups[label]}" for label in LABELS))
    else:
        print("\n[!] 没有场景组字段：无法按组切分。退而用「相同 history 视为同一会话」做近似分组。")
        threads = defaultdict(list)
        for record in records:
            history = record.get(history_key) if history_key else None
            key = json.dumps(history, ensure_ascii=False, sort_keys=True) if history else f"single:{record.get(id_key)}"
            threads[key].append(record)
        multi = {key: rows for key, rows in threads.items() if not key.startswith("single:")}
        print(f"  非空 history 的会话   {len(multi)} 个，覆盖 {sum(len(rows) for rows in multi.values())} 条")
        print(f"  单轮（history 为空）  {sum(1 for record in records if not record.get(history_key))} 条")
        sizes = Counter(len(rows) for rows in multi.values())
        print("  每个会话的条数分布    " + ", ".join(f"{size}条×{count}" for size, count in sorted(sizes.items())))
        if sum(1 for rows in multi.values() if len(rows) > 1):
            print("  → 这些多轮会话必须整组同进同出，否则同一段上下文会被训练集和评测集同时看到。")
        else:
            print("  → 每个非空 history 只对应 1 条样本：数据是「各自独立的单轮 + 少量上下文」，没有可复用的场景组。")

    # ---- 切片（计划文档要求按切片报指标）
    for field in SLICE_FIELDS:
        if any(field in record for record in records):
            distribution = Counter(str(record.get(field)) for record in records)
            print(f"\n切片 {field}   " + ", ".join(f"{key}={count}" for key, count in distribution.most_common()))
    if any("tags" in record for record in records):
        tag_counts = Counter()
        for record in records:
            tags = record.get("tags")
            if isinstance(tags, list):
                tag_counts.update(str(tag) for tag in tags)
        if tag_counts:
            print("切片 tags      " + ", ".join(f"{tag}={count}" for tag, count in tag_counts.most_common(12)))

    # ---- 重复
    def signature(record):
        return json.dumps([record.get(input_key), record.get(history_key)], ensure_ascii=False, sort_keys=True)

    signatures = Counter(signature(record) for record in records)
    dupes = sum(count - 1 for count in signatures.values() if count > 1)
    print(f"\n完全重复    {dupes} 条（输入与历史都相同）")

    # ---- 长度
    try:
        from transformers import AutoTokenizer

        tok = AutoTokenizer.from_pretrained(str(paths.model_dir()))
        encode = lambda text: len(tok(text, add_special_tokens=False)["input_ids"])
        source = "Qwen 分词器实测"
    except Exception as error:  # noqa: BLE001 - 缺模型时退化为粗估，不该让审计失败
        print(f"\n[!] 无法加载分词器（{type(error).__name__}），长度改为粗估（汉字≈1 token，英文≈4 字符/token）")
        encode = lambda text: sum(1 for ch in text if ord(ch) > 127) + max(1, len(text) // 4)
        source = "粗估"

    lengths = [encode(text_of(record, input_key, history_key)) for record in records]
    lengths.sort()
    p = lambda q: lengths[min(len(lengths) - 1, int(len(lengths) * q))]
    label_lengths = [encode(str(record.get(label_key, ""))) for record in records]
    print(f"\n输入 token（{source}）  min {lengths[0]}  p50 {int(p(0.5))}  p90 {p(0.9)}  max {lengths[-1]}")
    print(f"标签 token               max {max(label_lengths)}（输出只需一个枚举）")
    over = sum(1 for value in lengths if value + max(label_lengths) > args.seq)
    print(f"会超 {args.seq} 的样本     {over} 条（输入+标签合计超限；超了会截断历史，不是丢样本）")
    cover_p90 = int(p(0.9)) + max(label_lengths) + 8
    print(f"覆盖 p90 的序列长度       ≈ {cover_p90}（向上取到 128 的倍数：{-(-cover_p90 // 128) * 128}）")

    if len(records) < 400:
        print(f"\n[!] 只有 {len(records)} 条。计划文档写的是 413 条，确认是否导全。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
