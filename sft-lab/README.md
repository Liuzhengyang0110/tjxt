# 课程顾问路由 · 小模型 LoRA 微调实验台

在 **RTX 3060 Laptop 6 GB** 上，把 `Qwen2.5-0.5B-Instruct` 微调成"有上下文的单标签意图路由"，
并以可判定的数字回答一个问题：**同一条链路上，LoRA 比 prompt-only 的 0.5B 强多少，值不值得多维护一个服务。**

> 训练代码是手写的（数据管线 / 训练循环 / 评测 / 导出），只用 PEFT 提供 LoRA 层。
> 不用 TRL、不用 Trainer，目的是让每一步都能在代码里指出来。

---

## 1. 任务与标签契约

**输入**：当前用户问题 + 按序保留的近期用户/助手历史（可为空）+ 固定的标签定义说明
**输出**：恰好一个枚举值

**首轮只做四类分类**（已在数据上核实为 4 类；`ABSTAIN` 推迟到第二阶段）。

| 标签 | 含义 | 标注条数 | 服务端放行策略 |
|---|---|---:|---|
| `RECOMMEND` | 推荐平台课程 | 101 | 可直接分发 |
| `CONSULT` | 咨询平台具体课程 | 116 | 可直接分发 |
| `BUY` | 购买 / 预下单已选课程 | 84 | 模型可输出，**首版仍交给 Qwen-Plus** |
| `KNOWLEDGE` | 通用知识与编程问题（现网也用它兜底问候/无关请求） | 112 | 可直接分发 |
| ~~`ABSTAIN`~~ | 信息不足 / 意图难判 / 不适合本地分发 | **阶段二**：需人工标注「该回退」与「难但能判」对照样本 | 只触发回退，不映射业务 Agent |

**输入模板、裁剪规则、标签顺序在训练 / 离线评测 / 服务端三处必须完全一致** —— 版本号写在 `src/schema.py` 顶部，导出制品时一并记录。

> 阶段二才引入 `ABSTAIN`，届时要单独回答两个问题：**该退不退**（错误放行）与**能判却退**（过度回退）。首轮不掺这个轴，四类分类的结论才能干净归因于 LoRA。

## 2. 数据与切分纪律

- 原始：`data/raw/route-eval-v1.jsonl`（**413 条 / 103 组 + 1 条独立**），**不进 git**；
  `data/manifest.json` 记录样本数、各类计数、文件 SHA-256 与切分规则。
- **组 ID 从 `id` 前缀取**（`route-00NN-a..d` → `route-00NN`），**不要用 `notes` 里的组号**：
  `reference` 类样本的 notes 写的是"引用第 N 组改写"，编号与自身 id 差一位。
- **按组切分**，绝不按行随机切：每组 4 条是同一场景的改写，跨集合会直接把指标抬高。
- 历史保留集规则（已在本数据上复现，见 `tools/verify_holdout.py`）：
  `SHA-256(组ID) 前 4 字节大端 uint32 % 5 == 0` → holdout，**15 组 / 60 条**，冻结不参与选模。
- 开发集 **88 组 + 1 条独立 = 353 条** → 再按组切 train / val（建议 80 组训练 + 8 组验证）。

| 集合 | 条数 | BUY | CONSULT | KNOWLEDGE | RECOMMEND |
|---|---:|---:|---:|---:|---:|
| 开发集（train+val） | 353 | 84 | 92 | 100 | 77 |
| 历史保留集（冻结） | 60 | **0** | 24 | 12 | 24 |
| 合计 | 413 | 84 | 116 | 112 | 101 |

> ⚠️ 保留集里**一条 BUY 都没有**（历史切分如此）。所以 BUY 的指标无法在冻结集上评估——报告里要明说"BUY 不可评"，不要用训练集内的 BUY 准确率冒充泛化。

- 另建一份从未参与选模的**回退难例集**，用于最终评估（阶段二的重点）。
- 只从开发集造阶段二的新样本，且不得改变已冻结集合的标签。

## 3. 手写实现清单

