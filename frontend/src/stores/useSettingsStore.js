import { defineStore } from 'pinia'
import { fetchSettings, updateSettings } from '../api/filters'

export const useSettingsStore = defineStore('settings', {
  state: () => ({
    font_size: 'large', // normal | large | xlarge
    refresh_sec: 5,
    autoRefresh: true,
    notify_app: true,
    notify_email: false,
    loaded: false,
  }),
  getters: {
    coreFont: (s) => (s.font_size === 'xlarge' ? '26pt' : s.font_size === 'large' ? '24pt' : '22pt'),
  },
  actions: {
    async load() {
      try {
        const data = await fetchSettings()
        this.font_size = data.font_size
        this.refresh_sec = data.refresh_sec
        this.notify_app = data.notify_app
        this.notify_email = data.notify_email
        this.loaded = true
      } catch {
        /* 未登录时静默使用默认值 */
      }
    },
    async save() {
      const data = await updateSettings({
        font_size: this.font_size,
        refresh_sec: this.refresh_sec,
        notify_app: this.notify_app,
        notify_email: this.notify_email,
      })
      this.font_size = data.font_size
      this.refresh_sec = data.refresh_sec
    },
  },
})
