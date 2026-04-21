# AI训练与回复生成优化方案（Java 后端版）

## 1. 目标

基于现有 AutoWeChatV2 的能力，优化两条主链路：

1. 人格训练链路：`/api/v1/ai/personas/{personaId}/train`
2. 回复生成链路：`/api/v1/ai/recommendations`

核心原则：从“单层统计画像”升级为“Persona（行为规则）+ Memory（事实记忆）双通道驱动”，并支持增量进化与纠偏闭环。

---

## 2. 设计要点（参考 ex-skill 思路）

可迁移的关键机制：

1. 双层结构
- Part A：Relationship Memory（事实记忆）
- Part B：Persona（行为规则）

2. 回复生成顺序
- 先由 Persona 决定“怎么说”
- 再由 Memory 补充“说什么细节更真实”

3. 增量进化
- 新材料进入时 merge，不覆盖历史结论
- 出现冲突时保留冲突候选，待人工确认

4. 纠偏机制
- 用户反馈“这不像我/ta 不会这么说”后，立即记录并参与下一轮生成

5. 会话摘要回灌
- 每轮会话结束生成 summary
- 下次对话前注入最近摘要，保持连续性

---

## 3. 当前问题（与语言无关）

### 3.1 训练链路问题

当前画像字段主要集中在 `tone`、`avg_length`、`opening_phrases`、`ending_phrases`、`emoji_preference`，存在以下不足：

1. 粒度偏浅：缺少情绪模式、冲突处理、关系边界等可执行规则
2. 通道未分离：事实记忆与人格行为混在一层
3. 缺少增量 merge：新训练结果容易覆盖历史结论
4. 缺少纠偏沉淀：用户否定意见没有结构化进入 profile

### 3.2 回复生成问题

1. Prompt 层级不清：硬约束、软偏好、事实上下文混合
2. 候选生成规则偏固定：`candidate_count` 未完全动态一致
3. 画像信息不足：难以稳定体现“像谁在说话”
4. 纠偏优先级不够：最新纠偏不能优先覆盖旧习惯

---

## 4. Java 后端目标架构

### 4.1 技术栈建议

1. `Java 21` + `Spring Boot 3.x`
2. Web 层：`spring-boot-starter-web`
3. 校验层：`spring-boot-starter-validation`
4. 持久层：`MyBatis-Plus`（或 `Spring Data JPA`）
5. 缓存：`Redis`
6. 异步任务：`Spring Events` / `MQ (Kafka/RabbitMQ)`
7. 可观测性：`Micrometer + Prometheus + Grafana`

### 4.2 分层与职责

1. `controller`：参数校验、协议转换、返回结构统一
2. `application`：编排训练/生成流程
3. `domain`：Persona、Memory、Correction 的核心规则
4. `infrastructure`：数据库、缓存、LLM Client、向量检索适配

### 4.3 Python 到 Java 的职责映射

1. `ai_config.py` -> `AiConfigController` + `PersonaTrainingApplicationService`
2. `ai_recommend_service.py` -> `AiRecommendationApplicationService`
3. `chat_archive_service.py` -> `ChatArchiveDomainService`
4. `schemas/*.py` -> `dto/request` + `dto/response` + `domain/model`

---

## 5. 数据结构升级（summary_json v2）

在 `ai_persona_profile.summary_json` 中使用以下结构：

```json
{
  "version": 2,
  "persona_layers": {
    "layer0_hard_rules": [],
    "layer1_identity": {},
    "layer2_style": {},
    "layer3_emotion": {},
    "layer4_relationship_behavior": {}
  },
  "memory_profile": {
    "timeline": [],
    "ongoing_topics": [],
    "preferences": [],
    "conflict_patterns": [],
    "highlights": []
  },
  "corrections": [],
  "evidence": {
    "source_message_count": 0,
    "sample_pairs": 0,
    "last_message_id": 0
  }
}
```

说明：

1. `persona_layers` 存放行为规则
2. `memory_profile` 存放关系事实与长期偏好
3. `corrections` 存放最近纠偏记录，生成时优先级最高
4. `last_message_id` 支持增量训练边界

可选新增表（推荐）：`ai_persona_corrections`

1. 字段：`id, persona_id, contact_id, scope, field_path, old_value, new_value, source_text, created_at`
2. 价值：可审计、可回滚、可统计高频纠偏点

