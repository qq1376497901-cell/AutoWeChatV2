<template>
  <div class="ai-recommend-card">
    <div class="card-header">
      <span class="title">
        <el-icon><MagicStick /></el-icon>
        AI 回复推荐
      </span>
      <div class="actions">
        <el-button text size="small" @click="runArchive" :loading="archiveLoading">
          增量归档
        </el-button>
        <el-button text size="small" @click="openMemoryDialog" :loading="memoryLoading">
          查看记忆
        </el-button>
        <el-button text size="small" @click="refreshRecommendations" :loading="loading">
          <el-icon><Refresh /></el-icon>
          换一批
        </el-button>
      </div>
    </div>

    <div class="recommendation-list" v-loading="loading">
      <div
        v-for="(rec, index) in displayCandidates"
        :key="index"
        class="recommendation-item"
      >
        <div class="rec-content">
          <span class="rec-number">{{ index + 1 }}.</span>
          <div class="rec-main">
            <span class="rec-text">{{ rec.text }}</span>
            <div class="rec-meta" v-if="rec.style_score !== undefined || rec.sendability_score !== undefined || rec.risk_level">
              <span v-if="rec.style_score !== undefined">风格 {{ formatScore(rec.style_score) }}</span>
              <span v-if="rec.sendability_score !== undefined">可发 {{ formatScore(rec.sendability_score) }}</span>
              <span v-if="rec.risk_level">风险 {{ rec.risk_level }}</span>
            </div>
          </div>
        </div>
        <el-tooltip content="复制" placement="top">
          <el-button text @click="copyRecommendation(rec.text, index)">
            <el-icon><DocumentCopy /></el-icon>
          </el-button>
        </el-tooltip>
      </div>
      <el-empty v-if="displayCandidates.length === 0 && !loading" description="暂无推荐" :image-size="60" class="small-empty" />
    </div>

    <div class="persona-manager">
      <div class="persona-info">
        <span class="label">当前人格:</span>
        <el-tag size="small" type="success">
          {{ activePersonaDisplay }}
        </el-tag>
      </div>
      <div class="persona-actions">
        <el-select v-model="selectedMode" size="small" class="mode-select" @change="handleModeChange">
          <el-option label="推荐模式" value="recommend" />
          <el-option label="半自动模式" value="semi_auto" />
          <el-option label="自动模式" value="auto" />
        </el-select>
        <el-button text size="small" @click="showPersonaDialog = true">
          人格管理
        </el-button>
        <el-button text size="small" @click="showCustomPromptDialog">
          自定义要求...
        </el-button>
      </div>
    </div>

    <el-dialog v-model="showCustomPrompt" title="自定义回复要求" width="450px">
      <el-form label-width="80px">
        <el-form-item label="提示词">
          <el-input
            v-model="customPrompt"
            type="textarea"
            :rows="4"
            placeholder="请输入您希望AI如何回复的描述..."
          />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="showCustomPrompt = false">取消</el-button>
        <el-button type="primary" @click="applyCustomPrompt">应用</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="showMemoryDialog" title="聊天归档记忆" width="680px">
      <div v-loading="memoryLoading" class="memory-wrap">
        <template v-if="memoryData">
          <div class="memory-meta">
            <span>归档区间：{{ formatDateTime(memoryData.period_start) }} - {{ formatDateTime(memoryData.period_end) }}</span>
            <span>来源片段：{{ memoryData.source_chunk_count }} 个</span>
          </div>

          <div class="memory-section" v-if="memoryData.memory?.ongoing_topics?.length">
            <div class="section-title">持续话题</div>
            <el-tag v-for="topic in memoryData.memory.ongoing_topics" :key="topic" size="small" class="topic-tag">
              {{ topic }}
            </el-tag>
          </div>

          <div class="memory-section" v-if="memoryData.memory?.highlights?.length">
            <div class="section-title">关键事件</div>
            <div v-for="(item, idx) in memoryData.memory.highlights" :key="idx" class="highlight-item">
              {{ idx + 1 }}. {{ item }}
            </div>
          </div>

          <div class="memory-section" v-if="memoryKeywords.length">
            <div class="section-title">关键词</div>
            <el-tag
              v-for="item in memoryKeywords"
              :key="item.normalized_keyword"
              type="info"
              size="small"
              class="topic-tag"
            >
              {{ item.keyword }} ({{ item.weight.toFixed(0) }})
            </el-tag>
          </div>
        </template>

        <el-empty v-else description="暂无归档记忆，请先点击“增量归档”" />
      </div>
      <template #footer>
        <el-button @click="showMemoryDialog = false">关闭</el-button>
      </template>
    </el-dialog>

    <AIPersonaDialog v-model:visible="showPersonaDialog" />
  </div>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { ElMessage } from 'element-plus'
