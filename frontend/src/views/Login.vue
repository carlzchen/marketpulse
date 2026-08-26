<script setup>
import { ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { showToast, showSuccessToast } from 'vant'
import { useAuthStore } from '../stores/useAuthStore'
import { getWsClient } from '../websocket/client'

const auth = useAuthStore()
const route = useRoute()
const router = useRouter()
const username = ref('dad')
const password = ref('')
const loading = ref(false)

async function onLogin() {
  if (!password.value) {
    showToast('请输入密码')
    return
  }
  loading.value = true
  try {
    await auth.login(username.value, password.value)
    showSuccessToast('登录成功')
    getWsClient().connect() // 登录后开启实时推送
    router.replace(route.query.redirect || '/')
  } catch {
    showToast('用户名或密码错误')
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <div class="login-page">
    <h1 class="title">A股行情</h1>
    <p class="subtitle">登录后可使用提醒与设置功能</p>

    <div class="card login-card">
      <van-field v-model="username" label="账号" placeholder="dad" size="large" />
      <van-field
        v-model="password"
        type="password"
        label="密码"
        placeholder="请输入密码"
        size="large"
        @keyup.enter="onLogin"
      />
      <div style="height: 16px" />
      <van-button type="primary" block size="large" :loading="loading" @click="onLogin">
        登录
      </van-button>
    </div>
  </div>
</template>

<style scoped>
.login-page { padding: 80px 24px; }
.title { text-align: center; font-size: 30pt; margin: 0; }
.subtitle { text-align: center; color: var(--muted); font-size: 14pt; margin: 8px 0 32px; }
.login-card { padding: 20px; }
</style>