- [x] `src/schema.py` —— 标签枚举、系统提示词、输入模板、输出解析（单一来源）
- [x] `src/dataset.py` —— chat 模板、**prompt 段掩码为 `-100`**、截断、动态 padding
- [x] `src/train.py` —— 手写循环：梯度累积、warmup+cosine、梯度裁剪、验证、best 选择
- [x] `src/evaluate.py` —— 自由生成、准确率+置信区间、宏 F1、**协议无效输出率**、混淆矩阵、配对检验
- [x] `src/make_splits.py` —— 按组切分 + holdout 哈希规则复现 + manifest
- [ ] `src/export_gguf.py` —— 合并 adapter → `convert_hf_to_gguf` → `llama-quantize`
- [ ] `src/lora_manual.py`（可选）—— 手写 LoRA 注入与 merge，与 peft 结果对齐

## 4. 实验结果（v1 存档 → v2 当前）

> 本节数字来自 **route-v1 口径**（标签 v1、prompt v1）。v2 已重标 8 条并升级判据，
> 重测结果与版本对照见 `docs/实验台账.md`，历史产物归档在 `reports-v1/`。

### 数据切分（`src/make_splits.py`，规则见 `data/splits/manifest.json`）

| 集合 | 条数 | 组数 | BUY | CONSULT | KNOWLEDGE | RECOMMEND |
|---|---:|---:|---:|---:|---:|---:|
| train | 321 | 80 (+1 独立) | 76 | 84 | 92 | 69 |
| val | 32 | 8 | 8 | 8 | 8 | 8 |
| holdout（冻结） | 60 | 15 | **0** | 24 | 12 | 24 |

### 训练配置

`QLoRA` 关闭、普通 LoRA；`r=8 / α=16 / dropout 0.05 / all-linear`；bf16 底座；`seq 256`；
`batch 1 × 累积 8`；`lr 2e-4`（warmup 3% + cosine）；3 轮 = **120 步**；seed 42。

| 项 | 值 |
|---|---|
| 可训练参数 | 4,399,104 / 498,431,872（**0.88%**） |
| 纯训练耗时 / 总墙钟 | **28.1 s** / 237.7 s（其余是 5 次验证） |
| 吞吐 / 峰值显存 | 5998 tok/s / **1.90 GiB** |

| step | train loss | val loss | val 整段命中率（教师强制） |
|---:|---:|---:|---:|
| 20 | 0.069 | 0.086 | 0.875 |
| 40 | 0.020 | 0.0023 | **1.000** |
| 60 | 0.0002 | 0.00028 | 1.000 |
| 120 | 0.0001 | 0.00018 | 1.000 |

> 第 40 步即饱和（loss 1e-4 量级）。**继续加轮数没有意义**，要提升泛化只能加数据多样性。

### holdout 对照（60 条，自由生成，非教师强制）

| 指标 | base + prompt | LoRA r8 |
|---|---:|---:|
| 主准确率 | **20.0%**（12/60） | **100%**（60/60） |
| 95% CI | 11.8% – 31.8% | **94.0% – 100%** |
| 协议无效输出 | 4 条（6.67%） | **0 条** |
| 宏 F1（覆盖 3 类） | 0.118 | **1.000** |

配对比较（McNemar 精确检验）：两者都对 12 · 基线独对 0 · LoRA 独对 48 · 都错 0，**p < 0.0001**。

按切片（holdout 内）：基线在 `boundary` / `multiIntent` / `reference` / `typo` / `colloquial` 上全为 0、
`clear` 仅 8/32；LoRA 在全部切片满分。基线的 4 条无效输出是**直接回答用户问题**而非输出标签
（`该课程目前还在连载中，请稍…`），说明它缺失的是"只输出标签"的任务意识，而非分类能力。

### 结果可信度审计（`tools/audit_predictions.py`）

| 检查 | 结果 |
|---|---|
| holdout 问题原文在 train 出现过 | 0 / 60 |
| (问题 + 历史) 与 train 完全相同 | 0 / 60 |
| 问题/历史里出现期望标签名 | 0 |
| 与 train 最相似问法的字符 bigram 相似度 | p50 0.23 / p90 0.33 / max 0.39 |
| 输出干净度 | 7–9 字符，60/60 可解析 |

### 这份结果**不能**写成"准确率 100%"

