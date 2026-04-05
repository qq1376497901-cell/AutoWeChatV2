import request from './index'

// ============== 类型定义 ==============

export interface AIConfig {
  id: number
  name: string
  provider: 'openai' | 'deepseek' | 'claude' | 'doubao' | 'qwen' | 'local' | 'custom'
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
  provider: 'openai' | 'deepseek' | 'claude' | 'doubao' | 'qwen' | 'local' | 'custom'
  base_url: string
  api_key: string
  model: string
  temperature?: number
  max_tokens?: number
  timeout?: number
}

export interface AIConfigUpdate {
  name?: string
  provider?: string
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

// ============== 配置管理接口 ==============

// 获取配置列表
export async function getAIConfigs(): Promise<{ items: AIConfig[]; total: number }> {
  return request.get('/ai/configs') as Promise<{ items: AIConfig[]; total: number }>
}

// 获取单个配置
export async function getAIConfig(id: number): Promise<AIConfig> {
  return request.get(`/ai/configs/${id}`) as Promise<AIConfig>
}

// 创建配置
export async function createAIConfig(data: AIConfigCreate): Promise<AIConfig> {
  return request.post('/ai/configs', data) as Promise<AIConfig>
}

// 更新配置
export async function updateAIConfig(id: number, data: AIConfigUpdate): Promise<AIConfig> {
  return request.put(`/ai/configs/${id}`, data) as Promise<AIConfig>
}

// 删除配置
export async function deleteAIConfig(id: number): Promise<void> {
  return request.delete(`/ai/configs/${id}`) as Promise<void>
}

// 激活配置
export async function activateAIConfig(id: number): Promise<void> {
  return request.patch(`/ai/configs/${id}/activate`) as Promise<void>
}

// 测试连接 (已保存的配置)
export async function testAIConfig(id: number): Promise<AITestResult> {
  return request.post(`/ai/configs/${id}/test`) as Promise<AITestResult>
}

// 测试连接 (未保存的配置)
export async function testAIConnection(data: AITestRequest): Promise<AITestResult> {
  return request.post('/ai/configs/test', data) as Promise<AITestResult>
}

// 拉取模型列表（实时）
export async function fetchAIModels(data: AIModelsRequest): Promise<{ items: string[] }> {
  return request.post('/ai/configs/models', data) as Promise<{ items: string[] }>
}

// ============== 人格管理接口 ==============

// 获取人格列表
export async function getAIPersonas(): Promise<{ presets: AIPersona[]; customs: AIPersona[] }> {
  return request.get('/ai/personas') as Promise<{ presets: AIPersona[]; customs: AIPersona[] }>
}

// 创建自定义人格
export async function createAIPersona(data: AIPersonaCreate): Promise<AIPersona> {
  return request.post('/ai/personas', data) as Promise<AIPersona>
}

// 更新自定义人格
export async function updateAIPersona(id: number, data: AIPersonaUpdate): Promise<AIPersona> {
  return request.put(`/ai/personas/${id}`, data) as Promise<AIPersona>
}

// 删除自定义人格
export async function deleteAIPersona(id: number): Promise<void> {
  return request.delete(`/ai/personas/${id}`) as Promise<void>
}

// 激活人格
export async function activateAIPersona(id: number): Promise<void> {
  return request.patch(`/ai/personas/${id}/activate`) as Promise<void>
}

// ============== 使用统计接口 ==============

// 获取今日统计
export async function getAITodayStats(): Promise<AIUsageStats> {
  return request.get('/ai/stats/today') as Promise<AIUsageStats>
}

// 获取趋势数据
export async function getAITrend(range: string = '7days'): Promise<{ data: AITrendItem[] }> {
  return request.get('/ai/stats/trend', { params: { range } }) as Promise<{ data: AITrendItem[] }>
}

// 获取功能使用分布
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
]
