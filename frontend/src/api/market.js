import http from './http'

// 行情
export const fetchQuotes = (params) => http.get('/quotes', { params })
export const fetchQuote = (code) => http.get(`/quotes/${code}`)
export const fetchQuoteHistory = (code, days = 30) =>
  http.get(`/quotes/${code}/history`, { params: { days } })
export const fetchRefresh = () => http.get('/market/refresh')

// 认证
export const login = (body) => http.post('/auth/login', body)
