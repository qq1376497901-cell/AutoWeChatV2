import request from './index'

export type AIProviderValue = 'openai' | 'deepseek' | 'claude' | 'doubao' | 'qwen' | 'local' | 'custom'

// ============== 类型定义 ==============

export interface AIConfig {
  id: number
  name: string
  provider: AIProviderValue
  base_url: string
  api_key: string
  model: string
  temperature: number
  max_tokens: number
  timeout: number
  is_active: boolean
  last_test_at?: string
  last_test_result?: string
  total_calls: number
  total_tokens: number
  created_at: string
  updated_at: string
}

export interface AIConfigCreate {
  name: string
  provider: AIProviderValue
  base_url: string
  api_key: string
  model: string
  temperature?: number
  max_tokens?: number
  timeout?: number
}

export interface AIConfigUpdate {
  name?: string
  provider?: AIProviderValue
  base_url?: string
  api_key?: string
  model?: string
  temperature?: number
  max_tokens?: number
  timeout?: number
}

export interface AITestRequest {
  base_url: string
  api_key: string
  model: string
}

export interface AIModelsRequest {
  base_url: string
  api_key: string
}

export interface AITestResult {
  success: boolean
  message: string
  model_info?: {
    name: string
    max_tokens?: number
  }
  response_time?: number
}

export interface AIPersona {
  id: number
  name: string
  icon: string
  description: string
  tone_examples?: string[]
  do_list?: string[]
  dont_list?: string[]
  is_preset: boolean
  is_active: boolean
  created_at: string
}

export interface AIPersonaCreate {
  name: string
  icon?: string
  description: string
  tone_examples?: string[]
  do_list?: string[]
  dont_list?: string[]
}

export interface AIPersonaUpdate {
  name?: string
  icon?: string
  description?: string
  tone_examples?: string[]
  do_list?: string[]
  dont_list?: string[]
}

export interface AIPersonaTrainRequest {
  contact_id?: number
  scope?: 'all' | 'recent_90d' | 'recent_30d' | string
  max_messages?: number
  min_reply_length?: number
  rebuild?: boolean
}

export interface AIPersonaTrainResponse {
  success: boolean
  persona_id: number
  profile_version: number
  processed_messages: number
  sample_pairs: number
  incremental?: boolean
  last_message_id?: number
  conflict_candidates?: string[]
  applied_corrections?: number
  updated_at: string
}

export interface AIPersonaProfile {
  persona_id: number
  contact_id?: number | null
  profile_version: number
  summary: Record<string, any>
  source_message_count: number
  sample_pairs: number
  updated_at: string
}

export interface AIUsageStats {
  total_calls: number
  total_tokens: number
  avg_response_time: number
  success_rate: number
  calls_change: number
  tokens_change: number
  response_time_change: number
  success_rate_change: number
}

export interface AITrendItem {
  date: string
  calls: number
  tokens: number
  success_rate: number
}

export interface AIUsageDistribution {
  type: string
  count: number
  percent: number
}

export type AICallScene = 'recommendations' | 'archive' | 'config_test' | 'fetch_models'

export interface AICallLogItem {
  id: number
  trace_id: string
  scene: AICallScene | string
  config_id?: number | null
  provider?: string | null
  model?: string | null
  url: string
  method: string
  attempt_label: string
  attempt_index: number
  response_status_code?: number | null
  success: boolean
  error_message?: string | null
  duration_ms?: number | null
  created_at: string
}

export interface AICallLogDetail extends AICallLogItem {
  request_headers_json?: Record<string, any> | null
  request_body_json?: Record<string, any> | null
  response_headers_json?: Record<string, any> | null
  response_body_text?: string | null
}

export interface AICallLogQuery {
  page?: number
  page_size?: number
  scene?: AICallScene | string
  success?: boolean
  provider?: string
  config_id?: number
  trace_id?: string
  keyword?: string
  time_from?: string
  time_to?: string
}

export interface AICallLogDeleteQuery {
  before?: string
  all?: boolean
}

// ============== 配置管理接口 ==============

export async function getAIConfigs(): Promise<{ items: AIConfig[]; total: number }> {
  return request.get('/ai/configs') as Promise<{ items: AIConfig[]; total: number }>
}

export async function getAIConfig(id: number): Promise<AIConfig> {
  return request.get(`/ai/configs/${id}`) as Promise<AIConfig>
}

export async function createAIConfig(data: AIConfigCreate): Promise<AIConfig> {
  return request.post('/ai/configs', data) as Promise<AIConfig>
}

export async function updateAIConfig(id: number, data: AIConfigUpdate): Promise<AIConfig> {
  return request.put(`/ai/configs/${id}`, data) as Promise<AIConfig>
}

export async function deleteAIConfig(id: number): Promise<void> {
  return request.delete(`/ai/configs/${id}`) as Promise<void>
}

