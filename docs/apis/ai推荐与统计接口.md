# AI推荐、代聊与统计接口

## 基本信息

- 路由文件：`service/src/main/java/com/autowechat/controller/AIController.java`
- 核心服务：`AIRecommendationServiceImpl`、`AIChatCallServiceImpl`
- 前缀：`/api/v1/ai`
- 设计原则：AI代聊不单独拆新体系，统一并入“推荐接口”，通过模式参数控制行为。

## 一体化能力说明

1. 推荐模式（`recommend`）
- 只返回候选回复，不自动发送。

2. 半自动模式（`semi_auto`）
- 返回候选回复，用户点选后确认发送。

3. 自动模式（`auto`）
- 满足阈值与风控规则时自动发送，否则降级为半自动确认。

说明：三种模式都走同一套推荐主链路（上下文检索 + 人格约束 + 评分风控）。

---

## 接口列表

### 1. 生成 AI 推荐/代聊候选（统一入口）

- 方法：`POST`
- 路径：`/api/v1/ai/recommendations`
- 请求体：`RecommendationRequest`（扩展）
- 响应模型：`RecommendationResponse`（扩展）

#### 1.1 请求参数定义（统一版）

- `contact_id: int` 必填，联系人 ID
- `context_count?: int` 可选，默认 `10`
- `custom_prompt?: string` 可选，附加要求
- `mode?: string` 可选，默认 `recommend`
  - `recommend | semi_auto | auto`
- `candidate_count?: int` 可选，默认 `3`，建议 `1~5`
- `need_scores?: bool` 可选，默认 `true`
- `preview_only?: bool` 可选，默认 `true`
  - `true`：仅生成候选
  - `false`：允许进入自动发送判定（仅 `auto` 生效）

#### 1.2 响应结构定义（统一版）

- `recommendations: string[]` 兼容字段（保留）
- `recommendation_ids?: number[]` 兼容字段（保留）
- `candidates?: CandidateItem[]` 新字段（代聊推荐主字段）
  - `id: number`
  - `text: string`
  - `style_score?: number`
  - `sendability_score?: number`
  - `risk_level?: low|medium|high`
  - `risk_tags?: string[]`
- `mode: string` 本次生效模式
- `needs_human_confirm?: bool` 是否需要人工确认
- `auto_sent?: bool` 是否已自动发送
- `model: string`
- `usage: { prompt_tokens, completion_tokens }`

#### 1.3 业务处理流程（统一版）

1. 路由层接收 `POST /api/v1/ai/recommendations`。
2. 校验联系人是否存在。
3. 服务层读取：
- 激活 AI 配置（模型）
- 激活人格（`ai_personas`）
- 人格训练画像（见 `ai配置接口.md` 人格训练部分）
- 最近消息上下文 + 聊天归档记忆
4. 通过 `AIChatCallService` 发起模型调用，默认优先 Spring AI。
5. 模型不可用时自动降级到 OpenAI 兼容 HTTP 调用（使用当前激活配置的 `base_url/api_key/model`）。
6. 打分与风控：风格一致性、可发送性、风险等级。
7. 按模式处理：
- `recommend`：直接返回候选
- `semi_auto`：返回候选并标记 `needs_human_confirm=true`
- `auto`：满足阈值且低风险则自动发送，否则转人工确认
8. 落库：`ai_recommendations`、`ai_recommendation_usages`，并更新统计。
9. 调用日志：每次模型调用均写入 `ai_call_logs`，可在 `/api/v1/ai/call-logs*` 查看请求与返回详情。

#### 1.4 关键规则

- 风格来源优先级：`custom_prompt > 激活人格训练画像 > 激活人格基础定义`。
- `style` 作为历史兼容字段逐步弱化（由人格主导）。
- 无法调用模型时可降级模板，保证可用性。
- 缓存命中条件需包含：`contact_id + latest_message_id + mode + prompt_hash + active_persona_id + persona_profile_version`。
- 调用链路优先级：`spring-ai -> http-fallback -> template-fallback`。
- 同一调用链共享 `trace_id`，用于日志排查与链路追踪。

---

### 2. 采纳推荐/确认发送（统一接口）

- 方法：`POST`
- 路径：`/api/v1/ai/recommendations/{recommendation_id}/accept`
- 请求体：`AcceptRecommendationRequest`（扩展）

请求字段建议：

- `selected_index: int` 必填
- `send_now?: bool` 可选，默认 `false`
- `edited_text?: string` 可选，发送前人工改写文本
- `dry_run?: bool` 可选，默认 `false`

说明：

- `send_now=false`：仅记录采纳。
- `send_now=true`：进入发送流程（半自动确认发送）。
- 若发送失败，返回失败原因并保留采纳日志。

---

### 3. 设置推荐/代聊模式（会话级或全局）

- 方法：`POST`
- 路径：`/api/v1/ai/recommendations/mode`
- 作用：管理推荐模式与自动发送门槛，不单独新开 `/ai/agent/*`。

请求字段建议：

- `contact_id?: int` 可选，不传为全局
- `mode: recommend|semi_auto|auto`
- `enabled: bool`
- `confidence_threshold?: float` 默认 `0.85`
- `cooldown_seconds?: int` 默认 `120`
- `allow_auto_send?: bool` 默认 `false`

### 4. 获取推荐/代聊模式

- 方法：`GET`
- 路径：`/api/v1/ai/recommendations/mode`
- Query：`contact_id?`

---

### 5. 获取单聊统计

- 方法：`GET`
- 路径：`/api/v1/ai/chat-stats/{contact_id}`
- Query：`time_range`（默认 `7days`）
- 响应模型：`ChatStatsResponse`

### 6. 获取整体统计

- 方法：`GET`
- 路径：`/api/v1/ai/overview-stats`
- 响应模型：`OverviewStatsResponse`

### 7. 获取待跟进提醒

- 方法：`GET`
- 路径：`/api/v1/ai/followup-reminders`
- 响应模型：`FollowupRemindersResponse`

---

## 前端联动点

- 推荐/代聊主入口：`web/src/components/AIRecommendCard.vue`
- 推荐 API：`web/src/api/ai.ts -> generateRecommendations()`
- 人格与训练入口：`/settings/ai`（人格管理内）
- 长期记忆来源：`聊天压缩归档接口`

## 状态

- 当前代码：推荐与统计已实现，代聊模式为设计合并方案。
- 本文档已将“AI代聊”并入“AI推荐与统计”，避免重复设计。
