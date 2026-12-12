# 评测报告 · prompt-only 基线

- 模型：`E:\learning\github\tjxt\sft-lab\models\Qwen2.5-0.5B-Instruct`
- adapter：`无（prompt-only 基线）`
- 数据：`data\eval\validation-v3.jsonl`（160 条）
- 模板版本：`route-v2`

## 总体

| 指标 | 值 |
|---|---|
| 主准确率 | **33.75%**（95% CI 26.88%–41.38%） |
| 正确 / 请求 | 54 / 160 |
| 协议无效输出 | 44 条（27.50%） |
| 宏 F1 | 0.3109（覆盖 4 类：RECOMMEND, CONSULT, BUY, KNOWLEDGE） |

## 分类别

| 标签 | 样本数 | 预测数 | 精确率 | 召回率 | F1 | 召回 95% CI |
|---|---:|---:|---:|---:|---:|---|
| `RECOMMEND` | 40 | 0 | 0.000 | 0.000 | 0.000 | 0.00–0.09 |
| `CONSULT` | 40 | 7 | 0.571 | 0.100 | 0.170 | 0.04–0.23 |
| `BUY` | 40 | 45 | 0.578 | 0.650 | 0.612 | 0.50–0.78 |
| `KNOWLEDGE` | 40 | 64 | 0.375 | 0.600 | 0.462 | 0.45–0.74 |

## 混淆矩阵（行=人工标签，列=模型输出）

| 真实 \ 预测 | `RECOMMEND` | `CONSULT` | `BUY` | `KNOWLEDGE` | `INVALID` |
|---|---:|---:|---:|---:|---:|
| `RECOMMEND` | 0 | 0 | 8 | 22 | 10 |
| `CONSULT` | 0 | 4 | 9 | 14 | 13 |
| `BUY` | 0 | 2 | 26 | 4 | 8 |
| `KNOWLEDGE` | 0 | 1 | 2 | 24 | 13 |

## 错例（最多 15 条）

| id | 期望 | 模型原文 |
|---|---|---|
| `v2new-c-032` | CONSULT | '需要开始下单吗？' |
| `v2new-r-007` | RECOMMEND | 'KNOWLEDGE' |
| `v2new-r-003` | RECOMMEND | 'KNOWLEDGE' |
| `v2new-r-030` | RECOMMEND | '这门课主要讲的是数据挖掘' |
| `v2new-r-028` | RECOMMEND | 'KNOWLEDGE' |
| `v2new-r-013` | RECOMMEND | 'KNOWLEDGE' |
| `v2new-c-037` | CONSULT | '你有什么问题？' |
| `v2new-b-022` | BUY | 'CONSULT' |
| `v2new-c-035` | CONSULT | '知道了，帮您查询一下。' |
| `v2new-c-010` | CONSULT | 'KNOWLEDGE' |
| `v2new-c-022` | CONSULT | 'BUY' |
| `v2new-r-006` | RECOMMEND | 'KNOWLEDGE' |
| `v2new-c-009` | CONSULT | 'KNOWLEDGE' |
| `v2new-r-008` | RECOMMEND | 'BUY' |
| `v2new-r-010` | RECOMMEND | 'BUY' |

> 说明：60 条量级的集合里 1 条 = 1.67 个百分点，准确率差异小于 2 条时应视为噪声。
> 协议无效（空输出、带解释、未知标签）在「主准确率」里按错误计，并单独列在混淆矩阵的 INVALID 列。
