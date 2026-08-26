<script setup>
import { ref, onMounted, onBeforeUnmount } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { showToast } from 'vant'
import * as echarts from 'echarts'
import { fetchQuote, fetchQuoteHistory } from '../api/market'

const route = useRoute()
const router = useRouter()
const quote = ref(null)
const chartEl = ref(null)
let chart = null

onMounted(async () => {
  try {
    quote.value = await fetchQuote(route.params.code)
    const history = await fetchQuoteHistory(route.params.code, 30)
    renderChart(history)
  } catch {
    showToast('获取失败，请重试')
  }
})

onBeforeUnmount(() => chart && chart.dispose())

function renderChart(history) {
  if (!chartEl.value || !history.length) return
  chart = echarts.init(chartEl.value)
  chart.setOption({
    tooltip: { trigger: 'axis' },
    legend: { data: ['RSI', '收盘价'], top: 0 },
    grid: { left: 40, right: 40, top: 34, bottom: 28 },
    xAxis: { type: 'category', data: history.map((p) => p.date.slice(5)) },
    yAxis: [
      { type: 'value', name: 'RSI', min: 0, max: 100, splitLine: { show: true } },
      { type: 'value', name: '价格', scale: true },
    ],
    series: [
      { name: 'RSI', type: 'line', data: history.map((p) => p.rsi), smooth: true, itemStyle: { color: '#1a73e8' } },
      { name: '收盘价', type: 'line', yAxisIndex: 1, data: history.map((p) => p.close), smooth: true, itemStyle: { color: '#e03131' } },
    ],
  })
}

function fmt(v) {
  return v == null || Number.isNaN(v) ? '--' : Number(v).toFixed(2)
}
const fields = (q) => [
  { label: '最新价', value: fmt(q.price), cls: q.change_pct > 0 ? 'up' : q.change_pct < 0 ? 'down' : '' },
  { label: '涨跌幅', value: `${q.change_pct > 0 ? '↑' : q.change_pct < 0 ? '↓' : '—'}${fmt(q.change_pct)}%`, cls: q.change_pct > 0 ? 'up' : q.change_pct < 0 ? 'down' : '' },
  { label: '涨跌额', value: fmt(q.change_amt) },
  { label: '换手率', value: `${fmt(q.turnover)}%` },
  { label: '量比', value: fmt(q.vol_ratio) },
  { label: 'RSI(14)', value: fmt(q.rsi), cls: q.rsi > 70 ? 'up' : q.rsi < 30 ? 'down' : '' },
  { label: '成交量', value: `${q.volume ?? 0}手` },
  { label: '成交额', value: `${(q.amount / 1e8).toFixed(2)}亿` },
  { label: '振幅', value: `${fmt(q.amplitude)}%` },
  { label: '今开', value: fmt(q.open) },
  { label: '最高', value: fmt(q.high) },
  { label: '最低', value: fmt(q.low) },
  { label: '昨收', value: fmt(q.prev_close) },
]
</script>

<template>
  <div class="page">
    <van-nav-bar :title="quote ? `${quote.name} ${quote.code}` : '详情'" left-arrow @click-left="router.back()" />

    <template v-if="quote">
      <div class="card">
        <div class="price" :class="quote.change_pct > 0 ? 'up' : quote.change_pct < 0 ? 'down' : ''">
          {{ fmt(quote.price) }}
        </div>
        <div class="chg" :class="quote.change_pct > 0 ? 'up' : quote.change_pct < 0 ? 'down' : ''">
          {{ quote.change_pct > 0 ? '↑' : quote.change_pct < 0 ? '↓' : '—' }} {{ fmt(quote.change_pct) }}%
        </div>
      </div>

      <div class="card">
        <div v-for="f in fields(quote)" :key="f.label" class="field-row">
          <span class="label">{{ f.label }}</span>
          <span class="value" :class="f.cls || ''">{{ f.value }}</span>
        </div>
      </div>

      <div class="card">
        <h3 class="chart-title">RSI / 价格 30日趋势</h3>
        <div ref="chartEl" class="chart" />
      </div>
    </template>

    <van-loading v-else style="margin-top: 60px" />
  </div>
</template>

<style scoped>
.price { font-size: 34pt; font-weight: 700; }
.chg { font-size: 20pt; margin-top: 4px; }
.field-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 10px 0;
  border-bottom: 1px solid var(--border);
  font-size: 18pt;
}
.field-row:last-child { border-bottom: none; }
.field-row .label { color: var(--muted); }
.chart-title { font-size: 16pt; margin: 0 0 8px; }
.chart { width: 100%; height: 300px; }
</style>
