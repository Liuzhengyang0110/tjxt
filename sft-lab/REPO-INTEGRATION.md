# 迁入 tjxt 仓库：操作说明（v2-lora 同步）

目标：把本地 `sft-lab` 作为 `tjxt` 的子目录（建议 `tjxt/sft-lab/`），让复测的人拿到
**数据版本、prompt 版本、切分规则、训练记录、历史结果** 五样东西。

- 待提交：**65 个文件 / 约 0.6 MB**
- 版本：`route-eval-v2` + `TEMPLATE_VERSION = route-v2`
- 本次同步内容：v2 微调产物、v2 评测报告、边界裁决表、实验台账、口径同步清单

---

## 1. 校验值（放进 PR 描述，复测时用来确认拿到的是同一份）

| 文件 | SHA-256 |
|---|---|
| `data/raw/route-eval-v2.jsonl` | `b87a97b506208e588752ef3216470158b14cd68be36be0f0ea502bd7ca044136` |
| `data/raw/relabel-v1-to-v2.json` | `a1aea25173d4cdc87020779a483c5c4a7e778e8c041c8c08cc3282a183a9f634` |
| `data/splits/manifest.json` | `4877c7dace5d4d372f5c0590977befde03eb1b478ec7a22b01c3745ebe09a977` |
| `runs/v2-lora-r8/summary.json` | `72291fc58bdf44e6235a7dade2fd4894a020a775594d38bcb211278dee8a8db6` |

---

## 2. 会进仓库的内容

| 路径 | 内容 | 为什么 |
|---|---|---|
| `data/raw/route-eval-v1.jsonl` | 历史 413 行 | 复现历史口径 |
| `data/raw/route-eval-v2.jsonl` | 重标后 413 行 | **当前口径** |
| `data/raw/relabel-v1-to-v2.json` | 8 条改标凭证 | 回答"改了什么、为什么" |
| `data/splits/{train,val,holdout}.jsonl` + `manifest.json` | 切分、哈希、15 个 holdout 组号 | 防止复测时重新随机切 |
| `data/eval/independent-v1.jsonl` | 独立测试集 60 条 | 见第 6 节注意 |
| `runs/v2-lora-r8/{config,metrics,summary}.json` | v2 训练配置、逐步曲线、最终指标 | **复测的核心证据**（约 15 KB） |
| `runs/v1-lora-r8/…` | v1 训练元数据 | 历史对照 |
| `reports/v2/` | v2 四组评测：summary + 逐条预测 + report.md | 可直接复算 |
| `reports-v1/` | v1 口径报告（含 smoke） | 历史存档，不与 v2 混引 |
| `src/` | schema / dataset / train / evaluate / make_splits | 可复现训练与评测 |
| `tools/` | 审计、校验、重标、demo 脚本 | 复测时自查 |
| `docs/标签边界裁决表.md` | 四类边界与 10 项裁决 | 口径的书面依据 |
| `docs/实验台账.md` | v1/v2 对照、归因、待办 | **复测先读这页** |
| `docs/v2-口径同步清单.md` | Java 侧对接（RouteAgent / Jev / LoRA） | 三处 prompt 对齐方案 |
| `README.md` / `REPO-INTEGRATION.md` / `requirements.txt` | 项目说明 | — |

## 3. 不进仓库的内容

| 路径 | 体积 | 原因 |
|---|---:|---|
| `.venv/` | ~5 GB | 可由 `requirements.txt` 重建 |
| `wheels/` | ~2.3 GB | torch 轮子，本地已有 |
| `runs/*/adapter/` | ~30 MB/次 | 权重；`config.json` + 数据足以重训 |
| `runs/*/checkpoint-*/` | 同上 | 中间产物 |
| `*.gguf`、`merged/`、`gguf/` | — | 可由 adapter + 底模导出 |

> 需要把某一版 adapter 纳入版本管理时用 Git LFS，不要整体放行 `runs/`：
> ```powershell
> git lfs install
> git lfs track "sft-lab/runs/*/adapter/*.safetensors"
> git add .gitattributes sft-lab/runs/v2-lora-r8/adapter/adapter_model.safetensors
> ```

---

## 4. 操作步骤

### ① 克隆并建分支

```powershell
git clone https://github.com/Liuzhengyang0110/tjxt.git E:\learning\github\tjxt
cd E:\learning\github\tjxt
git checkout -b feat/route-lora-v2
```

### ② 拷贝（排除大件；`/XD adapter` 会跳过所有权重目录）

```powershell
robocopy "E:\learning\DeepLearning\LoRA\sft-lab" "E:\learning\github\tjxt\sft-lab" /E `
  /XD .venv __pycache__ wheels merged gguf .git adapter `
  /XF *.safetensors *.bin *.gguf *.pyc
```

