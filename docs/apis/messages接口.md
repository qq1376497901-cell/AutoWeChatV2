# 消息接口

## 基本信息

- 路由文件：`service/app/api/v1/message.py`
- 前缀：`/api/v1/messages`

## 接口列表

### 1. 获取消息列表

- 方法：`GET`
- 路径：`/api/v1/messages/{talker_id}`
- Query：`page`、`page_size`
- 响应模型：`MessageListResponse`

### 2. 同步单会话消息

- 方法：`POST`
- 路径：`/api/v1/messages/sync`
- 请求体：`MessageSyncRequest`
  - `talker_wxid`
  - `time_start?` (`YYYY-MM-DD`)
  - `time_end?` (`YYYY-MM-DD`)
  - `limit`
- 响应模型：`MessageSyncResponse`

### 3. 同步最近会话消息

- 方法：`POST`
- 路径：`/api/v1/messages/sync-all`
- Query：`days`（1~30，默认 7）
- 响应：`synced_count`、`contacts_synced`、`errors`
