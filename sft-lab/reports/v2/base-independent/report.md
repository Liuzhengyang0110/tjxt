# 评测报告 · prompt-only 基线

- 模型：`E:/learning/DeepLearning/LoRA/models/Qwen2.5-0.5B-Instruct`
- adapter：`无（prompt-only 基线）`
- 数据：`data\eval\independent-v1.jsonl`（60 条）
- 模板版本：`route-v2`

## 总体

| 指标 | 值 |
|---|---|
| 主准确率 | **45.00%**（95% CI 33.09%–57.51%） |
| 正确 / 请求 | 27 / 60 |
| 协议无效输出 | 5 条（8.33%） |
| 宏 F1 | 0.3902（覆盖 4 类：RECOMMEND, CONSULT, BUY, KNOWLEDGE） |

## 分类别

| 标签 | 样本数 | 预测数 | 精确率 | 召回率 | F1 | 召回 95% CI |
|---|---:|---:|---:|---:|---:|---|
| `RECOMMEND` | 15 | 0 | 0.000 | 0.000 | 0.000 | 0.00–0.20 |
| `CONSULT` | 15 | 3 | 0.667 | 0.133 | 0.222 | 0.04–0.38 |
| `BUY` | 15 | 13 | 0.923 | 0.800 | 0.857 | 0.55–0.93 |
| `KNOWLEDGE` | 15 | 39 | 0.333 | 0.867 | 0.481 | 0.62–0.96 |

## 混淆矩阵（行=人工标签，列=模型输出）

| 真实 \ 预测 | `RECOMMEND` | `CONSULT` | `BUY` | `KNOWLEDGE` | `INVALID` |
|---|---:|---:|---:|---:|---:|
| `RECOMMEND` | 0 | 0 | 1 | 13 | 1 |
| `CONSULT` | 0 | 2 | 0 | 12 | 1 |
| `BUY` | 0 | 1 | 12 | 1 | 1 |
| `KNOWLEDGE` | 0 | 0 | 0 | 13 | 2 |

## 错例（最多 15 条）

| id | 期望 | 模型原文 |
|---|---|---|
| `ind-0007` | BUY | 'KNOWLEDGE' |
| `ind-0009` | BUY | ' CONSULT' |
| `ind-0011` | BUY | 'BOUNCE' |
| `ind-0016` | CONSULT | 'KNOWLEDGE' |
| `ind-0017` | CONSULT | 'KNOWLEDGE' |
| `ind-0019` | CONSULT | 'KNOWLEDGE' |
| `ind-0020` | CONSULT | 'KNOWLEDGE' |
| `ind-0022` | CONSULT | 'KNOWLEDGE' |
| `ind-0023` | CONSULT | 'KNOWLEDGE' |
| `ind-0024` | CONSULT | 'KNOWLEDGE' |
| `ind-0025` | CONSULT | 'KNOWLEDGE' |
| `ind-0026` | CONSULT | 'KNOWLEDGE' |
| `ind-0027` | CONSULT | 'KNOWLEDGE' |
| `ind-0028` | CONSULT | 'KNOWLEDGE' |
| `ind-0029` | CONSULT | 'KNOWLEDGE' |

> 说明：60 条量级的集合里 1 条 = 1.67 个百分点，准确率差异小于 2 条时应视为噪声。
> 协议无效（空输出、带解释、未知标签）在「主准确率」里按错误计，并单独列在混淆矩阵的 INVALID 列。
