import { defineStore } from 'pinia'
import {
  fetchPresets,
  runFilter,
  fetchCustomFilters,
  saveCustomFilter,
  deleteCustomFilter,
} from '../api/filters'

export const useFilterStore = defineStore('filter', {
  state: () => ({
    presets: [],
    customFilters: [],
    resultTotal: 0,
    resultItems: [],
    running: false,
  }),
  actions: {
    async loadPresets() {
      this.presets = await fetchPresets()
    },
    async loadCustom() {
      this.customFilters = await fetchCustomFilters()
    },
    async run(body) {
      this.running = true
      try {
        const data = await runFilter(body)
        this.resultTotal = data.total
        this.resultItems = data.items
        return data
      } finally {
        this.running = false
      }
    },
    async saveCustom(name, groups) {
      const saved = await saveCustomFilter({ name, groups })
      await this.loadCustom()
      return saved
    },
    async removeCustom(id) {
      await deleteCustomFilter(id)
      await this.loadCustom()
    },
  },
})
