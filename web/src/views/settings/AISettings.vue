<template>
  <div class="ai-settings">
    <el-card class="active-config-card" v-if="activeConfig">
      <template #header>
        <div class="card-header">
          <span>
            <el-icon><Check /></el-icon>
            当前激活配置
          </span>
        </div>
      </template>
      <div class="active-config">
        <div class="config-info">
          <div class="config-name">
            <el-icon><Cpu /></el-icon>
            {{ activeConfig.name }}
            <el-tag type="success" size="small">已激活</el-tag>
          </div>
          <div class="config-detail">
            模型: {{ activeConfig.model }} | 服务商: {{ getProviderLabel(activeConfig.provider) }}
          </div>
          <div class="config-stats">
            <span>今日调用: {{ todayStats?.total_calls || 0 }} 次</span>
            <span>Token 消耗: {{ todayStats?.total_tokens || 0 }}</span>
          </div>
        </div>
        <div class="config-actions">
          <el-button @click="testConnection(activeConfig.id)" :loading="testingId === activeConfig.id">
            测试连接
          </el-button>
        </div>
      </div>
    </el-card>

    <el-card class="config-list-card">
      <template #header>
        <div class="card-header">
          <span>配置列表</span>
          <el-button type="primary" @click="openAddDialog">
            <el-icon><Plus /></el-icon>
            添加配置
          </el-button>
        </div>
      </template>

      <el-table :data="configs" v-loading="loading" empty-text="暂无 AI 配置">
        <el-table-column label="名称" min-width="150">
          <template #default="{ row }">
            <div class="config-name-cell">
              <span>{{ row.name }}</span>
              <el-tag v-if="row.is_active" type="success" size="small">激活</el-tag>
            </div>
          </template>
        </el-table-column>

        <el-table-column label="服务商" prop="provider" width="120">
          <template #default="{ row }">
            {{ getProviderLabel(row.provider) }}
          </template>
        </el-table-column>

        <el-table-column label="模型" prop="model" min-width="150" />

        <el-table-column label="状态" width="100">
          <template #default="{ row }">
            <el-tag
              :type="row.last_test_result === 'success' ? 'success' : row.last_test_result === 'failed' ? 'danger' : 'info'"
              size="small"
            >
              {{ row.last_test_result === 'success' ? '正常' : row.last_test_result === 'failed' ? '异常' : '未测试' }}
            </el-tag>
          </template>
        </el-table-column>

        <el-table-column label="调用次数" width="100" align="right">
          <template #default="{ row }">
            {{ row.total_calls }}
          </template>
        </el-table-column>

        <el-table-column label="操作" width="220" fixed="right">
          <template #default="{ row }">
            <el-button-group>
              <el-button v-if="!row.is_active" size="small" @click="activateConfig(row.id)">激活</el-button>
              <el-button size="small" @click="openEditDialog(row)">编辑</el-button>
              <el-button size="small" @click="testConnection(row.id)" :loading="testingId === row.id">测试</el-button>
              <el-button size="small" type="danger" @click="deleteConfig(row)" :disabled="row.is_active">删除</el-button>
            </el-button-group>
          </template>
        </el-table-column>
      </el-table>
    </el-card>

    <div class="quick-actions">
      <el-card shadow="hover" class="action-card" @click="showPersonaDialog = true">
        <div class="action-content">
          <el-icon :size="24"><User /></el-icon>
          <span>人格管理/训练</span>
        </div>
        <div class="action-desc">配置人格并基于历史聊天训练画像</div>
      </el-card>

      <el-card shadow="hover" class="action-card" @click="showStatsDialog = true">
        <div class="action-content">
          <el-icon :size="24"><DataLine /></el-icon>
          <span>使用统计</span>
        </div>
        <div class="action-desc">查看 API 调用与 Token 消耗</div>
      </el-card>

      <el-card shadow="hover" class="action-card" @click="showCallLogsDialog = true">
        <div class="action-content">
          <el-icon :size="24"><Document /></el-icon>
          <span>调用记录</span>
        </div>
        <div class="action-desc">调试查看请求与响应明细</div>
      </el-card>
    </div>

    <AIConfigDialog v-model:visible="showConfigDialog" :config="editingConfig" @saved="loadConfigs" />
    <AIPersonaDialog v-model:visible="showPersonaDialog" />
    <AIStatsDialog v-model:visible="showStatsDialog" />
    <AICallLogsDialog v-model:visible="showCallLogsDialog" />
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Check, Cpu, DataLine, Document, Plus, User } from '@element-plus/icons-vue'
import * as aiConfigApi from '@/api/aiConfig'
import AICallLogsDialog from '@/components/AICallLogsDialog.vue'
import AIConfigDialog from '@/components/AIConfigDialog.vue'
import AIPersonaDialog from '@/components/AIPersonaDialog.vue'
import AIStatsDialog from '@/components/AIStatsDialog.vue'

