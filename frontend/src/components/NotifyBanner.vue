<script setup>
import { useNotifyStore } from '../stores/useNotifyStore'
import { useRouter } from 'vue-router'

const notify = useNotifyStore()
const router = useRouter()

function go() {
  const id = notify.banner?.payload?.alert_id
  notify.dismiss()
  router.push('/alerts')
}
</script>

<template>
  <div v-if="notify.banner" class="banner" @click="go">
    <div class="banner-title">{{ notify.banner.title }}</div>
    <div class="banner-body">{{ notify.banner.body }} · 点击查看</div>
  </div>
</template>

<style scoped>
.banner {
  position: fixed;
  top: 0;
  left: 0;
  right: 0;
  z-index: 3000;
  background: var(--van-primary-color);
  color: #fff;
  padding: 14px 16px;
  cursor: pointer;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.2);
}
.banner-title { font-size: 20pt; font-weight: 700; }
.banner-body { font-size: 16pt; margin-top: 4px; opacity: 0.95; }
</style>
