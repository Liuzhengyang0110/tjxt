# 评测报告 · LoRA

- 模型：`E:\learning\github\tjxt\sft-lab\models\Qwen2.5-0.5B-Instruct`
- adapter：`runs\seed-balanced-s44\adapter`
- 数据：`data\eval\validation-v3.jsonl`（160 条）
- 模板版本：`route-v2`

## 总体

| 指标 | 值 |
|---|---|
| 主准确率 | **88.12%**（95% CI 82.20%–92.26%） |
| 正确 / 请求 | 141 / 160 |
| 协议无效输出 | 1 条（0.62%） |
| 宏 F1 | 0.8840（覆盖 4 类：RECOMMEND, CONSULT, BUY, KNOWLEDGE） |

## 分类别

| 标签 | 样本数 | 预测数 | 精确率 | 召回率 | F1 | 召回 95% CI |
|---|---:|---:|---:|---:|---:|---|
| `RECOMMEND` | 40 | 32 | 1.000 | 0.800 | 0.889 | 0.65–0.90 |
| `CONSULT` | 40 | 39 | 0.949 | 0.925 | 0.937 | 0.80–0.97 |
| `BUY` | 40 | 51 | 0.784 | 1.000 | 0.879 | 0.91–1.00 |
| `KNOWLEDGE` | 40 | 37 | 0.865 | 0.800 | 0.831 | 0.65–0.90 |

## 混淆矩阵（行=人工标签，列=模型输出）

| 真实 \ 预测 | `RECOMMEND` | `CONSULT` | `BUY` | `KNOWLEDGE` | `INVALID` |
|---|---:|---:|---:|---:|---:|
| `RECOMMEND` | 32 | 1 | 2 | 5 | 0 |
| `CONSULT` | 0 | 37 | 3 | 0 | 0 |
| `BUY` | 0 | 0 | 40 | 0 | 0 |
| `KNOWLEDGE` | 0 | 1 | 6 | 32 | 1 |

## 错例（最多 15 条）

| id | 期望 | 模型原文 |
|---|---|---|
| `v2new-r-013` | RECOMMEND | 'KNOWLEDGE' |
| `v2new-c-022` | CONSULT | 'BUY' |
| `v2new-k-014` | KNOWLEDGE | 'BUY' |
| `v2new-k-028` | KNOWLEDGE | 'BUY' |
| `v2new-k-033` | KNOWLEDGE | 'CONSULT' |
| `v2new-k-036` | KNOWLEDGE | '可以先了解一致性。' |
| `v2new-k-009` | KNOWLEDGE | 'BUY' |
| `v2new-r-027` | RECOMMEND | 'CONSULT' |
| `v2new-r-018` | RECOMMEND | 'KNOWLEDGE' |
| `v2new-r-005` | RECOMMEND | 'KNOWLEDGE' |
| `v2new-k-034` | KNOWLEDGE | 'BUY' |
| `v2new-c-015` | CONSULT | 'BUY' |
| `v2new-r-014` | RECOMMEND | 'KNOWLEDGE' |
| `v2new-r-001` | RECOMMEND | 'BUY' |
| `v2new-k-037` | KNOWLEDGE | 'BUY' |

> 说明：60 条量级的集合里 1 条 = 1.67 个百分点，准确率差异小于 2 条时应视为噪声。
> 协议无效（空输出、带解释、未知标签）在「主准确率」里按错误计，并单独列在混淆矩阵的 INVALID 列。
