import { defineStore } from 'pinia'

export const useNotifyStore = defineStore('notify', {
  state: () => ({
    wsConnected: false,
    banner: null, // { title, body, level, payload }
    _timer: null,
  }),
  actions: {
    setWsStatus(ok) {
      this.wsConnected = ok
    },
    /** 收到提醒结果 → 顶部大横幅，15 秒自动消失 */
    push(msg) {
      this.banner = msg
      clearTimeout(this._timer)
      this._timer = setTimeout(() => {
        this.banner = null
      }, 15000)
    },
    dismiss() {
      clearTimeout(this._timer)
      this.banner = null
    },
  },
})
