<template>
  <div class="chat-panel">
    <!-- 顶部栏 -->
    <div class="chat-header">
      <div class="contact-info">
        <el-avatar :size="36">
          {{ (contact.remark || contact.nick_name || '?').charAt(0) }}
        </el-avatar>
        <div class="info-text">
          <div class="name">
            {{ contact.remark || contact.nick_name || '未知' }}
            <el-tag v-if="contact.level" :type="getLevelType(contact.level)" size="small" style="margin-left: 8px;">
              {{ contact.level }}级
            </el-tag>
          </div>
          <div class="status">{{ contact.user_type === 'chatroom' ? '群聊' : '联系人' }}</div>
        </div>
      </div>
      <div class="actions">
        <el-button text @click="toggleStar">
          <el-icon :style="{ color: contact.is_starred ? '#E6A23C' : '#909399' }">
            <StarFilled v-if="contact.is_starred" />
            <Star v-else />
          </el-icon>
        </el-button>
        <el-button text @click="showSyncDialog = true" :loading="syncLoading">
          <el-icon><Refresh /></el-icon>
          同步
        </el-button>
        <el-dropdown trigger="click">
          <el-button text>
            <el-icon><MoreFilled /></el-icon>
          </el-button>
          <template #dropdown>
            <el-dropdown-menu>
              <el-dropdown-item @click="viewContactDetail">查看联系人详情</el-dropdown-item>
              <el-dropdown-item divided @click="clearMessages">清空聊天记录</el-dropdown-item>
            </el-dropdown-menu>
          </template>
        </el-dropdown>
      </div>
    </div>

    <!-- Tab切换 -->
    <div class="chat-tabs">
      <div
        class="chat-tab"
        :class="{ active: activeTab === 'chat' }"
        @click="activeTab = 'chat'"
      >
        聊天
      </div>
      <div
        class="chat-tab"
        :class="{ active: activeTab === 'stats' }"
        @click="activeTab = 'stats'"
      >
        统计
      </div>
    </div>

    <!-- 聊天Tab内容 -->
    <div v-if="activeTab === 'chat'" class="chat-content">
      <!-- 消息区域（占主要空间） -->
      <div class="chat-messages" ref="messagesContainer" v-loading="loading" @scroll="handleScroll">
        <div v-if="displayCount < allMessages.length" class="load-more-tip">
          ↑ 上滑加载更多 ({{ allMessages.length - displayCount }} 条)
        </div>
        <div v-if="messages.length === 0 && !loading" class="empty-messages">
          <el-empty description="暂无消息记录">
            <el-button type="primary" @click="showSyncDialog = true">同步消息</el-button>
          </el-empty>
        </div>
        <div v-else class="message-list">
          <div
            v-for="msg in messages"
            :key="msg.id"
            class="message-item"
            :class="{ 'is-self': msg.is_self }"
          >
            <div class="message-time" v-if="shouldShowTime(msg)">
              {{ formatMessageTime(msg.msg_time) }}
            </div>
            <div class="message-bubble">
              <div class="bubble-content" v-html="formatContent(msg.content, msg.msg_type)"></div>
            </div>
          </div>
        </div>
      </div>

      <!-- 底部：AI推荐 + 输入框 -->
      <div class="chat-bottom">
        <!-- 左侧：AI推荐 -->
        <div class="ai-recommend-section" v-if="contact.id">
          <AIRecommendCard :contactId="contact.id" @select="handleRecommendSelect" />
        </div>

        <!-- 右侧：输入框 -->
        <div class="input-section">
          <div class="chat-input">
            <div class="input-tools">
              <el-button text><el-icon><ChatDotRound /></el-icon></el-button>
              <el-button text><el-icon><Paperclip /></el-icon></el-button>
            </div>
            <div class="input-area">
              <el-input
                v-model="inputMessage"
                type="textarea"
                :rows="4"
                placeholder="输入消息..."
                resize="none"
                @keydown.enter.ctrl="sendMessage"
              />
            </div>
            <div class="input-actions">
              <el-button type="primary" @click="sendMessage" :disabled="!inputMessage.trim()">
                发送 (Ctrl+Enter)
              </el-button>
            </div>
          </div>
        </div>
      </div>
    </div>

    <!-- 统计Tab内容 -->
    <div v-else-if="activeTab === 'stats'" class="stats-content" v-if="contact.id">
      <ChatStatsCard :contactId="contact.id" />
    </div>

    <!-- 同步弹窗 -->
    <el-dialog v-model="showSyncDialog" title="同步消息" width="400px">
      <el-form label-width="80px">
        <el-form-item label="时间范围">
          <el-radio-group v-model="syncRange">
            <el-radio label="1day">最近1天</el-radio>
            <el-radio label="7days">最近7天</el-radio>
            <el-radio label="30days">最近30天</el-radio>
            <el-radio label="custom">自定义</el-radio>
          </el-radio-group>
        </el-form-item>
        <el-form-item v-if="syncRange === 'custom'" label="日期范围">
          <el-date-picker
            v-model="syncDateRange"
            type="daterange"
            start-placeholder="开始日期"
            end-placeholder="结束日期"
            style="width: 100%;"
          />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="showSyncDialog = false">取消</el-button>
        <el-button type="primary" @click="doSyncMessages" :loading="syncLoading">
          开始同步
        </el-button>
      </template>
    </el-dialog>

    <!-- 联系人详情弹窗 -->
    <el-dialog v-model="showContactDialog" title="联系人详情" width="450px">
      <div class="contact-detail">
        <div class="detail-header">
          <el-avatar :size="64">
            {{ (contact.remark || contact.nick_name || '?').charAt(0) }}
          </el-avatar>
          <div class="detail-name">
            <h3>{{ contact.remark || contact.nick_name || '未知' }}</h3>
            <el-tag v-if="contact.level" :type="getLevelType(contact.level)" size="small">
              {{ contact.level }}级
            </el-tag>
            <el-tag type="info" size="small" style="margin-left: 8px;">
              {{ formatUserType(contact.user_type) }}
            </el-tag>
          </div>
        </div>
        <el-divider />
        <el-descriptions :column="1" border>
          <el-descriptions-item label="微信ID">
            {{ contact.user_name }}
          </el-descriptions-item>
          <el-descriptions-item label="昵称">
            {{ contact.nick_name || '-' }}
          </el-descriptions-item>
          <el-descriptions-item label="备注">
            {{ contact.remark || '-' }}
          </el-descriptions-item>
          <el-descriptions-item label="最后消息时间">
            {{ formatDateTime(contact.last_msg_time) }}
          </el-descriptions-item>
          <el-descriptions-item label="最后消息">
            <span class="last-msg">{{ contact.last_msg_content || '-' }}</span>
          </el-descriptions-item>
          <el-descriptions-item label="未读消息">
            <el-tag :type="contact.unread_count > 0 ? 'danger' : 'info'" size="small">
              {{ contact.unread_count }} 条
            </el-tag>
          </el-descriptions-item>
          <el-descriptions-item label="星标">
            <el-icon :style="{ color: contact.is_starred ? '#E6A23C' : '#909399' }">
              <StarFilled v-if="contact.is_starred" />
              <Star v-else />
            </el-icon>
          </el-descriptions-item>
        </el-descriptions>
      </div>
      <template #footer>
        <el-button @click="showContactDialog = false">关闭</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, watch, nextTick } from 'vue'
