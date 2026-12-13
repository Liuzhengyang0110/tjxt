"""把对照对并入 v3，生成 route-eval-v4.jsonl。

规则与 build_v3 一致：
  - v3 的 565 条原样保留、顺序不变；
  - 对照对 80 条追加在后；
  - 不覆盖 v3。

用法：
    python tools/build_v4.py
"""
from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
V3 = ROOT / "data/raw/route-eval-v3.jsonl"
CONTRAST = ROOT / "data/eval/v4-contrast-draft.jsonl"
V4 = ROOT / "data/raw/route-eval-v4.jsonl"


def load(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def main() -> int:
    v3, contrast = load(V3), load(CONTRAST)

    clash = {row["id"] for row in v3} & {row["id"] for row in contrast}
    if clash:
        print(f"id 冲突 {len(clash)} 个：{sorted(clash)[:5]}")
        return 1

    v3_questions = {row["question"].strip() for row in v3}
    dup = [row["id"] for row in contrast if row["question"].strip() in v3_questions]
    if dup:
        print(f"问题文本与 v3 重复 {len(dup)} 条：{dup[:5]}")
        return 1

    merged = v3 + contrast
    with V4.open("w", encoding="utf-8", newline="\n") as handle:
        for row in merged:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")

    counts = Counter(row["expectedAgent"] for row in merged)
    print(f"v3 {len(v3)} + 对照对 {len(contrast)} = {len(merged)} 条 → {V4.name}")
    print("标签：" + ", ".join(f"{k}={v}" for k, v in sorted(counts.items())))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
