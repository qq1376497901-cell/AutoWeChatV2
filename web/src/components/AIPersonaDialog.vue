<template>
  <el-dialog
    :model-value="visible"
    title="人格管理"
    width="800px"
    @close="handleClose"
    destroy-on-close
  >
    <el-tabs v-model="activeTab">
      <!-- 预设人格 -->
      <el-tab-pane label="预设人格" name="presets">
        <div class="persona-grid">
          <div
            v-for="persona in presets"
            :key="persona.id"
            class="persona-card"
            :class="{ active: persona.is_active }"
          >
            <div class="persona-icon">{{ persona.icon }}</div>
            <div class="persona-name">{{ persona.name }}</div>
            <div class="persona-desc">{{ persona.description }}</div>
            <div class="persona-actions">
              <el-button
                v-if="!persona.is_active"
                type="primary"
                size="small"
                @click="activatePersona(persona.id)"
              >
                使用
              </el-button>
              <el-tag v-else type="success" size="small">使用中</el-tag>
              <el-button size="small" text @click="previewPersona(persona)">
                预览
              </el-button>
            </div>
          </div>
        </div>
      </el-tab-pane>

      <!-- 自定义人格 -->
      <el-tab-pane label="自定义人格" name="customs">
        <div class="custom-header">
          <el-button type="primary" @click="openCreateDialog">
            <el-icon><Plus /></el-icon>
            创建自定义人格
          </el-button>
        </div>

        <div class="persona-list" v-if="customs.length > 0">
          <div
            v-for="persona in customs"
            :key="persona.id"
            class="persona-item"
            :class="{ active: persona.is_active }"
          >
            <div class="persona-info">
              <span class="persona-icon-small">{{ persona.icon }}</span>
              <div class="persona-details">
                <div class="persona-name">{{ persona.name }}</div>
                <div class="persona-desc">{{ persona.description }}</div>
              </div>
            </div>
            <div class="persona-actions">
              <el-button
                v-if="!persona.is_active"
                size="small"
                @click="activatePersona(persona.id)"
              >
                使用
              </el-button>
              <el-tag v-else type="success" size="small">使用中</el-tag>
              <el-button size="small" text @click="openEditDialog(persona)">编辑</el-button>
              <el-button size="small" text type="danger" @click="deletePersona(persona)">删除</el-button>
            </div>
          </div>
        </div>
        <el-empty v-else description="暂无自定义人格" />
      </el-tab-pane>

      <el-tab-pane label="人格训练" name="training">
        <div class="train-panel">
          <el-form label-width="100px">
            <el-form-item label="目标人格" required>
              <el-select v-model="trainForm.persona_id" placeholder="请选择要训练的人格" style="width: 100%">
                <el-option
                  v-for="item in allPersonas"
                  :key="item.id"
                  :label="`${item.icon} ${item.name}`"
                  :value="item.id"
                />
              </el-select>
            </el-form-item>
            <el-form-item label="联系人ID">
              <el-input-number v-model="trainForm.contact_id" :min="1" :precision="0" :step="1" />
              <span class="tip-text">留空表示全局训练</span>
            </el-form-item>
            <el-form-item label="时间范围">
              <el-select v-model="trainForm.scope" style="width: 100%">
                <el-option label="最近30天" value="recent_30d" />
                <el-option label="最近90天" value="recent_90d" />
                <el-option label="全部历史" value="all" />
              </el-select>
            </el-form-item>
            <el-form-item label="最大样本数">
              <el-input-number v-model="trainForm.max_messages" :min="100" :max="20000" :step="100" />
            </el-form-item>
          </el-form>

          <div class="train-actions">
            <el-button type="primary" :loading="trainingLoading" @click="runTraining">开始训练</el-button>
            <el-button :loading="profileLoading" @click="loadProfile">查看画像</el-button>
            <el-button type="danger" plain :loading="profileLoading" @click="clearProfile">清理画像</el-button>
          </div>

          <div class="train-result" v-if="trainResult">
            <el-alert
              type="success"
              :closable="false"
              :title="`训练完成：样本 ${trainResult.processed_messages} 条，版本 v${trainResult.profile_version}`"
            />
          </div>

          <div class="profile-preview" v-if="profileData">
            <div class="profile-line">
              <span>版本：v{{ profileData.profile_version }}</span>
              <span>样本：{{ profileData.source_message_count }} 条</span>
              <span>对话对：{{ profileData.sample_pairs }} 对</span>
              <span>更新时间：{{ formatDateTime(profileData.updated_at) }}</span>
            </div>
            <div class="profile-line" v-if="profileView.tone">
              语气：{{ profileView.tone }}
            </div>
            <div class="profile-line" v-if="profileView.avgLength !== null">
              平均长度：{{ profileView.avgLength }}
            </div>
            <div class="profile-tags" v-if="profileView.openingPhrases.length">
              <span class="tag-title">高频开场：</span>
              <el-tag v-for="item in profileView.openingPhrases" :key="item" size="small">{{ item }}</el-tag>
            </div>
            <div class="profile-tags" v-if="profileView.endingPhrases.length">
              <span class="tag-title">高频结尾：</span>
              <el-tag v-for="item in profileView.endingPhrases" :key="item" size="small" type="success">{{ item }}</el-tag>
            </div>
            <div class="profile-tags" v-if="profileView.commonPhrases.length">
              <span class="tag-title">常用短语：</span>
              <el-tag v-for="item in profileView.commonPhrases" :key="item" size="small" type="warning">{{ item }}</el-tag>
            </div>
            <div class="profile-tags" v-if="profileView.ongoingTopics.length">
              <span class="tag-title">持续话题：</span>
              <el-tag v-for="item in profileView.ongoingTopics" :key="item" size="small" type="info">{{ item }}</el-tag>
            </div>
            <div class="profile-tags" v-if="profileView.preferences.length">
              <span class="tag-title">偏好：</span>
              <el-tag v-for="item in profileView.preferences" :key="item" size="small" type="danger">{{ item }}</el-tag>
            </div>
            <div class="profile-tags" v-if="profileView.corrections.length">
              <span class="tag-title">纠偏规则：</span>
              <el-tag v-for="item in profileView.corrections" :key="item" size="small">{{ item }}</el-tag>
            </div>
            <div class="profile-tags" v-if="profileView.conflictCandidates.length">
              <span class="tag-title">潜在冲突：</span>
              <el-tag v-for="item in profileView.conflictCandidates" :key="item" size="small" type="danger">{{ item }}</el-tag>
            </div>
            <div class="profile-empty" v-if="!hasProfileHighlights">
              当前画像为结构化数据，未提取到可视化摘要字段，可展开下方 JSON 查看完整内容。
            </div>
            <el-collapse class="profile-raw">
              <el-collapse-item title="查看原始画像 JSON" name="raw-json">
                <pre class="profile-json">{{ profileJson }}</pre>
              </el-collapse-item>
            </el-collapse>
            <div class="profile-line" v-if="profileView.evidenceLastMessageId !== null">
              增量边界消息ID：{{ profileView.evidenceLastMessageId }}
            </div>
          </div>
        </div>
      </el-tab-pane>
    </el-tabs>

    <!-- 创建/编辑人格弹窗 -->
    <el-dialog
      v-model="showEditDialog"
      :title="editingPersona ? '编辑人格' : '创建人格'"
      width="500px"
      append-to-body
    >
      <el-form :model="personaForm" label-width="80px">
        <el-form-item label="名称" required>
          <el-input v-model="personaForm.name" placeholder="如: 客服专员" />
        </el-form-item>
        <el-form-item label="图标">
          <el-input v-model="personaForm.icon" placeholder="输入emoji" style="width: 100px" />
        </el-form-item>
        <el-form-item label="描述" required>
          <el-input
            v-model="personaForm.description"
            type="textarea"
            :rows="2"
            placeholder="描述这个人格的特点..."
          />
        </el-form-item>
        <el-form-item label="语气示例">
          <el-input
            v-model="personaForm.tone_examples_text"
            type="textarea"
            :rows="3"
            placeholder="每行一个示例，如：&#10;您好，很高兴为您服务！&#10;感谢您的反馈，我们会尽快处理。"
          />
        </el-form-item>
        <el-form-item label="应该做">
          <el-input
            v-model="personaForm.do_list_text"
            type="textarea"
            :rows="2"
            placeholder="每行一条，如：&#10;保持专业态度&#10;主动询问是否需要帮助"
          />
        </el-form-item>
        <el-form-item label="不应该做">
          <el-input
            v-model="personaForm.dont_list_text"
            type="textarea"
            :rows="2"
            placeholder="每行一条"
          />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="showEditDialog = false">取消</el-button>
        <el-button type="primary" @click="savePersona" :loading="saving">保存</el-button>
      </template>
    </el-dialog>

    <!-- 预览弹窗 -->
    <el-dialog v-model="showPreview" title="人格详情" width="450px" append-to-body>
      <div class="persona-preview" v-if="previewingPersona">
        <div class="preview-header">
          <span class="preview-icon">{{ previewingPersona.icon }}</span>
          <span class="preview-name">{{ previewingPersona.name }}</span>
        </div>
        <el-divider />
        <p class="preview-desc">{{ previewingPersona.description }}</p>
        <template v-if="previewingPersona.tone_examples?.length">
          <h4>语气示例</h4>
          <ul class="preview-list">
            <li v-for="(item, i) in previewingPersona.tone_examples" :key="i">{{ item }}</li>
          </ul>
        </template>
        <template v-if="previewingPersona.do_list?.length">
          <h4>应该做</h4>
          <ul class="preview-list do">
            <li v-for="(item, i) in previewingPersona.do_list" :key="i">✓ {{ item }}</li>
          </ul>
        </template>
        <template v-if="previewingPersona.dont_list?.length">
          <h4>不应该做</h4>
          <ul class="preview-list dont">
            <li v-for="(item, i) in previewingPersona.dont_list" :key="i">✗ {{ item }}</li>
          </ul>
        </template>
      </div>
    </el-dialog>

    <template #footer>
      <el-button @click="handleClose">关闭</el-button>
    </template>
  </el-dialog>
