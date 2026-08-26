<script setup>
import { onMounted, onBeforeUnmount } from 'vue'
import { useQuotesStore } from './stores/useQuotesStore'
import { useSettingsStore } from './stores/useSettingsStore'

const quotes = useQuotesStore()
const settings = useSettingsStore()

onMounted(async () => {
  await settings.load()
  await quotes.load()
  quotes.startAutoRefresh()
})
onBeforeUnmount(() => quotes.stopAutoRefresh())
</script>

<template>
  <router-view />
  <van-tabbar route fixed placeholder>
    <van-tabbar-item replace to="/" icon="chart-trending-o">行情</van-tabbar-item>
    <van-tabbar-item replace to="/filter" icon="filter-o">筛选</van-tabbar-item>
    <van-tabbar-item replace to="/alerts" icon="bell-o">提醒</van-tabbar-item>
    <van-tabbar-item replace to="/settings" icon="setting-o">设置</van-tabbar-item>
  </van-tabbar>
</template>