import { ElMessage } from 'element-plus'
import { Star, StarFilled, Refresh, MoreFilled, ChatDotRound, Paperclip } from '@element-plus/icons-vue'
import type { Session } from '@/api/session'
import * as messageApi from '@/api/message'
import type { Message } from '@/api/message'
import AIRecommendCard from '@/components/AIRecommendCard.vue'
import ChatStatsCard from '@/components/ChatStatsCard.vue'

const props = defineProps<{
  contact: Session
}>()

const emit = defineEmits<{
  (e: 'update:contact', contact: Session): void
}>()

const messagesContainer = ref<HTMLElement | null>(null)
const messages = ref<Message[]>([])
const allMessages = ref<Message[]>([])  // 存储所有消息
const displayCount = ref(100)  // 初始显示100条
const inputMessage = ref('')
const showSyncDialog = ref(false)
const syncRange = ref('7days')
const syncDateRange = ref<[Date, Date] | null>(null)
const syncLoading = ref(false)
const loading = ref(false)
const activeTab = ref<'chat' | 'stats'>('chat')

// 消息时间显示逻辑
let lastShownTime = ''
function shouldShowTime(msg: Message): boolean {
  if (!msg.msg_time) return false
  const timeKey = new Date(msg.msg_time).toDateString()
  if (timeKey !== lastShownTime) {
    lastShownTime = timeKey
    return true
  }
  return false
}

function formatMessageTime(time: string): string {
  const date = new Date(time)
  const now = new Date()
  const isToday = date.toDateString() === now.toDateString()
  if (isToday) {
    return date.toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit' })
  }
  return date.toLocaleString('zh-CN', {
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit'
  })
}

