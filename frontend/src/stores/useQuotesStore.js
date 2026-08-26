import { defineStore } from 'pinia'
import { fetchQuotes } from '../api/market'
import { useSettingsStore } from './useSettingsStore'

export const useQuotesStore = defineStore('quotes', {
  state: () => ({
    items: [],
    total: 0,
    updatedAt: null,
    loading: false,
    error: '',
    sortBy: 'code',
    desc: false,
    _timer: null,
  }),
  actions: {
    async load() {
      this.loading = true
      try {
        const data = await fetchQuotes({
          page: 1,
          page_size: 5000,
          sort_by: this.sortBy,
          desc: this.desc,
        })
        this.items = data.items
        this.total = data.total
        this.updatedAt = data.updated_at
        this.error = ''
      } catch {
        this.error = '行情获取失败，请检查网络'
      } finally {
        this.loading = false
      }
    },
    toggleSort(field) {
      if (this.sortBy === field) {
        this.desc = !this.desc
      } else {
        this.sortBy = field
        this.desc = false
      }
      this.load()
    },
    /** 阶段12：WS 增量更新（按 code 合并） */
    applyUpdate(payload) {
      if (!payload?.items?.length) return
      const map = new Map(this.items.map((q) => [q.code, q]))
      for (const q of payload.items) map.set(q.code, q)
      this.items = [...map.values()]
      this.total = this.items.length
      this.updatedAt = payload.updated_at || this.updatedAt
    },
    startAutoRefresh() {
      this.stopAutoRefresh()
      const settings = useSettingsStore()
      this._timer = setInterval(() => this.load(), Math.max(settings.refresh_sec, 3) * 1000)
    },
    stopAutoRefresh() {
      if (this._timer) clearInterval(this._timer)
      this._timer = null
    },
  },
})
