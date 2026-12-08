<script setup>
import { computed, ref } from 'vue'

const props = defineProps({
  models: {
    type: Array,
    default: () => []
  },
  scopeLabel: {
    type: String,
    default: '全站用量占比'
  }
})

const metric = ref('tokens') // 'tokens' | 'calls'

const displayModels = computed(() => {
  return (props.models || []).map(m => {
    const isTokens = metric.value === 'tokens'
    const pct = isTokens ? (m.token_percent ?? m.percent ?? 0) : (m.call_percent ?? m.percent ?? 0)
    const valText = isTokens
      ? `${(m.total_tokens || 0).toLocaleString()} Tok`
      : `${(m.call_count || 0).toLocaleString()} 次`
    return {
      ...m,
      pct,
      valText
    }
  })
})
</script>

<template>
  <div class="panel mon-model-panel">
    <div class="panel-hd">
      <h3>模型分布</h3>
      <span class="ph-sub">{{ scopeLabel }}</span>
    </div>

    <!-- 指标切换器：按 Token vs 按调用次数 -->
    <div class="seg model-metric-seg">
      <button
        :class="{ active: metric === 'tokens' }"
        @click="metric = 'tokens'"
      >
        按 Token
      </button>
      <button
        :class="{ active: metric === 'calls' }"
        @click="metric = 'calls'"
      >
        按调用次数
      </button>
    </div>

    <div class="mon-model-list">
      <div
        v-for="m in displayModels"
        :key="m.model"
        class="mon-model-row"
      >
        <div class="mmr-top">
          <span class="mmr-name">{{ m.model }}</span>
          <span class="mmr-val">{{ m.valText }}</span>
          <span class="mmr-pct">{{ m.pct }}%</span>
        </div>
        <div class="mmr-track">
          <i :style="{ width: `${m.pct}%`, background: m.color }"></i>
        </div>
      </div>
      <div
        v-if="!displayModels.length"
        class="mon-empty-hint"
      >
        暂无模型调用数据
      </div>
    </div>

    <div class="mon-model-foot">
      数据源：/api/monitor/model-distribution · token-summary
    </div>
  </div>
</template>

<style scoped>
.panel {
  background: var(--bg-secondary, #1e293b);
  border: 1px solid var(--border-color, rgba(255, 255, 255, 0.08));
  border-radius: 12px;
  padding: 16px 18px;
}

.panel-hd {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 12px;
}

.panel-hd h3 {
  font-size: 13.5px;
  font-weight: 700;
  color: var(--text-primary, #f8fafc);
  margin: 0;
}

.panel-hd .ph-sub {
  font-size: 11px;
  color: var(--text-muted, #64748b);
  margin-left: 2px;
}

.model-metric-seg {
  display: inline-flex;
  padding: 2px;
  background: var(--bg-primary, #0f172a);
  border: 1px solid var(--border-color, rgba(255, 255, 255, 0.08));
  border-radius: 8px;
  gap: 2px;
  margin-bottom: 12px;
}

.model-metric-seg button {
  background: transparent;
  border: none;
  font-size: 11px;
  font-weight: 500;
  color: var(--text-secondary, #94a3b8);
  padding: 3px 8px;
  border-radius: 6px;
  cursor: pointer;
  transition: all 0.2s ease;
}

.model-metric-seg button.active {
  background: var(--bg-tertiary, rgba(255, 255, 255, 0.08));
  color: var(--accent-color, #3b82f6);
  font-weight: 600;
}

.mon-model-list {
  display: flex;
  flex-direction: column;
  gap: 14px;
  padding-top: 2px;
  min-height: 140px;
}

.mon-model-row .mmr-top {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 11.5px;
  margin-bottom: 6px;
}

.mon-model-row .mmr-name {
  color: var(--text-secondary, #94a3b8);
  font-family: var(--font-mono, monospace);
  font-size: 11px;
}

.mon-model-row .mmr-val {
  font-size: 10.5px;
  color: var(--text-muted, #64748b);
  font-variant-numeric: tabular-nums;
  margin-left: auto;
}

.mon-model-row .mmr-pct {
  color: var(--text-primary, #f8fafc);
  font-weight: 700;
  font-variant-numeric: tabular-nums;
}

.mon-model-row .mmr-track {
  height: 6px;
  border-radius: 99px;
  background: var(--bg-primary, #0f172a);
  overflow: hidden;
}

.mon-model-row .mmr-track i {
  display: block;
  height: 100%;
  border-radius: 99px;
  transition: width 0.5s ease;
}

.mon-model-foot {
  font-size: 10.5px;
  color: var(--text-muted, #64748b);
  margin-top: 14px;
  padding-top: 10px;
  border-top: 1px solid var(--border-color, rgba(255, 255, 255, 0.08));
}

.mon-empty-hint {
  text-align: center;
  color: var(--text-muted, #64748b);
  font-size: 12px;
  padding: 30px 0;
}
</style>
