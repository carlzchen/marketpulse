<script setup>
import { useNotifyStore } from '../stores/useNotifyStore'

const notify = useNotifyStore()
</script>

<template>
  <span class="conn" :class="notify.wsConnected ? 'on' : 'off'">
    <span class="dot" />
    {{ notify.wsConnected ? '实时' : '已断开' }}
  </span>
</template>

<style scoped>
.conn {
  font-size: 12pt;
  margin-right: 8px;
  color: var(--muted);
  display: inline-flex;
  align-items: center;
}
.dot {
  display: inline-block;
  width: 12px;
  height: 12px;
  border-radius: 50%;
  margin-right: 5px;
}
.conn.on .dot { background: var(--down); }
.conn.off .dot { background: var(--up); }
</style>
