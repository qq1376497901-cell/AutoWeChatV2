# 会话接口

## 基本信息

- 路由文件：`service/app/api/v1/session.py`
- 前缀：`/api/v1/sessions`

## 接口列表

### 1. 获取会话列表

- 方法：`GET`
- 路径：`/api/v1/sessions`
- Query：`keyword?`
- 响应模型：`SessionListResponse`

### 2. 全量同步会话

- 方法：`POST`
- 路径：`/api/v1/sessions/sync`
- 响应模型：`SessionSyncResponse`

### 3. 增量同步会话与消息

- 方法：`POST`
- 路径：`/api/v1/sessions/incremental-sync`
- 响应：`sessions_updated`、`messages_synced`、`has_new_messages`

### 4. 获取会话 AI 状态

- 方法：`GET`
- 路径：`/api/v1/sessions/ai-status`
- Query：`keyword?`
- 响应模型：`SessionAIStatusResponse`
