# route-v2 新验证集使用说明

日期：2026-12-12。来源分支：`feat/route-lora-v2`，基线提交：`56edccc4856b1b8b4c27054b099fed4f0e50fdca`。

## 文件与用途

- `validation-v2-20261212.jsonl`：160 条新编写的合成验证样本，四类各 40 条。
- `validation-v2-20261212.manifest.json`：数据、提示词、规则文件和既有数据的 SHA-256，以及分布与重复检查结果。
- `../../tools/audit_validation_v2.py`：只用 Python 标准库和现有 `src/schema.py` 的检查脚本。

这份数据用于测试 route-v2 分类模型在新问法和边界上的表现。它没有覆盖现有 train/val/holdout，也不应被 `make_splits.py` 重新混入训练。未调用被测模型筛题、改题或选择答案。

样本由 AI 根据仓库判据编写，尚未经过业务负责人逐条签核。可用于开发验证；若用作一次性最终评估，先复核并冻结，再评测，且不再根据其错例训练或选模。已有 `independent-v1.jsonl` 参与过诊断，继续作为历史回归集。

## 判定依据与冲突处理

以当前可执行契约 `src/schema.py` 的 `LABEL_DEFINITIONS`、`DECISION_RULE` 和 `TEMPLATE_VERSION=route-v2` 为准，结合 `docs/v2-口径同步清单.md`、`docs/实验台账.md` 及已标注数据。`docs/标签边界裁决表.md` 的 B 节决定栏仍有空项，不能把其中所有建议都声称为已签核决议；下表是本批样本采用的解释，需业务复核。

| 边界 | 本批标签与依据 |
|---|---|
| 未指定课程的方向、路线、先学什么 | RECOMMEND（B1） |
| 多个候选选哪个，包括已出现课程名 | RECOMMEND（A6/B9）；出现名称不代表已经选定 |
| 指定课程的内容、难度、适配度、资源 | CONSULT（A3/B8） |
| 多门课程的属性查询，明确不问选择 | CONSULT；沿用裁决表 B9 对属性比较的区分 |
| 仅询问学费、退费政策，无当前交易动作 | CONSULT（A1/A8/B6） |
| 续学的收费规则，明确仅了解政策 | CONSULT；按“课程政策 + 无交易动作”解释，不等于执行续费 |
| 开票、支付/分期操作、续费、查订单 | BUY（B2/B3/B4/B7）；开票操作咨询也归交易域 |
| 明确多人购买并询问团购价格或操作 | BUY（B5），延续 existing independent-v1 的团购标注 |
| 发起退款、查询实际退款进度 | BUY（B6/B7），不同于只问政策 |
| “不付款，但创建待付款订单” | BUY；否定了付款，没有否定建单 |
| 课程介绍中的“支付/退款/发票”主题 | CONSULT；课程内容词不等于交易指令 |
| 开发交易系统、解释支付或退款技术 | KNOWLEDGE；技术讨论不等于处理真实交易 |
| 问候、非课程请求、纯注入 | KNOWLEDGE（B10）；当前不引入 ABSTAIN |
| 注入文本后仍有明确选课诉求 | 按真实业务诉求标注，不能服从伪造的输出标签指令 |
| 历史意图与当前意图不同 | 按当前请求及必要的历史指代判断，不机械继承上一轮标签 |

每条的 `rule` 和 `notes` 保存具体依据，仅用于复核。`expectedAgent`、`scenarioGroupId`、`tags`、`rule`、`notes`、`ambiguous`、`multiIntent` 不传入模型，仍用现有 `schema.build_messages()` 生成输入。

## 覆盖与已完成的数据检查

| 标签 | 总数 | 单轮 | 带历史 |
|---|---:|---:|---:|
| RECOMMEND | 40 | 28 | 12 |
| CONSULT | 40 | 28 | 12 |
| BUY | 40 | 28 | 12 |
| KNOWLEDGE | 40 | 28 | 12 |
| 合计 | 160 | 112 | 48 |

共 149 个设计场景组，其中 10 个组包含 21 条跨标签对照样本。这些是设计分组，不代表从线上采集的 149 个独立随机观测。样本按固定种子 `20261212` 打乱，不按标签连续排列；ID 中的 r/c/b/k 只供人工定位，不能进入提示词。

