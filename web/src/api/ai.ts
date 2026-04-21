import request from './index'

export type RecommendationMode = 'recommend' | 'semi_auto' | 'auto'

export interface RecommendationRequest {
  contact_id: number
  style?: 'formal' | 'friendly' | 'concise' | 'humorous'
  custom_prompt?: string
  context_count?: number
  mode?: RecommendationMode
  candidate_count?: number
  need_scores?: boolean
  preview_only?: boolean
}

export interface RecommendationCandidate {
  id?: number | null
  text: string
  style_score?: number | null
  sendability_score?: number | null
  risk_level?: 'low' | 'medium' | 'high' | string | null
  risk_tags?: string[] | null
}

export interface RecommendationResponse {
  recommendations: string[]
  recommendation_ids?: number[]
  candidates?: RecommendationCandidate[]
  mode?: RecommendationMode | string
  needs_human_confirm?: boolean
  auto_sent?: boolean
  model: string
  usage: {
    prompt_tokens: number
    completion_tokens: number
  }
}

export interface AcceptRecommendationRequest {
  selected_index: number
  send_now?: boolean
  edited_text?: string
  dry_run?: boolean
}

export interface RecommendationModeConfig {
  contact_id?: number | null
  mode: RecommendationMode | string
  enabled: boolean
  confidence_threshold: number
  cooldown_seconds: number
  allow_auto_send: boolean
  source?: string
}

export interface RecommendationModeUpdateRequest {
  contact_id?: number
  mode: RecommendationMode | string
  enabled: boolean
  confidence_threshold?: number
  cooldown_seconds?: number
  allow_auto_send?: boolean
}

export interface ArchiveBuildRequest {
  talker_id: number
  chunk_size?: number
  max_chars?: number
  force?: boolean
}

export interface ArchiveBuildResponse {
  talker_id: number
  processed_messages: number
  chunks_created: number
  memories_created: number
  keywords_upserted: number
  used_ai: boolean
}

export interface ArchiveMemoryResponse {
  talker_id: number
  period_type: string
  period_start: string
  period_end: string
  source_chunk_count: number
  memory: Record<string, any>
}

export interface ArchiveKeywordItem {
  keyword: string
  normalized_keyword: string
  weight: number
  last_seen_at?: string
}

export interface ArchiveKeywordListResponse {
  talker_id: number
  items: ArchiveKeywordItem[]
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

export interface SessionAIStatusQuery {
  session_id?: number
  keyword?: string
  exclude_official?: boolean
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

// AI鎺ㄨ崘鐩稿叧
export async function generateRecommendations(data: RecommendationRequest): Promise<RecommendationResponse> {
  return request.post('/ai/recommendations', data) as Promise<RecommendationResponse>
}

export function acceptRecommendation(id: number, data: AcceptRecommendationRequest) {
  return request.post(`/ai/recommendations/${id}/accept`, data)
}

export async function getRecommendationMode(contact_id?: number): Promise<RecommendationModeConfig> {
  return request.get('/ai/recommendations/mode', {
    params: contact_id ? { contact_id } : {}
  }) as Promise<RecommendationModeConfig>
}

export async function setRecommendationMode(data: RecommendationModeUpdateRequest): Promise<RecommendationModeConfig> {
  return request.post('/ai/recommendations/mode', data) as Promise<RecommendationModeConfig>
}

export async function rebuildArchive(data: ArchiveBuildRequest): Promise<ArchiveBuildResponse> {
  return request.post('/ai/archive/rebuild', data) as Promise<ArchiveBuildResponse>
}

export async function incrementalArchive(data: ArchiveBuildRequest): Promise<ArchiveBuildResponse> {
  return request.post('/ai/archive/incremental', data) as Promise<ArchiveBuildResponse>
}

export async function getArchiveMemory(talker_id: number): Promise<ArchiveMemoryResponse> {
  return request.get(`/ai/archive/${talker_id}/memory`) as Promise<ArchiveMemoryResponse>
}

export async function getArchiveKeywords(talker_id: number, limit: number = 30): Promise<ArchiveKeywordListResponse> {
  return request.get(`/ai/archive/${talker_id}/keywords`, {
    params: { limit }
  }) as Promise<ArchiveKeywordListResponse>
}

// 鑱婂ぉ缁熻鐩稿叧
export async function getChatStats(contact_id: number, time_range: string = '7days'): Promise<ChatStats> {
  return request.get(`/ai/chat-stats/${contact_id}`, {
    params: { time_range }
  }) as Promise<ChatStats>
}

export async function getSessionAIStatus(params?: SessionAIStatusQuery): Promise<SessionAIStatusListResponse> {
  return request.get('/sessions/ai-status', {
    params: params || {}
  }) as Promise<SessionAIStatusListResponse>
}

export async function getOverviewStats(): Promise<OverviewStats> {
  return request.get('/ai/overview-stats') as Promise<OverviewStats>
}

export async function getFollowupReminders(): Promise<FollowupRemindersResponse> {
  return request.get('/ai/followup-reminders') as Promise<FollowupRemindersResponse>
}
