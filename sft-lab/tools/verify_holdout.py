"""验证计划文档里的 holdout 规则能否在真实数据上复现那 15 个组。

规则（来自《课程顾问路由 LoRA 改造计划》第 60 行）：
    组 ID 的 UTF-8 字节做 SHA-256，取前 4 字节按大端解释为 uint32，对 5 取余 == 0 → holdout

这是**参考实现**，用途是核对规则，而不是替代你的 src/make_splits.py。
两边的结果必须逐组一致，否则历史 60 条对不上，指标不可比。

用法：
    python tools/verify_holdout.py data/raw/route-eval-v1.jsonl
"""
from __future__ import annotations

import hashlib
import json
import re
import struct
import sys
from collections import defaultdict

DOC_HOLDOUT = {
    "BUY": [],
    "CONSULT": ["route-0023", "route-0024", "route-0026", "route-0073", "route-0086", "route-0092"],
    "KNOWLEDGE": ["route-0052", "route-0053", "route-0099"],
    "RECOMMEND": ["route-0007", "route-0008", "route-0014", "route-0064", "route-0081", "route-0087"],
}

GROUP_RE = re.compile(r"第\s*(\d+)\s*组")
# 组 ID 只能从 id 取：`reference` 类样本的 notes 写的是「引用第 N 组改写」，
# 指的是被改写的来源组，不是它自己所在的组。用 notes 分组会把这类样本搬到别的组里。
ID_RE = re.compile(r"^(route-\d{4})-[a-d]$")


def is_holdout(group_id: str) -> bool:
    digest = hashlib.sha256(group_id.encode("utf-8")).digest()
    (value,) = struct.unpack(">I", digest[:4])
    return value % 5 == 0


def main(path: str) -> int:
    rows = [json.loads(line) for line in open(path, encoding="utf-8") if line.strip()]
    by_group = defaultdict(list)
    ungrouped = []
    note_mismatch = 0
    for row in rows:
        match = ID_RE.match(row["id"])
        if match is None:
            ungrouped.append(row["id"])
            continue
        by_group[match.group(1)].append(row)
        note = GROUP_RE.search(row.get("notes", ""))
        if note is not None and f"route-{int(note.group(1)):04d}" != match.group(1):
            note_mismatch += 1

    print(f"记录 {len(rows)} 条；组 {len(by_group)} 个；无组号 {len(ungrouped)} 条 {ungrouped}")
    print(f"notes 里的组号与 id 不一致：{note_mismatch} 条（reference 类样本，不能按 notes 分组）")

    # 真实 holdout 元组：id / 标签 / 条数
    expected = {gid for ids in DOC_HOLDOUT.values() for gid in ids}
    print(f"文档列出 {len(expected)} 个组")

    by_rule = {gid for gid in by_group if is_holdout(gid)}
    print(f"规则命中   {len(by_rule)} 个组")

    print(f"\n规则 == 文档：{'✅ 一致' if by_rule == expected else '❌ 不一致'}")
    only_rule = sorted(by_rule - expected)
    only_doc = sorted(expected - by_rule)
    if only_rule:
        print(f"  规则多出：{', '.join(only_rule)}")
    if only_doc:
        print(f"  规则缺少：{', '.join(only_doc)}")

    # 逐组核对条数与标签
    print("\n逐组核对")
    problems = 0
    for label, group_ids in DOC_HOLDOUT.items():
        for gid in group_ids:
            members = by_group.get(gid, [])
            labels = {row.get("expectedAgent") for row in members}
            ok = len(members) == 4 and labels == {label}
            problems += 0 if ok else 1
            print(f"  {gid}  {label:<10} {len(members)} 条  标签{labels}  {'✅' if ok else '❌'}")
    print(f"\n条数/标签异常组：{problems}")

    holdout_rows = [row for gid in expected for row in by_group.get(gid, [])]
    print(f"holdout 合计 {len(holdout_rows)} 条（文档写 60）")
    labels = defaultdict(int)
    for row in holdout_rows:
        labels[row.get("expectedAgent")] += 1
    print("  holdout 标签分布：" + ", ".join(f"{key}={value}" for key, value in sorted(labels.items())))

    dev_rows = [row for row in rows if row["id"] not in {r["id"] for r in holdout_rows}]
    print(f"开发集 {len(dev_rows)} 条（文档写 353）")
    dev_labels = defaultdict(int)
    for row in dev_rows:
        dev_labels[row.get("expectedAgent")] += 1
    print("  开发集标签分布：" + ", ".join(f"{key}={value}" for key, value in sorted(dev_labels.items())))

    return 0 if by_rule == expected and problems == 0 else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
