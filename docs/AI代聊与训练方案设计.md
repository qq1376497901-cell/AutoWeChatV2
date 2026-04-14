# AI训练与回复生成优化方案（参考 ex-skill-main）

## 1. 目标

基于 `Z:\python_project\ex-skill-main` 的训练思路，优化当前 AutoWeChatV2 的两条主链路：

1. 人格训练链路（`/api/v1/ai/personas/{persona_id}/train`）
2. 回复生成链路（`/api/v1/ai/recommendations`）

核心原则：从“单层统计画像”升级为“人格（Persona）+记忆（Memory）双通道驱动”，并支持增量进化与纠偏闭环。

---

## 2. 参考方法提炼（来自 ex-skill-main）

可直接迁移的关键机制：

1. 双层结构
- Part A：Relationship Memory（事实记忆）
- Part B：Persona（行为规则）

2. 回复生成顺序
- 先由 Persona 决定“会怎么回”
- 再由 Memory 补充“回什么细节更真实”

3. 增量进化
- 新材料追加时 merge，不覆盖历史结论
- 发生冲突时显式标注，待人工确认

4. 纠偏机制
- 用户说“这不像我/ta不会这么说”后，立即记录并修正
- 修正后下一轮回复立即生效

5. 会话摘要回灌
- 每轮会话结束生成 summary
- 下次对话前注入最近摘要，保持连续性

---

## 3. 当前实现现状（AutoWeChatV2）

### 3.1 训练侧

当前 `train_persona` 主要对“我方历史消息”做统计，输出字段集中在：

- `tone`
- `avg_length`
- `opening_phrases`
- `ending_phrases`
- `emoji_preference`

问题：

1. 粒度偏浅：缺少情感模式、冲突模式、边界偏好等可执行行为规则。
2. 无双通道：没有区分“事实记忆”与“人格行为”。
3. 无增量语义 merge：新版训练基本覆盖旧 summary，难以保留演化轨迹。
4. 无纠偏闭环：用户对候选回复的否定意见没有结构化沉淀到 profile。

### 3.2 回复生成侧

当前 `AIRecommendService` 已具备：

- 最近消息上下文
- 归档记忆检索（`ChatArchiveService`）
- 人格与训练画像注入
- 缓存、风控打分与降级模板

问题：

1. Prompt 层级不清晰：人格硬约束、软偏好、上下文事实混合在同一层。
2. 候选生成规则偏固定：系统提示写死“输出3条”，与 `candidate_count` 的灵活性不完全一致。
3. 训练画像字段少：即使注入 profile，也难显著改变“像谁说话”的稳定性。
4. 缺少“纠偏优先级”：用户最近的纠偏意见不会优先覆盖旧习惯。

---

## 4. 优化后总体架构

### 4.1 训练输出从单摘要升级为双通道

在 `AIPersonaProfile.summary_json` 中采用以下结构：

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

1. `persona_layers` 对齐 ex-skill 的 5 层行为规则。
2. `memory_profile` 承载关系事实、长期偏好、冲突剧本。
3. `corrections` 存最近纠偏记录，生成时优先级最高。
4. `last_message_id` 为增量训练提供边界。

### 4.2 训练流程升级

#### 阶段 A：样本构建

从“只看我方单句”改为“对话对样本”：

- 输入：`OTHER -> ME` 相邻回合对
- 提取：回复时延、语气迁移、冲突应对、开场与收尾习惯

#### 阶段 B：双路分析

1. Persona 分析（行为规则）
- 说话风格（长度、口头禅、emoji、标点）
- 情感模式（生气/敷衍/安抚）
- 关系行为（主动频率、边界、和好方式）

2. Memory 分析（事实记忆）
- 持续话题、偏好、近期事件、未闭环事项
- 与 `ChatArchiveMemory` 合并，形成可检索摘要

#### 阶段 C：增量 merge

训练时支持 `rebuild=false`：

1. 仅取 `id > last_message_id` 的消息做增量分析
2. 新证据追加，不直接覆盖旧结论
3. 发现冲突项时写入 `conflict_candidates`
4. 由人工确认后升级为正式结论

#### 阶段 D：纠偏回写

在采纳接口或新增纠偏接口中，把用户反馈写入 `corrections`：

- “太正式了” -> Layer2 风格纠偏
- “我不会这么说” -> Layer0/Layer2 强约束
- “这个事实不对” -> memory_profile 对应字段纠偏