---

## 6. 训练流程升级（Java 实施版）

### 阶段 A：样本构建

从“只看我方单句”升级为“对话对样本”：

1. 输入：`OTHER -> ME` 相邻回合
2. 提取：回复时延、语气迁移、冲突应对、开场与收尾习惯

### 阶段 B：双路分析

1. Persona 分析（行为规则）
- 长度、口头禅、emoji、标点风格
- 情绪表达模式（安抚、推进、拒绝、确认）
- 关系行为（主动频率、边界、和好方式）

2. Memory 分析（事实记忆）
- 持续话题、偏好、近期事件、未闭环事项
- 与归档记忆合并，形成可检索摘要

### 阶段 C：增量 merge

当 `rebuild=false` 时：

1. 只处理 `id > last_message_id` 的消息
2. 新证据追加，不直接覆盖旧结论
3. 冲突写入 `conflict_candidates`
4. 人工确认后再提升为正式结论

### 阶段 D：纠偏回灌

在采纳接口（或新增纠偏接口）写入 `corrections`：

1. “太正式了” -> `layer2_style`
2. “我不会这么说” -> `layer0_hard_rules` / `layer2_style`
3. “这个事实不对” -> `memory_profile` 对应字段

---

## 7. 回复生成链路优化（Java 实施版）

### 7.1 Prompt 分层（强制建议）

将 Prompt 组装拆成四层，优先级由高到低：

1. 安全与硬规则层（Layer0）
2. 人格行为层（Persona Layers）
3. 记忆事实层（Memory + Archive）
4. 任务层（本轮需求：`custom_prompt`、`candidate_count`、长度限制、输出格式）

### 7.2 候选生成改为“两段式”

1. 先规划
- 判定意图：安抚、推进、确认、拒绝、闲聊
- 判定情绪强度与风险级别

2. 再生成
- 每条候选采用不同策略（稳妥/自然/高效率）
- 严格按 `candidate_count` 返回

### 7.3 候选后处理增强

在归一化前增加约束检查：

1. Layer0 违规检查（硬拦截）
2. 最近纠偏命中检查（高优先级修正）
3. 风格分散度控制（避免候选几乎重复）

---

## 8. 接口与 DTO 调整建议

### 8.1 训练接口

`POST /api/v1/ai/personas/{personaId}/train`

请求体新增建议：

1. `rebuild`：是否全量重建
2. `fromMessageId`：可选增量起点
3. `dryRun`：仅分析不落库

响应体新增建议：

1. `profileVersion`
2. `processedMessageCount`
3. `conflictCount`
4. `correctionHitCount`

### 8.2 推荐接口

`POST /api/v1/ai/recommendations`

请求体重点：

1. `candidateCount`：动态候选数
2. `customPrompt`：任务层附加需求
3. `sceneTags`：场景标签（可选）

响应体重点：

1. `recommendations[]`
2. `strategyTag`（每条候选策略标记）
3. `riskFlags`（命中的风险与修正规则）

---

## 9. 落地路径（从 Python 平滑迁移到 Java）

### Phase 1（1-2 天）

1. 完成 Java API 骨架与 DTO 对齐
2. `summary_json` 升级到 v2（兼容旧结构读取）
3. 推荐接口按 `candidateCount` 动态返回

### Phase 2（3-4 天）

1. 训练改为“对话对样本 + 双通道分析”
2. 支持 `rebuild=false` 增量 merge
3. 纠偏回写 `summary_json.corrections`

### Phase 3（4-6 天）

1. 纠偏独立表落地 + 回滚能力
2. 会话摘要持久化并在生成前注入
3. 指标看板上线（采纳率、改写率、纠偏率、失败降级率）

---

## 10. 验收标准

1. 训练质量
- 同一联系人多次训练后，`profile_version` 稳定递增且保留关键历史特征

2. 回复一致性
- 连续 20 次请求中，“像本人语气”主观评分显著提升

3. 可运营性
- 能查看纠偏记录，并确认在下一轮回复中生效

4. 稳定性
- LLM 调用失败时可返回可用 fallback 候选，不中断主流程

---

## 11. 一句话总结

把当前“统计型训练 + 单层提示生成”升级为“Persona/Memory 双通道 + 增量进化 + 纠偏即时生效”的 Java 化闭环体系，能显著提升回复稳定性、真实性与可控性。
