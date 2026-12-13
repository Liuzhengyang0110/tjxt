"""把原始 413 条切成 train / val / holdout，并写下可复核的 manifest。

这一步是**实验有效性**的核心，不是"帮 train.py 准备文件"：

  - 按场景组切，绝不按行切：每组 4 条是同一场景的改写，跨集合会直接抬高指标；
  - holdout 用历史协议规则复现那 15 组 / 60 条，硬校验，对不上就退出；
  - 切分一旦跑过就不该再改：已存在 manifest 时必须显式 `--force` 才允许覆盖。

用法：
    python src/make_splits.py
    python src/make_splits.py --force          # 明知会破坏可比性时才用
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src import schema  # noqa: E402

RAW = ROOT / "data" / "raw" / "route-eval-v1.jsonl"
SPLITS = ROOT / "data" / "splits"
MANIFEST = SPLITS / "manifest.json"

GROUP_RE = re.compile(r"^(route-\d{4})-[a-d]$")
STANDALONE_IDS = {"route-0001"}  # 无组号、无 tags 的独立样本，固定进 train

# 历史协议：组 ID 的 UTF-8 SHA-256 前 4 字节按大端解释成 uint32，% 5 == 0 即 holdout
RULE = "sha256(group_id)[0:4] as big-endian uint32 % 5 == 0"
RULE_VERSION = "holdout-v1"

# 计划文档第 65–68 行列出的历史 15 组，用来硬校验
EXPECTED_HOLDOUT = {
    "route-0023", "route-0024", "route-0026", "route-0073", "route-0086", "route-0092",
    "route-0052", "route-0053", "route-0099",
    "route-0007", "route-0008", "route-0014", "route-0064", "route-0081", "route-0087",
}

VAL_PER_LABEL = 2          # 每类抽 2 组做验证集
VAL_SALT = "route-val-v1"  # 选组用的固定盐：换盐等于换切分，必须升 RULE_VERSION


def sha256_bytes(text: str) -> bytes:
    return hashlib.sha256(text.encode("utf-8")).digest()


def is_holdout(group_id: str) -> bool:
    """历史协议：前 4 字节按大端解释成 uint32，对 5 取余为 0。"""
    return int.from_bytes(sha256_bytes(group_id)[:4], "big") % 5 == 0


def val_rank(group_id: str) -> str:
    """按 hash 排序选 val 组：比 random.shuffle 更稳定，不依赖 Python 版本。"""
    return hashlib.sha256((VAL_SALT + group_id).encode("utf-8")).hexdigest()


def group_of(record: dict) -> str | None:
    match = GROUP_RE.match(record["id"])
    return match.group(1) if match else None


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--force", action="store_true", help="覆盖已有切分（会破坏与历史结果的比较）")
    parser.add_argument("--raw", default="data/raw/route-eval-v2.jsonl",
                        help="源数据；v2 是重标后的版本，v1 仅用于对历史报告复算")
    parser.add_argument("--freeze-from", default=None,
                        help="旧 manifest 路径：沿用其 holdout/val 组号，新组一律进 train")
    args = parser.parse_args()
    raw_path = ROOT / args.raw
    freeze_path = ROOT / args.freeze_from if args.freeze_from else None

    if MANIFEST.exists() and not args.force:
        print(f"切分已存在：{MANIFEST}")
        print("holdout 一旦划出就不该重划——确需覆盖请加 --force，并在报告里说明。")
        return 3

    text = raw_path.read_text(encoding="utf-8")
    records = [json.loads(line) for line in text.splitlines() if line.strip()]
    source_sha = hashlib.sha256(text.encode("utf-8")).hexdigest()

    # ---- 分组
    groups: dict[str, list[dict]] = defaultdict(list)
    standalone: list[dict] = []
    for record in records:
        group = group_of(record)
        if group is None:
            if record["id"] not in STANDALONE_IDS:
                print(f"{record['id']} 既没有组号也不在白名单里，拒绝继续")
                return 1
            standalone.append(record)
        else:
            groups[group].append(record)

    print(f"记录 {len(records)} 条 → {len(groups)} 组 + {len(standalone)} 条独立")
    bad = {group: len(rows) for group, rows in groups.items() if len(rows) != 4}
    if bad:
        print(f"以下组的条数不是 4：{bad}")
        return 1
    # 组内标签一致不是必须的：对照对（v4 起）就是同一场景、不同标签，
    # 目的正是让模型学"哪个线索决定分类"。真正要守住的是"同组同进同出"。
    mixed = {group: sorted({row["expectedAgent"] for row in rows}) for group, rows in groups.items()
             if len({row["expectedAgent"] for row in rows}) > 1}
    print(f"组内跨标签的组：{len(mixed)} 个" + (f"  例：{sorted(mixed)[:3]}" if mixed else ""))

    # ---- holdout：有 --freeze-from 就用冻结名单，否则按历史哈希规则复现
    frozen_holdout: set[str] = set()
    frozen_val: set[str] = set()
    if freeze_path is not None:
        frozen = json.loads(freeze_path.read_text(encoding="utf-8"))
        frozen_holdout = set(frozen["holdout_groups"])
        frozen_val = set(frozen["val_groups"])
        missing = (frozen_holdout | frozen_val) - set(groups)
        if missing:
            print(f"冻结名单里有 {len(missing)} 组在新数据中找不到：{sorted(missing)[:5]}")
            return 1
        # 冻结集必须与历史 15 组一致，否则说明冻结来源不是历史协议
        if frozen_holdout != EXPECTED_HOLDOUT:
            print("冻结的 holdout 与历史协议不一致：")
            print("  多出：" + (", ".join(sorted(frozen_holdout - EXPECTED_HOLDOUT)) or "无"))
            print("  缺少：" + (", ".join(sorted(EXPECTED_HOLDOUT - frozen_holdout)) or "无"))
            return 1
        # 标签一致性：冻结集每一组的标签必须与旧 manifest 记录的一致
        old_group_labels = frozen.get("group_labels") or {}
        drift = {
            group: (old_group_labels[group], {row["expectedAgent"] for row in groups[group]})
            for group in frozen_holdout | frozen_val
            if group in old_group_labels and old_group_labels[group] != groups[group][0]["expectedAgent"]
        }
        if drift:
            print(f"冻结集合的标签发生了变化，拒绝继续：{drift}")
            return 1
        holdout_groups = frozen_holdout
        print(f"holdout 来自冻结名单：{len(holdout_groups)} 组；val 冻结 {len(frozen_val)} 组")
    else:
        holdout_groups = {group for group in groups if is_holdout(group)}
        if holdout_groups != EXPECTED_HOLDOUT:
            print("holdout 复现失败，切分规则或数据与历史不一致：")
            print("  多出：" + ", ".join(sorted(holdout_groups - EXPECTED_HOLDOUT)) or "  多出：无")
            print("  缺少：" + ", ".join(sorted(EXPECTED_HOLDOUT - holdout_groups)) or "  缺少：无")
            return 1
        print(f"holdout 复现成功：{len(holdout_groups)} 组")

    # ---- dev → train / val
    dev_groups = sorted(set(groups) - holdout_groups)
    by_label: dict[str, list[str]] = defaultdict(list)
    for group in dev_groups:
        by_label[groups[group][0]["expectedAgent"]].append(group)

    if freeze_path is not None:
        # 冻结 val：只沿用旧名单，新组一律进 train。
        # 否则按哈希重选，新增组会改变 val 成员，v2 与 v3 的数字就不可比。
        val_groups = {group for group in frozen_val if group in dev_groups}
        print(f"val 沿用冻结名单：{len(val_groups)} 组")
    else:
        val_groups = set()
        for label, candidates in sorted(by_label.items()):
            ranked = sorted(candidates, key=val_rank)
            picked = ranked[:VAL_PER_LABEL]
            if len(picked) < VAL_PER_LABEL:
                print(f"标签 {label} 只有 {len(picked)} 组可做 val，不足 {VAL_PER_LABEL} 组")
                return 1
            val_groups.update(picked)

    train_groups = set(dev_groups) - val_groups

    def collect(groupset: set[str]) -> list[dict]:
        return [row for group in sorted(groupset) for row in groups[group]]

    splits = {
        "train": collect(train_groups) + standalone,
        "val": collect(val_groups),
        "holdout": collect(holdout_groups),
    }

    # ---- 自检：任何组只能出现在一个集合
    owner: dict[str, str] = {}
    for name, rows in splits.items():
        for row in rows:
            group = group_of(row)
            if group is None:
                continue
            if group in owner and owner[group] != name:
                print(f"组 {group} 同时出现在 {owner[group]} 与 {name}")
                return 1
            owner[group] = name
    ids = [row["id"] for rows in splits.values() for row in rows]
    if len(ids) != len(set(ids)):
        print("存在重复 id")
        return 1

    # ---- 落盘
    SPLITS.mkdir(parents=True, exist_ok=True)
    for name, rows in splits.items():
        path = SPLITS / f"{name}.jsonl"
        with path.open("w", encoding="utf-8") as handle:
            for row in rows:
                handle.write(json.dumps(row, ensure_ascii=False) + "\n")

    manifest = {
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "rule_version": RULE_VERSION,
        "rule": RULE,
        "val_rule": f"按 sha256('{VAL_SALT}' + group_id) 排序，每类取前 {VAL_PER_LABEL} 组",
        "frozen_from": str(freeze_path.relative_to(ROOT)) if freeze_path is not None else None,
        "template_version": schema.TEMPLATE_VERSION,
        "labels": list(schema.LABELS),
        "source": {"path": str(raw_path.relative_to(ROOT)), "sha256": source_sha, "records": len(records)},
        "standalone": sorted(row["id"] for row in standalone),
        "sets": {
            name: {
                "records": len(rows),
                "groups": len({group_of(row) for row in rows if group_of(row)}),
                "per_label": dict(sorted(Counter(row["expectedAgent"] for row in rows).items())),
                "sha256": hashlib.sha256(
                    "".join(row["id"] + "\n" for row in rows).encode("utf-8")
                ).hexdigest(),
            }
            for name, rows in splits.items()
        },
        # 组 → 标签：下次冻结时用来校验"冻结集合的标签是否被改过"
        "group_labels": {group: (rows[0]["expectedAgent"] if len({r["expectedAgent"] for r in rows}) == 1 else "MIXED") for group, rows in sorted(groups.items())},
        "holdout_groups": sorted(holdout_groups),
        "val_groups": sorted(val_groups),
    }
    MANIFEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")

    # ---- 打印
    print("\n集合            条数   组数   BUY  CONSULT  KNOWLEDGE  RECOMMEND")
    for name in ("train", "val", "holdout"):
        entry = manifest["sets"][name]
        per = entry["per_label"]
        print(f"{name:<14} {entry['records']:>5} {entry['groups']:>6} "
              f"{per.get('BUY', 0):>5} {per.get('CONSULT', 0):>8} {per.get('KNOWLEDGE', 0):>10} "
              f"{per.get('RECOMMEND', 0):>10}")
    print(f"\nval 组：{', '.join(sorted(val_groups))}")
    print(f"holdout 组：{', '.join(sorted(holdout_groups))}")
    print(f"\n写入 {SPLITS}")
    print(f"manifest：{MANIFEST}")

    if manifest["sets"]["holdout"]["per_label"].get("BUY", 0) == 0:
        print("\n[!] holdout 里没有 BUY（历史切分如此）：BUY 的泛化无法评估，报告里要写明。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
