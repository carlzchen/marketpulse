<script setup>
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import { RecycleScroller } from 'vue-virtual-scroller'
import 'vue-virtual-scroller/dist/vue-virtual-scroller.css'
import { useQuotesStore } from '../stores/useQuotesStore'
import ConnectionStatus from '../components/ConnectionStatus.vue'

const quotes = useQuotesStore()
const router = useRouter()
const refreshing = ref(false)

const columns = [
  { key: 'code', label: '代码' },
  { key: 'name', label: '名称' },
  { key: 'price', label: '最新价' },
  { key: 'change_pct', label: '涨跌幅' },
  { key: 'turnover', label: '换手' },
  { key: 'vol_ratio', label: '量比' },
  { key: 'rsi', label: 'RSI' },
]

function fmt(v, digits = 2) {
  return v == null || Number.isNaN(v) ? '--' : Number(v).toFixed(digits)
}
function trendClass(q) {
  return q.change_pct > 0 ? 'up' : q.change_pct < 0 ? 'down' : ''
}
function trendArrow(q) {
  return q.change_pct > 0 ? '↑' : q.change_pct < 0 ? '↓' : '—'
}
function rsiClass(v) {
  return v == null ? '' : v > 70 ? 'up' : v < 30 ? 'down' : ''
}
function openDetail(q) {
  router.push(`/detail/${q.code}`)
}
async function onRefresh() {
  await quotes.load()
  refreshing.value = false
}
</script>

<template>
  <div class="page market-page">
    <van-nav-bar title="A股行情" :border="false">
      <template #right>
        <ConnectionStatus />
        <span v-if="quotes.updatedAt" class="refresh-time">{{ quotes.updatedAt.slice(11, 19) }}</span>
        <van-icon name="replay" size="24" @click="quotes.load()" />
      </template>
    </van-nav-bar>

    <van-pull-refresh v-model="refreshing" @refresh="onRefresh">
      <div class="row header">
        <span
          v-for="c in columns"
          :key="c.key"
          class="col"
          :class="{ active: quotes.sortBy === c.key }"
          @click="quotes.toggleSort(c.key)"
        >
          {{ c.label }}<template v-if="quotes.sortBy === c.key">{{ quotes.desc ? ' ↓' : ' ↑' }}</template>
        </span>
      </div>

      <RecycleScroller
        v-if="quotes.items.length"
        class="scroller"
        :items="quotes.items"
        :item-size="56"
        key-field="code"
        v-slot="{ item }"
      >
        <div class="row" @click="openDetail(item)">
          <span class="col">{{ item.code }}</span>
          <span class="col name">{{ item.name }}</span>
          <span class="col core">{{ fmt(item.price) }}</span>
          <span class="col core" :class="trendClass(item)">{{ trendArrow(item) }}{{ fmt(item.change_pct) }}%</span>
          <span class="col">{{ fmt(item.turnover) }}%</span>
          <span class="col">{{ fmt(item.vol_ratio) }}</span>
          <span class="col" :class="rsiClass(item.rsi)">{{ fmt(item.rsi) }}</span>
        </div>
      </RecycleScroller>

      <van-empty v-if="!quotes.loading && quotes.items.length === 0" description="暂无行情数据" />
      <div v-if="quotes.error" class="error-tip">{{ quotes.error }}</div>
      <div class="list-status">
        <van-loading v-if="quotes.loading" size="20">加载中</van-loading>
        <span v-else-if="quotes.total">共 {{ quotes.total }} 只</span>
      </div>
    </van-pull-refresh>
  </div>
</template>

<style scoped>
.row {
  display: grid;
  grid-template-columns: 1.2fr 1.5fr 1fr 1.3fr 1fr 0.8fr 0.8fr;
  align-items: center;
  height: var(--row-height);
  background: var(--card);
  border-bottom: 1px solid var(--border);
  padding: 0 8px;
  cursor: pointer;
}
.header {
  position: sticky;
  top: 0;
  z-index: 2;
  height: 44px;
  font-weight: 700;
  background: var(--bg);
}
.col {
  font-size: 16pt;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.col.core { font-size: var(--font-size-core); }
.col.name { color: var(--muted); }
.col.active { color: var(--van-primary-color); }
.scroller { height: calc(100vh - 220px); }
.refresh-time { font-size: 12pt; color: var(--muted); margin-right: 8px; }
.error-tip { text-align: center; color: var(--up); font-size: 16pt; padding: 16px; }
.list-status { text-align: center; color: var(--muted); font-size: 12pt; padding: 12px; }
</style>
