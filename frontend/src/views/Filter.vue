<script setup>
import { ref, onMounted } from 'vue'
import { showToast } from 'vant'
import { useFilterStore } from '../stores/useFilterStore'
import FilterPanel from '../components/FilterPanel.vue'
import { useRouter } from 'vue-router'

const store = useFilterStore()
const router = useRouter()
const activePreset = ref(null)
const showCustom = ref(false)

onMounted(async () => {
  await store.loadPresets()
  try {
    await store.loadCustom()
  } catch {
    /* 未登录时忽略 */
  }
})

async function runPreset(preset) {
  activePreset.value = preset.id
  const data = await store.run({ preset_id: preset.id })
  showToast(`共 ${data.total} 只`)
}

function fmt(v) {
  return v == null || Number.isNaN(v) ? '--' : Number(v).toFixed(2)
}
function trendClass(q) {
  return q.change_pct > 0 ? 'up' : q.change_pct < 0 ? 'down' : ''
}
</script>

<template>
  <div class="page">
    <h1 class="page-title">条件筛选</h1>

    <!-- 预设方案：大按钮一键启用 -->
    <div class="preset-grid">
      <van-button
        v-for="p in store.presets"
        :key="p.id"
        type="primary"
        plain
        size="large"
        class="preset-btn"
        @click="runPreset(p)"
      >
        <div class="preset-name">{{ p.name }}</div>
        <div class="preset-desc">{{ p.description }}</div>
      </van-button>
    </div>

    <div class="card">
      <van-button type="primary" block size="large" @click="showCustom = true">
        自定义筛选条件
      </van-button>
    </div>

    <!-- 筛选结果 -->
    <template v-if="store.resultItems.length || store.resultTotal > 0">
      <h2 class="section-title">结果 · 共 {{ store.resultTotal }} 只</h2>
      <div
        v-for="q in store.resultItems"
        :key="q.code"
        class="result-row"
        @click="router.push(`/detail/${q.code}`)"
      >
        <span class="code">{{ q.code }}</span>
        <span class="name">{{ q.name }}</span>
        <span class="core">{{ fmt(q.price) }}</span>
        <span class="core" :class="trendClass(q)">{{ q.change_pct > 0 ? '↑' : q.change_pct < 0 ? '↓' : '—' }}{{ fmt(q.change_pct) }}%</span>
        <span class="muted">换{{ fmt(q.turnover) }}%</span>
        <span class="muted">量比{{ fmt(q.vol_ratio) }}</span>
      </div>
      <van-empty v-if="store.resultTotal === 0" description="没有符合条件的股票" />
    </template>

    <FilterPanel
      v-model:show="showCustom"
      @ran="(d) => { store.resultTotal = d.total; store.resultItems = d.items }"
    />
  </div>
</template>

<style scoped>
.preset-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 12px;
  margin-bottom: 12px;
}
.preset-btn {
  height: 96px !important;
  display: flex;
  flex-direction: column;
  justify-content: center;
  gap: 4px;
}
.preset-name { font-size: var(--font-size-base); font-weight: 700; }
.preset-desc { font-size: 12pt; opacity: 0.8; }
.section-title { font-size: 18pt; margin: 16px 4px 8px; }
.result-row {
  display: grid;
  grid-template-columns: 1fr 1.4fr 1fr 1.2fr 1fr 1fr;
  align-items: center;
  background: var(--card);
  border-radius: 10px;
  padding: 12px 10px;
  margin-bottom: 8px;
  cursor: pointer;
  font-size: 15pt;
}
.result-row .code { font-size: 16pt; }
.result-row .name { color: var(--muted); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.result-row .core { font-size: var(--font-size-core); }
.result-row .muted { color: var(--muted); }
</style>