</template>

<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Plus } from '@element-plus/icons-vue'
import * as aiConfigApi from '@/api/aiConfig'

const props = defineProps<{
  visible: boolean
}>()

const emit = defineEmits<{
  (e: 'update:visible', value: boolean): void
}>()

const activeTab = ref('presets')
const presets = ref<aiConfigApi.AIPersona[]>([])
const customs = ref<aiConfigApi.AIPersona[]>([])
const showEditDialog = ref(false)
const showPreview = ref(false)
const editingPersona = ref<aiConfigApi.AIPersona | null>(null)
const previewingPersona = ref<aiConfigApi.AIPersona | null>(null)
const saving = ref(false)
const trainingLoading = ref(false)
const profileLoading = ref(false)
const trainResult = ref<aiConfigApi.AIPersonaTrainResponse | null>(null)
const profileData = ref<aiConfigApi.AIPersonaProfile | null>(null)

const personaForm = ref({
  name: '',
  icon: '🎯',
  description: '',
  tone_examples_text: '',
  do_list_text: '',
  dont_list_text: ''
})

const trainForm = ref({
  persona_id: undefined as number | undefined,
  contact_id: undefined as number | undefined,
  scope: 'recent_90d',
  max_messages: 5000
})

const allPersonas = computed(() => [...presets.value, ...customs.value])
const profileView = computed(() => {
  const summary = profileData.value?.summary || {}
  const personaLayers = isRecord(summary.persona_layers) ? summary.persona_layers : {}
  const styleLayer = isRecord(personaLayers.layer2_style) ? personaLayers.layer2_style : {}
  const memoryProfile = isRecord(summary.memory_profile) ? summary.memory_profile : {}
  const legacy = isRecord(summary.legacy) ? summary.legacy : {}
  const evidence = isRecord(summary.evidence) ? summary.evidence : {}

  const corrections = toStringList(summary.corrections, 8).concat(
    (Array.isArray(summary.corrections) ? summary.corrections : [])
      .map(item => {
        if (!isRecord(item)) return ''
        const text = String(item.new_value ?? item.instruction ?? '').trim()
        if (text) return text
        const field = String(item.field_path ?? '').trim()
        return field ? `${field} 已修正` : ''
      })
      .filter(Boolean)
      .slice(0, 8)
  )

  return {
    tone: pickText(styleLayer.tone, summary.tone, legacy.tone),
    avgLength: pickNumber(styleLayer.avg_length, summary.avg_length, legacy.avg_length),
    openingPhrases: toStringList(styleLayer.opening_phrases, 8).length
      ? toStringList(styleLayer.opening_phrases, 8)
      : toStringList(summary.opening_phrases, 8),
    endingPhrases: toStringList(styleLayer.ending_phrases, 8).length
      ? toStringList(styleLayer.ending_phrases, 8)
      : toStringList(summary.ending_phrases, 8),
    commonPhrases: toStringList(styleLayer.common_phrases, 10),
    ongoingTopics: toStringList(memoryProfile.ongoing_topics, 10),
    preferences: toStringList(memoryProfile.preferences, 10),
    corrections: Array.from(new Set(corrections)),
    conflictCandidates: toStringList(summary.conflict_candidates, 10),
    evidenceLastMessageId: pickNumber(evidence.last_message_id)
  }
})

