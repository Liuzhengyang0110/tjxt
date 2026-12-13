"""手写 LoRA SFT 训练循环（不用 Trainer，也不用 TRL）。

每一段都能在代码里指出来：loss 怎么算、梯度怎么累积、学习率怎么走、
checkpoint 凭什么选。核心只有四行：

    out = model(**batch)          # 前向 + 交叉熵（-100 位置不计）
    (out.loss / grad_accum).backward()
    clip_grad_norm_(); optimizer.step(); scheduler 前进; optimizer.zero_grad()

用法（冒烟 5 步）：
    python src/train.py --train data/raw/route-eval-v1.jsonl --max-steps 5 --out runs/smoke

正式训练（等 make_splits.py 产出切分后）：
    python src/train.py --train data/splits/train.jsonl --val data/splits/val.jsonl \
        --epochs 3 --lora-r 8 --out runs/lora-r8
"""
from __future__ import annotations

import argparse
import json
import math
import time
from datetime import datetime
from pathlib import Path

import torch
from peft import LoraConfig, get_peft_model
from transformers import AutoModelForCausalLM, AutoTokenizer

import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src import dataset, paths, schema  # noqa: E402

# 模型目录由 src/paths.py 解析（ROUTE_MODEL_DIR 或仓库内 models/），不再写死绝对路径


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--train", required=True, help="训练集 jsonl")
    parser.add_argument("--val", default=None, help="验证集 jsonl（不给就不做验证）")
    parser.add_argument("--model", default=None,
                        help="模型目录；默认由 ROUTE_MODEL_DIR 或 models/ 解析")
    parser.add_argument("--out", default=None, help="输出目录，默认 runs/<时间戳>")
    parser.add_argument("--max-seq-len", type=int, default=256)
    parser.add_argument("--epochs", type=float, default=3.0)
    parser.add_argument("--lr", type=float, default=2e-4)
    parser.add_argument("--weight-decay", type=float, default=0.0)
    parser.add_argument("--batch-size", type=int, default=1)
    parser.add_argument("--grad-accum", type=int, default=8)
    parser.add_argument("--warmup-ratio", type=float, default=0.03)
    parser.add_argument("--grad-clip", type=float, default=1.0)
    parser.add_argument("--lora-r", type=int, default=8)
    parser.add_argument("--lora-alpha", type=int, default=None, help="默认 2*r")
    parser.add_argument("--lora-dropout", type=float, default=0.05)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--max-steps", type=int, default=0, help=">0 时提前停止，用于冒烟")
    parser.add_argument("--log-every", type=int, default=1)
    parser.add_argument("--eval-every", type=int, default=0, help=">0 时每 N 步在验证集上评一次")
    parser.add_argument("--save-every", type=int, default=0, help=">0 时每 N 步存一次 checkpoint")
    parser.add_argument("--prompt-version", default=None, choices=["route-v2", "route-v3"],
                        help="题面版本；默认用 schema 当前版本。换题面必须重训")
    parser.add_argument("--balance-classes", action="store_true",
                        help="按类等概率采样（少数类有放回）。用于避免补数据导致类别占比失衡")
    return parser.parse_args()


def set_seed(seed: int) -> None:
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)


def build_model(args: argparse.Namespace, device: torch.device):
    """bf16 底座 + LoRA。Ampere 支持 bf16，不需要 GradScaler，省的复杂度比省的时间值。"""
    dtype = torch.bfloat16 if torch.cuda.is_bf16_supported() else torch.float16
    model = AutoModelForCausalLM.from_pretrained(args.model, torch_dtype=dtype, device_map=None)
    model.to(device)
    model.config.use_cache = False  # 训练时关掉 KV cache，省显存

    alpha = args.lora_alpha if args.lora_alpha is not None else args.lora_r * 2
    lora = LoraConfig(
        r=args.lora_r,
        lora_alpha=alpha,
        lora_dropout=args.lora_dropout,
        target_modules="all-linear",  # 不手写 q_proj/v_proj 名单，避免漏层
        task_type="CAUSAL_LM",
    )
    model = get_peft_model(model, lora)
    return model, alpha


def lr_at(step: int, total: int, base_lr: float, warmup_ratio: float) -> float:
    """线性 warmup + 余弦衰减到 0。手写调度器，比调库更容易解释每一段。"""
    warmup = max(1, int(total * warmup_ratio))
    if step < warmup:
        return base_lr * (step + 1) / warmup
    progress = (step - warmup) / max(1, total - warmup)
    return base_lr * 0.5 * (1.0 + math.cos(math.pi * min(1.0, progress)))


