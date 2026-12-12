"""按《标签边界裁决表》把 route-eval-v1 重标为 v2。

只改两处，其余 405 条原样保留：

  B1  route-0051（学习 Java 后端的一般路线是什么）  KNOWLEDGE → RECOMMEND
      理由：问"该学什么/路线"属于选课引导，交给推荐 Agent；
  B2  route-0025（报名后能不能开发票）              CONSULT  → BUY
      理由：开票只能基于订单，属交易域。

每条改标记录保留原始标签（label_v1）与改标依据（relabel_rule），
便于事后复核；v1 文件不动，历史报告仍可对 v1 复算。

用法：
    python tools/relabel_v2.py
"""
from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
V1 = ROOT / "data/raw/route-eval-v1.jsonl"
V2 = ROOT / "data/raw/route-eval-v2.jsonl"
REPORT = ROOT / "data/raw/relabel-v1-to-v2.json"

# 显式列 id，不用正则猜：改标是治理动作，必须逐条可指认
CHANGES = {
    **{f"route-0051-{suffix}": ("RECOMMEND", "B1") for suffix in "abcd"},
    **{f"route-0025-{suffix}": ("BUY", "B2") for suffix in "abcd"},
}

RULES = {
    "B1": "学习路线/该学什么（未锁定具体课程）→ RECOMMEND",
    "B2": "发票/开票（交易域）→ BUY",
}


def main() -> int:
    records = [json.loads(line) for line in V1.read_text(encoding="utf-8").splitlines() if line.strip()]
    before = Counter(record["expectedAgent"] for record in records)

    applied = []
    with V2.open("w", encoding="utf-8") as handle:
        for record in records:
            new_label = CHANGES.get(record["id"])
            if new_label is not None:
                target, rule = new_label
                if record["expectedAgent"] != target:
                    applied.append({
                        "id": record["id"],
                        "question": record["question"],
                        "from": record["expectedAgent"],
                        "to": target,
                        "rule": rule,
                        "reason": RULES[rule],
                    })
                    record = {**record, "label_v1": record["expectedAgent"],
                              "expectedAgent": target, "relabeled": True, "relabel_rule": rule}
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")

    after = Counter(json.loads(line)["expectedAgent"] for line in V2.read_text(encoding="utf-8").splitlines() if line.strip())

    REPORT.write_text(json.dumps({
        "source": "data/raw/route-eval-v1.jsonl",
        "target": "data/raw/route-eval-v2.jsonl",
        "rules": RULES,
        "changed_records": len(applied),
        "counts_before": dict(sorted(before.items())),
        "counts_after": dict(sorted(after.items())),
        "changes": applied,
    }, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"记录 {len(records)} 条，改标 {len(applied)} 条")
    print("改标前 " + ", ".join(f"{k}={v}" for k, v in sorted(before.items())))
    print("改标后 " + ", ".join(f"{k}={v}" for k, v in sorted(after.items())))
    print("\n逐条：")
    for item in applied:
        print(f"  {item['id']:<14} {item['from']:<9} → {item['to']:<9} [{item['rule']}] {item['question']}")
    print(f"\n写入 {V2.name} 与 {REPORT.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