import { MagicStick, Refresh, DocumentCopy } from '@element-plus/icons-vue'
import * as aiApi from '@/api/ai'
import * as aiConfigApi from '@/api/aiConfig'
import type { ArchiveKeywordItem, ArchiveMemoryResponse, RecommendationCandidate, RecommendationMode } from '@/api/ai'
import type { AIPersona } from '@/api/aiConfig'
import AIPersonaDialog from '@/components/AIPersonaDialog.vue'

const props = defineProps<{
  contactId: number
}>()

const emit = defineEmits<{
  (e: 'select', text: string): void
}>()

const loading = ref(false)
const archiveLoading = ref(false)
const memoryLoading = ref(false)
const recommendations = ref<string[]>([])
const candidates = ref<RecommendationCandidate[]>([])
const recommendationIds = ref<number[]>([])
const showCustomPrompt = ref(false)
const customPrompt = ref('')
const selectedMode = ref<RecommendationMode>('recommend')
const showPersonaDialog = ref(false)
const activePersona = ref<AIPersona | null>(null)

const showMemoryDialog = ref(false)
const memoryData = ref<ArchiveMemoryResponse | null>(null)
const memoryKeywords = ref<ArchiveKeywordItem[]>([])

const activePersonaDisplay = computed(() => {
  const persona = activePersona.value
  if (!persona) return '默认人格'
  const icon = persona.icon?.trim() || '🤖'
  return `${icon} ${persona.name}`
})

const displayCandidates = computed(() => {
  if (candidates.value.length > 0) {
    return candidates.value
  }
  return recommendations.value.map((text, index) => ({
    id: recommendationIds.value[index],
    text
  }))
})

watch(() => props.contactId, async (newId) => {
  if (newId) {
    memoryData.value = null
    memoryKeywords.value = []
    await loadActivePersona()
    await loadModeSetting()
    await loadRecommendations()
  }
}, { immediate: true })

watch(showPersonaDialog, (visible, previous) => {
  if (!visible && previous) {
    void loadActivePersona()
    void loadRecommendations()
  }
})

async function loadRecommendations() {
  if (!props.contactId) return

  loading.value = true
  try {
    const res = await aiApi.generateRecommendations({
      contact_id: props.contactId,
      custom_prompt: customPrompt.value || undefined,
      context_count: 10,
      mode: selectedMode.value,
      candidate_count: 3,
      need_scores: true,
      preview_only: true
    })
    recommendations.value = res.recommendations || []
    recommendationIds.value = res.recommendation_ids || []
    candidates.value = res.candidates || []
  } catch (error) {
    console.error('Generate recommendations error:', error)
    ElMessage.error('生成推荐失败')
  } finally {
    loading.value = false
  }
}

async function runArchive() {
  if (!props.contactId) return

  archiveLoading.value = true
  try {
    const res = await aiApi.incrementalArchive({
      talker_id: props.contactId,
      chunk_size: 100,
      max_chars: 4000
    })
    ElMessage.success(`归档完成：新增 ${res.chunks_created} 个片段，关键词 ${res.keywords_upserted} 个`)
    await loadRecommendations()
  } catch (error: any) {
    console.error('Run archive error:', error)
    ElMessage.error(error?.response?.data?.detail || '归档失败')
  } finally {
    archiveLoading.value = false
  }
}

async function openMemoryDialog() {
  showMemoryDialog.value = true
  if (!props.contactId) return

  memoryLoading.value = true
  try {
    const [memoryRes, keywordRes] = await Promise.all([
      aiApi.getArchiveMemory(props.contactId),
      aiApi.getArchiveKeywords(props.contactId, 20)
    ])
    memoryData.value = memoryRes
    memoryKeywords.value = keywordRes.items || []
  } catch (error: any) {
    console.error('Load memory error:', error)
    memoryData.value = null
    memoryKeywords.value = []
    ElMessage.warning(error?.response?.data?.detail || '暂无归档记忆，请先归档')
  } finally {
    memoryLoading.value = false
  }
}

async function refreshRecommendations() {
  await loadRecommendations()
  ElMessage.success('已刷新推荐')
}

async function loadModeSetting() {
  if (!props.contactId) return
  try {
    const modeRes = await aiApi.getRecommendationMode(props.contactId)
    const mode = modeRes.mode
    if (mode === 'recommend' || mode === 'semi_auto' || mode === 'auto') {
      selectedMode.value = mode
    } else {
      selectedMode.value = 'recommend'
    }
  } catch (error) {
    console.error('Load recommendation mode error:', error)
    selectedMode.value = 'recommend'
  }
}