const loading = ref(false)
const configs = ref<aiConfigApi.AIConfig[]>([])
const todayStats = ref<aiConfigApi.AIUsageStats | null>(null)
const testingId = ref<number | null>(null)

const showConfigDialog = ref(false)
const showPersonaDialog = ref(false)
const showStatsDialog = ref(false)
const showCallLogsDialog = ref(false)
const editingConfig = ref<aiConfigApi.AIConfig | null>(null)

const activeConfig = computed(() => configs.value.find(c => c.is_active))

const providerLabels: Record<string, string> = {
  openai: 'OpenAI',
  deepseek: 'DeepSeek',
  claude: 'Claude',
  doubao: '豆包',
  qwen: '通义千问',
  local: '本地模型',
  custom: '自定义'
}

function getProviderLabel(provider: string): string {
  return providerLabels[provider] || provider
}

async function loadConfigs() {
  loading.value = true
  try {
    const res = await aiConfigApi.getAIConfigs()
    configs.value = res.items || []
  } catch (error) {
    console.error('Load configs error:', error)
    ElMessage.error('加载配置失败')
  } finally {
    loading.value = false
  }
}

async function loadTodayStats() {
  try {
    todayStats.value = await aiConfigApi.getAITodayStats()
  } catch (error) {
    console.error('Load stats error:', error)
  }
}

async function activateConfig(id: number) {
  try {
    await aiConfigApi.activateAIConfig(id)
    ElMessage.success('已激活')
    await loadConfigs()
  } catch (error: any) {
    ElMessage.error(error.response?.data?.detail || '激活失败')
  }
}

async function testConnection(id: number) {
  testingId.value = id
  try {
    const result = await aiConfigApi.testAIConfig(id)
    if (result.success) {
      ElMessage.success(`连接成功 (${result.response_time}ms)`)
    } else {
      ElMessage.error(result.message || '连接失败')
    }
    await loadConfigs()
  } catch (error: any) {
    ElMessage.error(error.response?.data?.detail || '测试失败')
  } finally {
    testingId.value = null
  }
}

async function deleteConfig(config: aiConfigApi.AIConfig) {
  if (config.is_active) {
    ElMessage.warning('无法删除当前激活的配置')
    return
  }

  try {
    await ElMessageBox.confirm(`确定要删除配置 "${config.name}" 吗？`, '确认删除', { type: 'warning' })
    await aiConfigApi.deleteAIConfig(config.id)
    ElMessage.success('删除成功')
    await loadConfigs()
  } catch (error: any) {
    if (error !== 'cancel') {
      ElMessage.error(error.response?.data?.detail || '删除失败')
    }
  }
}

function openAddDialog() {
  editingConfig.value = null
  showConfigDialog.value = true
}

function openEditDialog(config: aiConfigApi.AIConfig) {
  editingConfig.value = { ...config }
  showConfigDialog.value = true
}

onMounted(() => {
  loadConfigs()
  loadTodayStats()
})
</script>

<style scoped>
.ai-settings {
  padding: 20px;
  display: flex;
  flex-direction: column;
  gap: 20px;
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.card-header span {
  display: flex;
  align-items: center;
  gap: 6px;
  font-weight: 600;
}

.active-config-card {
  border: 2px solid #67c23a;
}

.active-config {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.config-info {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.config-name {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 18px;
  font-weight: 600;
}

.config-detail {
  color: #606266;
  font-size: 13px;
}

.config-stats {
  display: flex;
  gap: 20px;
  color: #909399;
  font-size: 12px;
}

.config-name-cell {
  display: flex;
  align-items: center;
  gap: 8px;
}

.quick-actions {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 16px;
}

.action-card {
  cursor: pointer;
  transition: all 0.3s;
}

.action-card:hover {
  border-color: #409eff;
}

.action-content {
  display: flex;
  align-items: center;
  gap: 12px;
  font-size: 16px;
  font-weight: 500;
  color: #303133;
}

.action-desc {
  margin-top: 8px;
  font-size: 13px;
  color: #909399;
}

@media (max-width: 1200px) {
  .quick-actions {
    grid-template-columns: 1fr;
  }
}
</style>
