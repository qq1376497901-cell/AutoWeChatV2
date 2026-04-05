<template>
  <div class="chat-detail">
    <div class="chat-header">
      <div class="user-info">
        <el-avatar :size="40">{{ conversation?.nick_name?.charAt(0) || '?' }}</el-avatar>
        <span class="name">{{ conversation?.remark || conversation?.nick_name || '未知' }}</span>
      </div>
      <div class="actions">
        <el-button size="small" @click="showInitDialog = true">初始化</el-button>
        <el-button size="small" type="primary" @click="showSyncDialog = true">同步</el-button>
      </div>
      <div v-if="syncStatus" class="sync-progress">
        <el-progress :percentage="syncStatus.progress || 0" :status="progressStatus" />
      </div>
    </div>

    <div class="messages-area" ref="messagesArea">
      <div v-for="msg in messages" :key="msg.id" class="message-item" :class="{ self: msg.is_self }">
        <div class="msg-time">{{ formatTime(msg.msg_time) }}</div>
        <div class="msg-bubble">
          {{ msg.content }}
        </div>
      </div>
    </div>

    <div class="input-area">
      <div class="toolbar">
        <el-button link>📎</el-button>
        <el-button link>😊</el-button>
      </div>
      <el-input
        v-model="inputText"
        type="textarea"
        :rows="3"
        placeholder="输入消息..."
      />
      <div class="send-bar">
        <el-button @click="generateRecommend">生成推荐</el-button>
        <el-button type="primary">发送</el-button>
      </div>
    </div>

    <el-dialog v-model="showInitDialog" title="初始化历史消息" width="400px">
      <el-form label-position="top">
        <el-form-item label="开始时间">
          <el-date-picker v-model="initTimeStart" type="date" />
        </el-form-item>
        <el-form-item label="结束时间">
          <el-date-picker v-model="initTimeEnd" type="date" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="showInitDialog = false">取消</el-button>
        <el-button type="primary" @click="doInit">确认初始化</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="showSyncDialog" title="同步消息" width="400px">
      <el-radio-group v-model="syncOption">
        <el-radio label="7d">最近7天</el-radio>
        <el-radio label="30d">最近30天</el-radio>
        <el-radio label="custom">自定义范围</el-radio>
      </el-radio-group>
      <el-form v-if="syncOption === 'custom'" label-position="top" style="margin-top: 16px;">
        <el-form-item label="开始时间">
          <el-date-picker v-model="syncTimeStart" type="date" />
        </el-form-item>
        <el-form-item label="结束时间">
          <el-date-picker v-model="syncTimeEnd" type="date" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="showSyncDialog = false">取消</el-button>
        <el-button type="primary" @click="doSync">确认同步</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { useRoute } from 'vue-router'
import type { Message, Conversation, SyncStatus } from '@/types'

const route = useRoute()

const messagesArea = ref<HTMLElement>()
const messages = ref<Message[]>([])
const conversation = ref<Conversation>()
const inputText = ref('')

const showInitDialog = ref(false)
const showSyncDialog = ref(false)
const initTimeStart = ref()
const initTimeEnd = ref()
const syncOption = ref('7d')
const syncTimeStart = ref()
const syncTimeEnd = ref()
const syncStatus = ref<SyncStatus | null>(null)

const progressStatus = computed(() => {
  if (!syncStatus.value) return ''
  if (syncStatus.value.status === 'failed') return 'exception'
  if (syncStatus.value.status === 'success') return 'success'
  return ''
})

function formatTime(time: string) {
  return new Date(time).toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit' })
}

function generateRecommend() {
  // TODO: 实现 AI 推荐
}

async function doInit() {
  // TODO: 调用初始化接口
  showInitDialog.value = false
}

async function doSync() {
  // TODO: 调用同步接口
  showSyncDialog.value = false
}

onMounted(() => {
  // TODO: 加载消息和会话信息
})
</script>

<style scoped>
.chat-detail {
  height: 100%;
  display: flex;
  flex-direction: column;
}

.chat-header {
  padding: 12px 20px;
  border-bottom: 1px solid #e4e7ed;
  display: flex;
  align-items: center;
  gap: 16px;
}

.user-info {
  display: flex;
  align-items: center;
  gap: 12px;
  flex: 1;
}

.name {
  font-size: 16px;
  font-weight: 500;
}

.sync-progress {
  width: 200px;
}

.messages-area {
  flex: 1;
  overflow-y: auto;
  padding: 20px;
  background: #f5f7fa;
}

.message-item {
  margin-bottom: 16px;
}

.message-item.self {
  display: flex;
  flex-direction: column;
  align-items: flex-end;
}

.msg-time {
  font-size: 12px;
  color: #909399;
  text-align: center;
  margin-bottom: 8px;
}

.msg-bubble {
  background: #fff;
  padding: 12px 16px;
  border-radius: 8px;
  max-width: 60%;
  display: inline-block;
}

.message-item.self .msg-bubble {
  background: #d1edff;
}

.input-area {
  padding: 16px 20px;
  border-top: 1px solid #e4e7ed;
}

.toolbar {
  margin-bottom: 8px;
}

.send-bar {
  margin-top: 12px;
  text-align: right;
}
</style>
