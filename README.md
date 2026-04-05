# AutoWeChat - 微信辅助聊天机器人

基于 Vue3 + FastAPI 的微信辅助聊天机器人系统。

## 功能特性

- 📨 **消息管理**: 查看与每位联系人/群聊的历史聊天记录
- 🤖 **AI 推荐答复**: 基于大模型生成智能回复建议，支持一键复制
- 👥 **通讯录管理**: 客户信息维护（标签、等级、备注等）
- 👥 **群聊支持**: 支持群聊消息查看和管理
- ⚡ **实时消息推送**: WebSocket 实时推送新消息

## 技术栈

### 前端
- Vue 3 (Composition API)
- TypeScript
- Vite
- Element Plus
- Vue Router 4
- Pinia
- Axios

### 后端
- FastAPI
- SQLAlchemy 2.0 (异步)
- SQLite / MySQL
- Alembic (数据库迁移)
- httpx (异步 HTTP 客户端)

## 项目结构

```
AutoWeChatV2/
├── web/                   # 前端项目
│   ├── src/
│   │   ├── api/          # API 接口封装
│   │   ├── components/   # 公共组件
│   │   ├── stores/       # Pinia 状态管理
│   │   ├── views/        # 页面组件
│   │   ├── router/       # 路由配置
│   │   ├── types/        # TypeScript 类型定义
│   │   └── main.ts
│   └── package.json
│
├── service/               # 后端项目
│   ├── app/
│   │   ├── api/          # API 路由
│   │   ├── core/         # 核心配置
│   │   ├── models/       # SQLAlchemy 模型
│   │   ├── schemas/      # Pydantic 模型
│   │   ├── services/     # 业务服务层
│   │   ├── wechat/       # 微信接口适配层
│   │   └── main.py
│   └── requirements.txt
│
├── docs/                  # 文档
├── 项目设计文档.md
└── README.md
```

## 快速开始

### 启动顺序（重要）

本项目依赖 chatlog 项目提供微信接口，必须按以下顺序：

1. 先启动 chatlog 项目
2. 启动 chatlog 的 HTTP 服务
3. 开启自动解密
4. 再启动本项目后端与前端

详细说明见：[docs/启动说明.md](./docs/启动说明.md)

### 后端启动

1. 进入后端目录:
```bash
cd service
```

2. 创建虚拟环境并安装依赖:
```bash
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

3. 配置环境变量:
```bash
cp .env.example .env
# 编辑 .env 文件，填入你的配置
```

请确保 `service/.env` 中 `WECHAT_API_BASE_URL` 指向 chatlog HTTP 服务地址（例如 `http://127.0.0.1:5030`）。

4. 初始化数据库（首次启动）:
```bash
python scripts/init_db.py
```

5. 启动服务:
```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

后端 API 文档将在 http://localhost:8000/docs 可用

### 前端启动

1. 进入前端目录:
```bash
cd web
```

2. 安装依赖:
```bash
npm install
```

3. 启动开发服务器:
```bash
npm run dev
```

前端将在 http://localhost:5173 可用

## 开发计划

- [x] 项目初始化与基础框架
- [x] 数据库表设计与创建
- [x] 微信接口客户端封装
- [ ] 会话/消息 API
- [ ] 通讯录/群聊 API
- [ ] AI 推荐模块
- [ ] 前端页面完善

## 设计文档

详细设计请查看 [项目设计文档.md](./项目设计文档.md)

## License

MIT
