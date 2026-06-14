import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import api from '@/utils/api'

export const useAuthStore = defineStore('auth', () => {
  const token = ref(localStorage.getItem('token') || '')
  const adminToken = ref(localStorage.getItem('adminToken') || '')
  const user = ref(JSON.parse(localStorage.getItem('user') || 'null'))

  const isAuthenticated = computed(() => !!token.value)
  const isAdminAuthenticated = computed(() => !!adminToken.value)

  async function login(username, password) {
    const response = await api.post('/auth/login', { username, password })
    token.value = response.data.access_token
    localStorage.setItem('token', response.data.access_token)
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
      localStorage.setItem('user', JSON.stringify(response.data))
    } catch (e) {
      console.error('获取用户信息失败', e)
    }
  }

  async function adminLogin(username, password) {
    const response = await api.post('/admin/login', { username, password })
    adminToken.value = response.data.access_token
    localStorage.setItem('adminToken', response.data.access_token)
    return response.data
  }

  function logout() {
    token.value = ''
    user.value = null
    localStorage.removeItem('token')
    localStorage.removeItem('user')
  }

  function adminLogout() {
    adminToken.value = ''
    localStorage.removeItem('adminToken')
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
