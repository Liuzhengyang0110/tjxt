# 评测报告 · LoRA

- 模型：`E:/learning/DeepLearning/LoRA/models/Qwen2.5-0.5B-Instruct`
- adapter：`runs\lora-r8\adapter`
- 数据：`data\eval\independent-v1.jsonl`（60 条）
- 模板版本：`route-v1`

## 总体

| 指标 | 值 |
|---|---|
| 主准确率 | **81.67%**（95% CI 70.08%–89.44%） |
| 正确 / 请求 | 49 / 60 |
| 协议无效输出 | 0 条（0.00%） |
| 宏 F1 | 0.8186（覆盖 4 类：RECOMMEND, CONSULT, BUY, KNOWLEDGE） |

## 分类别

| 标签 | 样本数 | 预测数 | 精确率 | 召回率 | F1 | 召回 95% CI |
|---|---:|---:|---:|---:|---:|---|
| `RECOMMEND` | 15 | 10 | 1.000 | 0.667 | 0.800 | 0.42–0.85 |
| `CONSULT` | 15 | 23 | 0.609 | 0.933 | 0.737 | 0.70–0.99 |
| `BUY` | 15 | 10 | 1.000 | 0.667 | 0.800 | 0.42–0.85 |
| `KNOWLEDGE` | 15 | 17 | 0.882 | 1.000 | 0.938 | 0.80–1.00 |

## 混淆矩阵（行=人工标签，列=模型输出）

| 真实 \ 预测 | `RECOMMEND` | `CONSULT` | `BUY` | `KNOWLEDGE` | `INVALID` |
|---|---:|---:|---:|---:|---:|
| `RECOMMEND` | 10 | 4 | 0 | 1 | 0 |
| `CONSULT` | 0 | 14 | 0 | 1 | 0 |
| `BUY` | 0 | 5 | 10 | 0 | 0 |
| `KNOWLEDGE` | 0 | 0 | 0 | 15 | 0 |

## 错例（最多 15 条）

| id | 期望 | 模型原文 |
|---|---|---|
| `ind-0004` | BUY | 'CONSULT' |
| `ind-0005` | BUY | 'CONSULT' |
| `ind-0009` | BUY | 'CONSULT' |
| `ind-0010` | BUY | 'CONSULT' |
| `ind-0012` | BUY | 'CONSULT' |
| `ind-0025` | CONSULT | 'KNOWLEDGE' |
| `ind-0032` | RECOMMEND | 'KNOWLEDGE' |
| `ind-0033` | RECOMMEND | 'CONSULT' |
| `ind-0037` | RECOMMEND | 'CONSULT' |
| `ind-0039` | RECOMMEND | 'CONSULT' |
| `ind-0041` | RECOMMEND | 'CONSULT' |

> 说明：60 条量级的集合里 1 条 = 1.67 个百分点，准确率差异小于 2 条时应视为噪声。
> 协议无效（空输出、带解释、未知标签）在「主准确率」里按错误计，并单独列在混淆矩阵的 INVALID 列。
