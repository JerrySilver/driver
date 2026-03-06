import axios from 'axios'
import { ElMessage } from 'element-plus'

const REQUEST_TIMEOUT_MS = 15000
const NETWORK_ERROR_TOAST_GAP_MS = 6000

let lastNetworkErrorToastAt = 0

const shouldThrottleNetworkToast = () => {
  const now = Date.now()
  if (now - lastNetworkErrorToastAt < NETWORK_ERROR_TOAST_GAP_MS) {
    return true
  }
  lastNetworkErrorToastAt = now
  return false
}

const isTimeoutError = (error) => {
  return error?.code === 'ECONNABORTED' || String(error?.message || '').toLowerCase().includes('timeout')
}

const request = axios.create({
  baseURL: '/api',
  timeout: REQUEST_TIMEOUT_MS
})

// 请求拦截器
request.interceptors.request.use(
  config => {
    const token = localStorage.getItem('token')
    if (token) {
      config.headers.Authorization = `Bearer ${token}`
    }
    return config
  },
  error => {
    return Promise.reject(error)
  }
)

// 响应拦截器
request.interceptors.response.use(
  response => {
    return response.data
  },
  error => {
    if (error.response) {
      const { status, data, config } = error.response
      const requestUrl = config?.url || ''
      
      if (status === 401) {
        if (requestUrl.includes('/auth/login')) {
          ElMessage.error(data?.detail || '用户名或密码错误')
        } else {
          ElMessage.error('未授权，请重新登录')
          localStorage.removeItem('token')
          window.location.href = '/login'
        }
      } else if (status === 404) {
        ElMessage.error('请求的资源不存在')
      } else if (status === 500) {
        ElMessage.error(data?.detail || '服务器错误')
      } else {
        ElMessage.error(data?.detail || '请求失败')
      }
    } else {
      if (shouldThrottleNetworkToast()) {
        return Promise.reject(error)
      }

      if (isTimeoutError(error)) {
        ElMessage.error(`请求超时（>${REQUEST_TIMEOUT_MS / 1000}s），请确认后端和数据库服务正常`)
      } else {
        ElMessage.error('无法连接后端服务，请检查 API 服务是否已启动')
      }
    }
    
    return Promise.reject(error)
  }
)

export default request