const hasProfileHighlights = computed(() => {
  const view = profileView.value
  return Boolean(
    view.tone ||
      view.avgLength !== null ||
      view.openingPhrases.length ||
      view.endingPhrases.length ||
      view.commonPhrases.length ||
      view.ongoingTopics.length ||
      view.preferences.length ||
      view.corrections.length ||
      view.conflictCandidates.length
  )
})

const profileJson = computed(() => {
  const summary = profileData.value?.summary
  if (!summary) return '{}'
  try {
    return JSON.stringify(summary, null, 2)
  } catch {
    return String(summary)
  }
})

function isRecord(value: any): value is Record<string, any> {
  return value !== null && typeof value === 'object' && !Array.isArray(value)
}

function toStringList(value: any, limit = 10): string[] {
  if (!Array.isArray(value)) return []
  const items = value.map(item => String(item).trim()).filter(Boolean)
  return Array.from(new Set(items)).slice(0, limit)
}

function pickText(...values: any[]): string {
  for (const value of values) {
    const text = String(value ?? '').trim()
    if (text) return text
  }
  return ''
}

function pickNumber(...values: any[]): number | null {
  for (const value of values) {
    const num = Number(value)
    if (Number.isFinite(num)) return num
  }
  return null
}

function formatDateTime(value?: string): string {
  if (!value) return '-'
  return value.replace('T', ' ').replace('Z', '')
}

