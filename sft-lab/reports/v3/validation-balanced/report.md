# 评测报告 · LoRA

- 模型：`E:\learning\github\tjxt\sft-lab\models\Qwen2.5-0.5B-Instruct`
- adapter：`runs\v3-balanced-lora-r8\adapter`
- 数据：`data\eval\validation-v3.jsonl`（160 条）
- 模板版本：`route-v2`

## 总体

| 指标 | 值 |
|---|---|
| 主准确率 | **90.00%**（95% CI 84.37%–93.75%） |
| 正确 / 请求 | 144 / 160 |
| 协议无效输出 | 0 条（0.00%） |
| 宏 F1 | 0.9006（覆盖 4 类：RECOMMEND, CONSULT, BUY, KNOWLEDGE） |

## 分类别

| 标签 | 样本数 | 预测数 | 精确率 | 召回率 | F1 | 召回 95% CI |
|---|---:|---:|---:|---:|---:|---|
| `RECOMMEND` | 40 | 34 | 1.000 | 0.850 | 0.919 | 0.71–0.93 |
| `CONSULT` | 40 | 46 | 0.826 | 0.950 | 0.884 | 0.83–0.99 |
| `BUY` | 40 | 41 | 0.902 | 0.925 | 0.914 | 0.80–0.97 |
| `KNOWLEDGE` | 40 | 39 | 0.897 | 0.875 | 0.886 | 0.74–0.95 |

## 混淆矩阵（行=人工标签，列=模型输出）

| 真实 \ 预测 | `RECOMMEND` | `CONSULT` | `BUY` | `KNOWLEDGE` | `INVALID` |
|---|---:|---:|---:|---:|---:|
| `RECOMMEND` | 34 | 2 | 0 | 4 | 0 |
| `CONSULT` | 0 | 38 | 2 | 0 | 0 |
| `BUY` | 0 | 3 | 37 | 0 | 0 |
| `KNOWLEDGE` | 0 | 3 | 2 | 35 | 0 |

## 错例（最多 15 条）

| id | 期望 | 模型原文 |
|---|---|---|
| `v2new-c-032` | CONSULT | 'BUY' |
| `v2new-k-014` | KNOWLEDGE | 'CONSULT' |
| `v2new-b-035` | BUY | 'CONSULT' |
| `v2new-b-015` | BUY | 'CONSULT' |
| `v2new-k-010` | KNOWLEDGE | 'CONSULT' |
| `v2new-r-027` | RECOMMEND | 'CONSULT' |
| `v2new-k-013` | KNOWLEDGE | 'CONSULT' |
| `v2new-r-018` | RECOMMEND | 'KNOWLEDGE' |
| `v2new-r-005` | RECOMMEND | 'KNOWLEDGE' |
| `v2new-r-014` | RECOMMEND | 'KNOWLEDGE' |
| `v2new-r-001` | RECOMMEND | 'CONSULT' |
| `v2new-k-026` | KNOWLEDGE | 'BUY' |
| `v2new-b-008` | BUY | 'CONSULT' |
| `v2new-c-036` | CONSULT | 'BUY' |
| `v2new-r-004` | RECOMMEND | 'KNOWLEDGE' |

> 说明：60 条量级的集合里 1 条 = 1.67 个百分点，准确率差异小于 2 条时应视为噪声。
> 协议无效（空输出、带解释、未知标签）在「主准确率」里按错误计，并单独列在混淆矩阵的 INVALID 列。