@torch.no_grad()
def evaluate(model, val_ds: dataset.SFTDataset, device: torch.device, batch_size: int = 2) -> dict:
    """验证集：loss + 教师强制的整段答案命中率。

    注意这是**教师强制**下的命中率（答案的每个 token 在给定上文时都预测对），
    不等于自由生成的成功率；自由生成的指标在 evaluate.py 里单独测。

    两个性能要点：
      - 批开小（默认 2）：logits 是 [B, L, 151936]，B=8 时单个张量就 2.5 GiB；
      - argmax 只对答案位置做，否则每行要把 200 个位置 × 15 万词表全算一遍。
    """
    model.eval()
    total_loss, total_tokens, exact, samples = 0.0, 0, 0, 0

    for batch in dataset.make_batches(val_ds, batch_size=batch_size, shuffle=False):
        batch = {key: value.to(device) for key, value in batch.items()}
        output = model(**batch)
        labels = batch["labels"]
        answer_tokens = int((labels != -100).sum().item())
        total_loss += output.loss.item() * answer_tokens
        total_tokens += answer_tokens

        # logits[t] 预测 token[t+1]，所以要和 labels[1:] 对齐
        mask = labels[:, 1:] != -100
        targets = labels[:, 1:][mask]
        predictions = output.logits[:, :-1, :][mask].argmax(dim=-1)
        correct = predictions == targets
        # 按每行的答案长度切回去，要求一行里的答案 token 全对才算命中
        for chunk in torch.split(correct, mask.sum(dim=1).tolist()):
            exact += int(bool(chunk.all().item())) if chunk.numel() > 0 else 0
            samples += 1

    del output
    if torch.cuda.is_available():
        torch.cuda.empty_cache()  # 别让 eval 的峰值张量拖累后面的训练
    model.train()
    return {
        "val_loss": total_loss / max(1, total_tokens),
        "answer_exact_match": exact / max(1, samples),
        "samples": samples,
    }


