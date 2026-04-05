# 联系人接口

## 基本信息

- 路由文件：`service/app/api/v1/contacts.py`
- 前缀：`/api/v1/contacts`

## 接口列表

### 1. 获取联系人列表

- 方法：`GET`
- 路径：`/api/v1/contacts`
- Query：
  - `page`、`page_size`
  - `keyword?`
  - `level?`
  - `is_starred?`
  - `sort_by` (`level|last_msg_time|unread_count|created_at|updated_at`)
  - `sort_order` (`asc|desc`)
- 响应模型：`ContactListResponse`

### 2. 获取联系人详情

- 方法：`GET`
- 路径：`/api/v1/contacts/{contact_id}`
- 响应模型：`ContactResponse`

### 3. 更新联系人

- 方法：`PUT`
- 路径：`/api/v1/contacts/{contact_id}`
- 请求体：`ContactUpdate`
- 响应模型：`ContactResponse`

### 4. 切换星标

- 方法：`PATCH`
- 路径：`/api/v1/contacts/{contact_id}/star`
- 响应：`id`、`is_starred`

### 5. 同步联系人

- 方法：`POST`
- 路径：`/api/v1/contacts/sync`
- 响应：`synced_count`、`contacts`
