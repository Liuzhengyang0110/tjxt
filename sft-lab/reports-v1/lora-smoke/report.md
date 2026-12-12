# 评测报告 · LoRA

- 模型：`E:/learning/DeepLearning/LoRA/models/Qwen2.5-0.5B-Instruct`
- adapter：`runs\smoke-splits\adapter`
- 数据：`data\splits\holdout.jsonl`（60 条）
- 模板版本：`route-v1`

## 总体

| 指标 | 值 |
|---|---|
| 主准确率 | **45.00%**（95% CI 33.09%–57.51%） |
| 正确 / 请求 | 27 / 60 |
| 协议无效输出 | 3 条（5.00%） |
| 宏 F1 | 0.3893（覆盖 3 类：RECOMMEND, CONSULT, KNOWLEDGE） |

## 分类别

| 标签 | 样本数 | 预测数 | 精确率 | 召回率 | F1 | 召回 95% CI |
|---|---:|---:|---:|---:|---:|---|
| `RECOMMEND` | 24 | 6 | 1.000 | 0.250 | 0.400 | 0.12–0.45 |
| `CONSULT` | 24 | 40 | 0.500 | 0.833 | 0.625 | 0.64–0.93 |
| `BUY` | 0 | 9 | 0.000 | — | — | — |
| `KNOWLEDGE` | 12 | 2 | 0.500 | 0.083 | 0.143 | 0.01–0.35 |

## 混淆矩阵（行=人工标签，列=模型输出）

| 真实 \ 预测 | `RECOMMEND` | `CONSULT` | `BUY` | `KNOWLEDGE` | `INVALID` |
|---|---:|---:|---:|---:|---:|
| `RECOMMEND` | 6 | 13 | 5 | 0 | 0 |
| `CONSULT` | 0 | 20 | 0 | 1 | 3 |
| `BUY` | 0 | 0 | 0 | 0 | 0 |
| `KNOWLEDGE` | 0 | 7 | 4 | 1 | 0 |

## 错例（最多 15 条）

| id | 期望 | 模型原文 |
|---|---|---|
| `route-0007-a` | RECOMMEND | 'CONSULT' |
| `route-0007-b` | RECOMMEND | 'BUY' |
| `route-0007-c` | RECOMMEND | 'CONSULT' |
| `route-0007-d` | RECOMMEND | 'CONSULT' |
| `route-0008-c` | RECOMMEND | 'CONSULT' |
| `route-0008-d` | RECOMMEND | 'CONSULT' |
| `route-0052-b` | KNOWLEDGE | 'BUY' |
| `route-0052-c` | KNOWLEDGE | 'BUY' |
| `route-0052-d` | KNOWLEDGE | 'CONSULT' |
| `route-0053-a` | KNOWLEDGE | 'CONSULT' |
| `route-0053-b` | KNOWLEDGE | 'CONSULT' |
| `route-0053-c` | KNOWLEDGE | 'CONSULT' |
| `route-0053-d` | KNOWLEDGE | 'CONSULT' |
| `route-0064-a` | RECOMMEND | 'CONSULT' |
| `route-0064-b` | RECOMMEND | 'BUY' |

> 说明：60 条量级的集合里 1 条 = 1.67 个百分点，准确率差异小于 2 条时应视为噪声。
> 协议无效（空输出、带解释、未知标签）在「主准确率」里按错误计，并单独列在混淆矩阵的 INVALID 列。
