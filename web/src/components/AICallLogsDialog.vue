<template>
  <el-dialog
    :model-value="visible"
    title="AI 调用记录"
    width="1100px"
    @close="handleClose"
    destroy-on-close
  >
    <div class="filters">
      <el-select v-model="filters.scene" clearable placeholder="场景" style="width: 140px">
        <el-option label="推荐回复" value="recommendations" />
        <el-option label="聊天归档" value="archive" />
        <el-option label="测试连接" value="config_test" />
        <el-option label="拉取模型" value="fetch_models" />
      </el-select>

      <el-select v-model="filters.success" placeholder="结果" style="width: 120px">
        <el-option label="全部结果" value="" />
        <el-option label="成功" value="true" />
        <el-option label="失败" value="false" />
      </el-select>

      <el-select v-model="filters.provider" clearable placeholder="服务商" style="width: 130px">
        <el-option v-for="item in providerOptions" :key="item" :label="item" :value="item" />
      </el-select>

      <el-select v-model="filters.config_id" clearable placeholder="配置" style="width: 180px">
        <el-option
          v-for="item in configOptions"
          :key="item.id"
          :label="`${item.name} (#${item.id})`"
          :value="item.id"
        />
      </el-select>

      <el-date-picker
        v-model="filters.time_range"
        type="datetimerange"
        range-separator="到"
        start-placeholder="开始时间"
        end-placeholder="结束时间"
        style="width: 320px"
      />

      <el-input
        v-model="filters.keyword"
        placeholder="关键字（URL/模型/错误）"
        clearable
        style="width: 240px"
        @keyup.enter="loadLogs(true)"
      />
    </div>

    <div class="toolbar">
      <div class="left">
        <el-button type="primary" @click="loadLogs(true)" :loading="loading">查询</el-button>
        <el-button @click="resetFilters">重置</el-button>
      </div>
      <div class="right">
        <el-switch v-model="autoRefresh" inline-prompt active-text="自动刷新" inactive-text="手动" />
        <el-button type="danger" plain @click="clearLogs" :loading="clearing">清理日志</el-button>
      </div>
    </div>

    <el-table
      :data="logs"
      v-loading="loading"
      height="420"
      empty-text="暂无调用记录"
      @row-click="openDetail"
    >
      <el-table-column label="时间" min-width="170">
        <template #default="{ row }">
          {{ formatTime(row.created_at) }}
        </template>
      </el-table-column>

      <el-table-column label="场景" width="120">
        <template #default="{ row }">
          <el-tag size="small" effect="plain">{{ sceneLabel(row.scene) }}</el-tag>
        </template>
      </el-table-column>

      <el-table-column label="模型" min-width="180">
        <template #default="{ row }">
          {{ row.model || '-' }}
        </template>
      </el-table-column>

      <el-table-column label="URL" min-width="220" show-overflow-tooltip prop="url" />

      <el-table-column label="Attempt" width="110">
        <template #default="{ row }">
          {{ row.attempt_label }}#{{ row.attempt_index }}
        </template>
      </el-table-column>

      <el-table-column label="状态码" width="90" align="center">
        <template #default="{ row }">
          {{ row.response_status_code ?? '-' }}
        </template>
      </el-table-column>

      <el-table-column label="结果" width="90">
        <template #default="{ row }">
          <el-tag :type="row.success ? 'success' : 'danger'" size="small">
            {{ row.success ? '成功' : '失败' }}
          </el-tag>
        </template>
      </el-table-column>

      <el-table-column label="耗时" width="90" align="right">
        <template #default="{ row }">
          {{ row.duration_ms ?? 0 }}ms
        </template>
      </el-table-column>

      <el-table-column label="错误摘要" min-width="200" show-overflow-tooltip>
        <template #default="{ row }">
          {{ row.error_message || '-' }}
        </template>
      </el-table-column>
    </el-table>

    <div class="pager">
      <el-pagination
        v-model:current-page="page"
        v-model:page-size="pageSize"
        layout="total, sizes, prev, pager, next"
        :page-sizes="[20, 50, 100]"
        :total="total"
        @current-change="loadLogs"
        @size-change="loadLogs(true)"
      />
    </div>

    <el-drawer v-model="showDetail" title="调用记录详情" size="55%">
      <el-skeleton :loading="detailLoading" animated :rows="10">
        <div v-if="detail" class="detail-wrap">
          <div class="meta">
            <div><strong>ID:</strong> {{ detail.id }}</div>
            <div><strong>Trace:</strong> {{ detail.trace_id }}</div>
            <div><strong>场景:</strong> {{ sceneLabel(detail.scene) }}</div>
            <div><strong>URL:</strong> {{ detail.url }}</div>
            <div><strong>耗时:</strong> {{ detail.duration_ms ?? 0 }}ms</div>
          </div>

          <div class="block">
            <div class="block-head">
              <span>Request Headers</span>
              <el-button text @click="copyText(formatJson(detail.request_headers_json))">复制</el-button>
            </div>
            <pre>{{ formatJson(detail.request_headers_json) }}</pre>
          </div>

          <div class="block">
            <div class="block-head">
              <span>Request Body</span>
              <el-button text @click="copyText(formatJson(detail.request_body_json))">复制</el-button>
            </div>
            <pre>{{ formatJson(detail.request_body_json) }}</pre>
          </div>

          <div class="block">
            <div class="block-head">
              <span>Response Headers</span>
              <el-button text @click="copyText(formatJson(detail.response_headers_json))">复制</el-button>
            </div>
            <pre>{{ formatJson(detail.response_headers_json) }}</pre>
          </div>

          <div class="block">
            <div class="block-head">
              <span>Response Body</span>
              <el-button text @click="copyText(detail.response_body_text || '')">复制</el-button>
            </div>
            <pre>{{ detail.response_body_text || '-' }}</pre>
          </div>
        </div>
      </el-skeleton>
    </el-drawer>

    <template #footer>
      <el-button @click="handleClose">关闭</el-button>
    </template>
  </el-dialog>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, reactive, ref, watch } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import * as aiConfigApi from '@/api/aiConfig'

