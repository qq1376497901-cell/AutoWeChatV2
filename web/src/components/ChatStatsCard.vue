<template>
  <div class="chat-stats-card">
    <div class="card-header">
      <span class="title">
        <el-icon><TrendCharts /></el-icon>
        聊天统计分析
      </span>
      <el-select v-model="timeRange" size="small" @change="loadStats">
        <el-option label="近1天" value="1day" />
        <el-option label="近7天" value="7days" />
        <el-option label="近30天" value="30days" />
      </el-select>
    </div>

    <div class="stats-content" v-loading="loading">
      <!-- 对话概览 -->
      <div class="stats-section" v-if="stats">
        <h4><el-icon><DataLine /></el-icon> 对话概览</h4>
        <div class="stats-grid">
          <div class="stat-card">
            <div class="stat-value">{{ stats.conversation_count }}</div>
            <div class="stat-label">对话次数</div>
          </div>
          <div class="stat-card">
            <div class="stat-value">{{ stats.total_messages }}</div>
            <div class="stat-label">消息总数</div>
          </div>
          <div class="stat-card">
            <div class="stat-value" style="color: #409eff">{{ stats.self_initiated }}</div>
            <div class="stat-label">您主动</div>
          </div>
          <div class="stat-card">
            <div class="stat-value" style="color: #67c23a">{{ stats.other_initiated }}</div>
            <div class="stat-label">对方主动</div>
          </div>
        </div>
      </div>

      <!-- 活跃时段 -->
      <div class="stats-section" v-if="stats?.active_slots?.length">
        <h4><el-icon><Clock /></el-icon> 活跃时段</h4>
        <div class="time-slots">
          <div v-for="slot in stats.active_slots" :key="slot.time" class="time-slot">
            <span class="slot-time">{{ slot.time }}</span>
            <div class="slot-bar">
              <div class="slot-bar-fill" :style="{ width: slot.percent + '%' }"></div>
            </div>
            <span class="slot-percent">{{ slot.percent }}%</span>
          </div>
        </div>
      </div>

      <!-- 回复速度 -->
      <div class="stats-section" v-if="stats">
        <h4><el-icon><Lightning /></el-icon> 回复速度</h4>
        <div class="reply-speed">
          <div class="speed-item">
            <span class="speed-label">您:</span>
            <span class="speed-value">平均 {{ stats.self_reply_avg || '--' }} 分钟</span>
          </div>
          <div class="speed-divider"></div>
          <div class="speed-item">
            <span class="speed-label">对方:</span>
            <span class="speed-value">平均 {{ stats.other_reply_avg || '--' }} 分钟</span>
          </div>
        </div>
      </div>

      <!-- 消息类型 -->
      <div class="stats-section" v-if="stats?.msg_types?.length">
        <h4><el-icon><Document /></el-icon> 消息类型</h4>
        <div class="msg-types">
          <div v-for="type in stats.msg_types" :key="type.type" class="msg-type-item">
            <span class="type-icon">{{ type.icon }}</span>
            <span class="type-name">{{ type.name }}: {{ type.count }}条 ({{ type.percent }}%)</span>
          </div>
        </div>
      </div>

      <!-- 关键词 -->
      <div class="stats-section" v-if="stats?.keywords?.length">
        <h4><el-icon><PriceTag /></el-icon> 高频关键词</h4>
        <div class="keywords">
          <el-tag v-for="(keyword, index) in stats.keywords" :key="index" size="small" style="margin-right: 6px; margin-bottom: 6px;">
            {{ keyword }}
          </el-tag>
        </div>
      </div>

      <el-empty v-if="!stats && !loading" description="暂无统计数据" />
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, watch } from 'vue'
import { ElMessage } from 'element-plus'
import { TrendCharts, DataLine, Clock, Lightning, Document, PriceTag } from '@element-plus/icons-vue'
import * as aiApi from '@/api/ai'
import type { ChatStats } from '@/api/ai'

const props = defineProps<{
  contactId: number
}>()

const loading = ref(false)
const stats = ref<ChatStats | null>(null)
const timeRange = ref<string>('7days')

// 监听contactId变化，加载统计
watch(() => props.contactId, (newId) => {
  if (newId) {
    loadStats()
  }
}, { immediate: true })

async function loadStats() {
  if (!props.contactId) return

  loading.value = true
  try {
    const res = await aiApi.getChatStats(props.contactId, timeRange.value)
    stats.value = res
  } catch (error) {
    console.error('Load chat stats error:', error)
    ElMessage.error('加载统计数据失败')
  } finally {
    loading.value = false
  }
}
</script>

<style scoped>
.chat-stats-card {
  background: #fff;
  border-radius: 12px;
  padding: 16px;
  border: 1px solid #ebeef5;
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 16px;
}

.title {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 15px;
  font-weight: 600;
  color: #303133;
}

.title .el-icon {
  color: #67c23a;
}

.stats-content {
  min-height: 100px;
}

.stats-section {
  margin-bottom: 20px;
}

.stats-section:last-child {
  margin-bottom: 0;
}

.stats-section h4 {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 13px;
  font-weight: 600;
  color: #606266;
  margin: 0 0 12px 0;
}

.stats-section h4 .el-icon {
  font-size: 14px;
}

.stats-grid {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 12px;
}

.stat-card {
  background: linear-gradient(135deg, #f5f7fa 0%, #ecf5ff 100%);
  border-radius: 8px;
  padding: 12px;
  text-align: center;
}

.stat-value {
  font-size: 20px;
  font-weight: 700;
  color: #303133;
  line-height: 1.2;
}

.stat-label {
  font-size: 11px;
  color: #909399;
  margin-top: 4px;
}

.time-slots {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.time-slot {
  display: flex;
  align-items: center;
  gap: 12px;
}

.slot-time {
  width: 90px;
  font-size: 13px;
  color: #606266;
  flex-shrink: 0;
}

.slot-bar {
  flex: 1;
  height: 8px;
  background: #f0f2f5;
  border-radius: 4px;
  overflow: hidden;
}

.slot-bar-fill {
  height: 100%;
  background: linear-gradient(90deg, #409eff 0%, #67c23a 100%);
  border-radius: 4px;
  transition: width 0.5s ease;
}

.slot-percent {
  width: 40px;
  text-align: right;
  font-size: 12px;
  color: #909399;
  font-weight: 500;
}

.reply-speed {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 24px;
  padding: 12px;
  background: #f5f7fa;
  border-radius: 8px;
}

.speed-item {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 4px;
}

.speed-label {
  font-size: 12px;
  color: #909399;
}

.speed-value {
  font-size: 16px;
  font-weight: 600;
  color: #303133;
}

.speed-divider {
  width: 1px;
  height: 32px;
  background: #dcdfe6;
}

.msg-types {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.msg-type-item {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 8px 12px;
  background: #f5f7fa;
  border-radius: 6px;
  font-size: 13px;
  color: #606266;
}

.type-icon {
  font-size: 16px;
}

.keywords {
  display: flex;
  flex-wrap: wrap;
}
</style>
