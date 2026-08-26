import http from './http'

// 筛选
export const fetchPresets = () => http.get('/filters/presets')
export const runFilter = (body) => http.post('/filters/run', body)
export const fetchCustomFilters = () => http.get('/filters/custom')
export const saveCustomFilter = (body) => http.post('/filters/custom', body)
export const deleteCustomFilter = (id) => http.delete(`/filters/custom/${id}`)

// 提醒
export const fetchAlerts = () => http.get('/alerts')
export const createAlert = (body) => http.post('/alerts', body)
export const toggleAlert = (id, enabled) => http.put(`/alerts/${id}/toggle`, { enabled })
export const deleteAlert = (id) => http.delete(`/alerts/${id}`)
export const runAlert = (id) => http.post(`/alerts/${id}/run`)
export const fetchAlertHistory = (id) => http.get(`/alerts/${id}/history`)

// 设置
export const fetchSettings = () => http.get('/settings')
export const updateSettings = (body) => http.put('/settings', body)