> `/XD adapter` 跳过任何名为 `adapter` 的目录（权重 + 随附 tokenizer）；
> 即使漏拷，`.gitignore` 里的 `runs/*/adapter/` 也会兜住。

### ③ 提交前核对（三条都要过）

```powershell
# 0) 先关掉路径转义，否则中文文件名会显示成 \346\240\207...，下面的搜索会失败
git config core.quotepath false

# a) 应看到 65 个文件、约 0.6 MB
git add sft-lab
(git status --short sft-lab | Measure-Object -Line).Lines
git diff --cached --stat | Select-Object -Last 1

# b) 关键文件必须在（应匹配到 4 类）
git ls-files sft-lab | Select-String 'route-eval-v2|manifest.json|v2-lora-r8/summary.json|实验台账'

# c) 权重不能进来（应无输出）
git ls-files sft-lab | Select-String 'safetensors|\.venv|adapter/'
```

> `core.quotepath false` 只影响本仓库的显示；不设也能提交，只是路径会被转义、
> 用中文名搜索时查不到。

### ④ 提交

```powershell
git commit -m "feat(route-lora): 同步 v2 微调实现与评测结果

数据与口径
- 新增 route-eval-v2.jsonl：按《标签边界裁决表》重标 2 组 8 条
  （route-0025 发票 CONSULT→BUY，route-0051 学习路线 KNOWLEDGE→RECOMMEND）
- TEMPLATE_VERSION 升至 route-v2：标签定义改为可操作判据
  （有交易动作→BUY；已锁定课程→CONSULT；在选学什么→RECOMMEND；否则 KNOWLEDGE）
- 切分不变：holdout 仍为历史 15 组 / 60 条，标签未变

实现
- schema/dataset/train/evaluate/make_splits 手写实现（无 TRL，无 transformers Trainer）
- 训练开销：120 步 / 27.8 s / 峰值 2.08 GiB（RTX 3060 Laptop 6 GB）

结果（holdout 60 / 独立集 60）
- base+prompt：20.0% / 45.0%；LoRA r8：98.3% / 90.0%，协议无效 0
- 归因：base 不训练，独立集 26.7%→45.0% 纯由 prompt 判据带来

文档
- docs/标签边界裁决表.md、docs/实验台账.md、docs/v2-口径同步清单.md
- REPO-INTEGRATION.md：迁入与复测说明"
git push -u origin feat/route-lora-v2
```

---

## 5. 复测者三步上手

```powershell
# 1) 先读版本与口径
sft-lab\docs\实验台账.md          # 用哪份数据、改了什么、哪些必须重跑
sft-lab\docs\v2-口径同步清单.md   # RouteAgent / Jev / LoRA 三处 prompt 对齐

# 2) 复现本机数字（约 2 分钟，需 6 GB 显卡）
cd sft-lab
.\.venv\Scripts\Activate.ps1
python src\train.py --train data\splits\train.jsonl --val data\splits\val.jsonl --epochs 3 --lora-r 8 --lr 2e-4 --max-seq-len 256 --eval-every 20 --out runs\v2-lora-r8
python src\evaluate.py --data data\splits\holdout.jsonl --out reports\v2\base-holdout
python src\evaluate.py --data data\splits\holdout.jsonl --adapter runs\v2-lora-r8\adapter --out reports\v2\lora-r8

# 3) 对齐后的预期数字（判断复现是否成功）
#    base 20.0%（12/60）· LoRA 98.3%（59/60）· 无效输出 0
```

> 训练**不可逐位复现**（cuDNN/显卡差异），但 loss 曲线形状、val 命中率、峰值显存应当一致；
> 若差距 > 2 个百分点，先怀疑数据或模板版本没对上（用第 1 节的哈希核对）。

---

## 6. 注意与遗留

| 项 | 说明 |
|---|---|
| `data/eval/independent-v1.jsonl` | **已被用于诊断**（逐条看过错例），只能做回归，不能当最终评估集 |
| Jev（线上 API，不可重训） | 只能改调用 prompt；改 prompt 会改变置信度分布 → **回退率与 P95 必须重测、阈值 0.85 需重标定** |
| Qwen-Plus 基线 | 需用 v2 判据重跑留出 60×3 = 180 次，历史 `177/180` 才可引用 |
| 变动 8 条 | 有逐条预测则重算；无则 ≤24 次调用 |
| 三层对照第三层（GGUF 量化） | 未做；`src/export_gguf.py` 仍待实现 |
| tjxt CI | 若会跑 Python，请在 CI 排除 `sft-lab`，或只跑 `tools/` 下的只读校验脚本 |
