import { createRouter, createWebHistory } from 'vue-router'
import Market from '../views/Market.vue'
import FilterView from '../views/Filter.vue'
import Detail from '../views/Detail.vue'
import Alerts from '../views/Alerts.vue'
import Settings from '../views/Settings.vue'
import Login from '../views/Login.vue'
import { useAuthStore } from '../stores/useAuthStore'

const routes = [
  { path: '/', name: 'market', component: Market },
  { path: '/filter', name: 'filter', component: FilterView },
  { path: '/detail/:code', name: 'detail', component: Detail },
  { path: '/alerts', name: 'alerts', component: Alerts, meta: { requiresAuth: true } },
  { path: '/settings', name: 'settings', component: Settings, meta: { requiresAuth: true } },
  { path: '/login', name: 'login', component: Login },
]

const router = createRouter({ history: createWebHistory(), routes })

router.beforeEach((to) => {
  const auth = useAuthStore()
  if (to.meta.requiresAuth && !auth.token) {
    return { name: 'login', query: { redirect: to.fullPath } }
  }
})

export default router
