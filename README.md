# AutoWeChat - 微信辅助聊天机器人

基于 Vue 3 + Spring Boot + Spring AI 的微信辅助聊天系统。

## 功能特性

- 消息管理：查看与联系人/群聊的历史消息
- AI 推荐回复：基于大模型生成多条候选回复，支持一键发送
- 通讯录管理：联系人标签、等级、备注维护
- 群聊支持：群会话消息查看与管理
- 实时消息推送：通过 WebSocket 推送新消息

## 技术栈

### 前端

- Vue 3 (Composition API)
- TypeScript
- Vite
- Element Plus
- Vue Router 4
- Pinia
- Axios

### 后端（Java）

- Java 21
- Spring Boot 3.x
- Spring Web
- Spring Validation
- Spring Data JPA（或 MyBatis-Plus）
- Spring AI（OpenAI/兼容模型接入）
- Redis（缓存与会话上下文）
- MySQL / SQLite
- Springdoc OpenAPI（Swagger）

## 项目结构

```text
AutoWeChatV2/
├── web/                         # 前端项目
│   ├── src/
│   │   ├── api/                 # API 封装
│   │   ├── components/          # 公共组件
│   │   ├── stores/              # Pinia 状态管理
│   │   ├── views/               # 页面
│   │   ├── router/              # 路由配置
│   │   ├── types/               # TS 类型定义
│   │   └── main.ts
│   └── package.json
│
├── service/                     # Java 后端（Spring Boot）
│   ├── src/main/java/com/autowechat/
│   │   ├── controller/          # API 控制器
│   │   ├── application/         # 应用服务编排
│   │   ├── domain/              # 领域模型与规则
│   │   ├── infrastructure/      # 持久化、外部适配、AI 客户端
│   │   ├── wechat/              # 微信接口适配层
│   │   └── AutoWeChatApplication.java
│   ├── src/main/resources/
│   │   ├── application.yml
│   │   └── db/migration/
│   ├── src/test/java/
│   └── pom.xml
│
├── docs/                        # 文档
├── 项目设计文档.md
└── README.md
```

## 快速开始

### 启动顺序（重要）

本项目依赖 chatlog 项目提供微信接口，建议按以下顺序启动：

1. 启动 chatlog 项目
2. 启动 chatlog 的 HTTP 服务
3. 开启自动监听
4. 启动本项目后端与前端

详细说明见：[docs/启动说明.md](./docs/启动说明.md)

### 后端启动（Spring Boot）

1. 进入后端目录：

```bash
cd service
```

2. 准备环境：

```bash
java -version   # 建议 Java 21+
mvn -v          # 建议 Maven 3.9+
```

3. 配置环境变量（示例）：

```bash
# 数据库
SPRING_DATASOURCE_URL=jdbc:mysql://127.0.0.1:3306/autowechat?useSSL=false&serverTimezone=Asia/Shanghai
SPRING_DATASOURCE_USERNAME=root
SPRING_DATASOURCE_PASSWORD=your_password

# Redis
SPRING_DATA_REDIS_HOST=127.0.0.1
SPRING_DATA_REDIS_PORT=6379

# 微信接口
WECHAT_API_BASE_URL=http://127.0.0.1:5030

# Spring AI（以 OpenAI 为例）
SPRING_AI_OPENAI_API_KEY=your_api_key
SPRING_AI_OPENAI_CHAT_OPTIONS_MODEL=gpt-4.1-mini
```

4. 启动服务：

```bash
mvn clean spring-boot:run
```

5. 访问接口文档：

- Swagger UI: `http://localhost:8080/swagger-ui/index.html`
- OpenAPI JSON: `http://localhost:8080/v3/api-docs`

### 前端启动

1. 进入前端目录：

```bash
cd web
```

2. 安装依赖：

```bash
npm install
```

3. 启动开发服务器：

```bash
npm run dev
```

前端默认地址：`http://localhost:5173`

## AI 模块说明（Spring AI）

- 推荐统一通过 `ChatClient` 或 `ChatModel` 调用模型能力
- 在 `application` 层封装提示词拼装、候选生成和风控校验
- 在 `domain` 层沉淀 Persona + Memory + Corrections 规则
- 将模型调用参数（模型名、温度、最大 token）放入配置中心统一管理

## 开发计划

- [x] 项目初始化与基础框架
- [x] 数据结构与核心模块设计
- [ ] 会话/消息 API 完善
- [ ] 通讯录/群聊 API 完善
- [ ] AI 推荐与训练链路优化（Spring AI）
- [ ] 前端页面与交互完善

## 设计文档

详细设计请查看：[项目设计文档.md](./项目设计文档.md)

## License

MIT
