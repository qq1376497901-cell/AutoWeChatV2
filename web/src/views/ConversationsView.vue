<template>
  <div class="conversations-page">
    <el-container class="main-container">
      <el-header class="header">
        <div class="logo">AutoWeChat</div>
        <el-menu
          :default-active="activeMenu"
          mode="horizontal"
          :ellipsis="false"
          @select="handleMenuSelect"
        >
          <el-menu-item index="/conversations">会话</el-menu-item>
          <el-menu-item index="/contacts">联系人</el-menu-item>
          <el-menu-item index="/chatrooms">群聊</el-menu-item>
          <el-menu-item index="/settings">设置</el-menu-item>
        </el-menu>
      </el-header>

      <el-container class="content-container">
        <el-aside width="320px" class="aside">
          <div class="search-bar">
            <el-input
              v-model="searchKeyword"
              placeholder="搜索会话..."
              clearable
              @keyup.enter="loadSessions"
            />
          </div>
          <div class="action-bar">
            <el-button size="small" type="primary" @click="doSync" :loading="syncLoading">
              <el-icon><Refresh /></el-icon>
              同步
            </el-button>
            <div class="auto-refresh">
              <el-switch
                v-model="autoRefresh"
                size="small"
                active-text="自动刷新"
                @change="handleAutoRefreshChange"
              />
              <el-select
                v-model="refreshInterval"
                size="small"
                style="width: 90px; margin-left: 8px;"
                :disabled="!autoRefresh"
              >
                <el-option label="10秒" :value="10" />
                <el-option label="30秒" :value="30" />
                <el-option label="1分钟" :value="60" />
                <el-option label="5分钟" :value="300" />
              </el-select>
            </div>
          </div>
          <div class="conversation-list" v-loading="loading">
            <div
              v-for="item in filteredConversations"
              :key="item.id"
              class="conversation-item"
              :class="{ active: selectedContact?.id === item.id }"
              @click="selectConversation(item)"
            >
              <div class="avatar">
                <el-avatar :size="40">
                  {{ (item.remark || item.nick_name || '?').charAt(0) }}
                </el-avatar>
                <span v-if="item.is_starred" class="star-badge">⭐</span>
              </div>
              <div class="info">
                <div class="name-row">
                  <span class="name">
                    {{ item.remark || item.nick_name || '未知' }}
                    <el-tag v-if="item.level" :type="getLevelType(item.level)" size="small">
                      {{ item.level }}
                    </el-tag>
                  </span>
                  <span v-if="item.unread_count > 0" class="unread-badge">{{ item.unread_count }}</span>
                </div>
                <div class="preview">{{ item.last_msg_content || '' }}</div>
                <div class="time">{{ formatTime(item.last_msg_time) }}</div>
                <div class="ai-indicators">
                  <span
                    v-if="getSessionAIStatus(item.id)?.has_ai_recommendation"
                    class="ai-recommend-tag"
                  >
                    <el-icon><MagicStick /></el-icon>
                    有AI推荐
                  </span>
                  <span
                    v-else-if="formatStatLabel(getSessionAIStatus(item.id)?.chat_stats)"
                    class="chat-stat-tag"
                  >
                    <el-icon><TrendCharts /></el-icon>
                    {{ formatStatLabel(getSessionAIStatus(item.id)?.chat_stats) }}
                  </span>
                </div>
              </div>
            </div>
            <el-empty v-if="filteredConversations.length === 0 && !loading" description="暂无会话" />
          </div>
        </el-aside>

        <el-main class="main">
          <div v-if="!selectedContact" class="empty-state">
            <el-empty description="选择一个对话开始聊天">
              <template #image>
                <el-icon :size="80" color="#C0C4CC"><ChatDotRound /></el-icon>
              </template>
            </el-empty>
          </div>
          <ChatPanel v-else :contact="selectedContact" @update:contact="handleContactUpdate" />
        </el-main>
      </el-container>
      <!-- 整体统计面板 -->
      <div v-if="overviewStats" class="overview-stats-panel">
        <div class="stats-title">
          <el-icon><TrendCharts /></el-icon>
          整体统计
        </div>
        <div class="stats-grid">
          <div class="stat-item">
            <span class="stat-value">{{ overviewStats.today_conversations }}</span>
            <span class="stat-label">今日对话</span>
          </div>
          <div class="stat-item">
            <span class="stat-value">{{ overviewStats.ai_recommendations_used }}</span>
            <span class="stat-label">AI推荐</span>
          </div>
          <div class="stat-item">
            <span class="stat-value">{{ overviewStats.pending_followups }}</span>
            <span class="stat-label">待跟进</span>
          </div>
        </div>
      </div>
    </el-container>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, onUnmounted, watch } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { ElMessage } from 'element-plus'
