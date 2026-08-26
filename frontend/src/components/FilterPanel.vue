<script setup>
import { ref, reactive } from 'vue'
import { showToast } from 'vant'
import { useFilterStore } from '../stores/useFilterStore'
import { useAuthStore } from '../stores/useAuthStore'

defineProps({
  show: { type: Boolean, default: false },
})
const emit = defineEmits(['update:show', 'ran'])

const store = useFilterStore()
const auth = useAuthStore()

const FIELDS = [
  { value: 'price', label: '最新价' },
  { value: 'change_pct', label: '涨跌幅' },
  { value: 'change_amt', label: '涨跌额' },
  { value: 'turnover', label: '换手率' },
  { value: 'vol_ratio', label: '量比' },
  { value: 'rsi', label: 'RSI(14)' },
  { value: 'volume', label: '成交量' },
  { value: 'amount', label: '成交额' },
]
const OPS = [
  { value: '>', label: '大于' },
  { value: '>=', label: '大于等于' },
  { value: '<', label: '小于' },
  { value: '<=', label: '小于等于' },
  { value: '==', label: '等于' },
]

const groupLogic = ref('and') // and | or
const conditions = reactive([{ field: 'turnover', op: '>', val: 3 }])
const saveName = ref('')

function addCondition() {
  conditions.push({ field: 'change_pct', op: '>', val: 3 })
}
function removeCondition(i) {
  conditions.splice(i, 1)
}

/** 构建 RuleGroup：组内 and_ 全部条件；组间按 groupLogic 生成 or_ */
function buildGroups() {
  const valid = conditions
    .filter((c) => c.field && c.op && c.val !== '' && c.val != null)
    .map((c) => ({ field: c.field, op: c.op, val: Number(c.val) }))
  if (!valid.length) return []
  if (groupLogic.value === 'and') {
    return [{ and_: valid, or_: [] }]
  }
  // or 模式：每组一个条件，组间 OR
  return valid.map((c) => ({ and_: [c], or_: [] }))
}

async function runNow() {
  const groups = buildGroups()
  if (!groups.length) {
    showToast('请至少填写一个有效条件')
    return
  }
  const data = await store.run({ groups })
  emit('ran', data)
  emit('update:show', false)
}

async function saveAs() {
  if (!saveName.value.trim()) {
    showToast('请输入方案名称')
    return
  }
  if (!auth.token) {
    showToast('请先登录再保存方案')
    return
  }
  const groups = buildGroups()
  await store.saveCustom(saveName.value.trim(), groups)
  showToast('方案已保存')
  emit('update:show', false)
}
</script>

<template>
  <van-popup :show="show" position="bottom" round :style="{ maxHeight: '85vh' }" @update:show="(v) => emit('update:show', v)">
    <div class="builder">
      <h2 class="title">自定义筛选</h2>

      <div v-for="(c, i) in conditions" :key="i" class="cond-row">
        <van-field v-model="c.field" label="字段">
          <template #input>
            <van-dropdown-menu>
              <van-dropdown-item v-model="c.field" :options="FIELDS" />
            </van-dropdown-menu>
          </template>
        </van-field>
        <van-field v-model="c.op" label="条件">
          <template #input>
            <van-dropdown-menu>
              <van-dropdown-item v-model="c.op" :options="OPS" />
            </van-dropdown-menu>
          </template>
        </van-field>
        <van-field v-model="c.val" type="number" label="数值" />
        <van-button icon="delete-o" size="small" @click="removeCondition(i)" />
      </div>

      <div class="logic-row">
        <span>条件关系</span>
        <van-radio-group v-model="groupLogic" direction="horizontal">
          <van-radio name="and">全部满足(AND)</van-radio>
          <van-radio name="or">任一满足(OR)</van-radio>
        </van-radio-group>
      </div>

      <van-button size="large" plain type="primary" block @click="addCondition">+ 添加条件</van-button>

      <div style="height: 12px" />

      <div class="actions">
        <van-button type="primary" block size="large" @click="runNow">立即筛选</van-button>
        <van-field v-model="saveName" placeholder="方案名称（如：我的超买）" style="margin-top: 12px" />
        <van-button block size="large" plain type="success" @click="saveAs">保存为方案</van-button>
      </div>
    </div>
  </van-popup>
</template>

<style scoped>
.builder { padding: 16px 16px 24px; }
.title { font-size: 20pt; margin: 0 0 12px; }
.cond-row { display: flex; align-items: center; gap: 4px; margin-bottom: 8px; }
.logic-row { display: flex; align-items: center; gap: 12px; margin: 12px 0; font-size: 16pt; }
</style>
