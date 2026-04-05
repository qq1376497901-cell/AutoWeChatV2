import request from './index'

export interface Message {
  id: number
  wechat_seq?: number
  talker_wxid: string
  sender_wxid?: string
  sender_name?: string
  is_self: boolean
  msg_type: number
  content?: string
  msg_time: string
  is_read: boolean
}

export interface MessageListResponse {
  items: Message[]
  total: number
  has_more: boolean
}

export interface MessageSyncParams {
  talker_wxid: string
  time_start?: string  // YYYY-MM-DD
  time_end?: string    // YYYY-MM-DD
  limit?: number
}

export interface MessageSyncResponse {
  synced_count: number
  messages: any[]
}

/**
 * 获取消息列表
 */
export async function getMessages(talkerId: number, page: number = 1, pageSize: number = 50): Promise<MessageListResponse> {
  return request.get(`/messages/${talkerId}`, {
    params: { page, page_size: pageSize }
  })
}

/**
 * 同步消息
 */
export async function syncMessages(params: MessageSyncParams): Promise<MessageSyncResponse> {
  return request.post('/messages/sync', params)
}

/**
 * 同步所有会话的最近消息
 */
export async function syncAllMessages(days: number = 7): Promise<{ synced_count: number; errors: string[] }> {
  return request.post('/messages/sync-all', null, {
    params: { days }
  })
}
