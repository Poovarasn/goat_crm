import axios from 'axios'

const api = axios.create({
  baseURL: '/api/v1',
  headers: {
    'Content-Type': 'application/json',
  },
})

api.interceptors.request.use((config) => {
  const token = localStorage.getItem('goat_crm_token')
  if (token) {
    config.headers.Authorization = `Bearer ${token}`
  }
  return config
})

function formatValidationDetail(detail: unknown): unknown {
  if (typeof detail === 'string' || detail == null) return detail
  if (Array.isArray(detail)) {
    const messages = detail
      .map((item) => {
        if (typeof item === 'string') return item
        if (item && typeof item === 'object') {
          const obj = item as { loc?: unknown[]; msg?: unknown }
          const loc = Array.isArray(obj.loc)
            ? obj.loc.filter((part) => part !== 'body').join('.')
            : ''
          const msg = typeof obj.msg === 'string' ? obj.msg : JSON.stringify(item)
          return loc ? `${loc}: ${msg}` : msg
        }
        return String(item)
      })
      .filter(Boolean)
    return messages.length > 0 ? messages.join('; ') : 'Validation error.'
  }
  if (typeof detail === 'object') {
    const obj = detail as { msg?: unknown; message?: unknown }
    if (typeof obj.msg === 'string') return obj.msg
    if (typeof obj.message === 'string') return obj.message
    return JSON.stringify(detail)
  }
  return String(detail)
}

api.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response?.data && typeof error.response.data === 'object' && 'detail' in error.response.data) {
      error.response.data.detail = formatValidationDetail(error.response.data.detail)
    }
    if (error.response?.status === 401 && !window.location.pathname.includes('/login')) {
      localStorage.removeItem('goat_crm_token')
      localStorage.removeItem('goat_crm_user')
      window.location.href = '/login'
    }
    return Promise.reject(error)
  }
)

export default api
