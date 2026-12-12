# 基于课程微服务的多 Agent 智能课程顾问

以天机学堂课程相关微服务为业务基础，开发面向在线教育场景的 Agent 系统，支持课程推荐、课程咨询、购买预下单与知识问答。项目重点是**多 Agent 职责拆分、Jev 结构化意图路由、置信度门控与 LLM 回退**，并提供可复算的路由对比评测资料。

## 项目来源与个人工作

课程、交易、用户、鉴权等微服务基于已有天机学堂项目，作为 Agent 可调用的业务底座。个人开发工作集中在 `tj-aigc`：从对话服务扩展到多 Agent 系统，接入课程与交易工具、会话记忆、RAG 和语音能力，进一步实现 Jev 路由及对比评测。

| 范围 | 内容 |
| --- | --- |
| 已有业务基础 | 课程、交易、用户、鉴权等微服务及其业务接口 |
| 个人核心开发 | 多 Agent 分工与调度；Jev 路由接入、响应校验、置信度门控、LLM 回退与安全默认路由 |
| 个人配套开发 | 课程查询与预下单工具、流式对话、会话记忆与历史、RAG、语音识别与合成、路由观测与评测 |

原业务项目的来源标识保留在代码中；具体参考仓库或课程链接尚待补充。本仓库展示在既有业务系统上开发 Agent 应用的实现过程与验证材料。

## 核心能力

### 1. 多 Agent 分工与业务接入

按用户意图拆分四个业务 Agent，各自维护提示词、工具与检索配置。路由决策完成后，调度层通过 Agent 类型查找对应实例，并以 SSE 返回流式事件。

| Agent | 职责 | 接入能力 | 代码 |
| --- | --- | --- | --- |
| `RecommendAgent` | 课程推荐 | 课程查询工具、向量检索增强 | [实现](tj-aigc/src/main/java/com/tianji/aigc/agent/RecommendAgent.java) |
| `ConsultAgent` | 具体课程咨询 | 课程查询工具、向量检索增强 | [实现](tj-aigc/src/main/java/com/tianji/aigc/agent/ConsultAgent.java) |
| `BuyAgent` | 已选课程的购买咨询与预下单 | 交易预下单工具 | [实现](tj-aigc/src/main/java/com/tianji/aigc/agent/BuyAgent.java) |
| `KnowledgeAgent` | 通用知识与编程问答 | 模型回答；默认兜底目标 | [实现](tj-aigc/src/main/java/com/tianji/aigc/agent/KnowledgeAgent.java) |

当前采用一次请求选择一个业务 Agent 的路由协作模式。`RouteAgent` 承担 LLM 分类，Jev 可替代该分类阶段；后续仍由业务 Agent 生成回答。

工程实现要点：

- **职责与工具分离**：推荐和咨询 Agent 配置课程工具，购买 Agent 配置交易工具；新增业务 Agent 可通过统一接口接入调度层。
- **复用真实业务接口**：`CourseTools` 经 `CourseClient` 查询课程，`OrderTools` 经 `TradeClient` 获取预下单信息，并把结构化结果写入请求级结果容器。
- **保留业务身份**：工具上下文携带用户与请求信息；调度层在请求线程构造工具上下文。
- **会话连续性**：复用聊天记忆构造路由上下文，并对 LLM 分类产生的中间记录进行优化。
- **检索按职责配置**：推荐与咨询 Agent 接入 Elasticsearch 向量检索，当前检索参数为相似度阈值 `0.6`、`topK=6`。

代码入口：[Agent 接口与实现](tj-aigc/src/main/java/com/tianji/aigc/agent)、[调度服务](tj-aigc/src/main/java/com/tianji/aigc/service/impl/AgentServiceImpl.java)、[业务工具](tj-aigc/src/main/java/com/tianji/aigc/tools)。预下单工具返回订单确认相关信息，实际下单与支付仍由原交易流程处理。

### 2. Jev 结构化路由与分层回退

将“选择哪个 Agent”抽象为独立的 `RouteDecisionService`，支持 LLM 主路由、Jev 主路由及影子对比模式。

Jev 主路由的处理步骤：

1. 从会话中提取用户和助手消息，清洗文本，并按消息数量与字符预算裁剪上下文；当前默认上限为 8 条历史消息、问题与历史合计 4000 字符。
2. 调用 Jev，在 `RECOMMEND`、`CONSULT`、`BUY`、`KNOWLEDGE` 四个选项间进行结构化决策。
3. 校验返回模型、答案类型、Agent 枚举、置信度和概率分布，包括概率取值与概率和。
4. 置信度达到阈值时采用 Jev 结果；默认阈值 `0.85`，支持按 Agent 单独覆盖。
5. 低置信、超时或非法响应等情况按配置回退到 LLM；LLM 失败或禁用回退时进入安全默认路由，默认选择 `KNOWLEDGE`，禁止以 `BUY` 作为安全默认目标。

影子模式保留 LLM 为实际路由，在请求线程先截取上下文，再异步调用 Jev 进行对比。实现中记录决策来源、回退原因、耗时、置信度与分歧指标，指标记录失败不会阻断路由。

