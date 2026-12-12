# 评测报告 · prompt-only 基线

- 模型：`E:/learning/DeepLearning/LoRA/models/Qwen2.5-0.5B-Instruct`
- adapter：`无（prompt-only 基线）`
- 数据：`data\splits\holdout.jsonl`（60 条）
- 模板版本：`route-v1`

## 总体

| 指标 | 值 |
|---|---|
| 主准确率 | **20.00%**（95% CI 11.83%–31.78%） |
| 正确 / 请求 | 12 / 60 |
| 协议无效输出 | 4 条（6.67%） |
| 宏 F1 | 0.1176（覆盖 3 类：RECOMMEND, CONSULT, KNOWLEDGE） |

## 分类别

| 标签 | 样本数 | 预测数 | 精确率 | 召回率 | F1 | 召回 95% CI |
|---|---:|---:|---:|---:|---:|---|
| `RECOMMEND` | 24 | 0 | 0.000 | 0.000 | 0.000 | 0.00–0.14 |
| `CONSULT` | 24 | 0 | 0.000 | 0.000 | 0.000 | 0.00–0.14 |
| `BUY` | 0 | 0 | 0.000 | — | — | — |
| `KNOWLEDGE` | 12 | 56 | 0.214 | 1.000 | 0.353 | 0.76–1.00 |

## 混淆矩阵（行=人工标签，列=模型输出）

| 真实 \ 预测 | `RECOMMEND` | `CONSULT` | `BUY` | `KNOWLEDGE` | `INVALID` |
|---|---:|---:|---:|---:|---:|
| `RECOMMEND` | 0 | 0 | 0 | 24 | 0 |
| `CONSULT` | 0 | 0 | 0 | 20 | 4 |
| `BUY` | 0 | 0 | 0 | 0 | 0 |
| `KNOWLEDGE` | 0 | 0 | 0 | 12 | 0 |

## 错例（最多 15 条）

| id | 期望 | 模型原文 |
|---|---|---|
| `route-0007-a` | RECOMMEND | 'KNOWLEDGE' |
| `route-0007-b` | RECOMMEND | 'KNOWLEDGE' |
| `route-0007-c` | RECOMMEND | 'KNOWLEDGE' |
| `route-0007-d` | RECOMMEND | 'KNOWLEDGE' |
| `route-0008-a` | RECOMMEND | 'KNOWLEDGE' |
| `route-0008-b` | RECOMMEND | 'KNOWLEDGE' |
| `route-0008-c` | RECOMMEND | 'KNOWLEDGE' |
| `route-0008-d` | RECOMMEND | 'KNOWLEDGE' |
| `route-0014-a` | RECOMMEND | 'KNOWLEDGE' |
| `route-0014-b` | RECOMMEND | 'KNOWLEDGE' |
| `route-0014-c` | RECOMMEND | 'KNOWLEDGE' |
| `route-0014-d` | RECOMMEND | 'KNOWLEDGE' |
| `route-0023-a` | CONSULT | 'KNOWLEDGE' |
| `route-0023-b` | CONSULT | 'KNOWLEDGE' |
| `route-0023-c` | CONSULT | 'KNOWLEDGE' |

> 说明：60 条量级的集合里 1 条 = 1.67 个百分点，准确率差异小于 2 条时应视为噪声。
> 协议无效（空输出、带解释、未知标签）在「主准确率」里按错误计，并单独列在混淆矩阵的 INVALID 列。
