"""在冻结集合上做**自由生成**评测，并给出可判定的数字。

与 train.py 的 eval 区别：那边是教师强制（答案 token 在给定上文的条件下判对错），
这边是真的让模型从 `<|im_start|>assistant` 往下自由生成，再做协议解析——
线上遇到的就是这种情形，所以"协议无效输出率"只在这里才测得出来。

用法：
    # 基线：底座 + 同一份 prompt
    python src/evaluate.py --data data/splits/holdout.jsonl --out reports/base-holdout

    # 微调后
    python src/evaluate.py --data data/splits/holdout.jsonl \
        --adapter runs/lora-r8/adapter --out reports/lora-holdout

    # 配对比较（同一批样本，谁赢谁）
    python src/evaluate.py --compare reports/base-holdout/predictions.jsonl \
                                     reports/lora-holdout/predictions.jsonl
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from collections import Counter
from pathlib import Path

import torch
from transformers import AutoModelForCausalLM, AutoTokenizer

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src import dataset, paths, schema  # noqa: E402

# 模型目录由 src/paths.py 解析（ROUTE_MODEL_DIR 或仓库内 models/），不再写死绝对路径


def wilson(successes: int, total: int, z: float = 1.96) -> tuple[float, float]:
    """比例的 Wilson 置信区间。60 条样本下，普通正态近似会给出越界的上下限。"""
    if total == 0:
        return (0.0, 0.0)
    p = successes / total
    denominator = 1 + z * z / total
    centre = (p + z * z / (2 * total)) / denominator
    margin = z * math.sqrt(p * (1 - p) / total + z * z / (4 * total * total)) / denominator
    return (max(0.0, centre - margin), min(1.0, centre + margin))


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", help="评测集 jsonl（通常是 holdout）")
    parser.add_argument("--adapter", default=None, help="adapter 目录；不给就是 prompt-only 基线")
    parser.add_argument("--prompt-version", default=None, choices=["route-v2", "route-v3"],
                        help="题面版本；必须与该 adapter 训练时一致")
    parser.add_argument("--model", default=None,
                        help="模型目录；默认由 ROUTE_MODEL_DIR 或 models/ 解析")
    parser.add_argument("--out", help="输出目录")
    parser.add_argument("--batch-size", type=int, default=8)
    parser.add_argument("--max-new-tokens", type=int, default=8)
    parser.add_argument("--max-seq-len", type=int, default=256, help="prompt 截断上限")
    parser.add_argument("--limit", type=int, default=0, help=">0 时只评前 N 条，用于冒烟")
    parser.add_argument("--compare", nargs=2, metavar=("BASE", "CAND"), help="配对比较两个 predictions.jsonl")
    return parser.parse_args()


# --------------------------------------------------------------------- 生成
@torch.no_grad()
def run_generation(model, tokenizer, rows: list[dict], device, batch_size: int,
                   max_new_tokens: int, max_seq_len: int) -> list[dict]:
    """逐批自由生成。左 padding 是批量生成的前提，否则短句的续写会错位。"""
    tokenizer.padding_side = "left"
    results: list[dict] = []

    for start in range(0, len(rows), batch_size):
        batch = rows[start:start + batch_size]
        prompts = [
            tokenizer.apply_chat_template(
                schema.build_messages(row), tokenize=False, add_generation_prompt=True
            )
            for row in batch
        ]
        encoded = tokenizer(
            prompts, return_tensors="pt", padding=True, truncation=True, max_length=max_seq_len
        ).to(device)
        output = model.generate(
            **encoded,
            max_new_tokens=max_new_tokens,
            do_sample=False,              # 贪心：评测要可复现，不要采样
            pad_token_id=tokenizer.pad_token_id,
        )
        new_tokens = output[:, encoded["input_ids"].shape[1]:]
        texts = tokenizer.batch_decode(new_tokens, skip_special_tokens=True)

        for row, text in zip(batch, texts):
            parsed = schema.parse_output(text)
            results.append({
                "id": row["id"],
                "expected": row["expectedAgent"],
                "raw": text,
                "parsed": parsed,
                "correct": parsed == row["expectedAgent"],
                "tags": row.get("tags"),
            })
        done = min(start + batch_size, len(rows))
        print(f"  {done}/{len(rows)}", end="\r", flush=True)
    print(" " * 24, end="\r")
    return results


# --------------------------------------------------------------------- 指标
def compute_metrics(predictions: list[dict]) -> dict:
    labels = list(schema.LABELS)
    total = len(predictions)
    correct = sum(1 for item in predictions if item["correct"])
    invalid = sum(1 for item in predictions if item["parsed"] is None)

    per_class = {}
    for label in labels:
        true_positive = sum(1 for p in predictions if p["expected"] == label and p["parsed"] == label)
        predicted = sum(1 for p in predictions if p["parsed"] == label)
        support = sum(1 for p in predictions if p["expected"] == label)
        # predicted=0 时精确率记 0 而不是 None：这类样本全被判成别的类，
        # 精确率无从定义、召回率是 0，按惯例把 F1 也算 0。否则宏 F1 会"漏掉"整类。
        precision = true_positive / predicted if predicted else 0.0
        recall = true_positive / support if support else None
        if support == 0:
            f1 = None
        elif precision + recall == 0:
            f1 = 0.0
        else:
            f1 = 2 * precision * recall / (precision + recall)
        low, high = wilson(true_positive, support) if support else (0.0, 0.0)
        per_class[label] = {
            "support": support, "predicted": predicted, "tp": true_positive,
            "precision": precision, "recall": recall, "f1": f1,
            "recall_ci95": [round(low, 4), round(high, 4)] if support else None,
        }

    # 宏 F1 只在"评测集里真有样本"的类别上平均，并注明覆盖了几类
    covered = [label for label in labels if per_class[label]["f1"] is not None]
    macro_f1 = sum(per_class[label]["f1"] for label in covered) / len(covered) if covered else None

    confusion = {label: Counter() for label in labels}
    for item in predictions:
        confusion[item["expected"]][item["parsed"] or "INVALID"] += 1

    low, high = wilson(correct, total)
    return {
        "requests": total,
        "correct": correct,
        "accuracy": correct / total if total else None,
        "accuracy_ci95": [round(low, 4), round(high, 4)],
        "invalid_outputs": invalid,
        "invalid_rate": invalid / total if total else None,
        "macro_f1": macro_f1,
        "macro_f1_classes": covered,
        "per_class": per_class,
        "confusion": {label: dict(counter) for label, counter in confusion.items()},
    }


def write_report(path: Path, title: str, metrics: dict, predictions: list[dict],
                 meta: dict) -> None:
    lines = [f"# {title}", ""]
    lines += [f"- 模型：`{meta['model']}`", f"- adapter：`{meta['adapter'] or '无（prompt-only 基线）'}`",
              f"- 数据：`{meta['data']}`（{metrics['requests']} 条）",
              f"- 模板版本：`{meta['template_version']}`", ""]

    lines += ["## 总体", "", "| 指标 | 值 |", "|---|---|",
              f"| 主准确率 | **{metrics['accuracy']:.2%}**（95% CI {metrics['accuracy_ci95'][0]:.2%}–{metrics['accuracy_ci95'][1]:.2%}） |",
              f"| 正确 / 请求 | {metrics['correct']} / {metrics['requests']} |",
              f"| 协议无效输出 | {metrics['invalid_outputs']} 条（{metrics['invalid_rate']:.2%}） |",
              f"| 宏 F1 | {metrics['macro_f1']:.4f}（覆盖 {len(metrics['macro_f1_classes'])} 类：{', '.join(metrics['macro_f1_classes'])}） |",
              ""]

    lines += ["## 分类别", "", "| 标签 | 样本数 | 预测数 | 精确率 | 召回率 | F1 | 召回 95% CI |",
              "|---|---:|---:|---:|---:|---:|---|"]
    for label, entry in metrics["per_class"].items():
        def fmt(value):
            return "—" if value is None else f"{value:.3f}"
        ci = entry["recall_ci95"]
        ci_text = "—" if ci is None else f"{ci[0]:.2f}–{ci[1]:.2f}"
        lines.append(f"| `{label}` | {entry['support']} | {entry['predicted']} | {fmt(entry['precision'])} | "
                     f"{fmt(entry['recall'])} | {fmt(entry['f1'])} | {ci_text} |")
    lines.append("")

    lines += ["## 混淆矩阵（行=人工标签，列=模型输出）", ""]
    columns = list(metrics["per_class"].keys()) + ["INVALID"]
    lines.append("| 真实 \\ 预测 | " + " | ".join(f"`{c}`" for c in columns) + " |")
    lines.append("|---|" + "---:|" * len(columns))
    for label, counter in metrics["confusion"].items():
        cells = [str(counter.get(column, 0)) for column in columns]
        lines.append(f"| `{label}` | " + " | ".join(cells) + " |")
    lines.append("")

    wrong = [item for item in predictions if not item["correct"]]
    if wrong:
        lines += ["## 错例（最多 15 条）", "", "| id | 期望 | 模型原文 |", "|---|---|---|"]
        for item in wrong[:15]:
            raw = item["raw"].replace("\n", "\\n")[:60]
            lines.append(f"| `{item['id']}` | {item['expected']} | {raw!r} |")
        lines.append("")

    lines += ["> 说明：60 条量级的集合里 1 条 = 1.67 个百分点，准确率差异小于 2 条时应视为噪声。",
              "> 协议无效（空输出、带解释、未知标签）在「主准确率」里按错误计，并单独列在混淆矩阵的 INVALID 列。"]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


# --------------------------------------------------------------------- 比较
def mcnemar_exact(base_only: int, cand_only: int) -> float:
    """配对不一致样本的精确二项检验（双侧）。"""
    n = base_only + cand_only
    if n == 0:
        return 1.0
    k = min(base_only, cand_only)
    tail = sum(math.comb(n, i) for i in range(0, k + 1)) / (2 ** n)
    return min(1.0, 2 * tail)


def compare(base_path: Path, cand_path: Path) -> int:
    base = {item["id"]: item for item in map(json.loads, base_path.read_text(encoding="utf-8").splitlines())}
    cand = {item["id"]: item for item in map(json.loads, cand_path.read_text(encoding="utf-8").splitlines())}
    shared = sorted(set(base) & set(cand))
    if not shared:
        print("两份预测没有共同的 id")
        return 1

    both = sum(1 for i in shared if base[i]["correct"] and cand[i]["correct"])
    base_only = sum(1 for i in shared if base[i]["correct"] and not cand[i]["correct"])
    cand_only = sum(1 for i in shared if not base[i]["correct"] and cand[i]["correct"])
    neither = sum(1 for i in shared if not base[i]["correct"] and not cand[i]["correct"])
    p = mcnemar_exact(base_only, cand_only)

    print(f"共同样本 {len(shared)} 条")
    print(f"  两者都对 {both}   基线独对 {base_only}   候选独对 {cand_only}   两者都错 {neither}")
    print(f"  基线准确率 {both + base_only}/{len(shared)} = {(both + base_only) / len(shared):.2%}")
    print(f"  候选准确率 {both + cand_only}/{len(shared)} = {(both + cand_only) / len(shared):.2%}")
    print(f"  McNemar 精确检验 p = {p:.4f}{'（差异显著）' if p < 0.05 else '（差异不显著）'}")

    changes = [i for i in shared if base[i]["correct"] != cand[i]["correct"]]
    if changes:
        print("\n  改变结果的样本：")
        for i in changes[:15]:
            print(f"    {i:<14} 期望={cand[i]['expected']:<10} 基线={base[i]['parsed'] or 'INVALID':<10} "
                  f"候选={cand[i]['parsed'] or 'INVALID'}")
    return 0


def main() -> int:
    args = parse_args()

    if args.compare:
        return compare(Path(args.compare[0]), Path(args.compare[1]))

    if args.prompt_version:
        schema.use_prompt(args.prompt_version)
    if not args.model:
        args.model = str(paths.model_dir())

    if not args.data or not args.out:
        print("评测需要 --data 与 --out；或用 --compare 比较两份预测。")
        return 2

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    rows = dataset.load_records(args.data)
    if args.limit:
        rows = rows[: args.limit]

    tokenizer = AutoTokenizer.from_pretrained(args.model)
    if tokenizer.pad_token_id is None:
        tokenizer.pad_token = tokenizer.eos_token

    print(f"加载 {args.model}" + (f" + adapter {args.adapter}" if args.adapter else "（基线）"))
    model = AutoModelForCausalLM.from_pretrained(args.model, torch_dtype=torch.bfloat16).to(device)
    if args.adapter:
        from peft import PeftModel
        model = PeftModel.from_pretrained(model, args.adapter)
    model.eval()

    if torch.cuda.is_available():
        torch.cuda.reset_peak_memory_stats()
    predictions = run_generation(model, tokenizer, rows, device, args.batch_size,
                                 args.max_new_tokens, args.max_seq_len)

    metrics = compute_metrics(predictions)
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)

    meta = {"model": args.model, "adapter": args.adapter, "data": args.data,
            "template_version": schema.TEMPLATE_VERSION, "labels": list(schema.LABELS),
            "max_new_tokens": args.max_new_tokens, "batch_size": args.batch_size}

    with (out_dir / "predictions.jsonl").open("w", encoding="utf-8") as handle:
        for item in predictions:
            handle.write(json.dumps(item, ensure_ascii=False) + "\n")
    (out_dir / "summary.json").write_text(
        json.dumps({**meta, **metrics}, ensure_ascii=False, indent=2), encoding="utf-8")
    title = "评测报告 · " + ("LoRA" if args.adapter else "prompt-only 基线")
    write_report(out_dir / "report.md", title, metrics, predictions, meta)

    print(f"\n主准确率 {metrics['accuracy']:.2%}（{metrics['correct']}/{metrics['requests']}），"
          f"95% CI {metrics['accuracy_ci95'][0]:.2%}–{metrics['accuracy_ci95'][1]:.2%}")
    print(f"协议无效 {metrics['invalid_outputs']} 条（{metrics['invalid_rate']:.2%}）")
    print(f"宏 F1 {metrics['macro_f1']:.4f}（覆盖 {len(metrics['macro_f1_classes'])} 类）")
    if torch.cuda.is_available():
        print(f"生成峰值显存 {torch.cuda.max_memory_allocated() / 1024 ** 3:.2f} GiB")
    print(f"\n产物：{out_dir.resolve()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
