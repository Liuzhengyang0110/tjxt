"""src/dataset.py 的验收测试。运行：

    python tools/test_dataset.py

只查契约（train.py 和 evaluate.py 依赖的性质），不看实现细节。
"""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src import dataset, schema  # noqa: E402

DATA = ROOT / "data" / "raw" / "route-eval-v3.jsonl"
MODEL = "E:/learning/DeepLearning/LoRA/models/Qwen2.5-0.5B-Instruct"

passed: list[str] = []
failed: list[str] = []


def check(name: str, condition: bool, detail: str = "") -> None:
    if condition:
        passed.append(name)
        print(f"  ✅ {name}")
    else:
        failed.append(f"{name}{(' — ' + detail) if detail else ''}")
        print(f"  ❌ {name}{(' — ' + detail) if detail else ''}")


def main() -> int:
    from transformers import AutoTokenizer

    tok = AutoTokenizer.from_pretrained(MODEL)

    print("[1] 加载与体检")
    records = dataset.load_records(DATA)
    check("读到 565 条", len(records) == 565, f"实际 {len(records)}")
    problems = [p for record in records for p in schema.validate_record(record)]
    check("全部通过 schema 体检", not problems, "; ".join(problems[:3]))

    print("\n[2] 构建 256 长度数据集")
    ds = dataset.SFTDataset(DATA, tok, max_seq_len=256)
    summary = ds.summary()
    print("     " + json.dumps(summary, ensure_ascii=False))
    check("565 条全部可用（无丢弃）", len(ds) == 565, f"实际 {len(ds)}，丢弃 {ds.dropped[:3]}")
    check("无丢弃记录", not ds.dropped, str(ds.dropped[:3]))
    check("tokens_max ≤ max_seq_len", summary["tokens_max"] <= 256, f"实际 {summary['tokens_max']}")

    print("\n[3] 逐条检查遮蔽与标签")
    bad_len, bad_mask, bad_label = 0, 0, 0
    for index in range(len(ds)):
        example = ds[index]
        if len(example["labels"]) != len(example["input_ids"]):
            bad_len += 1
        if (example["labels"][: example["prompt_length"]].count(-100) != example["prompt_length"]
                or any(token == -100 for token in example["labels"][example["prompt_length"]:])):
            bad_mask += 1
        answer = tok.decode(example["input_ids"][example["prompt_length"]:], skip_special_tokens=True).strip()
        if answer != example["label"]:
            bad_label += 1
    check("labels 与 input_ids 等长", bad_len == 0, f"{bad_len} 条不等长")
    check("prompt 段全 -100、答案段无 -100", bad_mask == 0, f"{bad_mask} 条错位")
    check("答案段解码 == 目标标签", bad_label == 0, f"{bad_label} 条不符")

    print("\n[4] padding 与 batch")
    batches = list(dataset.make_batches(ds, batch_size=8, shuffle=True, seed=42))
    check("批数正确（413/8 向上取整 = 52）", len(batches) == 52, f"实际 {len(batches)}")
    first = batches[0]
    check("三件张量形状一致", first["input_ids"].shape == first["labels"].shape == first["attention_mask"].shape,
          f"{tuple(first['input_ids'].shape)} / {tuple(first['labels'].shape)} / {tuple(first['attention_mask'].shape)}")
    pad_positions = (first["attention_mask"] == 0)
    check("attention_mask=0 的位置上 labels 也是 -100",
          bool((first["labels"][pad_positions] == -100).all()) if bool(pad_positions.any()) else True)

    # 用两条长度不同的样本强制产生 padding，逐行核对 pad 区
    two = [ds[0], ds[1]]
    padded = dataset.collate(two, dataset.pad_token_id_of(tok))
    pad_id = dataset.pad_token_id_of(tok)
    ok_mask, ok_pad, ok_label = True, True, True
    for row, example in enumerate(two):
        length = len(example["input_ids"])
        if int(padded["attention_mask"][row].sum()) != length:
            ok_mask = False
        if not bool((padded["input_ids"][row][length:] == pad_id).all()):
            ok_pad = False
        if not bool((padded["labels"][row][length:] == -100).all()):
            ok_label = False
    check("每行 attention_mask 的有效长度 == 原样本长度", ok_mask)
    check("pad 区 input_ids 全是 pad_token_id", ok_pad)
    check("pad 区 labels 全是 -100", ok_label)

    print("\n[5] 可复现性")
    order_a = [batch["labels"][0, -5:].tolist() for batch in dataset.make_batches(ds, 8, True, 42)]
    order_b = [batch["labels"][0, -5:].tolist() for batch in dataset.make_batches(ds, 8, True, 42)]
    check("同种子两次打乱顺序一致", order_a == order_b)

    print("\n[6] 超长时先丢历史，截不到答案")
    long_record = {
        "id": "synthetic-long",
        "history": [
            {"role": "user", "content": "这是一段很长的历史。" * 30},
            {"role": "assistant", "content": "这是很长的回复。" * 30},
        ] * 3,
        "question": "那门课总共几节？",
        "expectedAgent": "CONSULT",
    }
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "one.jsonl"
        path.write_text(json.dumps(long_record, ensure_ascii=False) + "\n", encoding="utf-8")
        trimmed = dataset.SFTDataset(path, tok, max_seq_len=256)
        check("长历史样本仍可用", len(trimmed) == 1, f"实际 {len(trimmed)}，丢弃 {trimmed.dropped}")
        check("记录了裁剪（可能多次）", len(trimmed.trimmed) >= 1, f"实际 {len(trimmed.trimmed)}")
        check("裁剪后长度回到上限内",
              len(trimmed[0]["input_ids"]) <= 256, f"实际 {len(trimmed[0]['input_ids'])}")
        example = trimmed[0]
        decoded = tok.decode(example["input_ids"], skip_special_tokens=False)
        check("当前问题仍在输入里", "那门课总共几节？" in decoded)
        check("答案未被截断", example["label"] == "CONSULT"
              and tok.decode(example["input_ids"][example["prompt_length"]:], skip_special_tokens=True).strip() == "CONSULT")

    print("\n[7] 放不下时整条丢弃而不是截断")
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "one.jsonl"
        path.write_text(json.dumps(long_record, ensure_ascii=False) + "\n", encoding="utf-8")
        tight = dataset.SFTDataset(path, tok, max_seq_len=100)
        check("被丢弃", len(tight) == 0, f"实际 {len(tight)}")
        check("丢弃原因可读", len(tight.dropped) == 1 and "超长" in tight.dropped[0]["reason"], str(tight.dropped))

    print("\n[8] 坏数据要炸")
    bad = {"id": "bad-1", "history": [], "question": "x", "expectedAgent": "REFUND"}
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "bad.jsonl"
        path.write_text(json.dumps(bad, ensure_ascii=False) + "\n", encoding="utf-8")
        try:
            dataset.SFTDataset(path, tok, max_seq_len=256)
            check("非法标签抛异常", False, "没有抛异常")
        except ValueError as error:
            check("非法标签抛异常", "REFUND" in str(error), str(error))
            check("异常里带 id", "bad-1" in str(error))

    print(f"\n{'=' * 46}")
    print(f"通过 {len(passed)} 项，失败 {len(failed)} 项")
    if failed:
        for item in failed:
            print(f"  - {item}")
        return 1
    print("dataset 契约成立，可以写 train.py。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
