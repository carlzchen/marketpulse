<script setup>
import { onMounted } from 'vue'
import { showSuccessToast } from 'vant'
import { useSettingsStore } from '../stores/useSettingsStore'
import { useQuotesStore } from '../stores/useQuotesStore'

const settings = useSettingsStore()
const quotes = useQuotesStore()

onMounted(async () => {
  await settings.load()
  quotes.startAutoRefresh()
})

const FONT_OPTIONS = [
  { label: '普通', value: 'normal' },
  { label: '大', value: 'large' },
  { label: '特大', value: 'xlarge' },
]

async function onSave() {
  await settings.save()
  quotes.startAutoRefresh() // 按新频率重启定时器
  showSuccessToast('已保存')
}
</script>

<template>
  <div class="page">
    <h1 class="page-title">设置</h1>

    <div class="card">
      <div class="setting-row">
        <span class="label">字号大小</span>
        <div class="font-options">
          <van-button
            v-for="f in FONT_OPTIONS"
            :key="f.value"
            size="small"
            :type="settings.font_size === f.value ? 'primary' : 'default'"
            @click="settings.font_size = f.value"
          >
            {{ f.label }}
          </van-button>
        </div>
      </div>

      <div class="setting-row">
        <span class="label">自动刷新</span>
        <van-switch v-model="settings.autoRefresh" />
      </div>

      <div class="setting-row">
        <span class="label">刷新频率</span>
        <van-stepper v-model="settings.refresh_sec" :min="3" :max="60" :step="1" integer />
      </div>

      <div class="setting-row">
        <span class="label">应用内提醒</span>
        <van-switch v-model="settings.notify_app" />
      </div>
    </div>

    <van-button type="primary" block size="large" @click="onSave">保存设置</van-button>
  </div>
</template>

<style scoped>
.setting-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 14px 0;
  border-bottom: 1px solid var(--border);
  font-size: 18pt;
}
.setting-row:last-child { border-bottom: none; }
.setting-row .label { color: var(--text); }
.font-options { display: flex; gap: 8px; }
</style>
