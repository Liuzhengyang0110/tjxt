# 评测报告 · LoRA

- 模型：`E:\learning\github\tjxt\sft-lab\models\Qwen2.5-0.5B-Instruct`
- adapter：`runs\v2-lora-r8\adapter`
- 数据：`data\eval\validation-v3.jsonl`（160 条）
- 模板版本：`route-v2`

## 总体

| 指标 | 值 |
|---|---|
| 主准确率 | **85.00%**（95% CI 78.65%–89.71%） |
| 正确 / 请求 | 136 / 160 |
| 协议无效输出 | 0 条（0.00%） |
| 宏 F1 | 0.8514（覆盖 4 类：RECOMMEND, CONSULT, BUY, KNOWLEDGE） |

## 分类别

| 标签 | 样本数 | 预测数 | 精确率 | 召回率 | F1 | 召回 95% CI |
|---|---:|---:|---:|---:|---:|---|
| `RECOMMEND` | 40 | 37 | 0.919 | 0.850 | 0.883 | 0.71–0.93 |
| `CONSULT` | 40 | 52 | 0.731 | 0.950 | 0.826 | 0.83–0.99 |
| `BUY` | 40 | 32 | 0.969 | 0.775 | 0.861 | 0.62–0.88 |
| `KNOWLEDGE` | 40 | 39 | 0.846 | 0.825 | 0.835 | 0.68–0.91 |

## 混淆矩阵（行=人工标签，列=模型输出）

| 真实 \ 预测 | `RECOMMEND` | `CONSULT` | `BUY` | `KNOWLEDGE` | `INVALID` |
|---|---:|---:|---:|---:|---:|
| `RECOMMEND` | 34 | 1 | 0 | 5 | 0 |
| `CONSULT` | 1 | 38 | 0 | 1 | 0 |
| `BUY` | 2 | 7 | 31 | 0 | 0 |
| `KNOWLEDGE` | 0 | 6 | 1 | 33 | 0 |

## 错例（最多 15 条）

| id | 期望 | 模型原文 |
|---|---|---|
| `v2new-b-007` | BUY | 'CONSULT' |
| `v2new-c-010` | CONSULT | 'KNOWLEDGE' |
| `v2new-b-003` | BUY | 'RECOMMEND' |
| `v2new-b-034` | BUY | 'RECOMMEND' |
| `v2new-k-040` | KNOWLEDGE | 'CONSULT' |
| `v2new-b-015` | BUY | 'CONSULT' |
| `v2new-b-020` | BUY | 'CONSULT' |
| `v2new-k-033` | KNOWLEDGE | 'CONSULT' |
| `v2new-k-036` | KNOWLEDGE | 'CONSULT' |
| `v2new-r-027` | RECOMMEND | 'CONSULT' |
| `v2new-b-028` | BUY | 'CONSULT' |
| `v2new-k-013` | KNOWLEDGE | 'CONSULT' |
| `v2new-r-018` | RECOMMEND | 'KNOWLEDGE' |
| `v2new-r-005` | RECOMMEND | 'KNOWLEDGE' |
| `v2new-b-010` | BUY | 'CONSULT' |

> 说明：60 条量级的集合里 1 条 = 1.67 个百分点，准确率差异小于 2 条时应视为噪声。
> 协议无效（空输出、带解释、未知标签）在「主准确率」里按错误计，并单独列在混淆矩阵的 INVALID 列。
