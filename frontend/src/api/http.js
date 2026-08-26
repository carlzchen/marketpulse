import axios from 'axios'
import { useAuthStore } from '../stores/useAuthStore'

const http = axios.create({ baseURL: '/api/v1', timeout: 20000 })

// 自动附加 Bearer 令牌
http.interceptors.request.use((config) => {
  const auth = useAuthStore()
  if (auth.token) config.headers.Authorization = `Bearer ${auth.token}`
  return config
})

// 401 → 登出并跳转登录页
http.interceptors.response.use(
  (res) => res.data,
  (error) => {
    if (error.response?.status === 401) {
      const auth = useAuthStore()
      auth.logout()
      if (!window.location.pathname.startsWith('/login')) {
        window.location.href = '/login'
      }
    }
    return Promise.reject(error)
  },
)

export default http