async function loadPersonas() {
  try {
    const res = await aiConfigApi.getAIPersonas()
    presets.value = res.presets || []
    customs.value = res.customs || []
    if (!trainForm.value.persona_id) {
      const active = [...(res.presets || []), ...(res.customs || [])].find(item => item.is_active)
      trainForm.value.persona_id = active?.id || (res.presets?.[0]?.id ?? res.customs?.[0]?.id)
    }
  } catch (error) {
    console.error('Load personas error:', error)
  }
}

async function activatePersona(id: number) {
  try {
    await aiConfigApi.activateAIPersona(id)
    ElMessage.success('已切换人格')
    await loadPersonas()
  } catch (error: any) {
    ElMessage.error(error.response?.data?.detail || '切换失败')
  }
}

function previewPersona(persona: aiConfigApi.AIPersona) {
  previewingPersona.value = persona
  showPreview.value = true
}

function openCreateDialog() {
  editingPersona.value = null
  personaForm.value = {
    name: '',
    icon: '🎯',
    description: '',
    tone_examples_text: '',
    do_list_text: '',
    dont_list_text: ''
  }
  showEditDialog.value = true
}

function openEditDialog(persona: aiConfigApi.AIPersona) {
  editingPersona.value = persona
  personaForm.value = {
    name: persona.name,
    icon: persona.icon || '🎯',
    description: persona.description,
    tone_examples_text: persona.tone_examples?.join('\n') || '',
    do_list_text: persona.do_list?.join('\n') || '',
    dont_list_text: persona.dont_list?.join('\n') || ''
  }
  showEditDialog.value = true
}

