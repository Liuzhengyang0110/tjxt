# 评测报告 · LoRA

- 模型：`E:\learning\github\tjxt\sft-lab\models\Qwen2.5-0.5B-Instruct`
- adapter：`runs\promptC-v4-s43\adapter`
- 数据：`data\eval\validation-v3.jsonl`（160 条）
- 模板版本：`route-v3`

## 总体

| 指标 | 值 |
|---|---|
| 主准确率 | **93.75%**（95% CI 88.88%–96.57%） |
| 正确 / 请求 | 150 / 160 |
| 协议无效输出 | 0 条（0.00%） |
| 宏 F1 | 0.9380（覆盖 4 类：RECOMMEND, CONSULT, BUY, KNOWLEDGE） |

## 分类别

| 标签 | 样本数 | 预测数 | 精确率 | 召回率 | F1 | 召回 95% CI |
|---|---:|---:|---:|---:|---:|---|
| `RECOMMEND` | 40 | 40 | 0.975 | 0.975 | 0.975 | 0.87–1.00 |
| `CONSULT` | 40 | 44 | 0.864 | 0.950 | 0.905 | 0.83–0.99 |
| `BUY` | 40 | 39 | 0.923 | 0.900 | 0.911 | 0.77–0.96 |
| `KNOWLEDGE` | 40 | 37 | 1.000 | 0.925 | 0.961 | 0.80–0.97 |

## 混淆矩阵（行=人工标签，列=模型输出）

| 真实 \ 预测 | `RECOMMEND` | `CONSULT` | `BUY` | `KNOWLEDGE` | `INVALID` |
|---|---:|---:|---:|---:|---:|
| `RECOMMEND` | 39 | 1 | 0 | 0 | 0 |
| `CONSULT` | 1 | 38 | 1 | 0 | 0 |
| `BUY` | 0 | 4 | 36 | 0 | 0 |
| `KNOWLEDGE` | 0 | 1 | 2 | 37 | 0 |

## 错例（最多 15 条）

| id | 期望 | 模型原文 |
|---|---|---|
| `v2new-b-007` | BUY | 'CONSULT' |
| `v2new-b-034` | BUY | 'CONSULT' |
| `v2new-b-015` | BUY | 'CONSULT' |
| `v2new-k-033` | KNOWLEDGE | 'CONSULT' |
| `v2new-r-005` | RECOMMEND | 'CONSULT' |
| `v2new-k-034` | KNOWLEDGE | 'BUY' |
| `v2new-b-008` | BUY | 'CONSULT' |
| `v2new-c-029` | CONSULT | 'RECOMMEND' |
| `v2new-c-036` | CONSULT | 'BUY' |
| `v2new-k-005` | KNOWLEDGE | 'BUY' |

> 说明：60 条量级的集合里 1 条 = 1.67 个百分点，准确率差异小于 2 条时应视为噪声。
> 协议无效（空输出、带解释、未知标签）在「主准确率」里按错误计，并单独列在混淆矩阵的 INVALID 列。
