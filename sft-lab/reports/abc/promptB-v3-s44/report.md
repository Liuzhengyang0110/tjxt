# 评测报告 · LoRA

- 模型：`E:\learning\github\tjxt\sft-lab\models\Qwen2.5-0.5B-Instruct`
- adapter：`runs\promptB-v3-s44\adapter`
- 数据：`data\eval\validation-v3.jsonl`（160 条）
- 模板版本：`route-v3`

## 总体

| 指标 | 值 |
|---|---|
| 主准确率 | **85.62%**（95% CI 79.35%–90.23%） |
| 正确 / 请求 | 137 / 160 |
| 协议无效输出 | 3 条（1.88%） |
| 宏 F1 | 0.8660（覆盖 4 类：RECOMMEND, CONSULT, BUY, KNOWLEDGE） |

## 分类别

| 标签 | 样本数 | 预测数 | 精确率 | 召回率 | F1 | 召回 95% CI |
|---|---:|---:|---:|---:|---:|---|
| `RECOMMEND` | 40 | 32 | 0.969 | 0.775 | 0.861 | 0.62–0.88 |
| `CONSULT` | 40 | 50 | 0.740 | 0.925 | 0.822 | 0.80–0.97 |
| `BUY` | 40 | 41 | 0.878 | 0.900 | 0.889 | 0.77–0.96 |
| `KNOWLEDGE` | 40 | 34 | 0.971 | 0.825 | 0.892 | 0.68–0.91 |

## 混淆矩阵（行=人工标签，列=模型输出）

| 真实 \ 预测 | `RECOMMEND` | `CONSULT` | `BUY` | `KNOWLEDGE` | `INVALID` |
|---|---:|---:|---:|---:|---:|
| `RECOMMEND` | 31 | 8 | 0 | 1 | 0 |
| `CONSULT` | 1 | 37 | 2 | 0 | 0 |
| `BUY` | 0 | 3 | 36 | 0 | 1 |
| `KNOWLEDGE` | 0 | 2 | 3 | 33 | 2 |

## 错例（最多 15 条）

| id | 期望 | 模型原文 |
|---|---|---|
| `v2new-b-022` | BUY | 'CHECK' |
| `v2new-b-034` | BUY | 'CONSULT' |
| `v2new-k-014` | KNOWLEDGE | 'CONSULT' |
| `v2new-b-015` | BUY | 'CONSULT' |
| `v2new-r-038` | RECOMMEND | 'CONSULT' |
| `v2new-k-033` | KNOWLEDGE | 'CONSULT' |
| `v2new-c-019` | CONSULT | 'BUY' |
| `v2new-k-023` | KNOWLEDGE | 'GROUP BY' |
| `v2new-r-027` | RECOMMEND | 'CONSULT' |
| `v2new-r-018` | RECOMMEND | 'KNOWLEDGE' |
| `v2new-r-005` | RECOMMEND | 'CONSULT' |
| `v2new-c-015` | CONSULT | 'RECOMMEND' |
| `v2new-k-031` | KNOWLEDGE | 'BUY' |
| `v2new-r-014` | RECOMMEND | 'CONSULT' |
| `v2new-r-001` | RECOMMEND | 'CONSULT' |

> 说明：60 条量级的集合里 1 条 = 1.67 个百分点，准确率差异小于 2 条时应视为噪声。
> 协议无效（空输出、带解释、未知标签）在「主准确率」里按错误计，并单独列在混淆矩阵的 INVALID 列。
