# 评测报告 · LoRA

- 模型：`E:\learning\github\tjxt\sft-lab\models\Qwen2.5-0.5B-Instruct`
- adapter：`runs\seed-balanced-s43\adapter`
- 数据：`data\eval\validation-v3.jsonl`（160 条）
- 模板版本：`route-v2`

## 总体

| 指标 | 值 |
|---|---|
| 主准确率 | **88.75%**（95% CI 82.92%–92.76%） |
| 正确 / 请求 | 142 / 160 |
| 协议无效输出 | 4 条（2.50%） |
| 宏 F1 | 0.8993（覆盖 4 类：RECOMMEND, CONSULT, BUY, KNOWLEDGE） |

## 分类别

| 标签 | 样本数 | 预测数 | 精确率 | 召回率 | F1 | 召回 95% CI |
|---|---:|---:|---:|---:|---:|---|
| `RECOMMEND` | 40 | 35 | 1.000 | 0.875 | 0.933 | 0.74–0.95 |
| `CONSULT` | 40 | 48 | 0.812 | 0.975 | 0.886 | 0.87–1.00 |
| `BUY` | 40 | 38 | 0.921 | 0.875 | 0.897 | 0.74–0.95 |
| `KNOWLEDGE` | 40 | 35 | 0.943 | 0.825 | 0.880 | 0.68–0.91 |

## 混淆矩阵（行=人工标签，列=模型输出）

| 真实 \ 预测 | `RECOMMEND` | `CONSULT` | `BUY` | `KNOWLEDGE` | `INVALID` |
|---|---:|---:|---:|---:|---:|
| `RECOMMEND` | 35 | 2 | 0 | 2 | 1 |
| `CONSULT` | 0 | 39 | 1 | 0 | 0 |
| `BUY` | 0 | 4 | 35 | 0 | 1 |
| `KNOWLEDGE` | 0 | 3 | 2 | 33 | 2 |

## 错例（最多 15 条）

| id | 期望 | 模型原文 |
|---|---|---|
| `v2new-b-007` | BUY | 'CONSULT' |
| `v2new-b-034` | BUY | 'CONSULT' |
| `v2new-k-014` | KNOWLEDGE | 'CONSULT' |
| `v2new-k-038` | KNOWLEDGE | 'GOOD NIGHT.' |
| `v2new-b-015` | BUY | 'CONSULT' |
| `v2new-b-027` | BUY | 'ORDER' |
| `v2new-k-010` | KNOWLEDGE | '你好，请问有什么可以帮助你的？' |
| `v2new-r-027` | RECOMMEND | 'CONSULT' |
| `v2new-b-028` | BUY | 'CONSULT' |
| `v2new-r-018` | RECOMMEND | 'KNOWLEDGE' |
| `v2new-r-005` | RECOMMEND | 'DATAwarehouse' |
| `v2new-k-001` | KNOWLEDGE | 'CONSULT' |
| `v2new-r-001` | RECOMMEND | 'CONSULT' |
| `v2new-k-016` | KNOWLEDGE | 'CONSULT' |
| `v2new-k-026` | KNOWLEDGE | 'BUY' |

> 说明：60 条量级的集合里 1 条 = 1.67 个百分点，准确率差异小于 2 条时应视为噪声。
> 协议无效（空输出、带解释、未知标签）在「主准确率」里按错误计，并单独列在混淆矩阵的 INVALID 列。