function formatContent(content: string | undefined, msgType: number): string {
  if (!content) return ''

  // 消息类型: 1=文本, 3=图片, 34=语音, 43=视频, 47=表情, 49=文件/链接
  switch (msgType) {
    case 3:
      return '[图片]'
    case 34:
      return '[语音]'
    case 43:
      return '[视频]'
    case 47:
      return '[表情]'
    case 49:
      return '[文件/链接]'
    default:
      return content.replace(/\n/g, '<br>')
  }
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

async function toggleStar() {
  try {
    emit('update:contact', { ...props.contact, is_starred: !props.contact.is_starred })
    ElMessage.success(props.contact.is_starred ? '已取消星标' : '已添加星标')
  } catch (error) {
    ElMessage.error('操作失败')
  }
}

async function loadMessages() {
  if (!props.contact.id) return

  loading.value = true
  try {
    console.log('Loading messages for contact:', props.contact.id)
    const res = await messageApi.getMessages(props.contact.id, 1, 5000)  // 加载所有消息
    console.log('Loaded messages:', res.total, 'items')
    // 消息按时间正序排列（旧的在上面）
    allMessages.value = (res.items || []).reverse()
    // 初始只显示最后100条
    displayCount.value = 100
    updateDisplayedMessages()

    // 滚动到底部
    await nextTick()
    if (messagesContainer.value) {
      messagesContainer.value.scrollTop = messagesContainer.value.scrollHeight
    }
  } catch (error) {
    console.error('Load messages error:', error)
  } finally {
    loading.value = false
  }
}

function updateDisplayedMessages() {
  const total = allMessages.value.length
  const start = Math.max(0, total - displayCount.value)
  messages.value = allMessages.value.slice(start)
}

// 滚动加载更多
async function handleScroll(event: Event) {
  const container = event.target as HTMLElement
  // 当滚动到顶部时，加载更多
  if (container.scrollTop < 50 && displayCount.value < allMessages.value.length) {
    const oldScrollHeight = container.scrollHeight
    displayCount.value = Math.min(displayCount.value + 50, allMessages.value.length)
    updateDisplayedMessages()

    // 保持滚动位置
    await nextTick()
    const newScrollHeight = container.scrollHeight
    container.scrollTop = newScrollHeight - oldScrollHeight
  }
}

async function doSyncMessages() {
  syncLoading.value = true
  try {
    // 计算时间范围
    let timeStart = ''
    let timeEnd = ''

    const now = new Date()
    if (syncRange.value === '1day') {
      const start = new Date(now.getTime() - 1 * 24 * 60 * 60 * 1000)
      timeStart = start.toISOString().split('T')[0]
      timeEnd = now.toISOString().split('T')[0]
    } else if (syncRange.value === '7days') {
      const start = new Date(now.getTime() - 7 * 24 * 60 * 60 * 1000)
      timeStart = start.toISOString().split('T')[0]
      timeEnd = now.toISOString().split('T')[0]
    } else if (syncRange.value === '30days') {
      const start = new Date(now.getTime() - 30 * 24 * 60 * 60 * 1000)
      timeStart = start.toISOString().split('T')[0]
      timeEnd = now.toISOString().split('T')[0]
    } else if (syncRange.value === 'custom') {
      if (!syncDateRange.value || !syncDateRange.value[0] || !syncDateRange.value[1]) {
        ElMessage.warning('请选择自定义日期范围')
        syncLoading.value = false
        return
      }
      timeStart = syncDateRange.value[0].toISOString().split('T')[0]
      timeEnd = syncDateRange.value[1].toISOString().split('T')[0]
    }

    const params = {
      talker_wxid: props.contact.user_name,
      time_start: timeStart,
      time_end: timeEnd,
      limit: 5000
    }
    console.log('Sync messages params:', params)

    const res = await messageApi.syncMessages(params)

    console.log('Sync result:', res)
    const totalFetched = res.messages?.length || 0
    ElMessage.success(`同步完成，新增 ${res.synced_count} 条，共获取 ${totalFetched} 条消息`)
    showSyncDialog.value = false

    // 重新加载消息
    await loadMessages()
  } catch (error: any) {
    console.error('Sync messages error:', error)
    ElMessage.error(error.response?.data?.detail || '消息同步失败')
  } finally {
    syncLoading.value = false
  }
}

function sendMessage() {
  if (!inputMessage.value.trim()) return
  ElMessage.info('发送消息功能开发中...')
  inputMessage.value = ''
}

const showContactDialog = ref(false)

function viewContactDetail() {
  showContactDialog.value = true
}

function formatUserType(type: string): string {
  const map: Record<string, string> = {
    'contact': '联系人',
    'chatroom': '群聊'
  }
  return map[type] || type
}

function formatDateTime(time: string | undefined): string {
  if (!time) return '-'
  return new Date(time).toLocaleString('zh-CN')
}

function clearMessages() {
  ElMessage.info('清空聊天记录功能开发中...')
}

function handleRecommendSelect(text: string) {
  // 将选中的推荐内容填入输入框
  inputMessage.value = text
}

// 监听联系人变化，加载消息
watch(() => props.contact, (newContact) => {
  if (newContact) {
    lastShownTime = '' // 重置时间显示逻辑
    activeTab.value = 'chat' // 切换回聊天tab
    loadMessages()
  }
}, { immediate: true })
</script>

<style scoped>
.chat-panel {
  height: 100%;
  display: flex;
  flex-direction: column;
  background: #f5f5f5;
}

.chat-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 12px 16px;
  background: #fff;
  border-bottom: 1px solid #ebeef5;
}

