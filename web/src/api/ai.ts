import request from './index'

export interface RecommendationRequest {
  contact_id: number
  style?: 'formal' | 'friendly' | 'concise' | 'humorous'
  custom_prompt?: string
  context_count?: number
}

export interface RecommendationResponse {
  recommendations: string[]
  model: string
  usage: {
    prompt_tokens: number
    completion_tokens: number
  }
}

export interface AcceptRecommendationRequest {
  selected_index: number
}

export interface ActiveSlot {
  time: string
  percent: number
}

export interface MsgTypeStat {
  type: string
  name: string
  icon: string
  count: number
  percent: number
}

export interface ChatStats {
  conversation_count: number
  total_messages: number
  self_initiated: number
  other_initiated: number
  active_slots: ActiveSlot[]
  self_reply_avg?: number
  other_reply_avg?: number
  msg_types: MsgTypeStat[]
  keywords: string[]
}

export interface SessionChatStats {
  today_count: number
  yesterday_count: number
  last_7days_count: number
}

export interface SessionAIStatus {
  session_id: number
  has_ai_recommendation: boolean
  chat_stats: SessionChatStats
}

export interface SessionAIStatusListResponse {
  items: SessionAIStatus[]
}

export interface OverviewStats {
  today_conversations: number
  ai_recommendations_used: number
  pending_followups: number
}

export interface FollowupReminder {
  contact_id: number
  contact_name: string
  last_msg_time: string
  reason: string
  suggestion: string
}

export interface FollowupRemindersResponse {
  items: FollowupReminder[]
}

// AI推荐相关
export async function generateRecommendations(data: RecommendationRequest): Promise<RecommendationResponse> {
  return request.post('/ai/recommendations', data) as Promise<RecommendationResponse>
}

export function acceptRecommendation(id: number, data: AcceptRecommendationRequest) {
  return request.post(`/ai/recommendations/${id}/accept`, data)
}

// 聊天统计相关
export async function getChatStats(contact_id: number, time_range: string = '7days'): Promise<ChatStats> {
  return request.get(`/ai/chat-stats/${contact_id}`, {
    params: { time_range }
  }) as Promise<ChatStats>
}

export async function getSessionAIStatus(keyword?: string): Promise<SessionAIStatusListResponse> {
  return request.get('/sessions/ai-status', {
    params: keyword ? { keyword } : {}
  }) as Promise<SessionAIStatusListResponse>
}

export async function getOverviewStats(): Promise<OverviewStats> {
  return request.get('/ai/overview-stats') as Promise<OverviewStats>
}

export async function getFollowupReminders(): Promise<FollowupRemindersResponse> {
  return request.get('/ai/followup-reminders') as Promise<FollowupRemindersResponse>
}