async function savePersona() {
  if (!personaForm.value.name || !personaForm.value.description) {
    ElMessage.warning('请填写名称和描述')
    return
  }

  saving.value = true
  try {
    const data: aiConfigApi.AIPersonaCreate | aiConfigApi.AIPersonaUpdate = {
      name: personaForm.value.name,
      icon: personaForm.value.icon,
      description: personaForm.value.description,
      tone_examples: personaForm.value.tone_examples_text.split('\n').filter(Boolean),
      do_list: personaForm.value.do_list_text.split('\n').filter(Boolean),
      dont_list: personaForm.value.dont_list_text.split('\n').filter(Boolean)
    }

    if (editingPersona.value) {
      await aiConfigApi.updateAIPersona(editingPersona.value.id, data)
      ElMessage.success('更新成功')
    } else {
      await aiConfigApi.createAIPersona(data as aiConfigApi.AIPersonaCreate)
      ElMessage.success('创建成功')
    }

    showEditDialog.value = false
    await loadPersonas()
  } catch (error: any) {
    ElMessage.error(error.response?.data?.detail || '保存失败')
  } finally {
    saving.value = false
  }
}

async function deletePersona(persona: aiConfigApi.AIPersona) {
  try {
    await ElMessageBox.confirm(`确定要删除人格 "${persona.name}" 吗？`, '确认删除', { type: 'warning' })
    await aiConfigApi.deleteAIPersona(persona.id)
    ElMessage.success('删除成功')
    await loadPersonas()
  } catch (error: any) {
    if (error !== 'cancel') {
      ElMessage.error(error.response?.data?.detail || '删除失败')
    }
  }
}

async function runTraining() {
  if (!trainForm.value.persona_id) {
    ElMessage.warning('请先选择目标人格')
    return
  }

  trainingLoading.value = true
  try {
    trainResult.value = await aiConfigApi.trainAIPersona(trainForm.value.persona_id, {
      contact_id: trainForm.value.contact_id,
      scope: trainForm.value.scope,
      max_messages: trainForm.value.max_messages,
      rebuild: true
    })
    ElMessage.success('人格训练完成')
    await loadProfile()
  } catch (error: any) {
    ElMessage.error(error.response?.data?.detail || '人格训练失败')
  } finally {
    trainingLoading.value = false
  }
}

async function loadProfile() {
  if (!trainForm.value.persona_id) {
    ElMessage.warning('请先选择目标人格')
    return
  }

  profileLoading.value = true
  try {
    profileData.value = await aiConfigApi.getAIPersonaProfile(trainForm.value.persona_id, trainForm.value.contact_id)
  } catch (error: any) {
    profileData.value = null
    ElMessage.warning(error.response?.data?.detail || '暂无训练画像')
  } finally {
    profileLoading.value = false
  }
}

