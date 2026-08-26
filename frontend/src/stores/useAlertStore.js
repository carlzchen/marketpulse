import { defineStore } from 'pinia'
import {
  fetchAlerts,
  createAlert,
  toggleAlert,
  deleteAlert,
  runAlert,
  fetchAlertHistory,
} from '../api/filters'

export const useAlertStore = defineStore('alert', {
  state: () => ({
    alerts: [],
    history: [],
  }),
  actions: {
    async load() {
      this.alerts = await fetchAlerts()
    },
    async create(body) {
      const alert = await createAlert(body)
      await this.load()
      return alert
    },
    async toggle(id, enabled) {
      await toggleAlert(id, enabled)
      await this.load()
    },
    async remove(id) {
      await deleteAlert(id)
      await this.load()
    },
    async runNow(id) {
      return await runAlert(id)
    },
    async loadHistory(id) {
      this.history = (await fetchAlertHistory(id)).items
    },
  },
})
