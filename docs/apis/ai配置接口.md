# AI配置接口（含人格训练）

## 基本信息

- 路由文件：`service/src/main/java/com/autowechat/controller/AIConfigController.java`
- 调用执行服务：`service/src/main/java/com/autowechat/service/impl/AIChatCallServiceImpl.java`
- 前缀：`/api/v1/ai`
- 设计原则：训练能力不单独拆模块，统一归入“人格管理”。

## 接口列表

### 一、配置管理

- `GET /api/v1/ai/configs` 获取配置列表
- `GET /api/v1/ai/configs/{config_id}` 获取单个配置
- `POST /api/v1/ai/configs` 创建配置（新建后默认激活）
- `PUT /api/v1/ai/configs/{config_id}` 更新配置
- `DELETE /api/v1/ai/configs/{config_id}` 删除配置（激活配置不可删）
- `PATCH /api/v1/ai/configs/{config_id}/activate` 激活配置
- `POST /api/v1/ai/configs/test` 测试未保存配置
- `POST /api/v1/ai/configs/{config_id}/test` 测试已保存配置

### 二、人格管理（基础）

- `GET /api/v1/ai/personas` 获取人格列表（首次会初始化预设）
- `POST /api/v1/ai/personas` 创建自定义人格
- `PUT /api/v1/ai/personas/{persona_id}` 更新自定义人格
- `DELETE /api/v1/ai/personas/{persona_id}` 删除自定义人格
- `PATCH /api/v1/ai/personas/{persona_id}/activate` 激活人格

说明：激活人格后会清理推荐缓存（内存 + 数据库兜底缓存），确保后续推荐按新人格重算。

### 三、人格训练（并入人格管理）

> 目标：将历史聊天提炼为“人格训练画像”，供推荐/代聊统一使用。

#### 3.1 启动人格训练

- 方法：`POST`
- 路径：`/api/v1/ai/personas/{persona_id}/train`
- 作用：基于历史聊天更新该人格的训练画像。

请求示例：

```json
{
  "contact_id": 123,
  "scope": "recent_90d",
  "max_messages": 5000,
  "min_reply_length": 2,
  "rebuild": true
}
```

请求字段建议：

- `contact_id?: int` 可选，不传表示全局训练
- `scope?: all|recent_90d|recent_30d` 默认 `recent_90d`
- `max_messages?: int` 默认 `5000`
- `min_reply_length?: int` 默认 `2`
- `rebuild?: bool` 默认 `true`

响应示例：

```json
{
  "success": true,
  "persona_id": 7,
  "profile_version": 3,
  "processed_messages": 3188,
  "sample_pairs": 1260,
  "incremental": true,
  "last_message_id": 998877,
  "conflict_candidates": ["tone: 友好稳重 -> 热情积极"],
  "applied_corrections": 2,
  "updated_at": "2026-04-07T11:00:00"
}
```

说明（新增）：

- `rebuild=false` 时按画像中的 `evidence.last_message_id` 进行增量训练。
- `incremental`：本次是否按增量模式执行。
- `last_message_id`：本次训练处理到的消息上界。
- `conflict_candidates`：增量 merge 发现的潜在风格冲突提示。
- `applied_corrections`：当前画像中已生效的纠偏条数。

#### 3.2 获取人格训练画像

- 方法：`GET`
- 路径：`/api/v1/ai/personas/{persona_id}/profile`
- Query：`contact_id?`

响应示例：

```json
{
  "persona_id": 7,
  "contact_id": 123,
  "profile_version": 3,
  "summary": {
    "tone": "友好、直接",
    "avg_length": 23,
    "opening_phrases": ["收到", "好的", "明白"],
    "ending_phrases": ["我先处理", "稍后回你"],
    "emoji_preference": ["🙂", "👌"]
  },
  "source_message_count": 3188,
  "updated_at": "2026-04-07T11:00:00"
}
```

#### 3.3 写入纠偏规则

- 方法：`POST`
- 路径：`/api/v1/ai/personas/{persona_id}/corrections`
- 作用：把用户反馈写入 `summary_json.corrections`，并按 `field_path` 同步回写到画像字段，下一轮推荐立即生效。

请求示例：

```json
{
  "contact_id": 123,
  "scope": "persona",
  "field_path": "persona_layers.layer2_style.tone",
  "old_value": "友好稳重",
  "new_value": "更口语、简短，不要太正式",
  "source_text": "太正式了，不像我平时说话"
}
```

响应示例：

```json
{
  "success": true,
  "persona_id": 7,
  "contact_id": 123,
  "profile_version": 4,
  "corrections_count": 3,
  "correction": {
    "scope": "persona",
    "field_path": "persona_layers.layer2_style.tone",
    "old_value": "友好稳重",
    "new_value": "更口语、简短，不要太正式",
    "source_text": "太正式了，不像我平时说话",
    "created_at": "2026-04-12T10:23:00"
  },
  "updated_at": "2026-04-12T10:23:00"
}
```

#### 3.4 清理人格训练画像

- 方法：`DELETE`
- 路径：`/api/v1/ai/personas/{persona_id}/profile`
- Query：`contact_id?`
- 作用：删除训练画像并回退到人格基础描述。

#### 3.5 人格训练与推荐链路关系

1. 推荐/代聊调用时读取激活人格。
2. 若命中该人格训练画像，优先使用画像约束生成。
3. 画像缺失时回退人格基础字段（`description/tone_examples/do_list/dont_list`）。
4. 切换人格后清缓存，避免使用旧画像缓存结果。

### 四、使用统计

- `GET /api/v1/ai/stats/today` 今日统计
- `GET /api/v1/ai/stats/trend?range=7days|30days` 趋势数据
- `GET /api/v1/ai/stats/distribution` 使用分布

### 五、调用记录（调试）

- `GET /api/v1/ai/call-logs` 获取调用记录列表（分页+筛选）
- `GET /api/v1/ai/call-logs/{log_id}` 获取调用记录详情
- `DELETE /api/v1/ai/call-logs` 清理调用记录（按时间范围或全部）

#### 5.1 列表接口

- 方法：`GET`
- 路径：`/api/v1/ai/call-logs`
- Query（建议）：
  - `page`、`page_size`
  - `scene`：`recommendations.generate | archive | config_test | fetch_models`
  - `success`：`true | false`
  - `provider`
  - `config_id`
  - `trace_id`
  - `keyword`（匹配 url/model/error）
  - `time_from`、`time_to`
  - `attempt_label`（建议，值：`spring-ai` / `http-fallback`）

#### 5.2 详情接口

- 方法：`GET`
- 路径：`/api/v1/ai/call-logs/{log_id}`
- 用途：查看完整请求与响应，便于调试。
- 重点字段：
  - `attempt_label`：本次调用通道（`spring-ai` / `http-fallback`）
  - `attempt_index`：同一 `trace_id` 下的尝试序号
  - `request_headers_json`、`request_body_json`
  - `response_status_code`、`response_headers_json`、`response_body_text`
  - `error_message`、`duration_ms`

#### 5.3 清理接口

- 方法：`DELETE`
- 路径：`/api/v1/ai/call-logs`
- Query：`before` 或 `all=true`

## 状态与备注

- 统计接口当前部分为示例数据，后续替换为真实统计。
- 文档已将“训练”与“人格管理”合并，避免重复体系。
