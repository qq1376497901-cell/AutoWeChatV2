import request from './index'
import type { Response } from './index'

export interface Session {
  id: number
  user_name: string
  user_type: string  // contact / chatroom
  nick_name?: string
  remark?: string
  level?: string     // A/B/C/D
  last_msg_time?: string
  last_msg_content?: string
  unread_count: number
  is_starred: boolean
}

export interface SessionListResponse {
  items: Session[]
  total: number
}

export interface SessionSyncResponse {
  synced_count: number
  sessions: any[]
}

export interface SessionListParams {
  keyword?: string
  exclude_official?: boolean
}

export interface IncrementalSyncResponse {
  sessions_updated: number
  messages_synced: number
  has_new_messages: boolean
  updated_session_ids?: number[]
  updated_user_names?: string[]
}

/**
 * 获取会话列表
 */
export async function getSessions(params?: SessionListParams): Promise<SessionListResponse> {
  return request.get('/sessions', {
    params: {
      exclude_official: true,
      ...(params || {})
    }
  })
}

/**
 * 同步会话
 */
export async function syncSessions(): Promise<SessionSyncResponse> {
  return request.post('/sessions/sync')
}

/**
 * 增量同步会话和消息
 */
export async function incrementalSyncSessions(): Promise<IncrementalSyncResponse> {
  return request.post('/sessions/incremental-sync')
}