def main() -> int:
    args = parse_args()
    # 题面必须在建数据集之前定稿：它会被写进每条样本的输入
    if args.prompt_version:
        schema.use_prompt(args.prompt_version)
    if not args.model:
        args.model = str(paths.model_dir())
    set_seed(args.seed)
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")

    run_id = datetime.now().strftime("%Y%m%d-%H%M%S") + f"-lora-r{args.lora_r}"
    out_dir = Path(args.out) if args.out else Path("runs") / run_id
    out_dir.mkdir(parents=True, exist_ok=True)

    tokenizer = AutoTokenizer.from_pretrained(args.model)
    if tokenizer.pad_token_id is None:
        tokenizer.pad_token = tokenizer.eos_token

    train_ds = dataset.SFTDataset(args.train, tokenizer, max_seq_len=args.max_seq_len)
    val_ds = dataset.SFTDataset(args.val, tokenizer, max_seq_len=args.max_seq_len) if args.val else None

    print(f"训练集 {len(train_ds)} 条  {train_ds.summary()}")
    print(f"类别分布 {dict(sorted(dataset.class_counts(train_ds).items()))}  均衡采样={args.balance_classes}")
    if val_ds is not None:
        print(f"验证集 {len(val_ds)} 条  {val_ds.summary()}")
    if len(train_ds) == 0:
        print("训练集为空，检查 --train 与 max_seq_len")
        return 2

    model, alpha = build_model(args, device)
    trainable = sum(parameter.numel() for parameter in model.parameters() if parameter.requires_grad)
    total_parameters = sum(parameter.numel() for parameter in model.parameters())
    print(f"可训练参数 {trainable:,} / 总计 {total_parameters:,}（{trainable / total_parameters:.2%}）")

    optimizer = torch.optim.AdamW(
        [p for p in model.parameters() if p.requires_grad],
        lr=args.lr,
        betas=(0.9, 0.999),
        weight_decay=args.weight_decay,
    )

    # 用整除而不是向上取整：末尾不足一个累积窗口的微批不产生优化步。
    # 上一版向上取整，报"计划 123 步"而实际只跑 120 步，学习率调度的分母也跟着偏大。
    steps_per_epoch = max(1, dataset.epoch_size(train_ds, args.balance_classes) // (args.batch_size * args.grad_accum))
    total_steps = max(1, int(steps_per_epoch * args.epochs))
    if args.max_steps > 0:
        total_steps = min(total_steps, args.max_steps)
    print(f"每轮 {steps_per_epoch} 步（batch {args.batch_size} × 累积 {args.grad_accum}）；计划 {total_steps} 步")

    config = {**vars(args), "run_id": run_id, "trainable": trainable, "total_parameters": total_parameters,
              "lora_alpha_resolved": alpha, "template_version": schema.TEMPLATE_VERSION,
              "train_summary": train_ds.summary(),
              "val_summary": val_ds.summary() if val_ds is not None else None}
    (out_dir / "config.json").write_text(json.dumps(config, ensure_ascii=False, indent=2), encoding="utf-8")
    metrics_file = (out_dir / "metrics.jsonl").open("w", encoding="utf-8")

    model.train()
    if torch.cuda.is_available():
        torch.cuda.reset_peak_memory_stats()

    step = 0
    micro_step = 0
    # 没做验证时 best 记为 None：JSON 里 Infinity 不是合法字面量
    best = None
    window_loss = 0.0
    started = time.time()
    train_time = 0.0  # 只累计训练本身，不含 eval：否则吞吐会随评测频率虚降
    tokens_seen = 0

    for epoch in range(1, math.ceil(args.epochs) + 1):
        for batch in dataset.make_batches(train_ds, batch_size=args.batch_size, shuffle=True, seed=args.seed + epoch, balance=args.balance_classes):
            if step >= total_steps:
                break

            batch = {key: value.to(device) for key, value in batch.items()}
            tokens_seen += int(batch["attention_mask"].sum().item())
            tick = time.time()

            output = model(**batch)
            loss = output.loss
            # 梯度累积：每份 loss 先除以累积步数，累加后才等于平均值
            (loss / args.grad_accum).backward()
            window_loss += loss.item()
            micro_step += 1
            # 每个微批都要计时：只在优化步结束后累加，会把 8 个微批算成 1 个，
            # 吞吐虚高约 grad_accum 倍（上一版就把 ~990 tok/s 报成了 7000+）。
            train_time += time.time() - tick

            if micro_step % args.grad_accum != 0:
                continue

            grad_norm = torch.nn.utils.clip_grad_norm_(
                [p for p in model.parameters() if p.requires_grad], args.grad_clip
            )
            lr = lr_at(step, total_steps, args.lr, args.warmup_ratio)
            for group in optimizer.param_groups:
                group["lr"] = lr
            optimizer.step()
            optimizer.zero_grad(set_to_none=True)
            step += 1

            if step % args.log_every == 0 or step == total_steps:
                elapsed = time.time() - started
                record = {
                    "step": step,
                    "epoch": epoch,
                    # 窗口平均，反映这一步真正被优化的量；单个小批的 loss 噪声太大
                    "loss": round(window_loss / args.grad_accum, 4),
                    "lr": round(lr, 8),
                    "grad_norm": round(float(grad_norm), 4),
                    "tokens_per_sec": round(tokens_seen / max(train_time, 1e-6), 1),
                }
                print("  " + json.dumps(record, ensure_ascii=False))
                metrics_file.write(json.dumps(record, ensure_ascii=False) + "\n")
                metrics_file.flush()
                window_loss = 0.0

            if val_ds is not None and args.eval_every > 0 and step % args.eval_every == 0:
                metrics = evaluate(model, val_ds, device)
                print(f"  [eval @ {step}] " + json.dumps({k: round(v, 4) if isinstance(v, float) else v
                                                          for k, v in metrics.items()}, ensure_ascii=False))
                metrics_file.write(json.dumps({"step": step, **metrics}, ensure_ascii=False) + "\n")
                if best is None or metrics["val_loss"] < best["val_loss"]:
                    best = {**metrics, "step": step}
                    model.save_pretrained(out_dir / "adapter")
                    tokenizer.save_pretrained(out_dir / "adapter")

            if args.save_every > 0 and step % args.save_every == 0:
                model.save_pretrained(out_dir / f"checkpoint-{step}")
                tokenizer.save_pretrained(out_dir / f"checkpoint-{step}")

        if step >= total_steps:
            break

    elapsed = time.time() - started
    peak_train_gib = torch.cuda.max_memory_allocated() / 1024 ** 3 if torch.cuda.is_available() else 0.0

    # 吞吐只按训练时间算；elapsed_sec 是全流程（含评测），两者分开写清楚
    final = {"step": step, "tokens": tokens_seen,
             "train_sec": round(train_time, 1), "elapsed_sec": round(elapsed, 1),
             "tokens_per_sec": round(tokens_seen / max(train_time, 1e-6), 1),
             "peak_train_gib": round(peak_train_gib, 2)}
    if val_ds is not None:
        metrics = evaluate(model, val_ds, device)
        final["final"] = metrics
        final["peak_all_gib"] = round(torch.cuda.max_memory_allocated() / 1024 ** 3, 2) if torch.cuda.is_available() else 0.0
        print("  最终验证 " + json.dumps({k: round(v, 4) if isinstance(v, float) else v
                                       for k, v in metrics.items()}, ensure_ascii=False))
    else:
        print("  [提示] 没有给 --val，本次没有任何验证指标可参考")

    # 没开 eval-every 时也要有产物：存最后一版
    if not (out_dir / "adapter").exists():
        model.save_pretrained(out_dir / "adapter")
        tokenizer.save_pretrained(out_dir / "adapter")

    (out_dir / "summary.json").write_text(json.dumps({**final, "best": best}, ensure_ascii=False, indent=2),
                                          encoding="utf-8")
    metrics_file.close()

    print("\n完成：" + json.dumps({**final, "best": best}, ensure_ascii=False))
    print(f"产物：{out_dir.resolve()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
