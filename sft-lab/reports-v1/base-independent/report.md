# 评测报告 · prompt-only 基线

- 模型：`E:/learning/DeepLearning/LoRA/models/Qwen2.5-0.5B-Instruct`
- adapter：`无（prompt-only 基线）`
- 数据：`data\eval\independent-v1.jsonl`（60 条）
- 模板版本：`route-v1`

## 总体

| 指标 | 值 |
|---|---|
| 主准确率 | **26.67%**（95% CI 17.13%–39.01%） |
| 正确 / 请求 | 16 / 60 |
| 协议无效输出 | 3 条（5.00%） |
| 宏 F1 | 0.1603（覆盖 4 类：RECOMMEND, CONSULT, BUY, KNOWLEDGE） |

## 分类别

| 标签 | 样本数 | 预测数 | 精确率 | 召回率 | F1 | 召回 95% CI |
|---|---:|---:|---:|---:|---:|---|
| `RECOMMEND` | 15 | 0 | 0.000 | 0.000 | 0.000 | 0.00–0.20 |
| `CONSULT` | 15 | 1 | 0.000 | 0.000 | 0.000 | 0.00–0.20 |
| `BUY` | 15 | 2 | 1.000 | 0.133 | 0.235 | 0.04–0.38 |
| `KNOWLEDGE` | 15 | 54 | 0.259 | 0.933 | 0.406 | 0.70–0.99 |

## 混淆矩阵（行=人工标签，列=模型输出）

| 真实 \ 预测 | `RECOMMEND` | `CONSULT` | `BUY` | `KNOWLEDGE` | `INVALID` |
|---|---:|---:|---:|---:|---:|
| `RECOMMEND` | 0 | 0 | 0 | 14 | 1 |
| `CONSULT` | 0 | 0 | 0 | 14 | 1 |
| `BUY` | 0 | 1 | 2 | 12 | 0 |
| `KNOWLEDGE` | 0 | 0 | 0 | 14 | 1 |

## 错例（最多 15 条）

| id | 期望 | 模型原文 |
|---|---|---|
| `ind-0001` | BUY | 'KNOWLEDGE' |
| `ind-0002` | BUY | 'KNOWLEDGE' |
| `ind-0004` | BUY | 'KNOWLEDGE' |
| `ind-0005` | BUY | 'KNOWLEDGE' |
| `ind-0006` | BUY | 'KNOWLEDGE' |
| `ind-0007` | BUY | 'KNOWLEDGE' |
| `ind-0008` | BUY | 'KNOWLEDGE' |
| `ind-0009` | BUY | ' CONSULT' |
| `ind-0010` | BUY | 'KNOWLEDGE' |
| `ind-0011` | BUY | 'KNOWLEDGE' |
| `ind-0012` | BUY | 'KNOWLEDGE' |
| `ind-0013` | BUY | 'KNOWLEDGE' |
| `ind-0015` | BUY | 'KNOWLEDGE' |
| `ind-0016` | CONSULT | 'KNOWLEDGE' |
| `ind-0017` | CONSULT | 'KNOWLEDGE' |

> 说明：60 条量级的集合里 1 条 = 1.67 个百分点，准确率差异小于 2 条时应视为噪声。
> 协议无效（空输出、带解释、未知标签）在「主准确率」里按错误计，并单独列在混淆矩阵的 INVALID 列。