| 关注点 | 代码入口 |
| --- | --- |
| 决策与回退编排 | [FallbackRouteDecisionService](tj-aigc/src/main/java/com/tianji/aigc/decision/service/impl/FallbackRouteDecisionService.java) |
| Jev 响应校验 | [JevRouteDecisionService](tj-aigc/src/main/java/com/tianji/aigc/decision/service/impl/JevRouteDecisionService.java) |
| 上下文构造 | [RoutingContextBuilder](tj-aigc/src/main/java/com/tianji/aigc/decision/context/RoutingContextBuilder.java) |
| 影子对比 | [ShadowRouteComparisonService](tj-aigc/src/main/java/com/tianji/aigc/decision/service/impl/ShadowRouteComparisonService.java) |
| 指标记录 | [RouteMetrics](tj-aigc/src/main/java/com/tianji/aigc/decision/metrics/RouteMetrics.java) |

### 3. 配套对话能力

- SSE 流式回答与终止接口。
- Redis 会话记忆、历史会话查询与会话管理。
- Elasticsearch 向量检索增强课程推荐与咨询。
- Nacos 提示词加载与动态监听。
- 语音识别、语音转文字及流式语音合成。

## 路由对比评测

以下数据来自仓库归档的 **2026-10-26 隔离 Java 路由实验**：413 条人工构造样本、104 个场景组，各重复 3 轮，每组正式决策 1239 次，并发为 1。基线为 qwen-plus 主路由，实验组为 Jev-1.13.0 加同一 LLM 回退，置信度阈值为 `0.85`。

| 指标 | LLM 主路由 | Jev + LLM 回退 |
| --- | --- | --- |
| 路由 P50 | 405.94 ms | 211.59 ms |
| 路由 P95 | 722.19 ms | 536.62 ms |
| 主准确率 | 94.75% | 98.47% |
| 路由阶段 LLM 逻辑调用 | 1239 次 | 49 次 |

在该实验配置下，路由 P50/P95 分别降低 **47.88% / 25.69%**，路由阶段 LLM 逻辑调用减少 **96.05%**。主准确率按计划正式请求为分母，安全默认路由即使与标签一致也计错。

计时仅覆盖路由决策，未执行下游业务 Agent 回答；Redis 与数据库使用内存适配。结果不代表聊天首字、完整回答、高并发或生产环境收益，也不等同于费用节省。部分复杂场景尾延迟变慢，样本存在相似改写与标签争议，详见完整报告。

- [完整测试报告](docs/Jev与LLM路由对比/测试报告.md)
- [原始证据索引](docs/Jev与LLM路由对比/证据索引.md)
- [采集器使用说明](docs/Jev与LLM路由对比/采集器使用说明.md)
- [统计工具使用说明](docs/Jev与LLM路由对比/统计工具使用说明.md)

无需启动业务服务或调用模型，可在仓库根目录复算归档结果：

```powershell
python "docs/Jev与LLM路由对比/benchmark_report.py" "docs/Jev与LLM路由对比/实测证据/jlc04-formal-live-20261026-203132-2b882a" --output-dir "target/route-report"
```

复算只验证归档数据，将统计结果写入 `target/route-report`，不会重新实测或覆盖归档汇总。重新调用模型需按采集器说明配置独立运行身份、凭据与预算。

## 技术与目录导航

| 层次 | 主要技术或模块 |
| --- | --- |
| Agent 应用 | Java 17 编译目标、Spring Boot 3.3.5、Spring AI 1.0.0、Spring AI Alibaba 1.0.0.2 |
| 决策与模型 | Jev、DashScope、置信度门控、LLM 回退 |
| 会话与检索 | Redis、MySQL、Elasticsearch 向量库 |
| 业务服务接入 | Spring Cloud、Nacos、Feign、课程与交易微服务 |
| 验证与观测 | Java 组件测试、Python 统计工具、Micrometer |

| 路径 | 用途 |
| --- | --- |
| [`tj-aigc`](tj-aigc) | 个人开发的 Agent 应用主体 |
| [`tj-aigc/src/test`](tj-aigc/src/test) | 路由、回退、会话集成、工具兼容与评测组件测试 |
| [`tj-api`](tj-api) | 课程、交易等服务的客户端接口 |
| [`tj-course`](tj-course)、[`tj-trade`](tj-trade) | Agent 依托的课程与交易业务 |
| [`tj-gateway`](tj-gateway)、[`tj-auth`](tj-auth) | 网关与鉴权基础 |
| [`docs/Jev与LLM路由对比`](docs/Jev与LLM路由对比) | 评测协议、报告、统计脚本及归档证据 |

## 运行与部署

当前采用开发机与虚拟机配合的部署方式，Nginx 在虚拟机中运行。应用配置依赖外部 Nacos，并接入 Redis、MySQL、向量库及课程相关服务。仓库尚未包含完整的环境初始化包，不能仅凭克隆代码完成全量启动。

见[运行环境与部署说明](docs/Agent运行与部署.md)，其中列出了现有配置、启动前提、路由模式和需要从运行环境补齐的材料。

## 当前边界与后续完善

- 已提供后端实现与路由评测资料；端到端演示截图和视频待补充。
- 完整 Nacos 配置、数据库初始化材料和虚拟机 Nginx 配置尚未形成可直接使用的脱敏环境包。
- 现有路由评测限定为人工样本和隔离链路，后续需补充真实应用链路及更多复杂多轮场景验证。
- 原业务基础的准确来源链接与授权信息待核实补充。