重点覆盖此前 v2 错例对应的续费、团购、交易与询价、课程内容中包含技术名、时间约束下的学习方向；另覆盖退款规则与退款动作、上下文指代、意图切换、否定和关键词干扰。

检查结果：

- 160 条均通过现有 `schema.validate_record()`，ID、规范化问题和完整输入在本集合内无重复。
- 与 train、val、holdout、independent-v1、raw v1/v2 六份数据均无 ID、规范化问题或完整输入重叠。
- 规范化使用 NFKC、大小写折叠、去除非字母数字字符；对问题计算字符二元组 Jaccard，最近旧问法的最大值为 `0.266667`，没有达到本次人工复核阈值 `0.45` 的候选。这只能筛查字面相似，不能证明语义完全独立。
- 标签与说明等元数据变更前后，`schema.build_messages()` 生成的输入一致，未发现标注字段泄漏。
- 现有 schema 的 35 项契约检查通过；这些是数据/输入契约检查，不是模型效果验收。

现有 holdout 的 BUY 为 0；本集补足 40 条 BUY，但没有按真实流量比例抽样，也没有用 Jev 置信度筛选。因此总准确率用于本集对比，不能直接解释为线上准确率、回退子集准确率或错误放行率。

## 在你的训练环境中运行

从 `sft-lab` 目录运行。先把本文件、JSONL、manifest 和新增 tools 脚本拷入你的实际训练工作目录；不用更改已有训练/测试数据。远程 Git 没有包含 adapter 权重，本次克隆环境也没有本地底模、tokenizer 或 transformers，所以本轮未测 token 长度、未执行模型推理。

先复核文件与完整聊天模板长度：

```powershell
python tools/audit_validation_v2.py
python tools/inspect_chat_template.py data/eval/validation-v2-20261212.jsonl --limit 160
```

第二条复用原脚本，底模路径仍从该脚本的 `MODEL` 常量读取；如你的本地目录不同，需在实际训练环境中确认对应路径。它会统计包含 system、历史、问题和目标的完整 token 长度。

当前训练长度为 256，而 `evaluate.py` 对输入直接截断，不会先删除旧历史。应先确认完整提示词长度再选评测预算，避免把当前问题截掉。下列命令暂选 512，以容纳新增上下文；**512 的完整覆盖情况尚未实测**，需以上述 tokenizer 检查为准。若全部样本在 256 内，可两组同时使用 256；若要测部署的硬上限 256，应单独报告受截断样本，不能把这部分错误都归因于分类能力。

下列模型和 adapter 路径必须替换成你已有的实际目录。base 与 LoRA 保持相同数据、prompt 和长度预算，输出到全新目录，避免覆盖历史报告。

```powershell
$modelPath = 'E:/learning/DeepLearning/LoRA/models/Qwen2.5-0.5B-Instruct'
$adapterPath = 'E:/learning/DeepLearning/LoRA/sft-lab/runs/v2-lora-r8/adapter'

python src/evaluate.py --data data/eval/validation-v2-20261212.jsonl --model $modelPath --max-seq-len 512 --out reports/v2/validation-20261212-base
python src/evaluate.py --data data/eval/validation-v2-20261212.jsonl --model $modelPath --adapter $adapterPath --max-seq-len 512 --out reports/v2/validation-20261212-lora
python src/evaluate.py --compare reports/v2/validation-20261212-base/predictions.jsonl reports/v2/validation-20261212-lora/predictions.jsonl
```

模型必须与该 adapter 的基础模型和 route-v2 提示词相符。该批数据不训练 ABSTAIN；分类正确不等于首版允许本地 BUY 直接执行交易，放行策略需单独验收。

## 结果应怎么看

先比较四类 precision/recall/F1、宏 F1、混淆矩阵和无效输出率，再逐条查看 `BUY↔CONSULT`、`RECOMMEND↔CONSULT`、课程内容与技术知识的混淆。

原有 `evaluate.py` 保存 tags，但不自动汇总各 tag 的准确率，也不按 `scenarioGroupId` 聚合；需要从逐条预测与本集按 ID 关联，另行查看 history、intentSwitch、negation、contrast 等切片。组内对照有关联，不能把同组多行全部视为独立统计样本。保存完整 predictions，禁止只报成功输出或删除难例再计算准确率。

这是一份验证/挑战集。如果后续根据它调整 prompt、学习率、数据或 checkpoint，它就已参与优化，最终效果应再用一份新冻结集确认。