1. **样本量**：60 条，1 条 = 1.67 个百分点。正确写法是「60/60，95% CI 94%–100%」。
2. **分布内**：holdout 与训练集同作者、同构造（每场景 4 个改写、同套历史模板）。它证明学会了这套标注口径，不证明能处理真实流量。
3. **BUY 不可评**：holdout 无 BUY；84 条 BUY 仅在训练集，val 的 8 条参与过选模型。
4. 训练第 40 步即饱和，说明模型已把 321 条的模式背下；同源 holdout 能过，换分布会掉。

### v2 结果（当前口径，`route-v2`）

v2 重标了 8 条并新增判据顺序，同一批样本上的变化：

| 集合 / 系统 | v1 | v2 | 差值 |
|---|---:|---:|---:|
| 独立集 · base + prompt | 26.7% | **45.0%** | +18.3 pp（纯 prompt） |
| 独立集 · LoRA r8 | 81.7% | **90.0%** | +8.3 pp |
| holdout · base | 20.0% | 20.0% | — |
| holdout · LoRA r8 | 100%（60/60） | 98.3%（59/60） | −1.7 pp |

> base 不参与训练，因此它在独立集上的提升**只可能来自 prompt**——这是最干净的一次归因。
> v2 训练：`runs/v2-lora-r8`，120 步 / 27.8 s / 峰值 2.08 GiB。
> 剩余错例全部对应已知覆盖空洞（续费、团购、内容+技术名、方向+时间），见 `docs/实验台账.md`。

## 5. 复现步骤

```powershell
.\.venv\Scripts\Activate.ps1

# 模型目录：脚本不写死绝对路径，按下面顺序解析（src/paths.py）
#   1. 环境变量 ROUTE_MODEL_DIR（模型目录，或包含模型目录的父目录）
#   2. <repo>/models/Qwen2.5-0.5B-Instruct
#   3. <repo>/../models/Qwen2.5-0.5B-Instruct
# 也可以在 train / evaluate 上显式传 --model <目录>
#   $env:ROUTE_MODEL_DIR = "E:\path\to\models"

# 数据：v3 是当前版本（v2 保留用于复现上一轮数字）
python tools\check_route_data.py data\raw\route-eval-v3.jsonl        # 审计（565 行 / 141 组）
python src\make_splits.py --raw data\raw\route-eval-v3.jsonl --freeze-from data\splits-v2\manifest.json --force
python src\train.py --train data\splits\train.jsonl --val data\splits\val.jsonl --max-steps 120 --lora-r 8 --lr 2e-4 --max-seq-len 256 --eval-every 20 --out runs\v3-lora-r8
python src\evaluate.py --data data\splits\holdout.jsonl --out reports\v3\base-holdout
python src\evaluate.py --data data\splits\holdout.jsonl --adapter runs\v3-lora-r8\adapter --out reports\v3\lora-holdout
python src\evaluate.py --compare reports\v3\base-holdout\predictions.jsonl reports\v3\lora-holdout\predictions.jsonl

# v1 的历史产物已归档在 reports-v1/，不要与新结果混引
```

## 6. 结论

在这批人工构造的路由数据上，**0.5B + LoRA 把 holdout 从 20%（多数类塌缩）提升到 60/60，
协议无效输出从 6.67% 降到 0**，且经审计无文本级泄漏。但这是**分布内**结果：样本仅 60 条、
构造同源、BUY 无法评估。

**是否值得接入线上：暂不结论。** 需要先建独立难例集（含 BUY、真实用户问法、Jev 低置信样本），
在同一口径下复测，才能回答"能否替掉多少 Qwen-Plus 调用"。

第三步（合并 → GGUF → CPU 推理）与更低成本方案（`export_gguf.py`）尚未实施。

---

## 附：硬件与已知约束

- 训练：RTX 3060 Laptop **6 GiB**；普通 LoRA、bf16 底座、`seq 256` 实测峰值 **1.90 GiB**（余量充足，不必上 QLoRA）
- 推理：CPU `llama-server`，GGUF `Q4_K_M`，首版不引入 Ollama
- 数据规模偏小（321 训练 / 32 验证 / 60 冻结）：**所有准确率都要带 n 与置信区间**，否则不成立

