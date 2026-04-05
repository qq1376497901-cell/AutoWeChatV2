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

#### 1.2 响应结构定义（当前）

`RecommendationResponse`：

- `recommendations: string[]` 推荐回复列表（默认 3 条）
- `model: string` 当前固定返回 `mock-model`
- `usage: { prompt_tokens, completion_tokens }` 当前为模拟值

#### 1.3 业务处理流程（当前真实实现）

1. 路由层接收请求：`POST /api/v1/ai/recommendations`
2. 校验联系人是否存在：
   - `db.get(WechatUser, request.contact_id)`
   - 不存在返回 `404 Contact not found`
3. 调用服务层：
   - `AIRecommendService.generate_recommendations(...)`
4. 服务层处理：
   - 先查询最近消息上下文 `_get_recent_messages(contact_id, context_count)`
   - 查询语句按 `msg_time DESC` 限制条数，再反转成时间正序返回
   - 根据 `style` 在预置模板中选 3 条推荐
   - 若传入 `custom_prompt`，优先走自定义分支（返回自定义提示相关文案）
5. 路由层组装响应：
   - 返回 `recommendations + model + usage`

#### 1.4 关键业务规则（当前）

- 自定义提示词优先级高于 `style`
- `context_count` 仅用于查询上下文条数（当前 mock 推荐不直接消费上下文文本）
- 未命中风格时回退到 `friendly`
- 当前接口不写入 `ai_recommendations` 表（仅返回推荐结果）

#### 1.5 错误与边界（当前）

- 联系人不存在：`404`
- 其他未捕获异常：由 FastAPI 默认 500 处理
- `style` 未做后端强枚举校验（由约定控制）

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
    "好的呀，我马上看看！",
    "没问题，放心交给我吧～",
    "收到收到，这就帮您处理！"
  ],
  "model": "mock-model",
  "usage": {
    "prompt_tokens": 500,
    "completion_tokens": 150
  }
}
```

#### 1.7 生产化目标逻辑（参考拆分前设计思路）

当前代码中的 `RealAIRecommendService` 注释已经给出目标形态，建议按以下路径落地：

1. 使用消息上下文构建 Prompt
   - `system_prompt = 风格约束 + 业务身份`
   - `user_prompt = 最近N条会话摘要 + 最新问题`
2. 调用真实模型（兼容 OpenAI 协议）
   - 使用 `ai_configs` 中激活配置（`base_url/api_key/model`）
3. 解析模型输出为多条可选回复
   - 约束返回条数、长度、语气
4. 落库审计
   - 保存到 `ai_recommendations` / `ai_recommendation_usages`
5. 回写统计
   - 更新推荐调用次数、采纳率、token 消耗

#### 1.8 前端联动点

- 前端调用：`web/src/api/ai.ts -> generateRecommendations(...)`
- 展示组件：`web/src/components/AIRecommendCard.vue`
- 交互：复制推荐文案后，回填到聊天输入框

### 2. 记录推荐采纳

- 方法：`POST`
- 路径：`/api/v1/ai/recommendations/{recommendation_id}/accept`
- 请求体：`AcceptRecommendationRequest`

#### 2.1 当前实现说明

- 当前返回固定成功结构：
  - `success`
  - `recommendation_id`
  - `selected_index`
- 尚未写入数据库采纳记录（接口预留）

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
