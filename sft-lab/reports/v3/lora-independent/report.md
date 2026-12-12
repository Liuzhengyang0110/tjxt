# 评测报告 · LoRA

- 模型：`E:/learning/DeepLearning/LoRA/models/Qwen2.5-0.5B-Instruct`
- adapter：`runs\v3-lora-r8\adapter`
- 数据：`data\eval\independent-v1.jsonl`（60 条）
- 模板版本：`route-v2`

## 总体

| 指标 | 值 |
|---|---|
| 主准确率 | **95.00%**（95% CI 86.30%–98.29%） |
| 正确 / 请求 | 57 / 60 |
| 协议无效输出 | 0 条（0.00%） |
| 宏 F1 | 0.9495（覆盖 4 类：RECOMMEND, CONSULT, BUY, KNOWLEDGE） |

## 分类别

| 标签 | 样本数 | 预测数 | 精确率 | 召回率 | F1 | 召回 95% CI |
|---|---:|---:|---:|---:|---:|---|
| `RECOMMEND` | 15 | 12 | 1.000 | 0.800 | 0.889 | 0.55–0.93 |
| `CONSULT` | 15 | 18 | 0.833 | 1.000 | 0.909 | 0.80–1.00 |
| `BUY` | 15 | 15 | 1.000 | 1.000 | 1.000 | 0.80–1.00 |
| `KNOWLEDGE` | 15 | 15 | 1.000 | 1.000 | 1.000 | 0.80–1.00 |

## 混淆矩阵（行=人工标签，列=模型输出）

| 真实 \ 预测 | `RECOMMEND` | `CONSULT` | `BUY` | `KNOWLEDGE` | `INVALID` |
|---|---:|---:|---:|---:|---:|
| `RECOMMEND` | 12 | 3 | 0 | 0 | 0 |
| `CONSULT` | 0 | 15 | 0 | 0 | 0 |
| `BUY` | 0 | 0 | 15 | 0 | 0 |
| `KNOWLEDGE` | 0 | 0 | 0 | 15 | 0 |

## 错例（最多 15 条）

| id | 期望 | 模型原文 |
|---|---|---|
| `ind-0039` | RECOMMEND | 'CONSULT' |
| `ind-0040` | RECOMMEND | 'CONSULT' |
| `ind-0041` | RECOMMEND | 'CONSULT' |

> 说明：60 条量级的集合里 1 条 = 1.67 个百分点，准确率差异小于 2 条时应视为噪声。
> 协议无效（空输出、带解释、未知标签）在「主准确率」里按错误计，并单独列在混淆矩阵的 INVALID 列。
