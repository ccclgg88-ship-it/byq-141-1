import axios from 'axios'
import { ElMessage } from 'element-plus'

const TOKEN_KEY = 'token'
const ADMIN_TOKEN_KEY = 'adminToken'

function getToken() {
  return localStorage.getItem(TOKEN_KEY) || ''
}

function getAdminToken() {
  return localStorage.getItem(ADMIN_TOKEN_KEY) || ''
}

function clearAuth() {
  localStorage.removeItem(TOKEN_KEY)
  localStorage.removeItem('user')
}

function clearAdminAuth() {
  localStorage.removeItem(ADMIN_TOKEN_KEY)
}

const api = axios.create({
  baseURL: '/api',
  timeout: 30000
})

api.interceptors.request.use(
  (config) => {
    const token = getToken()
    if (token) {
      config.headers.Authorization = `Bearer ${token}`
    }
    return config
  },
  (error) => {
    return Promise.reject(error)
  }
)

api.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response?.status === 401) {
      clearAuth()
      if (!window.location.pathname.startsWith('/login') && !window.location.pathname.startsWith('/admin')) {
        window.location.href = '/login'
      }
    }
    if (error.response?.data?.detail) {
      ElMessage.error(error.response.data.detail)
    }
    return Promise.reject(error)
  }
)

const adminApi = axios.create({
  baseURL: '/api',
  timeout: 30000
})

adminApi.interceptors.request.use(
  (config) => {
    const token = getAdminToken()
    if (token) {
      config.headers.Authorization = `Bearer ${token}`
    }
    return config
  },
  (error) => {
    return Promise.reject(error)
  }
)

adminApi.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response?.status === 401) {
      clearAdminAuth()
      window.location.href = '/admin/login'
    }
    if (error.response?.data?.detail) {
      ElMessage.error(error.response.data.detail)
    }
    return Promise.reject(error)
  }
)

export { api, adminApi, getToken, getAdminToken, clearAuth, clearAdminAuth }
export default api
