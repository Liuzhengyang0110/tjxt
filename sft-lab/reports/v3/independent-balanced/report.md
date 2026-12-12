# 评测报告 · LoRA

- 模型：`E:\learning\github\tjxt\sft-lab\models\Qwen2.5-0.5B-Instruct`
- adapter：`runs\v3-balanced-lora-r8\adapter`
- 数据：`data\eval\independent-v1.jsonl`（60 条）
- 模板版本：`route-v2`

## 总体

| 指标 | 值 |
|---|---|
| 主准确率 | **95.00%**（95% CI 86.30%–98.29%） |
| 正确 / 请求 | 57 / 60 |
| 协议无效输出 | 0 条（0.00%） |
| 宏 F1 | 0.9499（覆盖 4 类：RECOMMEND, CONSULT, BUY, KNOWLEDGE） |

## 分类别

| 标签 | 样本数 | 预测数 | 精确率 | 召回率 | F1 | 召回 95% CI |
|---|---:|---:|---:|---:|---:|---|
| `RECOMMEND` | 15 | 14 | 1.000 | 0.933 | 0.966 | 0.70–0.99 |
| `CONSULT` | 15 | 17 | 0.882 | 1.000 | 0.938 | 0.80–1.00 |
| `BUY` | 15 | 15 | 1.000 | 1.000 | 1.000 | 0.80–1.00 |
| `KNOWLEDGE` | 15 | 14 | 0.929 | 0.867 | 0.897 | 0.62–0.96 |

## 混淆矩阵（行=人工标签，列=模型输出）

| 真实 \ 预测 | `RECOMMEND` | `CONSULT` | `BUY` | `KNOWLEDGE` | `INVALID` |
|---|---:|---:|---:|---:|---:|
| `RECOMMEND` | 14 | 0 | 0 | 1 | 0 |
| `CONSULT` | 0 | 15 | 0 | 0 | 0 |
| `BUY` | 0 | 0 | 15 | 0 | 0 |
| `KNOWLEDGE` | 0 | 2 | 0 | 13 | 0 |

## 错例（最多 15 条）

| id | 期望 | 模型原文 |
|---|---|---|
| `ind-0041` | RECOMMEND | 'KNOWLEDGE' |
| `ind-0048` | KNOWLEDGE | 'CONSULT' |
| `ind-0056` | KNOWLEDGE | 'CONSULT' |

> 说明：60 条量级的集合里 1 条 = 1.67 个百分点，准确率差异小于 2 条时应视为噪声。
> 协议无效（空输出、带解释、未知标签）在「主准确率」里按错误计，并单独列在混淆矩阵的 INVALID 列。
