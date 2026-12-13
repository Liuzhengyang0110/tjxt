# 评测报告 · LoRA

- 模型：`E:\learning\github\tjxt\sft-lab\models\Qwen2.5-0.5B-Instruct`
- adapter：`runs\promptC-v4-s44\adapter`
- 数据：`data\eval\validation-v3.jsonl`（160 条）
- 模板版本：`route-v3`

## 总体

| 指标 | 值 |
|---|---|
| 主准确率 | **91.88%**（95% CI 86.60%–95.19%） |
| 正确 / 请求 | 147 / 160 |
| 协议无效输出 | 0 条（0.00%） |
| 宏 F1 | 0.9190（覆盖 4 类：RECOMMEND, CONSULT, BUY, KNOWLEDGE） |

## 分类别

| 标签 | 样本数 | 预测数 | 精确率 | 召回率 | F1 | 召回 95% CI |
|---|---:|---:|---:|---:|---:|---|
| `RECOMMEND` | 40 | 41 | 0.951 | 0.975 | 0.963 | 0.87–1.00 |
| `CONSULT` | 40 | 45 | 0.822 | 0.925 | 0.871 | 0.80–0.97 |
| `BUY` | 40 | 41 | 0.927 | 0.950 | 0.938 | 0.83–0.99 |
| `KNOWLEDGE` | 40 | 33 | 1.000 | 0.825 | 0.904 | 0.68–0.91 |

## 混淆矩阵（行=人工标签，列=模型输出）

| 真实 \ 预测 | `RECOMMEND` | `CONSULT` | `BUY` | `KNOWLEDGE` | `INVALID` |
|---|---:|---:|---:|---:|---:|
| `RECOMMEND` | 39 | 1 | 0 | 0 | 0 |
| `CONSULT` | 2 | 37 | 1 | 0 | 0 |
| `BUY` | 0 | 2 | 38 | 0 | 0 |
| `KNOWLEDGE` | 0 | 5 | 2 | 33 | 0 |

## 错例（最多 15 条）

| id | 期望 | 模型原文 |
|---|---|---|
| `v2new-k-014` | KNOWLEDGE | 'CONSULT' |
| `v2new-b-015` | BUY | 'CONSULT' |
| `v2new-k-033` | KNOWLEDGE | 'CONSULT' |
| `v2new-k-036` | KNOWLEDGE | 'CONSULT' |
| `v2new-r-027` | RECOMMEND | 'CONSULT' |
| `v2new-k-013` | KNOWLEDGE | 'CONSULT' |
| `v2new-c-027` | CONSULT | 'RECOMMEND' |
| `v2new-c-015` | CONSULT | 'RECOMMEND' |
| `v2new-k-031` | KNOWLEDGE | 'CONSULT' |
| `v2new-b-008` | BUY | 'CONSULT' |
| `v2new-k-037` | KNOWLEDGE | 'BUY' |
| `v2new-c-036` | CONSULT | 'BUY' |
| `v2new-k-005` | KNOWLEDGE | 'BUY' |

> 说明：60 条量级的集合里 1 条 = 1.67 个百分点，准确率差异小于 2 条时应视为噪声。
> 协议无效（空输出、带解释、未知标签）在「主准确率」里按错误计，并单独列在混淆矩阵的 INVALID 列。
