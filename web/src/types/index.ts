export type UserType = 'contact' | 'chatroom'
export type Level = 'A' | 'B' | 'C' | 'D'

export interface WechatUser {
  id: number
  user_name: string
  user_type: UserType
  nick_name?: string
  alias?: string
  remark?: string
  is_friend?: boolean
  level?: Level
  description?: string
  is_starred: boolean
  last_msg_time?: string
  last_msg_content?: string
  unread_count: number
  owner_wxid?: string
  created_at: string
  updated_at: string
}

export interface Message {
  id: number
  wechat_seq?: string
  wechat_msg_id?: string
  talker_id: number
  talker_wxid: string
  is_chatroom: boolean
  sender_wxid?: string
  sender_name?: string
  is_self: boolean
  msg_type: number
  sub_type: number
  content?: string
  is_read: boolean
  is_recommended: boolean
  msg_time: string
  created_at: string
}

export interface Conversation extends WechatUser {
}

export interface Tag {
  id: number
  name: string
  color: string
  sort_order: number
  created_at: string
}

export interface AIRecommendation {
  id: number
  message_id: number
  user_id: number
  provider?: string
  model?: string
  recommendation: string
  is_accepted: boolean
  created_at: string
}

export interface SyncStatus {
  task_id: string
  status: 'pending' | 'running' | 'success' | 'failed'
  progress?: number
  total_count?: number
  synced_count?: number
  error_msg?: string
}
