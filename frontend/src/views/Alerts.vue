<script setup>
import { ref, reactive, computed, onMounted } from 'vue'
import { showToast, showSuccessToast } from 'vant'
import { useAlertStore } from '../stores/useAlertStore'
import { useFilterStore } from '../stores/useFilterStore'

const store = useAlertStore()
const filterStore = useFilterStore()

const showCreate = ref(false)
const creating = ref(false)
const form = reactive({ name: '', filter_ref: 'preset:early_volume_spike', time: '09:35' })
const quickTimes = ['09:35', '09:45', '10:00', '13:30', '14:30']

onMounted(async () => {
  await store.load()
  await filterStore.loadPresets()
  try {
    await filterStore.loadCustom()
  } catch {
    /* 未登录忽略 */
  }
})

const PRESET_OPTIONS = computed(() => {
  const presets = filterStore.presets.map((p) => ({ text: p.name, value: `preset:${p.id}` }))
  const customs = filterStore.customFilters.map((f) => ({ text: `我的·${f.name}`, value: `custom:${f.id}` }))
  return [...presets, ...customs]
})

async function onCreate() {
  if (!form.name.trim()) {
    showToast('请输入提醒名称')
    return
  }
  creating.value = true
  try {
    await store.create({ ...form })
    showSuccessToast('已创建')
    showCreate.value = false
    form.name = ''
  } finally {
    creating.value = false
  }
}

async function onToggle(alert) {
  await store.toggle(alert.id, alert.enabled)
}

async function onRun(alert) {
  const r = await store.runNow(alert.id)
  showToast(`${alert.name}：共 ${r.match_count} 只`)
}

async function onRemove(alert) {
  await store.remove(alert.id)
  showSuccessToast('已删除')
}
</script>

<template>
  <div class="page">
    <h1 class="page-title">定时提醒</h1>

    <van-button type="primary" block size="large" icon="plus" @click="showCreate = true">
      新建提醒
    </van-button>

    <div style="height: 12px" />

    <div v-for="a in store.alerts" :key="a.id" class="card alert-card">
      <div class="alert-head">
        <div class="alert-name">
          <van-icon name="clock-o" /> {{ a.time }} {{ a.name }}
        </div>
        <van-switch v-model="a.enabled" @update:model-value="() => onToggle(a)" />
      </div>
      <div class="alert-meta">条件：{{ a.filter_ref }}</div>
      <div class="alert-actions">
        <van-button size="small" type="primary" plain @click="onRun(a)">立即执行</van-button>
        <van-button size="small" type="danger" plain @click="onRemove(a)">删除</van-button>
      </div>
    </div>

    <van-empty v-if="!store.alerts.length" description="还没有提醒任务，点击上方创建" />

    <!-- 新建提醒弹窗 -->
    <van-popup v-model:show="showCreate" position="bottom" round :style="{ maxHeight: '85vh' }">
      <div class="create-form">
        <h2 class="form-title">新建定时提醒</h2>
        <van-field v-model="form.name" label="名称" placeholder="如：早盘放量异动" />
        <van-field label="执行方案">
          <template #input>
            <van-dropdown-menu>
              <van-dropdown-item v-model="form.filter_ref" :options="PRESET_OPTIONS" />
            </van-dropdown-menu>
          </template>
        </van-field>
        <van-field label="时间" placeholder="HH:MM">
          <template #input>
            <div class="quick-times">
              <van-tag
                v-for="t in quickTimes"
                :key="t"
                size="large"
                :type="form.time === t ? 'primary' : 'default'"
                @click="form.time = t"
              >
                {{ t }}
              </van-tag>
            </div>
          </template>
        </van-field>
        <van-field v-model="form.time" label="自定义" placeholder="09:35" />
        <div style="height: 12px" />
        <van-button type="primary" block size="large" :loading="creating" @click="onCreate">
          创建
        </van-button>
      </div>
    </van-popup>
  </div>
</template>

<style scoped>
.alert-card .alert-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
}
.alert-name { font-size: 18pt; font-weight: 700; }
.alert-meta { color: var(--muted); font-size: 13pt; margin: 8px 0; }
.alert-actions { display: flex; gap: 10px; }
.create-form { padding: 16px 16px 28px; }
.form-title { font-size: 20pt; margin: 0 0 12px; }
.quick-times { display: flex; flex-wrap: wrap; gap: 8px; }
</style>
