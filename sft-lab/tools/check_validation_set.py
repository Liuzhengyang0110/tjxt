"""体检一份新验证集：能否用、与当前数据是否重叠、标签是否符合 route-v2 判据。

不是评测模型，而是评测**数据**。输出四块：
  1. 文件自身：sha256、条数、标签分布、schema 体检、id 唯一性
  2. 重叠：与当前 train/val/holdout（v3）及历史数据、独立集逐条比对
  3. 长度：完整 prompt 的 token 分布，以及在 256 / 384 / 512 下的截断条数
  4. 标签一致性：按 route-v2 的可执行判据做启发式扫描，列出可疑条目

启发式只用来**定位需要人看的条目**，不自动改标签。

用法：
    python tools/check_validation_set.py data/eval/validation-v3.jsonl
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
import unicodedata
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src import paths, schema  # noqa: E402

REFERENCES = {
    "train(v3)": ROOT / "data/splits/train.jsonl",
    "val(v3)": ROOT / "data/splits/val.jsonl",
    "holdout": ROOT / "data/splits/holdout.jsonl",
    "raw-v1": ROOT / "data/raw/route-eval-v1.jsonl",
    "raw-v2": ROOT / "data/raw/route-eval-v2.jsonl",
    "raw-v3": ROOT / "data/raw/route-eval-v3.jsonl",
    "independent-v1": ROOT / "data/eval/independent-v1.jsonl",
}

# —— route-v2 判据对应的词面线索（只用于定位可疑，不作裁决）——
TRANSACTION = re.compile(r"下单|付款|结算|支付|购买|买|开票|发票|续费|续报|续|退款|退费|退|建单|开单|订单|购物车|团购|拼团|优惠券|用券|分期|报名")
POLICY = re.compile(r"政策|规则|条款|怎么规定|多久内|能不能退|可以退吗|流程是什么")
COURSE_REF = re.compile(r"课程|课|训练营|班|营|这套|那门|这门|它|《[^》]+》")
ATTRIBUTE = re.compile(r"多少|几[节个周天]|讲|包含|难|适合|价格|课时|讲师|回放|资料|大纲|版本|环境|证书|内容|多久|谁")
DIRECTION = re.compile(r"推荐|该学|学什么|选什么|哪个好|方向|路线|入门|转行|适合我|怎么选|学哪个|挑一个|找.*课")
NEGATION = re.compile(r"不是|不要|不用|别|没|无需|不考虑|先不看|不提交|不问")


def load(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def norm(text: str) -> str:
    text = unicodedata.normalize("NFKC", text).casefold()
    return "".join(ch for ch in text if ch.isalnum())


def input_key(record: dict) -> str:
    parts = [norm(record.get("question", ""))]
    for turn in record.get("history") or []:
        parts.append(norm(turn.get("content", "")))
    return "|".join(parts)


def main() -> int:
    path = (Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else ROOT / "data/eval/validation-v3.jsonl")
    raw = path.read_bytes()
    rows = load(path)

    print(f"文件 {path.relative_to(ROOT)}")
    print(f"sha256 {hashlib.sha256(raw).hexdigest()}")
    print(f"记录 {len(rows)}")
    counts = Counter(row["expectedAgent"] for row in rows)
    print("标签 " + ", ".join(f"{k}={v}" for k, v in sorted(counts.items())))

    problems = [p for row in rows for p in schema.validate_record(row)]
    print(f"schema 体检问题 {len(problems)}")
    for item in problems[:5]:
        print("  " + item)

    ids = [row["id"] for row in rows]
    dup_ids = [item for item, n in Counter(ids).items() if n > 1]
    print(f"重复 id {len(dup_ids)}  例：{dup_ids[:3]}")

    print("\n=== 与现有数据的重叠 ===")
    mine_ids = set(ids)
    mine_q = {norm(row["question"]) for row in rows}
    mine_in = {input_key(row) for row in rows}
    for name, ref_path in REFERENCES.items():
        if not ref_path.exists():
            print(f"  {name:16} 文件不存在，跳过")
            continue
        other = load(ref_path)
        o_ids = {row["id"] for row in other}
        o_q = {norm(row["question"]) for row in other}
        o_in = {input_key(row) for row in other}
        print(f"  {name:16} {len(other):3} 条 | id {len(mine_ids & o_ids)} | 问题 {len(mine_q & o_q)} | 完整输入 {len(mine_in & o_in)}")

    print("\n=== 长度 ===")
    try:
        from transformers import AutoTokenizer

        tokenizer = AutoTokenizer.from_pretrained(str(paths.model_dir()))
        lengths = sorted(
            len(tokenizer.apply_chat_template(schema.build_messages(row), tokenize=True, add_generation_prompt=False))
            for row in rows
        )
        pick = lambda q: lengths[min(len(lengths) - 1, int(len(lengths) * q))]
        print(f"  完整 prompt：min {lengths[0]}  p50 {pick(0.5)}  p90 {pick(0.9)}  max {lengths[-1]}")
        for budget in (256, 384, 512):
            over = sum(1 for n in lengths if n > budget)
            print(f"  budget {budget}: 超出 {over} 条")
    except Exception as error:  # noqa: BLE001
        print(f"  [!] 无法测量：{type(error).__name__}: {error}")

    print("\n=== 标签一致性启发式扫描 ===")
    flags: list[tuple[str, str, str, str]] = []
    for row in rows:
        question = row["question"]
        label = row["expectedAgent"]
        has_deal = bool(TRANSACTION.search(question))
        has_policy = bool(POLICY.search(question))
        has_course = bool(COURSE_REF.search(question))
        has_attr = bool(ATTRIBUTE.search(question))
        has_dir = bool(DIRECTION.search(question))

        if label == "BUY" and not has_deal:
            flags.append((row["id"], label, "BUY 但无交易词", question))
        if label in {"CONSULT", "RECOMMEND"} and has_deal and not has_policy and not NEGATION.search(question):
            flags.append((row["id"], label, "有交易词却未标 BUY", question))
        if label == "CONSULT" and not has_course:
            flags.append((row["id"], label, "CONSULT 但没有课程指代", question))
        if label == "RECOMMEND" and has_course and has_attr and not has_dir:
            flags.append((row["id"], label, "像课程属性问询却标 RECOMMEND", question))
        if label == "KNOWLEDGE" and (has_deal or (has_course and has_attr)) and not NEGATION.search(question) and not re.search(r"怎么|如何|是什么|区别|原理|为什么|作用|设计", question):
            flags.append((row["id"], label, "KNOWLEDGE 但含课程/交易线索", question))

    print(f"  可疑 {len(flags)} 条 / 共 {len(rows)} 条")
    for item_id, label, reason, question in flags:
        print(f"  {item_id:<14} [{label:<9}] {reason:<24} {question[:52]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
