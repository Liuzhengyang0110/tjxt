# 评测报告 · LoRA

- 模型：`E:\learning\github\tjxt\sft-lab\models\Qwen2.5-0.5B-Instruct`
- adapter：`runs\promptA-v2-s43\adapter`
- 数据：`data\eval\validation-v3.jsonl`（160 条）
- 模板版本：`route-v2`

## 总体

| 指标 | 值 |
|---|---|
| 主准确率 | **89.38%**（95% CI 83.64%–93.26%） |
| 正确 / 请求 | 143 / 160 |
| 协议无效输出 | 0 条（0.00%） |
| 宏 F1 | 0.8951（覆盖 4 类：RECOMMEND, CONSULT, BUY, KNOWLEDGE） |

## 分类别

| 标签 | 样本数 | 预测数 | 精确率 | 召回率 | F1 | 召回 95% CI |
|---|---:|---:|---:|---:|---:|---|
| `RECOMMEND` | 40 | 36 | 0.972 | 0.875 | 0.921 | 0.74–0.95 |
| `CONSULT` | 40 | 50 | 0.780 | 0.975 | 0.867 | 0.87–1.00 |
| `BUY` | 40 | 35 | 0.971 | 0.850 | 0.907 | 0.71–0.93 |
| `KNOWLEDGE` | 40 | 39 | 0.897 | 0.875 | 0.886 | 0.74–0.95 |

## 混淆矩阵（行=人工标签，列=模型输出）

| 真实 \ 预测 | `RECOMMEND` | `CONSULT` | `BUY` | `KNOWLEDGE` | `INVALID` |
|---|---:|---:|---:|---:|---:|
| `RECOMMEND` | 35 | 2 | 0 | 3 | 0 |
| `CONSULT` | 1 | 39 | 0 | 0 | 0 |
| `BUY` | 0 | 5 | 34 | 1 | 0 |
| `KNOWLEDGE` | 0 | 4 | 1 | 35 | 0 |

## 错例（最多 15 条）

| id | 期望 | 模型原文 |
|---|---|---|
| `v2new-b-007` | BUY | 'CONSULT' |
| `v2new-k-014` | KNOWLEDGE | 'CONSULT' |
| `v2new-b-015` | BUY | 'CONSULT' |
| `v2new-k-033` | KNOWLEDGE | 'CONSULT' |
| `v2new-k-036` | KNOWLEDGE | 'CONSULT' |
| `v2new-b-024` | BUY | 'CONSULT' |
| `v2new-k-024` | KNOWLEDGE | 'CONSULT' |
| `v2new-b-028` | BUY | 'CONSULT' |
| `v2new-r-018` | RECOMMEND | 'KNOWLEDGE' |
| `v2new-r-005` | RECOMMEND | 'CONSULT' |
| `v2new-b-037` | BUY | 'KNOWLEDGE' |
| `v2new-r-014` | RECOMMEND | 'KNOWLEDGE' |
| `v2new-r-001` | RECOMMEND | 'CONSULT' |
| `v2new-b-008` | BUY | 'CONSULT' |
| `v2new-r-004` | RECOMMEND | 'KNOWLEDGE' |

> 说明：60 条量级的集合里 1 条 = 1.67 个百分点，准确率差异小于 2 条时应视为噪声。
> 协议无效（空输出、带解释、未知标签）在「主准确率」里按错误计，并单独列在混淆矩阵的 INVALID 列。
