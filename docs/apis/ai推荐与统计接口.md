# AI推荐与统计接口

## 基本信息

- 路由文件：`service/app/api/v1/ai.py`
- 前缀：`/api/v1/ai`

## 接口列表

### 1. 生成 AI 推荐

- 方法：`POST`
- 路径：`/api/v1/ai/recommendations`
- 请求体：`RecommendationRequest`
- 响应模型：`RecommendationResponse`

#### 1.1 请求参数定义（当前）

`RecommendationRequest`（`service/app/schemas/ai.py`）：

- `contact_id: int` 必填，联系人 ID
- `style?: string` 可选，默认 `friendly`
  - 当前约定值：`formal | friendly | concise | humorous`
- `custom_prompt?: string` 可选，自定义风格描述
- `context_count?: int` 可选，默认 `10`

#### 1.2 响应结构定义（当前开发版）

`RecommendationResponse`：

- `recommendations: string[]` 推荐回复列表（默认 3 条）
- `model: string` 本次调用的模型名（优先来自激活配置）
- `usage: { prompt_tokens, completion_tokens }` 模型返回的 token 使用信息
- `recommendation_ids?: number[]` 推荐记录 ID 列表（与 `recommendations` 一一对应）

#### 1.3 业务处理流程（开发实现）

1. 路由层接收请求：`POST /api/v1/ai/recommendations`
2. 校验联系人是否存在：
   - `db.get(WechatUser, request.contact_id)`
   - 不存在返回 `404 Contact not found`
3. 调用服务层：
   - `AIRecommendService.generate_recommendations(...)`
4. 服务层处理：
   - 查询激活 AI 配置（`ai_configs.is_active = true`）
   - 查询激活人格配置（`ai_personas.is_active = true`，可为空）
   - 查询最近消息上下文 `_get_recent_messages(contact_id, context_count)`，并定位最新消息
   - 构建 Prompt：
     - system：角色约束 + 风格约束 + 人格规则
     - user：最近上下文 + 自定义提示词（如有）
   - 调用兼容 OpenAI 协议的 `/chat/completions`（带网络回退策略）
   - 解析模型输出为 3 条推荐（JSON 优先，文本降级解析）
   - 模型调用失败时降级为本地模板推荐，保证接口可用
   - 将推荐结果写入 `ai_recommendations`
   - 回写配置统计：`total_calls`、`total_tokens`
5. 路由层组装响应：
   - 返回 `recommendations + model + usage + recommendation_ids`

#### 1.4 关键业务规则（开发实现）

- 自定义提示词优先级高于 `style`
- `context_count` 会用于真实 Prompt 构建（默认 10，建议 5~20）
- 未命中风格时回退到 `friendly`
- 推荐结果会做后处理：去重、清洗、补齐到 3 条
- 若无激活配置或模型不可用，会自动使用本地模板兜底
- 每次生成都会尝试写入 `ai_recommendations`，便于后续采纳与统计

#### 1.5 错误与边界（开发实现）

- 联系人不存在：`404`
- 消息上下文为空：返回业务错误（建议先同步会话消息）
- 模型网络/鉴权错误：服务层内部记录并自动降级模板，不直接抛 500
- `style` 未做后端强枚举校验（由约定控制，异常值回退 `friendly`）

#### 1.6 请求/响应示例

请求：

```json
{
  "contact_id": 123,
  "style": "friendly",
  "context_count": 10
}
```

响应：

```json
{
  "recommendations": [
    "收到，我先确认一下细节，稍后给你明确答复。",
    "好的，这件事我这边马上跟进，处理完第一时间同步你。",
    "明白了，我先按你说的方向推进，有进展就回你。"
  ],
  "recommendation_ids": [101, 102, 103],
  "model": "deepseek-chat",
  "usage": {
    "prompt_tokens": 468,
    "completion_tokens": 132
  }
}
```

#### 1.7 后续增强建议

1. 增加短时缓存（按 `contact_id + 最新消息ID + style + custom_prompt`）
2. 增加推荐评分（语气匹配、长度、可执行性）
3. 增加敏感词与风险表达过滤
4. 增加“已采纳文本 -> 真正发送结果”的闭环统计

#### 1.8 前端联动点

- 前端调用：`web/src/api/ai.ts -> generateRecommendations(...)`
- 展示组件：`web/src/components/AIRecommendCard.vue`
- 交互：复制推荐文案后，回填到聊天输入框
- 上下文增强：推荐服务会优先读取 `聊天压缩归档` 的相关片段与长期记忆（见 `docs/apis/聊天压缩归档接口.md`）

### 2. 记录推荐采纳

- 方法：`POST`
- 路径：`/api/v1/ai/recommendations/{recommendation_id}/accept`
- 请求体：`AcceptRecommendationRequest`

#### 2.1 当前实现说明

1. 校验 `recommendation_id` 是否存在于 `ai_recommendations`
2. 将目标推荐标记为已采纳：`is_accepted = true`
3. 查询同一消息下的推荐列表，写入 `ai_recommendation_usages`：
   - `message_id`
   - `user_id`
   - `selected_index`
   - `recommendations(JSON)`
   - `is_accepted = true`
   - `accepted_at = now`
4. 回写 `messages.is_recommended = true`
5. 返回：
   - `success`
   - `recommendation_id`
   - `selected_index`

### 3. 获取单聊统计

- 方法：`GET`
- 路径：`/api/v1/ai/chat-stats/{contact_id}`
- Query：`time_range`（默认 `7days`）
- 响应模型：`ChatStatsResponse`

### 4. 获取整体统计

- 方法：`GET`
- 路径：`/api/v1/ai/overview-stats`
- 响应模型：`OverviewStatsResponse`

### 5. 获取待跟进提醒

- 方法：`GET`
- 路径：`/api/v1/ai/followup-reminders`
- 响应模型：`FollowupRemindersResponse`
