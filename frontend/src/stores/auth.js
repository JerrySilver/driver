import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import { login as apiLogin, getCurrentUser } from '@/api/auth'

export const useAuthStore = defineStore('auth', () => {
  const token = ref(localStorage.getItem('token') || '')
  const user = ref(null)
  const lastErrorMessage = ref('')

  const isAuthenticated = computed(() => !!token.value)

  const resolveErrorMessage = (error, fallback = '请求失败') => {
    if (!error) return fallback
    if (error.response?.data?.detail) return error.response.data.detail
    if (error.code === 'ECONNABORTED') return '请求超时，请确认后端与数据库服务是否启动'
    if (!error.response) return '无法连接后端服务'
    return error.message || fallback
  }

  async function login(username, password) {
    lastErrorMessage.value = ''
    try {
      const data = await apiLogin(username, password)
      token.value = data.access_token
      localStorage.setItem('token', data.access_token)
      
      // 获取用户信息
      await fetchUser()
      return true
    } catch (error) {
      lastErrorMessage.value = resolveErrorMessage(error, '登录失败')
      console.error('登录失败:', error)
      return false
    }
  }

  async function fetchUser() {
    lastErrorMessage.value = ''
    try {
      const userData = await getCurrentUser()
      user.value = userData
      return userData
    } catch (error) {
      lastErrorMessage.value = resolveErrorMessage(error, '获取用户信息失败')
      console.error('获取用户信息失败:', error)
      return null
    }
  }

  function logout() {
    token.value = ''
    user.value = null
    lastErrorMessage.value = ''
    localStorage.removeItem('token')
  }

  return {
    token,
    user,
    lastErrorMessage,
    isAuthenticated,
    login,
    logout,
    fetchUser
  }
})