---

## 5. 回复生成链路优化

### 5.1 Prompt 分层（强烈建议）

将 `_build_system_prompt` 拆成四层拼装，优先级从高到低：

1. 安全与硬规则层（Layer0）
- 禁止越界表达、禁止虚构关键事实

2. 人格行为层（Persona Layers）
- layer2/3/4 的风格、情绪、关系行为

3. 记忆事实层（Memory Profile + Archive）
- ongoing topics、偏好、近期关键事件

4. 任务层（本轮需求）
- `custom_prompt`、候选数、长度限制、输出 JSON 格式

### 5.2 候选生成改为“两段式”

1. 先规划（隐式或显式）
- 判断本轮意图：安抚/推进/确认/拒绝/闲聊
- 判断情绪强度与风险级别

2. 再生成候选
- 每条候选对应不同策略（稳妥/自然/高效率）
- 严格按 `candidate_count` 返回

### 5.3 候选后处理增强

在 `_normalize_recommendations` 之前增加约束检查：

1. Layer0 违规检查（硬拦截）
2. 最近纠偏命中检查（高优先级修正）
3. 风格分散度控制（防止3条只改几个字）

---

## 6. 数据与接口改造建议

### 6.1 低风险（优先做）

1. 保持现有表结构，仅扩展 `summary_json` 结构。
2. `train_persona` 支持增量模式：
- `rebuild=false` 时基于 `last_message_id` 增量训练。
3. `generate_recommendations` 读取并优先应用 `corrections`。
4. 系统提示改为按 `candidate_count` 动态输出数量。

### 6.2 中风险（第二阶段）

新增纠偏记录表（推荐）：

- `ai_persona_corrections`
  - `id, persona_id, contact_id, scope(persona|memory), field_path, old_value, new_value, source_text, created_at`

收益：

1. 纠偏可审计
2. 可统计“哪些风格经常被否定”
3. 可回滚错误纠偏

### 6.3 可选增强（第三阶段）

新增会话摘要表：

- `ai_session_summaries`
  - `id, contact_id, summary_json, round_count, created_at`

在推荐生成前注入最近 1~3 条摘要，提升连续对话感。

---

## 7. 代码落点（按当前项目）

1. `service/app/api/v1/ai_config.py`
- 重构 `train_persona`：样本对抽取、双通道分析、增量 merge、纠偏写入。

2. `service/app/services/ai_recommend_service.py`
- 重构 `_build_system_prompt` 为分层拼装。
- 生成条数改为动态 `candidate_count`。
- 加入 Layer0/纠偏优先检查。

3. `service/app/services/chat_archive_service.py`
- `memory_json` 扩充 `conflict_patterns/preferences/open_loops`。
- 检索结果增加“近期+相关性”混合打分。

4. `service/app/schemas/ai_config.py`
- 扩展训练请求与响应字段（增量信息、冲突数、纠偏命中数）。

5. `docs/apis/ai配置接口.md` 与 `docs/apis/ai推荐与统计接口.md`
- 同步更新接口字段与流程说明。

---

## 8. 分阶段实施计划

### Phase 1（1-2 天，可快速见效）

1. 动态候选数修正
2. Prompt 分层拼装
3. `summary_json` v2 字段兼容读取（不破坏旧数据）

### Phase 2（2-4 天，质量提升明显）

1. `train_persona` 改为样本对训练
2. 增量 merge（`rebuild=false` 生效）
3. 纠偏回写到 `summary_json.corrections`

### Phase 3（3-5 天，形成闭环）

1. 纠偏独立表 + 回滚能力
2. 会话摘要持久化与注入
3. 指标看板（采纳率、改写率、纠偏率）

---

## 9. 验收标准（建议）

1. 训练质量
- 同一联系人训练后，`profile_version` 递增且保留历史关键风格。

2. 回复一致性
- 用户连续 20 次请求中，“像本人语气”的主观满意度提升。

3. 可运营性
- 能看到纠偏记录，并能确认其在下一轮回复已生效。

4. 稳定性
- 模型调用失败时仍可返回合规 fallback 候选，不中断主流程。

---

## 10. 一句话总结

参考 ex-skill-main 的最佳实践，建议把当前“统计型训练 + 单层提示生成”升级为“Persona/Memory 双通道训练 + 增量进化 + 纠偏即时生效”的闭环体系，这会显著提升回复的稳定性、真实性和可控性。
