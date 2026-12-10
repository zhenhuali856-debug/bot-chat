<script setup>
import { computed } from 'vue'
import { ElTooltip } from '../../../plugins/element'

const props = defineProps({
  alerts: {
    type: Array,
    default: () => []
  },
  totalCalls: {
    type: Number,
    default: 0
  },
  rangeLabel: {
    type: String,
    default: '近 7 日'
  },
  isAdmin: {
    type: Boolean,
    default: false
  },
  scope: {
    type: String,
    default: 'all'
  },
  size: {
    type: String,
    default: 'lg' // 'sm' | 'lg'
  }
})

const emit = defineEmits(['click-light'])

const healthState = computed(() => {
  if (!props.isAdmin || props.scope !== 'all') {
    return {
      status: 'muted',
      label: '个人视图',
      text: '个人视图不参与健康判定',
      tooltip: '仅管理员全站视图参与系统健康度判定（避免个人小样本误报）'
    }
  }
  if (!props.totalCalls || props.totalCalls === 0) {
    return {
      status: 'muted',
      label: '无数据',
      text: `${props.rangeLabel}暂无调用记录`,
      tooltip: '当前统计窗口暂无调用记录，无法判定健康度'
    }
  }
  const list = props.alerts || []
  if (list.length === 0) {
    return {
      status: 'green',
      label: '健康',
      text: `系统运行正常，${props.rangeLabel}无指标超标`,
      tooltip: `系统运行正常，${props.rangeLabel}无指标超标`
    }
  }
  const maxExceed = Math.max(...list.map((a) => Number(a.exceed_pct || 0)))
  if (maxExceed >= 50) {
    return {
      status: 'red',
      label: '异常',
      text: `${props.rangeLabel}有 ${list.length} 项指标显著超标，建议排查`,
      tooltip: list.map((a) => `${a.label} 超标 +${a.exceed_pct}%`).join('；')
    }
  }
  return {
    status: 'amber',
    label: '需关注',
    text: `${props.rangeLabel}有 ${list.length} 项指标超标，建议关注`,
    tooltip: list.map((a) => `${a.label} 超标 +${a.exceed_pct}%`).join('；')
  }
})
</script>

<template>
  <el-tooltip :content="healthState.tooltip" placement="bottom">
    <button
      type="button"
      class="health-light"
      :class="[`hl-${healthState.status}`, `hl-size-${size}`]"
      @click="emit('click-light', healthState)"
    >
      <span class="hl-dot"></span>
      <span class="hl-badge">{{ healthState.label }}</span>
      <span v-if="size === 'lg'" class="hl-text">{{ healthState.text }}</span>
    </button>
  </el-tooltip>
</template>

<style scoped>
.health-light {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  border-radius: 99px;
  border: 1px solid var(--border-color, rgba(255, 255, 255, 0.1));
  background: var(--bg-primary, #0f172a);
  cursor: pointer;
  transition: all 0.2s ease;
  text-align: left;
}

.health-light.hl-size-sm {
  padding: 4px 10px;
  font-size: 11px;
}

.health-light.hl-size-lg {
  padding: 6px 14px;
  font-size: 12px;
}

.health-light:hover {
  filter: brightness(1.1);
}

.hl-dot {
  width: 9px;
  height: 9px;
  border-radius: 50%;
  flex: none;
}

.hl-badge {
  font-weight: 700;
}

.hl-text {
  color: var(--text-secondary, #cbd5e1);
  font-size: 11.5px;
}

.hl-green .hl-dot {
  background: #10b981;
  box-shadow: 0 0 0 3px rgba(16, 185, 129, 0.2);
}
.hl-green .hl-badge {
  color: #34d399;
}

.hl-amber .hl-dot {
  background: #f59e0b;
  box-shadow: 0 0 0 3px rgba(245, 158, 11, 0.2);
}
.hl-amber .hl-badge {
  color: #fbbf24;
}

.hl-red .hl-dot {
  background: #ef4444;
  box-shadow: 0 0 0 3px rgba(239, 68, 68, 0.25);
}
.hl-red .hl-badge {
  color: #f87171;
}

.hl-muted .hl-dot {
  background: #64748b;
}
.hl-muted .hl-badge {
  color: #94a3b8;
}
</style>

