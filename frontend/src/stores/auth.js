import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import api, { clearAuth, clearAdminAuth } from '@/utils/api'

const TOKEN_KEY = 'token'
const ADMIN_TOKEN_KEY = 'adminToken'
const USER_KEY = 'user'

export const useAuthStore = defineStore('auth', () => {
  const token = ref(localStorage.getItem(TOKEN_KEY) || '')
  const adminToken = ref(localStorage.getItem(ADMIN_TOKEN_KEY) || '')
  const user = ref(JSON.parse(localStorage.getItem(USER_KEY) || 'null'))

  const isAuthenticated = computed(() => !!token.value)
  const isAdminAuthenticated = computed(() => !!adminToken.value)

  async function login(username, password) {
    const response = await api.post('/auth/login', { username, password })
    token.value = response.data.access_token
    localStorage.setItem(TOKEN_KEY, response.data.access_token)
    await fetchUser()
    return response.data
  }

  async function register(username, email, password) {
    const response = await api.post('/auth/register', { username, email, password })
    return response.data
  }

  async function fetchUser() {
    try {
      const response = await api.get('/auth/me')
      user.value = response.data
      localStorage.setItem(USER_KEY, JSON.stringify(response.data))
    } catch (e) {
      console.error('获取用户信息失败', e)
    }
  }

  async function adminLogin(username, password) {
    const response = await api.post('/admin/login', { username, password })
    adminToken.value = response.data.access_token
    localStorage.setItem(ADMIN_TOKEN_KEY, response.data.access_token)
    return response.data
  }

  function logout() {
    token.value = ''
    user.value = null
    clearAuth()
  }

  function adminLogout() {
    adminToken.value = ''
    clearAdminAuth()
  }

  return {
    token,
    adminToken,
    user,
    isAuthenticated,
    isAdminAuthenticated,
    login,
    register,
    fetchUser,
    adminLogin,
    logout,
    adminLogout
  }
})
