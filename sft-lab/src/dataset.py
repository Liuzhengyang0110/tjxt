"""从 jsonl 记录到可训练的张量批次。

职责边界：
  - schema.py  决定"文本长什么样"（模板、标签、解析）
  - dataset.py 决定"张量长什么样"（分词、遮蔽、截断、padding、组批）
  - train.py   决定"怎么训"（loss、梯度累积、调度、保存）

两条不变量在这里强制检查，违反就抛异常而不是静默继续：
  1. 完整对话的 token 必须以 prompt 的 token 为前缀（否则 -100 遮蔽错位）
  2. labels 里非 -100 的部分解码后必须恰好等于目标标签（否则 loss 在学错东西）
"""
from __future__ import annotations

import json
import random
from pathlib import Path

import torch

from src import schema


def load_records(path: str | Path) -> list[dict]:
    """读 JSONL（也接受顶层是数组的 JSON）。空行忽略。"""
    text = Path(path).read_text(encoding="utf-8").strip()
    if text.startswith("["):
        rows = json.loads(text)
        return rows if isinstance(rows, list) else []
    records = []
    for line in text.splitlines():
        if line.strip():
            records.append(json.loads(line))
    return records


class SFTDataset:
    """把记录集变成「prompt 段 -100、答案段保留」的样本。

    截断策略：超长时**从最旧的历史开始丢**，当前问题与答案永不截断；
    若丢光历史仍然超长（例如 max_seq_len 小于 system prompt 本身），
    整条丢弃并记入 dropped，而不是截断答案。
    """

    def __init__(self, path: str | Path, tokenizer, max_seq_len: int = 256) -> None:
        if max_seq_len < 64:
            raise ValueError(f"max_seq_len={max_seq_len} 太小，system prompt 本身就要 142 token")
        self.path = Path(path)
        self.tokenizer = tokenizer
        self.max_seq_len = max_seq_len

        records = load_records(path)
        problems: list[str] = []
        for record in records:
            problems.extend(schema.validate_record(record))
        if problems:
            raise ValueError("数据不合法：\n  " + "\n  ".join(problems[:10]))

        self.examples: list[dict] = []
        self.dropped: list[dict] = []
        self.trimmed: list[dict] = []

        for record in records:
            built = self._build(record)
            if built is not None:
                self.examples.append(built)

    # ------------------------------------------------------------------ 构建
    def _render(self, messages: list[dict], target: str | None) -> list[int]:
        """套模板。target 为 None 时按"待生成"渲染 prompt。"""
        if target is None:
            return self.tokenizer.apply_chat_template(
                messages, tokenize=True, add_generation_prompt=True
            )
        return self.tokenizer.apply_chat_template(
            messages + [{"role": "assistant", "content": target}],
            tokenize=True,
            add_generation_prompt=False,
        )

    def _build(self, record: dict) -> dict | None:
        messages = schema.build_messages(record)
        target = schema.target_text(record)
        system, question = messages[0], messages[-1]
        history = messages[1:-1]

        while True:
            prompt_ids = self._render(messages, None)
            full_ids = self._render(messages, target)

            if full_ids[: len(prompt_ids)] != prompt_ids:
                raise RuntimeError(
                    f"{record['id']}: 完整对话不以 prompt 为前缀，-100 遮蔽会错位"
                )

            if len(full_ids) <= self.max_seq_len:
                break

            if not history:
                self.dropped.append(
                    {"id": record["id"], "reason": "无历史仍超长", "tokens": len(full_ids)}
                )
                return None

            history = history[1:]
            # 保持历史从 user 开始，避免出现孤立的 assistant 开头
            while history and history[0]["role"] != "user":
                history = history[1:]
            self.trimmed.append({"id": record["id"], "tokens": len(full_ids)})
            messages = [system, *history, question]

        answer_ids = full_ids[len(prompt_ids):]
        labels = [-100] * len(prompt_ids) + answer_ids

        # 不变量 2：遮蔽段之外必须恰好是目标标签
        decoded = self.tokenizer.decode(answer_ids, skip_special_tokens=True).strip()
        if decoded != target:
            raise RuntimeError(f"{record['id']}: 答案段解码为 {decoded!r}，应为 {target!r}")

        return {
            "id": record["id"],
            "input_ids": list(full_ids),
            "labels": labels,
            "prompt_length": len(prompt_ids),
            "label": target,
        }

    # ------------------------------------------------------------- 序列协议
    def __len__(self) -> int:
        return len(self.examples)

    def __getitem__(self, index: int) -> dict:
        return self.examples[index]

    def summary(self) -> dict:
        lengths = sorted(len(example["input_ids"]) for example in self.examples) or [0]
        pick = lambda q: lengths[min(len(lengths) - 1, int(len(lengths) * q))]
        return {
            "examples": len(self.examples),
            "dropped": len(self.dropped),
            "trimmed": len(self.trimmed),
            "tokens_min": lengths[0],
            "tokens_p50": pick(0.5),
            "tokens_p90": pick(0.9),
            "tokens_max": lengths[-1],
            "max_seq_len": self.max_seq_len,
        }