const props = defineProps<{
  visible: boolean
}>()

const emit = defineEmits<{
  (e: 'update:visible', value: boolean): void
}>()

const loading = ref(false)
const clearing = ref(false)
const detailLoading = ref(false)
const logs = ref<aiConfigApi.AICallLogItem[]>([])
const detail = ref<aiConfigApi.AICallLogDetail | null>(null)
const showDetail = ref(false)
const total = ref(0)
const page = ref(1)
const pageSize = ref(20)
const autoRefresh = ref(false)
const configOptions = ref<aiConfigApi.AIConfig[]>([])

const filters = reactive<{
  scene: string
  success: '' | 'true' | 'false'
  provider: string
  config_id?: number
  keyword: string
  time_range: [Date, Date] | []
}>({
  scene: '',
  success: '',
  provider: '',
  config_id: undefined,
  keyword: '',
  time_range: []
})

let timer: number | null = null

const providerOptions = computed(() => {
  const providers = logs.value.map(item => item.provider || '').filter(Boolean)
  return Array.from(new Set(providers)).sort()
})

function sceneLabel(scene: string): string {
  const map: Record<string, string> = {
    recommendations: '推荐回复',
    archive: '聊天归档',
    config_test: '测试连接',
    fetch_models: '拉取模型'
  }
  return map[scene] || scene
}

function formatTime(value: string): string {
  if (!value) return '-'
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return value
  return `${date.toLocaleDateString()} ${date.toLocaleTimeString()}`
}

function formatJson(value: unknown): string {
  if (value === null || value === undefined) return '-'
  try {
    return JSON.stringify(value, null, 2)
  } catch (error) {
    return String(value)
  }
}

async function copyText(text: string) {
  if (!text || text === '-') {
    ElMessage.warning('没有可复制内容')
    return
  }
  try {
    await navigator.clipboard.writeText(text)
    ElMessage.success('已复制')
  } catch (error) {
    ElMessage.error('复制失败')
  }
}

