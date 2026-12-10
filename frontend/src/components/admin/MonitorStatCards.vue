<script setup>
defineProps({
  cards: {
    type: Array,
    required: true,
    default: () => []
  }
})

const emit = defineEmits(['export-csv'])
</script>

<template>
  <div class="mon-stat-grid cost5">
    <div
      v-for="(c, idx) in cards"
      :key="idx"
      class="stat-card"
      :class="{ 'token-card': c.isTokenCard, 'alert-over': c.isAlertOver }"
    >
      <div class="sc-top">
        <span class="sc-label">{{ c.label }}</span>
        <span v-if="c.isAlertOver" class="alert-badge">超标</span>
        <span v-else-if="c.isTokenCard" class="token-badge">API 返回</span>
        <span v-else class="sc-ic">{{ c.ic }}</span>
      </div>

      <div class="sc-val" :class="{ 'mon-sc-success': c.isSuccess }">
        {{ c.val }}
      </div>

      <div
        class="sc-trend"
        :class="{ 'mon-sc-fail': c.isFail, 'sc-split': c.splitHtml }"
      >
        <span v-if="c.splitHtml" v-html="c.splitHtml"></span>
        <span v-else>{{ c.trend }}</span>
      </div>

      <button
        v-if="c.isTokenCard"
        class="btn-csv-sm"
        title="导出当前筛选结果为 CSV（不含金额）"
        @click="emit('export-csv')"
      >
        <span>⬇ 导出 CSV</span>
      </button>
    </div>
  </div>
</template>

<style scoped>
.mon-stat-grid.cost5 {
  display: grid;
  grid-template-columns: repeat(5, 1fr);
  gap: 12px;
}

@media (max-width: 1240px) {
  .mon-stat-grid.cost5 {
    grid-template-columns: repeat(3, 1fr);
  }
}

@media (max-width: 820px) {
  .mon-stat-grid.cost5 {
    grid-template-columns: repeat(2, 1fr);
  }
}

.stat-card {
  background: var(--bg-secondary, #1e293b);
  border: 1px solid var(--border-color, rgba(255, 255, 255, 0.08));
  border-radius: 12px;
  padding: 15px 16px;
  position: relative;
  overflow: hidden;
  display: flex;
  flex-direction: column;
}

.stat-card::after {
  content: "";
  position: absolute;
  right: -14px;
  top: -14px;
  width: 64px;
  height: 64px;
  border-radius: 50%;
  background: var(--accent-color, #3b82f6);
  opacity: 0.06;
}

.stat-card.token-card {
  border-color: rgba(139, 92, 246, 0.45);
  background: linear-gradient(135deg, rgba(139, 92, 246, 0.16), rgba(59, 130, 246, 0.06));
}

.stat-card.token-card::after {
  background: #8b5cf6;
  opacity: 0.18;
}

.stat-card.token-card .sc-val {
  color: #c4b5fd;
}

.stat-card.alert-over {
  border-color: rgba(239, 68, 68, 0.55);
  background: linear-gradient(135deg, rgba(127, 29, 29, 0.25), rgba(30, 41, 59, 0.9));
}

.alert-badge {
  font-size: 9px;
  font-weight: 700;
  padding: 2px 6px;
  border-radius: 99px;
  background: rgba(239, 68, 68, 0.22);
  color: #fca5a5;
  border: 1px solid rgba(239, 68, 68, 0.45);
}

.token-badge {
  font-size: 9px;
  font-weight: 700;
  padding: 2px 7px;
  border-radius: 99px;
  background: rgba(139, 92, 246, 0.22);
  color: #c4b5fd;
  border: 1px solid rgba(139, 92, 246, 0.4);
}

.sc-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.sc-label {
  font-size: 11.5px;
  color: var(--text-secondary, #94a3b8);
}

.sc-ic {
  font-size: 16px;
  opacity: 0.85;
}

.stat-card .sc-val {
  font-size: 24px;
  font-weight: 800;
  color: var(--text-primary, #f8fafc);
  margin-top: 8px;
  line-height: 1;
}

.mon-sc-success {
  color: var(--success-color, #10b981) !important;
}

.stat-card .sc-trend {
  font-size: 10.5px;
  margin-top: 7px;
  color: var(--text-muted, #64748b);
  line-height: 1.4;
}

:deep(.sc-split b) {
  color: #c4b5fd;
  font-weight: 600;
}

.mon-sc-fail {
  color: var(--danger-color, #ef4444) !important;
}

.btn-csv-sm {
  margin-top: 10px;
  background: rgba(139, 92, 246, 0.14);
  color: #c4b5fd;
  font-size: 11px;
  font-weight: 600;
  padding: 5px 9px;
  border-radius: 7px;
  border: 1px solid rgba(139, 92, 246, 0.38);
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 4px;
  cursor: pointer;
  transition: all 0.2s;
  width: max-content;
}

.btn-csv-sm:hover {
  background: rgba(139, 92, 246, 0.26);
  border-color: rgba(139, 92, 246, 0.6);
}
</style>
