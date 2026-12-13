# 评测报告 · LoRA

- 模型：`E:\learning\github\tjxt\sft-lab\models\Qwen2.5-0.5B-Instruct`
- adapter：`runs\promptB-v3-s43\adapter`
- 数据：`data\eval\validation-v3.jsonl`（160 条）
- 模板版本：`route-v3`

## 总体

| 指标 | 值 |
|---|---|
| 主准确率 | **82.50%**（95% CI 75.87%–87.61%） |
| 正确 / 请求 | 132 / 160 |
| 协议无效输出 | 0 条（0.00%） |
| 宏 F1 | 0.8306（覆盖 4 类：RECOMMEND, CONSULT, BUY, KNOWLEDGE） |

## 分类别

| 标签 | 样本数 | 预测数 | 精确率 | 召回率 | F1 | 召回 95% CI |
|---|---:|---:|---:|---:|---:|---|
| `RECOMMEND` | 40 | 33 | 0.939 | 0.775 | 0.849 | 0.62–0.88 |
| `CONSULT` | 40 | 61 | 0.623 | 0.950 | 0.752 | 0.83–0.99 |
| `BUY` | 40 | 37 | 0.946 | 0.875 | 0.909 | 0.74–0.95 |
| `KNOWLEDGE` | 40 | 29 | 0.966 | 0.700 | 0.812 | 0.55–0.82 |

## 混淆矩阵（行=人工标签，列=模型输出）

| 真实 \ 预测 | `RECOMMEND` | `CONSULT` | `BUY` | `KNOWLEDGE` | `INVALID` |
|---|---:|---:|---:|---:|---:|
| `RECOMMEND` | 31 | 8 | 0 | 1 | 0 |
| `CONSULT` | 2 | 38 | 0 | 0 | 0 |
| `BUY` | 0 | 5 | 35 | 0 | 0 |
| `KNOWLEDGE` | 0 | 10 | 2 | 28 | 0 |

## 错例（最多 15 条）

| id | 期望 | 模型原文 |
|---|---|---|
| `v2new-b-034` | BUY | 'CONSULT' |
| `v2new-k-032` | KNOWLEDGE | 'CONSULT' |
| `v2new-k-014` | KNOWLEDGE | 'CONSULT' |
| `v2new-r-019` | RECOMMEND | 'CONSULT' |
| `v2new-k-029` | KNOWLEDGE | 'CONSULT' |
| `v2new-b-015` | BUY | 'CONSULT' |
| `v2new-k-033` | KNOWLEDGE | 'CONSULT' |
| `v2new-k-036` | KNOWLEDGE | 'CONSULT' |
| `v2new-b-024` | BUY | 'CONSULT' |
| `v2new-r-027` | RECOMMEND | 'CONSULT' |
| `v2new-k-024` | KNOWLEDGE | 'CONSULT' |
| `v2new-b-028` | BUY | 'CONSULT' |
| `v2new-k-013` | KNOWLEDGE | 'CONSULT' |
| `v2new-r-018` | RECOMMEND | 'KNOWLEDGE' |
| `v2new-r-005` | RECOMMEND | 'CONSULT' |

> 说明：60 条量级的集合里 1 条 = 1.67 个百分点，准确率差异小于 2 条时应视为噪声。
> 协议无效（空输出、带解释、未知标签）在「主准确率」里按错误计，并单独列在混淆矩阵的 INVALID 列。