.contact-info {
  display: flex;
  align-items: center;
}

.info-text {
  margin-left: 12px;
}

.info-text .name {
  font-size: 16px;
  font-weight: 500;
}

.info-text .status {
  font-size: 12px;
  color: #909399;
  margin-top: 2px;
}

.actions {
  display: flex;
  gap: 4px;
}

.chat-tabs {
  display: flex;
  background: #fff;
  border-bottom: 1px solid #ebeef5;
}

.chat-tab {
  padding: 12px 24px;
  font-size: 14px;
  color: #909399;
  cursor: pointer;
  position: relative;
  transition: all 0.2s;
}

.chat-tab:hover {
  color: #409eff;
}

.chat-tab.active {
  color: #409eff;
  font-weight: 600;
}

.chat-tab.active::after {
  content: '';
  position: absolute;
  bottom: 0;
  left: 50%;
  transform: translateX(-50%);
  width: 40px;
  height: 3px;
  background: #409eff;
  border-radius: 2px;
}

.chat-content {
  flex: 1;
  display: flex;
  flex-direction: column;
  overflow: hidden;
}

.stats-content {
  flex: 1;
  overflow-y: auto;
  padding: 16px;
}

.chat-messages {
  flex: 1;
  overflow-y: auto;
  padding: 16px;
  min-height: 0;
}

.load-more-tip {
  text-align: center;
  font-size: 12px;
  color: #909399;
  padding: 8px 0;
  margin-bottom: 8px;
}

.empty-messages {
  height: 100%;
  display: flex;
  align-items: center;
  justify-content: center;
}

.message-list {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.message-item {
  display: flex;
  flex-direction: column;
}

.message-time {
  text-align: center;
  font-size: 12px;
  color: #909399;
  margin-bottom: 8px;
}

.message-bubble {
  max-width: 70%;
}

.message-item.is-self .message-bubble {
  align-self: flex-end;
}

.bubble-content {
  padding: 10px 14px;
  border-radius: 8px;
  background: #fff;
  word-break: break-word;
  line-height: 1.5;
}

.message-item.is-self .bubble-content {
  background: #409eff;
  color: #fff;
}

.chat-bottom {
  display: flex;
  background: #fff;
  border-top: 1px solid #ebeef5;
  min-height: 100px;
  max-height: 300px;
}

.ai-recommend-section {
  flex: 1;
  padding: 12px;
  border-right: 1px solid #ebeef5;
  overflow-y: auto;
}

.input-section {
  flex: 1;
  display: flex;
  flex-direction: column;
}

.chat-input {
  flex: 1;
  display: flex;
  flex-direction: column;
  background: #fff;
  padding: 12px 16px;
}

.input-tools {
  display: flex;
  gap: 4px;
  margin-bottom: 8px;
}

.input-area {
  flex: 1;
  margin-bottom: 8px;
}

.input-area :deep(.el-textarea__inner) {
  height: 100%;
  min-height: 100px;
  resize: none;
}

.input-actions {
  display: flex;
  justify-content: flex-end;
}

.contact-detail {
  padding: 0 12px;
}

.detail-header {
  display: flex;
  align-items: center;
  margin-bottom: 8px;
}

.detail-name {
  margin-left: 16px;
}

.detail-name h3 {
  margin: 0 0 8px 0;
  font-size: 18px;
}

.last-msg {
  color: #606266;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  max-width: 280px;
  display: inline-block;
}
</style>
