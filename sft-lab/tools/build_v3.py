"""把 v3 草稿合并进 v2，生成 route-eval-v3.jsonl。

规则：
  - v2 的 413 条**原样保留**（含 8 条 v2 重标记录），顺序不变；
  - 草稿 152 条追加在后；
  - 不覆盖 v2，v2 是父本。

用法：
    python tools/build_v3.py
"""
from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
V2 = ROOT / "data/raw/route-eval-v2.jsonl"
DRAFT = ROOT / "data/eval/v3-draft-152.jsonl"
V3 = ROOT / "data/raw/route-eval-v3.jsonl"


def load(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def main() -> int:
    v2, draft = load(V2), load(DRAFT)

    v2_ids = {row["id"] for row in v2}
    clash = v2_ids & {row["id"] for row in draft}
    if clash:
        print(f"草稿与 v2 有 {len(clash)} 个重复 id：{sorted(clash)[:5]}")
        return 1

    v2_q = {row["question"].strip() for row in v2}
    dup_q = [row["id"] for row in draft if row["question"].strip() in v2_q]
    if dup_q:
        print(f"草稿有 {len(dup_q)} 条问题与 v2 文本相同：{dup_q[:5]}")
        return 1

    merged = v2 + draft
    with V3.open("w", encoding="utf-8") as handle:
        for row in merged:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")

    counts = Counter(row["expectedAgent"] for row in merged)
    print(f"v2 {len(v2)} 条 + 草稿 {len(draft)} 条 = {len(merged)} 条 → {V3.name}")
    print("标签：" + ", ".join(f"{k}={v}" for k, v in sorted(counts.items())))
    print(f"组数：{len({row['id'][:10] for row in merged if len(row['id']) > 10})} 组 + 1 条独立")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
