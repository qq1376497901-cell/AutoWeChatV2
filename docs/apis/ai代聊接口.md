# AI代聊接口（已合并）

本文件已并入以下文档，避免与现有 AI 推荐/人格管理重复维护：

1. 推荐与代聊统一接口：`docs/apis/ai推荐与统计接口.md`
2. 人格训练接口（并入人格管理）：`docs/apis/ai配置接口.md`

## 合并结论

- 不再单独维护 `/api/v1/ai/agent/*` 这一套接口设计。
- 代聊能力统一并入 `/api/v1/ai/recommendations*`。
- 训练能力统一并入 `/api/v1/ai/personas*`。
