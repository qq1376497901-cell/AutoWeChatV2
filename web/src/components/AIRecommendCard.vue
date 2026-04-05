<template>
  <div class="ai-recommend-card">
    <div class="card-header">
      <span class="title">
        <el-icon><MagicStick /></el-icon>
        AI 回复推荐
      </span>
      <div class="actions">
        <el-button text @click="refreshRecommendations" :loading="loading">
          <el-icon><Refresh /></el-icon>
          换一批
        </el-button>
      </div>
    </div>

    <div class="recommendation-list" v-loading="loading">
      <div
        v-for="(rec, index) in recommendations"
        :key="index"
        class="recommendation-item"
      >
        <div class="rec-content">
          <span class="rec-number">{{ index + 1 }}.</span>
          <span class="rec-text">{{ rec }}</span>
        </div>
        <el-tooltip content="复制" placement="top">
          <el-button text @click="copyRecommendation(rec)">
            <el-icon><DocumentCopy /></el-icon>
          </el-button>
        </el-tooltip>
      </div>
      <el-empty v-if="recommendations.length === 0 && !loading" description="暂无推荐" :image-size="60" class="small-empty" />
    </div>

    <div class="style-selector">
      <span class="label">回复风格:</span>
      <el-radio-group v-model="selectedStyle" size="small" @change="handleStyleChange">
        <el-radio-button value="formal">正式</el-radio-button>
        <el-radio-button value="friendly">友好</el-radio-button>
        <el-radio-button value="concise">简洁</el-radio-button>
        <el-radio-button value="humorous">幽默</el-radio-button>
      </el-radio-group>
      <el-button text size="small" @click="showCustomPromptDialog">
        自定义...
      </el-button>
    </div>

    <!-- 自定义提示词对话框 -->
    <el-dialog v-model="showCustomPrompt" title="自定义回复风格" width="450px">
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
  </div>
</template>

<script setup lang="ts">
import { ref, watch } from 'vue'
import { ElMessage } from 'element-plus'
import { MagicStick, Refresh, DocumentCopy } from '@element-plus/icons-vue'
import * as aiApi from '@/api/ai'

const props = defineProps<{
  contactId: number
}>()

const emit = defineEmits<{
  (e: 'select', text: string): void
}>()

const loading = ref(false)
const recommendations = ref<string[]>([])
const selectedStyle = ref<'formal' | 'friendly' | 'concise' | 'humorous'>('friendly')
const showCustomPrompt = ref(false)
const customPrompt = ref('')

// 初始化时加载推荐
watch(() => props.contactId, (newId) => {
  if (newId) {
    loadRecommendations()
  }
}, { immediate: true })

async function loadRecommendations() {
  if (!props.contactId) return

  loading.value = true
  try {
    const res = await aiApi.generateRecommendations({
      contact_id: props.contactId,
      style: selectedStyle.value,
      custom_prompt: customPrompt.value || undefined,
      context_count: 10
    })
    recommendations.value = res.recommendations
  } catch (error) {
    console.error('Generate recommendations error:', error)
    ElMessage.error('生成推荐失败')
  } finally {
    loading.value = false
  }
}

async function refreshRecommendations() {
  await loadRecommendations()
  ElMessage.success('已刷新推荐')
}

function handleStyleChange() {
  customPrompt.value = ''
  loadRecommendations()
}

function copyRecommendation(text: string) {
  navigator.clipboard.writeText(text)
    .then(() => {
      ElMessage.success('已复制到剪贴板')
      emit('select', text)
    })
    .catch(() => {
      ElMessage.error('复制失败')
    })
}

function showCustomPromptDialog() {
  showCustomPrompt.value = true
}

function applyCustomPrompt() {
  showCustomPrompt.value = false
  loadRecommendations()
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

.rec-number {
  font-weight: 600;
  color: #409eff;
  font-size: 12px;
  flex-shrink: 0;
  line-height: 1.4;
}

.rec-text {
  flex: 1;
  color: #303133;
  font-size: 12px;
  line-height: 1.4;
  word-break: break-word;
}

.style-selector {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
  flex-shrink: 0;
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
</style>