async function clearProfile() {
  if (!trainForm.value.persona_id) {
    ElMessage.warning('请先选择目标人格')
    return
  }
  profileLoading.value = true
  try {
    const res = await aiConfigApi.deleteAIPersonaProfile(trainForm.value.persona_id, trainForm.value.contact_id)
    profileData.value = null
    ElMessage.success(`已清理画像 ${res.deleted_count} 条`)
  } catch (error: any) {
    ElMessage.error(error.response?.data?.detail || '清理画像失败')
  } finally {
    profileLoading.value = false
  }
}

function handleClose() {
  emit('update:visible', false)
}

watch(() => props.visible, (val) => {
  if (val) {
    loadPersonas()
  }
})

onMounted(() => {
  if (props.visible) {
    loadPersonas()
  }
})
</script>

<style scoped>
.persona-grid {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 16px;
}

.persona-card {
  background: #f5f7fa;
  border-radius: 8px;
  padding: 16px;
  text-align: center;
  border: 2px solid transparent;
  transition: all 0.3s;
}

.persona-card:hover {
  border-color: #409eff;
}

.persona-card.active {
  border-color: #67c23a;
  background: #f0f9eb;
}

.persona-icon {
  font-size: 32px;
  margin-bottom: 8px;
}

.persona-name {
  font-weight: 600;
  margin-bottom: 4px;
}

.persona-desc {
  font-size: 12px;
  color: #909399;
  margin-bottom: 12px;
}

.persona-actions {
  display: flex;
  justify-content: center;
  gap: 8px;
}

.custom-header {
  margin-bottom: 16px;
}

.persona-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.persona-item {
  display: flex;
  justify-content: space-between;
  align-items: center;
  background: #f5f7fa;
  border-radius: 8px;
  padding: 12px 16px;
}

.persona-item.active {
  background: #f0f9eb;
  border: 1px solid #67c23a;
}

.persona-info {
  display: flex;
  align-items: center;
  gap: 12px;
}

.persona-icon-small {
  font-size: 24px;
}

.persona-details .persona-name {
  font-weight: 600;
}

.persona-details .persona-desc {
  font-size: 12px;
  color: #909399;
  margin: 0;
}

.persona-preview .preview-header {
  display: flex;
  align-items: center;
  gap: 12px;
}

.preview-icon {
  font-size: 32px;
}

.preview-name {
  font-size: 18px;
  font-weight: 600;
}

.preview-desc {
  color: #606266;
  line-height: 1.6;
}

.preview-list {
  padding-left: 20px;
  margin: 8px 0;
}

.preview-list li {
  margin: 4px 0;
  color: #606266;
}

.preview-list.do li {
  color: #67c23a;
}

.preview-list.dont li {
  color: #f56c6c;
}

h4 {
  margin: 16px 0 8px;
  font-size: 14px;
  color: #303133;
}

.train-panel {
  padding: 4px 2px;
}

.train-actions {
  display: flex;
  gap: 8px;
  margin: 8px 0 12px;
}

.train-result {
  margin-bottom: 12px;
}

.profile-preview {
  background: #f8fafc;
  border: 1px solid #e5e7eb;
  border-radius: 8px;
  padding: 10px 12px;
}

.profile-line {
  font-size: 12px;
  color: #606266;
  margin-bottom: 6px;
  display: flex;
  gap: 12px;
  flex-wrap: wrap;
}

.profile-tags {
  display: flex;
  align-items: center;
  gap: 6px;
  margin-top: 6px;
  flex-wrap: wrap;
}

.profile-empty {
  margin-top: 8px;
  font-size: 12px;
  color: #909399;
}

.profile-raw {
  margin-top: 8px;
}

.profile-json {
  margin: 0;
  max-height: 280px;
  overflow: auto;
  background: #0f172a;
  color: #e2e8f0;
  border-radius: 6px;
  padding: 10px;
  font-size: 12px;
  line-height: 1.45;
}

.tag-title {
  font-size: 12px;
  color: #606266;
}

.tip-text {
  margin-left: 8px;
  font-size: 12px;
  color: #909399;
}
</style>