def pad_token_id_of(tokenizer) -> int:
    """取 padding 用的 id。

    Qwen 系的 pad_token 是 `<|endoftext|>`(151643)，与 eos 的 `<|im_end|>`(151645)
    不是同一个 id；个别 tokenizer 版本没有 pad_token，则退回 eos。
    """
    if tokenizer.pad_token_id is not None:
        return tokenizer.pad_token_id
    if tokenizer.eos_token_id is not None:
        return tokenizer.eos_token_id
    raise ValueError("tokenizer 既没有 pad_token 也没有 eos_token")


def collate(batch: list[dict], pad_token_id: int) -> dict:
    """右 padding 成批。

    input_ids 的 pad 用 pad_token_id、attention_mask 用 0、**labels 用 -100**：
    labels 若填成真实 token id，loss 会去学"补 padding"。
    """
    width = max(len(example["input_ids"]) for example in batch)
    input_ids, attention_mask, labels = [], [], []
    for example in batch:
        pad = width - len(example["input_ids"])
        input_ids.append(example["input_ids"] + [pad_token_id] * pad)
        attention_mask.append([1] * len(example["input_ids"]) + [0] * pad)
        labels.append(example["labels"] + [-100] * pad)
    return {
        "input_ids": torch.tensor(input_ids, dtype=torch.long),
        "attention_mask": torch.tensor(attention_mask, dtype=torch.long),
        "labels": torch.tensor(labels, dtype=torch.long),
    }


def class_counts(dataset: SFTDataset) -> dict[str, int]:
    """各标签的样本数。"""
    counts: dict[str, int] = {}
    for example in dataset.examples:
        counts[example["label"]] = counts.get(example["label"], 0) + 1
    return counts


def epoch_size(dataset: SFTDataset, balance: bool = False) -> int:
    """一轮实际会迭代多少个样本。

    均衡采样会按"最大的类"把每一类补到同量，所以一轮的样本数会变多
    （最多 = 类数 × 最大类）。train.py 用它算每轮步数，别用 len(dataset)。
    """
    if not balance:
        return len(dataset)
    counts = class_counts(dataset)
    if not counts:
        return 0
    return max(counts.values()) * len(counts)


def make_batches(
    dataset: SFTDataset,
    batch_size: int = 1,
    shuffle: bool = True,
    seed: int = 42,
    drop_last: bool = False,
    balance: bool = False,
):
    """产出可直接 model(**batch) 的批次。

    `balance=True` 时按类等概率采样：每类都被采到"最大类"的样本量，
    少数类**有放回**抽取。这样不会丢数据，也不会改动磁盘上的训练集，
    避免"补了一类、把决策边界推歪"的问题（v3 的 BUY 就是这么失衡的）。
    """
    order = list(range(len(dataset)))
    if balance:
        by_label: dict[str, list[int]] = {}
        for index, example in enumerate(dataset.examples):
            by_label.setdefault(example["label"], []).append(index)
        if by_label:
            per_class = max(len(idxs) for idxs in by_label.values())
            rng = random.Random(seed)
            order = []
            for label in sorted(by_label):
                order.extend(rng.choices(by_label[label], k=per_class))
            rng.shuffle(order)
    elif shuffle:
        random.Random(seed).shuffle(order)

    pad_id = pad_token_id_of(dataset.tokenizer)
    batch: list[dict] = []
    for index in order:
        batch.append(dataset[index])
        if len(batch) == batch_size:
            yield collate(batch, pad_id)
            batch = []
    if batch and not drop_last:
        yield collate(batch, pad_id)
