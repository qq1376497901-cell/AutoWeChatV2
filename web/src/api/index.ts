import axios from 'axios'

const request = axios.create({
  baseURL: '/api/v1',
  timeout: 30000
})

request.interceptors.response.use(
  (response) => {
    return response.data
  },
  (error) => {
    console.error('API Error:', error)
    return Promise.reject(error)
  }
)

export interface Response<T = any> {
  code?: number
  message?: string
  data?: T
  // 直接返回数据的情况
  items?: T extends any[] ? T : never
  total?: number
  page?: number
  page_size?: number
  synced_count?: number
}

export interface PageResponse<T = any> {
  items: T[]
  total: number
  page: number
  page_size: number
}

export default request
