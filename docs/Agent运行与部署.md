# Agent 运行环境与部署说明

本文依据仓库现有配置整理，帮助理解 Agent 与课程微服务、外部基础设施之间的依赖。当前尚未提供完整环境初始化包，下面的配置说明与操作步骤不代表在全新环境中完成过端到端部署验证。

## 现有部署方式

开发环境采用开发机与虚拟机配合运行，Nginx 部署在虚拟机中。仓库默认使用 `local` profile，Agent 服务名称为 `aigc-service`，端口为 `8094`。

| 组件 | 用途 | 配置或材料状态 |
| --- | --- | --- |
| Nginx | 前端入口与反向代理；实际转发规则需以运行环境为准 | 在虚拟机中运行，仓库未提供配置 |
| Nacos | 服务注册发现、共享配置、模型配置与提示词 | 仓库提供导入项与 Data ID，完整内容需从环境脱敏导出 |
| MySQL | 会话及原业务数据 | Agent 配置的数据库名为 `tj_aigc`，初始化材料待补齐 |
| Redis | 会话记忆等运行状态 | 默认记忆类型为 `Redis`，连接信息由外部配置提供 |
| Elasticsearch 向量库 | 推荐与咨询 Agent 的检索增强 | `tj-aigc` 使用 8.15.5 Java 客户端；实际服务版本、连接和索引初始化需核实 |
| 课程、交易及鉴权相关服务 | 课程查询、预下单与用户身份 | 使用已有微服务环境，需具备可调用的接口和测试数据 |
| 模型服务 | LLM 回答、路由回退、向量化与语音 | 需要相应模型配置与有效凭据；Jev 使用独立配置 |

`tj-aigc` 的向量库依赖与原业务搜索模块分开核对，不能仅凭根 POM 中的 Elasticsearch 版本认定整个环境只需一个相同版本的实例。

## 配置入口

- [通用应用配置](../tj-aigc/src/main/resources/application.yml)
- [本地环境配置](../tj-aigc/src/main/resources/application-local.yml)
- [模型及提示词配置属性](../tj-aigc/src/main/java/com/tianji/aigc/config/AIProperties.java)
- [Jev 配置属性](../tj-aigc/src/main/java/com/tianji/aigc/decision/config/JevProperties.java)

当前 `application-local.yml` 包含固定的 Nacos 地址、命名空间与注册 IP，迁移时须按实际网络修改。不要直接沿用其中的示例账号和网络参数。

本地 profile 导入以下 Nacos 配置：

- `aigc-service.yaml`
- `shared-spring.yaml`
- `shared-redis.yaml`
- `shared-logs.yaml`
- `shared-feign.yaml`
- `shared-mybatis.yaml`

模型、数据库、Redis 和向量库等配置需结合上述实际内容核对。原有外部配置可能覆盖仓库值，启动时应确认最终生效配置。

提示词由 Nacos 加载并动态监听，仓库声明了以下 Data ID：

- `system-chat-message.txt`
- `route-agent-system-message.txt`
- `recommend-agent-system-message.txt`
- `buy-agent-system-message.txt`
- `consult-agent-system-message.txt`
- `knowledge-agent-system-message.txt`
- `text-system-chat-message.txt`

LLM 路由类内另有固定输出约束；业务 Agent 仍需对应的提示词。评测归档中的冻结提示词用于复现历史实验，不能自动视为完整应用运行配置。

## 路由模式

保持 `tj.ai.chat-type=ROUTE`，再选择路由配置：

| 模式 | `tj.ai.route.provider` | `tj.ai.route.shadow-enabled` | 行为 |
| --- | --- | --- | --- |
| LLM 主路由 | `LLM` | `false` | LLM 分类后执行业务 Agent |
| Jev 主路由 | `JEV` | `false` | Jev 达到阈值时直接采用，否则按配置回退 |
| 影子对比 | `LLM` | `true` | LLM 为实际路由，异步对比 Jev；还需启用并配置 Jev |

通用 YAML 的 provider 为 `LLM`，但当前默认启用的 `local` profile 将其覆盖为 `JEV`。本地 profile 还默认启用 Jev 的 `127.0.0.1:7890` HTTP 代理；没有该代理时，应设置 `JEV_PROXY_ENABLED=false`。

Jev 相关环境变量：

| 变量 | 用途 | 仓库默认值 |
| --- | --- | --- |
| `JEV_API_KEY` | Jev 凭据 | 空 |
| `JEV_MODEL` | Jev 模型标识 | `jev-1.13.0` |
| `JEV_ENABLED` | 本地 profile 的 Jev 开关 | `true` |
| `JEV_SHADOW_ENABLED` | 本地 profile 的影子开关 | `false` |
| `JEV_PROXY_ENABLED` | 是否使用 Jev 专用代理 | 通用为 `false`，本地覆盖为 `true` |
| `JEV_PROXY_HOST` | 代理主机 | `127.0.0.1` |
| `JEV_PROXY_PORT` | 代理端口 | `7890` |

这些变量只描述 Jev；其他模型凭据需按实际 Nacos 配置提供。不要把真实密钥写入 README 或示例配置。

## 启动与联调顺序

1. 准备 Java 17 或兼容 JDK、Maven，以及上述基础设施和原业务服务；先确认课程查询、交易预下单与身份认证能够工作。
2. 核对 Nacos 连接、命名空间、共享配置、模型配置与提示词，并准备 Agent 数据库及向量索引。
3. 在仓库根目录构建 Agent 及其依赖模块：

   ```powershell
   mvn -pl tj-aigc -am package -DskipTests
   ```

   该命令用于构建，不执行测试。也可在 IDE 导入根 POM，并运行 `com.tianji.AIGCApplication`。

4. 按所选路由模式注入配置与凭据，再启动：

   ```powershell
   java -jar tj-aigc/target/tj-aigc.jar --spring.profiles.active=local
   ```

5. 使用合法登录身份验证新建会话与流式聊天，再验证课程工具、预下单、RAG 和语音接口。经过网关或 Nginx 时，外部路径以实际转发规则为准。

主要服务内接口：

| 方法与路径 | 用途 |
| --- | --- |
| `POST /session` | 新建会话 |
| `POST /chat` | SSE 聊天，请求体字段为 `question`、`sessionId` |
| `POST /chat/stop?sessionId=...` | 终止生成 |
| `GET /session/history` | 查询历史会话列表 |
| `GET /session/{sessionId}` | 查询会话消息 |
| `POST /audio/asr`、`POST /audio/stt` | 上传音频识别，multipart 字段为 `audioFile` |
| `POST /audio/tts-stream` | 文本转流式音频 |

当前 `ROUTE` 实现的 `chatText` 方法返回空字符串，联调多 Agent 时使用 `POST /chat`。

## 虚拟机环境需要补齐的材料

为形成可复现的运行环境，后续应从实际运行环境整理：

- 脱敏的 Nginx `server` / `location` 配置、上游地址、前端访问方式及 SSE 转发设置。
- 各服务的实际部署位置、端口映射和开发机访问虚拟机的网络配置。
- 上述 Nacos YAML 和提示词示例，以占位符替换实际凭据与环境信息。
- Agent 数据库建表材料、必要测试数据、向量索引及知识库导入步骤。
- 已验证的启动顺序与一次课程查询、一次预下单的端到端演示记录。

这些信息需依据实际环境补齐，不能从现有 Java 代码推断出完整部署配置。
