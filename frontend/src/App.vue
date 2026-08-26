<script setup>
import { onMounted, onBeforeUnmount } from 'vue'
import { useQuotesStore } from './stores/useQuotesStore'
import { useSettingsStore } from './stores/useSettingsStore'
import { useAuthStore } from './stores/useAuthStore'
import { getWsClient } from './websocket/client'
import NotifyBanner from './components/NotifyBanner.vue'

const quotes = useQuotesStore()
const settings = useSettingsStore()

onMounted(async () => {
  await settings.load()
  await quotes.load()
  quotes.startAutoRefresh()
  if (useAuthStore().token) getWsClient().connect()
})
onBeforeUnmount(() => {
  quotes.stopAutoRefresh()
  getWsClient().close()
})
</script>

<template>
  <NotifyBanner />
  <router-view />
  <van-tabbar route fixed placeholder>
    <van-tabbar-item replace to="/" icon="chart-trending-o">行情</van-tabbar-item>
    <van-tabbar-item replace to="/filter" icon="filter-o">筛选</van-tabbar-item>
    <van-tabbar-item replace to="/alerts" icon="bell-o">提醒</van-tabbar-item>
    <van-tabbar-item replace to="/settings" icon="setting-o">设置</van-tabbar-item>
  </van-tabbar>
</template>
