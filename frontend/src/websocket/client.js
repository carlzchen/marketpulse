import { useQuotesStore } from '../stores/useQuotesStore'
import { useNotifyStore } from '../stores/useNotifyStore'
import { useAuthStore } from '../stores/useAuthStore'

let instance = null

function decodeUid(token) {
  try {
    const b64 = token
      .split('.')[0]
      .replace(/-/g, '+')
      .replace(/_/g, '/')
    const raw = atob(b64.padEnd(Math.ceil(b64.length / 4) * 4, '='))
    return JSON.parse(raw).uid
  } catch {
    return null
  }
}

function wsUrl() {
  const auth = useAuthStore()
  const proto = location.protocol === 'https:' ? 'wss' : 'ws'
  const uid = decodeUid(auth.token) || 1
  return `${proto}://${location.host}/ws/${uid}`
}

class WsClient {
  constructor() {
    this.ws = null
    this.connected = false
    this._retryDelay = 1000
    this._reconnectTimer = null
    this._pingTimer = null
    this._closed = false
  }

  /** 建立连接（登录后调用）；未登录无令牌时跳过 */
  connect() {
    if (this._closed || this.ws) return
    this._closed = false
    this._open()
  }

  close() {
    this._closed = true
    clearTimeout(this._reconnectTimer)
    this._stopHeartbeat()
    if (this.ws) {
      this.ws.onclose = null
      this.ws.close()
      this.ws = null
    }
    this.connected = false
    useNotifyStore().setWsStatus(false)
  }

  _open() {
    try {
      this.ws = new WebSocket(wsUrl())
    } catch {
      this._scheduleReconnect()
      return
    }
    this.ws.onopen = () => {
      this.connected = true
      this._retryDelay = 1000
      this._startHeartbeat()
      useNotifyStore().setWsStatus(true)
    }
    this.ws.onmessage = (e) => this._dispatch(e.data)
    this.ws.onclose = () => {
      this.connected = false
      this._stopHeartbeat()
      this.ws = null
      useNotifyStore().setWsStatus(false)
      this._scheduleReconnect()
    }
    this.ws.onerror = () => {
      if (this.ws) this.ws.close()
    }
  }

  _scheduleReconnect() {
    if (this._closed) return
    clearTimeout(this._reconnectTimer)
    this._reconnectTimer = setTimeout(() => this._open(), this._retryDelay)
    this._retryDelay = Math.min(this._retryDelay * 2, 30000)
  }

  _startHeartbeat() {
    this._stopHeartbeat()
    this._pingTimer = setInterval(() => {
      if (this.ws && this.ws.readyState === WebSocket.OPEN) this.ws.send('ping')
    }, 30000)
  }

  _stopHeartbeat() {
    clearInterval(this._pingTimer)
  }

  _dispatch(raw) {
    let msg
    try {
      msg = JSON.parse(raw)
    } catch {
      return
    }
    if (msg.type === 'quote_update') {
      useQuotesStore().applyUpdate(msg) // 行情增量
    } else if (msg.type === 'alert_result' || msg.title) {
      useNotifyStore().push(msg) // 提醒结果横幅
    }
  }
}

export function getWsClient() {
  if (!instance) instance = new WsClient()
  return instance
}