async function handleModeChange() {
  if (!props.contactId) return
  try {
    await aiApi.setRecommendationMode({
      contact_id: props.contactId,
      mode: selectedMode.value,
      enabled: true
    })
    ElMessage.success('模式已更新')
    await loadRecommendations()
  } catch (error: any) {
    ElMessage.error(error?.response?.data?.detail || '模式更新失败')
  }
}

async function loadActivePersona() {
  try {
    const res = await aiConfigApi.getAIPersonas()
    const all = [...(res.presets || []), ...(res.customs || [])]
    activePersona.value = all.find(item => item.is_active) || null
  } catch (error) {
    console.error('Load active persona error:', error)
    activePersona.value = null
  }
}

function copyRecommendation(text: string, index: number) {
  navigator.clipboard.writeText(text)
    .then(() => {
      ElMessage.success('已复制到剪贴板')
      emit('select', text)
      void reportRecommendationAccepted(index)
    })
    .catch(() => {
      ElMessage.error('复制失败')
    })
}

async function reportRecommendationAccepted(index: number) {
  const recommendationId = recommendationIds.value[index]
  if (!recommendationId) return

  try {
    await aiApi.acceptRecommendation(recommendationId, {
      selected_index: index
    })
  } catch (error) {
    console.error('Accept recommendation error:', error)
  }
}

function showCustomPromptDialog() {
  showCustomPrompt.value = true
}

function applyCustomPrompt() {
  showCustomPrompt.value = false
  void loadRecommendations()
}

function formatScore(value?: number | null) {
  if (value === undefined || value === null) return '-'
  return Number(value).toFixed(2)
}

function formatDateTime(dateStr?: string) {
  if (!dateStr) return '-'
  const date = new Date(dateStr)
  if (Number.isNaN(date.getTime())) return dateStr
  return `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, '0')}-${String(date.getDate()).padStart(2, '0')} ${String(date.getHours()).padStart(2, '0')}:${String(date.getMinutes()).padStart(2, '0')}`
}
</script>

<style scoped>
.ai-recommend-card {
  background: #f8fafc;
  border-radius: 8px;
  padding: 12px;
  border: 1px solid #e2e8f0;
  height: 100%;
  display: flex;
  flex-direction: column;
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 10px;
  flex-shrink: 0;
}

.actions {
  display: flex;
  align-items: center;
  gap: 4px;
}

.title {
  display: flex;
  align-items: center;
  gap: 4px;
  font-size: 13px;
  font-weight: 600;
  color: #409eff;
}

.title .el-icon {
  font-size: 16px;
}

.recommendation-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
  margin-bottom: 10px;
  flex: 1;
  overflow-y: auto;
  min-height: 0;
}

.recommendation-item {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  background: #fff;
  border-radius: 6px;
  padding: 8px 10px;
  box-shadow: 0 1px 3px rgba(0, 0, 0, 0.06);
  transition: all 0.2s;
  cursor: pointer;
}

.recommendation-item:hover {
  box-shadow: 0 2px 6px rgba(64, 158, 255, 0.12);
  transform: translateY(-1px);
}

.rec-content {
  flex: 1;
  display: flex;
  gap: 6px;
  align-items: flex-start;
  min-width: 0;
}

.rec-main {
  flex: 1;
  min-width: 0;
}

.rec-number {
  font-weight: 600;
  color: #409eff;
  font-size: 12px;
  flex-shrink: 0;
  line-height: 1.4;
}

.rec-text {
  color: #303133;
  font-size: 12px;
  line-height: 1.4;
  word-break: break-word;
}

.rec-meta {
  display: flex;
  gap: 8px;
  font-size: 11px;
  color: #909399;
  margin-top: 4px;
  flex-wrap: wrap;
}

.persona-manager {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
  flex-shrink: 0;
}

.persona-info {
  display: flex;
  align-items: center;
  gap: 6px;
}

.persona-actions {
  display: flex;
  align-items: center;
  gap: 2px;
}

.mode-select {
  width: 132px;
}

.label {
  font-size: 11px;
  color: #606266;
  font-weight: 500;
}

.small-empty {
  padding: 10px 0;
}

.small-empty :deep(.el-empty__description) {
  margin-top: 8px;
}

.small-empty :deep(.el-empty__description p) {
  font-size: 12px;
  color: #909399;
}

.memory-wrap {
  min-height: 220px;
}

.memory-meta {
  display: flex;
  flex-wrap: wrap;
  gap: 16px;
  font-size: 12px;
  color: #606266;
  margin-bottom: 12px;
}

.memory-section {
  margin-bottom: 12px;
}

.section-title {
  font-size: 13px;
  font-weight: 600;
  color: #303133;
  margin-bottom: 8px;
}

.topic-tag {
  margin-right: 6px;
  margin-bottom: 6px;
}

.highlight-item {
  font-size: 12px;
  color: #606266;
  line-height: 1.6;
  margin-bottom: 4px;
}
</style>