import { Refresh, ChatDotRound, MagicStick, TrendCharts } from '@element-plus/icons-vue'
import * as sessionApi from '@/api/session'
import * as aiApi from '@/api/ai'
import type { Session } from '@/api/session'
import type { SessionAIStatus, OverviewStats } from '@/api/ai'
import ChatPanel from '@/components/ChatPanel.vue'

const router = useRouter()
const route = useRoute()

const loading = ref(false)
const syncLoading = ref(false)
const searchKeyword = ref('')
const conversations = ref<Session[]>([])
const selectedContact = ref<Session | null>(null)
const aiStatusMap = ref<Map<number, SessionAIStatus>>(new Map())
const overviewStats = ref<OverviewStats | null>(null)

// 自动刷新
const autoRefresh = ref(false)
const refreshInterval = ref(60) // 默认1分钟
let refreshTimer: ReturnType<typeof setInterval> | null = null

const activeMenu = computed(() => route.path)

// 过滤会话列表
const filteredConversations = computed(() => {
  if (!searchKeyword.value) {
    return conversations.value
  }
  const keyword = searchKeyword.value.toLowerCase()
  return conversations.value.filter(c =>
    (c.nick_name?.toLowerCase().includes(keyword)) ||
    (c.remark?.toLowerCase().includes(keyword)) ||
    (c.user_name?.toLowerCase().includes(keyword))
  )
})

function handleMenuSelect(index: string) {
  router.push(index)
}

function selectConversation(item: Session) {
  selectedContact.value = item
  // 不再跳转路由，直接在右侧显示聊天
}

function handleContactUpdate(contact: Session) {
  // 更新列表中的联系人信息
  const index = conversations.value.findIndex(c => c.id === contact.id)
  if (index !== -1) {
    conversations.value[index] = contact
  }
}

function formatTime(dateStr?: string): string {
  if (!dateStr) return ''
  const date = new Date(dateStr)
  const now = new Date()
  const diff = now.getTime() - date.getTime()
  const minutes = Math.floor(diff / 60000)
  const hours = Math.floor(diff / 3600000)
  const days = Math.floor(diff / 86400000)

  if (minutes < 1) return '刚刚'
  if (minutes < 60) return `${minutes}分钟前`
  if (hours < 24) return `${hours}小时前`
  if (days < 7) return `${days}天前`
  return date.toLocaleDateString('zh-CN')
}

function getLevelType(level: string): string {
  const map: Record<string, string> = {
    'A': 'danger',
    'B': 'warning',
    'C': 'success',
    'D': 'info'
  }
  return map[level] || 'info'
}

function formatStatLabel(stats?: any): string {
  if (!stats) return ''
  if (stats.today_count > 0) {
    return `今天聊${stats.today_count}次`
  } else if (stats.yesterday_count > 0) {
    return `昨天聊${stats.yesterday_count}次`
  } else if (stats.last_7days_count > 0) {
    return `近7天${stats.last_7days_count}次`
  }
  return ''
}

function getSessionAIStatus(sessionId: number): SessionAIStatus | undefined {
  return aiStatusMap.value.get(sessionId)
}

async function loadSessionAIStatus() {
  try {
    const res = await aiApi.getSessionAIStatus(searchKeyword.value)
    const map = new Map<number, SessionAIStatus>()
    res.items.forEach(item => {
      map.set(item.session_id, item)
    })
    aiStatusMap.value = map
  } catch (error) {
    console.error('Load session AI status error:', error)
  }
}

async function loadOverviewStats() {
  try {
    const res = await aiApi.getOverviewStats()
    overviewStats.value = res
  } catch (error) {
    console.error('Load overview stats error:', error)
  }
}

async function loadSessions() {
  loading.value = true
  try {
    const res = await sessionApi.getSessions()
    if (res.items) {
      conversations.value = res.items
    }
    // 同时加载AI状态和概览统计
    await Promise.all([
      loadSessionAIStatus(),
      loadOverviewStats()
    ])
  } catch (error) {
    console.error('Load sessions error:', error)
    ElMessage.error('加载会话列表失败')
  } finally {
    loading.value = false
  }
}

async function doSync() {
  syncLoading.value = true
  try {
    const res = await sessionApi.syncSessions()
    ElMessage.success(`同步成功，共 ${res.synced_count} 个会话`)
    await loadSessions()
  } catch (error: any) {
    console.error('Sync sessions error:', error)
    ElMessage.error(error.response?.data?.detail || '同步会话失败')
  } finally {
    syncLoading.value = false
  }
}

// 增量同步（用于自动刷新）
async function doIncrementalSync() {
  try {
    const res = await sessionApi.incrementalSyncSessions()
    if (res.has_new_messages) {
      console.log(`增量同步: 更新${res.sessions_updated}个会话, 同步${res.messages_synced}条消息`)
      await loadSessions()
    }
  } catch (error: any) {
    console.error('Incremental sync error:', error)
  }
}