async function loadConfigs() {
  try {
    const res = await aiConfigApi.getAIConfigs()
    configOptions.value = res.items || []
  } catch {
    configOptions.value = []
  }
}

async function loadLogs(resetPage: boolean = false) {
  if (resetPage) page.value = 1
  loading.value = true
  try {
    const params: aiConfigApi.AICallLogQuery = {
      page: page.value,
      page_size: pageSize.value
    }
    if (filters.scene) params.scene = filters.scene
    if (filters.success) params.success = filters.success === 'true'
    if (filters.provider) params.provider = filters.provider
    if (filters.config_id !== undefined) params.config_id = filters.config_id
    if (filters.keyword.trim()) params.keyword = filters.keyword.trim()
    if (filters.time_range.length === 2) {
      params.time_from = filters.time_range[0].toISOString()
      params.time_to = filters.time_range[1].toISOString()
    }

    const res = await aiConfigApi.getAICallLogs(params)
    logs.value = res.items || []
    total.value = res.total || 0
  } catch (error: any) {
    ElMessage.error(error.response?.data?.detail || '加载调用记录失败')
  } finally {
    loading.value = false
  }
}

function resetFilters() {
  filters.scene = ''
  filters.success = ''
  filters.provider = ''
  filters.config_id = undefined
  filters.keyword = ''
  filters.time_range = []
  loadLogs(true)
}

async function openDetail(row: aiConfigApi.AICallLogItem) {
  detailLoading.value = true
  showDetail.value = true
  detail.value = null
  try {
    detail.value = await aiConfigApi.getAICallLogDetail(row.id)
  } catch (error: any) {
    ElMessage.error(error.response?.data?.detail || '加载详情失败')
    showDetail.value = false
  } finally {
    detailLoading.value = false
  }
}

async function clearLogs() {
  try {
    await ElMessageBox.confirm('确认清理当前调用记录吗？', '提示', { type: 'warning' })
  } catch {
    return
  }

  clearing.value = true
  try {
    const res = await aiConfigApi.clearAICallLogs({ all: true })
    ElMessage.success(`已清理 ${res.deleted_count} 条记录`)
    await loadLogs(true)
  } catch (error: any) {
    ElMessage.error(error.response?.data?.detail || '清理失败')
  } finally {
    clearing.value = false
  }
}

function startAutoRefresh() {
  stopAutoRefresh()
  timer = window.setInterval(() => {
    loadLogs()
  }, 3000)
}

function stopAutoRefresh() {
  if (timer !== null) {
    window.clearInterval(timer)
    timer = null
  }
}

function handleClose() {
  showDetail.value = false
  stopAutoRefresh()
  emit('update:visible', false)
}

watch(
  () => props.visible,
  async (val) => {
    if (!val) {
      stopAutoRefresh()
      return
    }
    await loadConfigs()
    await loadLogs(true)
    if (autoRefresh.value) startAutoRefresh()
  },
  { immediate: true }
)

watch(autoRefresh, (val) => {
  if (!props.visible) return
  if (val) {
    startAutoRefresh()
  } else {
    stopAutoRefresh()
  }
})

onBeforeUnmount(() => {
  stopAutoRefresh()
})
</script>

<style scoped>
.filters {
  display: flex;
  gap: 10px;
  flex-wrap: wrap;
  margin-bottom: 12px;
}

.toolbar {
  display: flex;
  justify-content: space-between;
  margin-bottom: 12px;
}

.toolbar .left,
.toolbar .right {
  display: flex;
  gap: 10px;
  align-items: center;
}

.pager {
  margin-top: 12px;
  display: flex;
  justify-content: flex-end;
}

.detail-wrap {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.meta {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 8px;
  font-size: 13px;
  color: #606266;
}

.block {
  border: 1px solid #ebeef5;
  border-radius: 8px;
  overflow: hidden;
}

.block-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 8px 10px;
  border-bottom: 1px solid #ebeef5;
  background: #f8fafc;
  font-size: 13px;
}

pre {
  margin: 0;
  padding: 10px;
  max-height: 220px;
  overflow: auto;
  font-size: 12px;
  line-height: 1.5;
  background: #ffffff;
}
</style>