export async function activateAIConfig(id: number): Promise<void> {
  return request.patch(`/ai/configs/${id}/activate`) as Promise<void>
}

export async function testAIConfig(id: number): Promise<AITestResult> {
  return request.post(`/ai/configs/${id}/test`) as Promise<AITestResult>
}

export async function testAIConnection(data: AITestRequest): Promise<AITestResult> {
  return request.post('/ai/configs/test', data) as Promise<AITestResult>
}

export async function fetchAIModels(data: AIModelsRequest): Promise<{ items: string[] }> {
  return request.post('/ai/configs/models', data) as Promise<{ items: string[] }>
}

// ============== AI 调用记录接口 ==============

export async function getAICallLogs(params: AICallLogQuery): Promise<{ items: AICallLogItem[]; total: number }> {
  return request.get('/ai/call-logs', { params }) as Promise<{ items: AICallLogItem[]; total: number }>
}

export async function getAICallLogDetail(id: number): Promise<AICallLogDetail> {
  return request.get(`/ai/call-logs/${id}`) as Promise<AICallLogDetail>
}

export async function clearAICallLogs(params: AICallLogDeleteQuery): Promise<{ success: boolean; deleted_count: number }> {
  return request.delete('/ai/call-logs', { params }) as Promise<{ success: boolean; deleted_count: number }>
}

// ============== 人格管理接口 ==============

export async function getAIPersonas(): Promise<{ presets: AIPersona[]; customs: AIPersona[] }> {
  return request.get('/ai/personas') as Promise<{ presets: AIPersona[]; customs: AIPersona[] }>
}

export async function createAIPersona(data: AIPersonaCreate): Promise<AIPersona> {
  return request.post('/ai/personas', data) as Promise<AIPersona>
}

export async function updateAIPersona(id: number, data: AIPersonaUpdate): Promise<AIPersona> {
  return request.put(`/ai/personas/${id}`, data) as Promise<AIPersona>
}

export async function deleteAIPersona(id: number): Promise<void> {
  return request.delete(`/ai/personas/${id}`) as Promise<void>
}

export async function activateAIPersona(id: number): Promise<void> {
  return request.patch(`/ai/personas/${id}/activate`) as Promise<void>
}

export async function trainAIPersona(id: number, data: AIPersonaTrainRequest): Promise<AIPersonaTrainResponse> {
  return request.post(`/ai/personas/${id}/train`, data) as Promise<AIPersonaTrainResponse>
}

export async function getAIPersonaProfile(id: number, contact_id?: number): Promise<AIPersonaProfile> {
  return request.get(`/ai/personas/${id}/profile`, {
    params: contact_id ? { contact_id } : {}
  }) as Promise<AIPersonaProfile>
}

export async function deleteAIPersonaProfile(id: number, contact_id?: number): Promise<{ success: boolean; deleted_count: number }> {
  return request.delete(`/ai/personas/${id}/profile`, {
    params: contact_id ? { contact_id } : {}
  }) as Promise<{ success: boolean; deleted_count: number }>
}

// ============== 使用统计接口 ==============

export async function getAITodayStats(): Promise<AIUsageStats> {
  return request.get('/ai/stats/today') as Promise<AIUsageStats>
}

export async function getAITrend(range: string = '7days'): Promise<{ data: AITrendItem[] }> {
  return request.get('/ai/stats/trend', { params: { range } }) as Promise<{ data: AITrendItem[] }>
}

export async function getAIUsageDistribution(): Promise<{ items: AIUsageDistribution[] }> {
  return request.get('/ai/stats/distribution') as Promise<{ items: AIUsageDistribution[] }>
}

// ============== 服务商预设 ==============

export const AI_PROVIDERS = [
  { value: 'openai', label: 'OpenAI', defaultUrl: 'https://api.openai.com/v1', models: ['gpt-4-turbo', 'gpt-4', 'gpt-3.5-turbo'] },
  { value: 'deepseek', label: 'DeepSeek', defaultUrl: 'https://api.deepseek.com', models: [] },
  { value: 'claude', label: 'Claude (Anthropic)', defaultUrl: 'https://api.anthropic.com', models: ['claude-3-opus', 'claude-3-sonnet', 'claude-3-haiku'] },
  { value: 'doubao', label: '豆包 (字节跳动)', defaultUrl: 'https://ark.cn-beijing.volces.com/api/v3', models: ['doubao-pro-32k', 'doubao-lite-32k'] },
  { value: 'qwen', label: '通义千问 (阿里云)', defaultUrl: 'https://dashscope.aliyuncs.com/api/v1', models: ['qwen-max', 'qwen-plus', 'qwen-turbo'] },
  { value: 'local', label: '本地模型', defaultUrl: 'http://localhost:11434/v1', models: [] },
  { value: 'custom', label: '自定义', defaultUrl: '', models: [] }
] as const