function handleAutoRefreshChange(enabled: boolean) {
  if (enabled) {
    startAutoRefresh()
  } else {
    stopAutoRefresh()
  }
}

function startAutoRefresh() {
  stopAutoRefresh() // 先清除旧的定时器
  refreshTimer = setInterval(() => {
    doIncrementalSync()  // 使用增量同步
  }, refreshInterval.value * 1000)
  ElMessage.success(`已开启自动刷新，每 ${refreshInterval.value} 秒同步一次`)
}

function stopAutoRefresh() {
  if (refreshTimer) {
    clearInterval(refreshTimer)
    refreshTimer = null
  }
}

// 监听刷新频率变化
watch(refreshInterval, (newVal) => {
  if (autoRefresh.value) {
    startAutoRefresh()
  }
})

onMounted(() => {
  loadSessions()
})

onUnmounted(() => {
  stopAutoRefresh()
})
</script>

<style scoped>
.conversations-page {
  width: 100%;
  height: 100%;
}

.main-container {
  height: 100%;
}

.header {
  display: flex;
  align-items: center;
  background: #fff;
  border-bottom: 1px solid #e4e7ed;
  padding: 0 20px;
}

.logo {
  font-size: 20px;
  font-weight: bold;
  margin-right: 40px;
}

.content-container {
  height: calc(100% - 60px);
}

.aside {
  background: #f5f7fa;
  border-right: 1px solid #e4e7ed;
  display: flex;
  flex-direction: column;
}

.search-bar {
  padding: 12px;
}

.action-bar {
  padding: 0 12px 12px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 8px;
}

.auto-refresh {
  display: flex;
  align-items: center;
}

.conversation-list {
  flex: 1;
  overflow-y: auto;
}

.conversation-item {
  display: flex;
  padding: 12px;
  cursor: pointer;
  border-bottom: 1px solid #ebeef5;
  transition: background 0.2s;
}

.conversation-item:hover {
  background: #ecf5ff;
}

.conversation-item.active {
  background: #409eff;
  color: #fff;
}

.conversation-item.active .preview,
.conversation-item.active .time {
  color: rgba(255, 255, 255, 0.8);
}

.avatar {
  margin-right: 12px;
  flex-shrink: 0;
  position: relative;
}

.star-badge {
  position: absolute;
  top: -4px;
  right: -4px;
  font-size: 12px;
}

.info {
  flex: 1;
  min-width: 0;
}

.name-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 4px;
}

.name {
  font-size: 14px;
  font-weight: 500;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  display: flex;
  align-items: center;
  gap: 4px;
}

.unread-badge {
  background: #f56c6c;
  color: #fff;
  font-size: 12px;
  padding: 2px 8px;
  border-radius: 10px;
  flex-shrink: 0;
}

.preview {
  font-size: 12px;
  color: #909399;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  margin-bottom: 2px;
}

.time {
  font-size: 11px;
  color: #c0c4cc;
}

.ai-indicators {
  margin-top: 4px;
  display: flex;
  gap: 8px;
  align-items: center;
}

.ai-recommend-tag {
  display: inline-flex;
  align-items: center;
  gap: 2px;
  font-size: 11px;
  color: #e6a23c;
  font-weight: 500;
}

.ai-recommend-tag .el-icon {
  font-size: 12px;
}

.chat-stat-tag {
  display: inline-flex;
  align-items: center;
  gap: 2px;
  font-size: 11px;
  color: #909399;
}

.chat-stat-tag .el-icon {
  font-size: 12px;
}

.conversation-item.active .ai-recommend-tag {
  color: #f0d99c;
}

.conversation-item.active .chat-stat-tag {
  color: rgba(255, 255, 255, 0.7);
}

.main {
  padding: 0;
  background: #fff;
  position: relative;
}

.empty-state {
  height: 100%;
  display: flex;
  align-items: center;
  justify-content: center;
  background: #f5f5f5;
}

.overview-stats-panel {
  position: fixed;
  bottom: 20px;
  left: 20px;
  width: 280px;
  background: #fff;
  border-radius: 12px;
  box-shadow: 0 4px 20px rgba(0, 0, 0, 0.12);
  padding: 16px;
  z-index: 100;
}

.stats-title {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 14px;
  font-weight: 600;
  color: #303133;
  margin-bottom: 12px;
}

.stats-title .el-icon {
  color: #409eff;
}

.stats-grid {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 12px;
}

.stat-item {
  display: flex;
  flex-direction: column;
  align-items: center;
  text-align: center;
}

.stat-value {
  font-size: 20px;
  font-weight: 700;
  color: #409eff;
  line-height: 1.2;
}

.stat-label {
  font-size: 11px;
  color: #909399;
  margin-top: 2px;
}
</style>
