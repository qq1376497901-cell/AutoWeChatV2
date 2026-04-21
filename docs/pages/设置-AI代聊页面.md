# 设置-AI代聊页面（已合并）

本页面设计已并入：`docs/pages/设置-AI配置页面.md`。

## 合并说明

1. 代聊模式配置并入 AI 配置页（`/settings/ai`）。
2. 人格训练入口并入人格管理弹窗。
3. 会话页代聊交互并入 `AIRecommendCard`，不再单独维护“AI代聊设置”页面。

请以以下文档为准：

- `docs/pages/设置-AI配置页面.md`
- `docs/pages/会话页面.md`

## 2026-04-22 变更说明（后端实现同步）

1. 推荐调用统一走 `AIChatCallService`，不再由推荐服务直接耦合调用实现。  
2. 调用链路支持双通道：优先 `spring-ai`，失败或未装配 `ChatModel` 时自动降级 `http-fallback`。  
3. 每次调用均写入 `ai_call_logs`，可在“设置-AI配置-调用记录”中查看：
- 请求参数（`request_body_json`）
- 返回结果（`response_body_text`）
- 错误信息（`error_message`）
- 通道信息（`attempt_label`、`attempt_index`、`trace_id`）
