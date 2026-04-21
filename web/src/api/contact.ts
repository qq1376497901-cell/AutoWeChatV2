import request from './index'
import type { Response, PageResponse } from './index'

export interface Contact {
  id: number
  user_name: string
  user_type: string
  nick_name?: string
  alias?: string
  remark?: string
  is_friend?: boolean
  level?: string
  description?: string
  is_starred: boolean
  last_msg_time?: string
  last_msg_content?: string
  unread_count: number
  created_at: string
  updated_at: string
}

export interface ContactListParams {
  page?: number
  page_size?: number
  keyword?: string
  level?: string
  is_starred?: boolean
  sort_by?: string
  sort_order?: string
}

export interface WechatContactPayload {
  userName: string
  nickName?: string
  alias?: string
  remark?: string
  isFriend?: boolean
}

export interface ContactSyncResponse {
  synced_count: number
  cleanup_candidate_count: number
  contacts: WechatContactPayload[]
}

export interface ContactCleanupRequest {
  keep_user_names?: string[]
}

export interface ContactCleanupResponse {
  deleted_count: number
}

export async function getContacts(params?: ContactListParams): Promise<Response<PageResponse<Contact>>> {
  return request.get('/contacts', { params })
}

export async function getContact(id: number): Promise<Response<Contact>> {
  return request.get(`/contacts/${id}`)
}

export async function syncContacts(): Promise<ContactSyncResponse> {
  return request.post('/contacts/sync')
}

export async function cleanupContacts(data?: ContactCleanupRequest): Promise<ContactCleanupResponse> {
  return request.post('/contacts/cleanup', data ?? {})
}

export async function updateContact(id: number, data: Partial<Contact>): Promise<Response<Contact>> {
  return request.put(`/contacts/${id}`, data)
}

export async function toggleContactStar(id: number): Promise<{ id: number; is_starred: boolean }> {
  return request.patch(`/contacts/${id}/star`)
}
