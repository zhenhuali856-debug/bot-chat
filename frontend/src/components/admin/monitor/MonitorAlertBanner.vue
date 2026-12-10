<script setup>
import { ref } from 'vue'
import { ElTable, ElTableColumn, ElTag } from '../../../plugins/element'

const props = defineProps({
  alerts: {
    type: Array,
    default: () => []
  },
  usingDefault: {
    type: Boolean,
    default: false
  }
})

const emit = defineEmits(['select-alert'])

const expanded = ref(false)

const formatVal = (val, unit) => {
  if (unit === 'ms') {
    return val >= 1000 ? `${(val / 1000).toFixed(1)}s (${val}ms)` : `${val}ms`
  }
  return `${val}${unit}`
}

const windowLabel = (w) => (w === '30d' ? '近 30 日' : '近 7 日')
</script>

<template>
  <div v-if="alerts && alerts.length > 0" class="alert-banner">
    <div class="ab-head">
      <span class="ab-title">⚠️ 阈值告警</span>
      <span class="ab-count">{{ alerts.length }} 项超标</span>
      <span class="ab-scope">
        全站维度实时判定{{ usingDefault ? ' · 使用默认阈值' : '' }}
      </span>
      <button class="ab-toggle" @click="expanded = !expanded">
        {{ expanded ? '收起明细 ▲' : '展开明细 ▼' }}
      </button>
    </div>

    <div class="ab-list">
      <div
        v-for="item in alerts"
        :key="item.type"
        class="ab-item"
        @click="emit('select-alert', item)"
      >
        <span class="abi-dot" :class="item.severity === 'red' ? 'red' : 'amber'"></span>
        <span class="abi-text">
          {{ windowLabel(item.window) }}<b>{{ item.label }}</b>
          当前 <b>{{ formatVal(item.current, item.unit) }}</b>
          超过阈值 {{ formatVal(item.threshold, item.unit) }}
        </span>
        <span class="abi-exceed">+{{ item.exceed_pct }}%</span>
        <span class="abi-go">点击筛选明细 →</span>
      </div>
    </div>

    <div v-if="expanded" class="ab-detail-table">
      <el-table :data="alerts" size="small" style="width: 100%">
        <el-table-column prop="label" label="指标" min-width="110" />
        <el-table-column label="统计窗口" width="100">
          <template #default="{ row }">{{ windowLabel(row.window) }}</template>
        </el-table-column>
        <el-table-column label="当前值" min-width="130">
          <template #default="{ row }">
            <b style="color: #fca5a5">{{ formatVal(row.current, row.unit) }}</b>
          </template>
        </el-table-column>
        <el-table-column label="告警阈值" min-width="130">
          <template #default="{ row }">{{ formatVal(row.threshold, row.unit) }}</template>
        </el-table-column>
        <el-table-column label="超标幅度" width="110">
          <template #default="{ row }">
            <el-tag type="danger" size="small" effect="dark">+{{ row.exceed_pct }}%</el-tag>
          </template>
        </el-table-column>
      </el-table>
    </div>

    <div class="ab-foot">
      💡 告警基于 /overview 实时计算，不落历史表；点击告警条目可快速联动下方流水明细（全程零金额）。
    </div>
  </div>
</template>

<style scoped>
.alert-banner {
  border-radius: 11px;
  padding: 13px 16px 12px;
  background: linear-gradient(135deg, rgba(127, 29, 29, 0.42), rgba(69, 26, 26, 0.3));
  border: 1px solid rgba(239, 68, 68, 0.55);
  box-shadow: 0 2px 14px rgba(239, 68, 68, 0.09);
}

.ab-head {
  display: flex;
  align-items: center;
  gap: 9px;
  flex-wrap: wrap;
}

.ab-title {
  font-size: 13px;
  font-weight: 700;
  color: #fca5a5;
  letter-spacing: 0.2px;
}

.ab-count {
  font-size: 10px;
  font-weight: 700;
  padding: 2px 7px;
  border-radius: 99px;
  background: rgba(239, 68, 68, 0.24);
  color: #fecaca;
  border: 1px solid rgba(239, 68, 68, 0.4);
}

.ab-scope {
  font-size: 11px;
  color: #94a3b8;
}

.ab-toggle {
  margin-left: auto;
  font-size: 11px;
  color: #fca5a5;
  background: rgba(239, 68, 68, 0.12);
  border: 1px solid rgba(239, 68, 68, 0.35);
  padding: 4px 10px;
  border-radius: 7px;
  cursor: pointer;
}

.ab-toggle:hover {
  background: rgba(239, 68, 68, 0.22);
}

.ab-list {
  margin-top: 9px;
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.ab-item {
  display: flex;
  align-items: center;
  gap: 10px;
  font-size: 12px;
  color: #fecaca;
  padding: 7px 10px;
  border-radius: 7px;
  background: rgba(239, 68, 68, 0.08);
  cursor: pointer;
  transition: background 0.15s;
}

.ab-item:hover {
  background: rgba(239, 68, 68, 0.16);
}

.abi-dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  flex: none;
}

.abi-dot.red {
  background: #ef4444;
  box-shadow: 0 0 0 3px rgba(239, 68, 68, 0.15);
}

.abi-dot.amber {
  background: #f59e0b;
  box-shadow: 0 0 0 3px rgba(245, 158, 11, 0.15);
}

.abi-text {
  flex: 1;
}

.abi-text b {
  color: #fff;
  font-weight: 700;
}

.abi-exceed {
  font-size: 10.5px;
  color: #fca5a5;
  background: rgba(239, 68, 68, 0.18);
  padding: 1px 6px;
  border-radius: 99px;
  white-space: nowrap;
}

.abi-go {
  font-size: 10.5px;
  color: #94a3b8;
  white-space: nowrap;
}

.ab-detail-table {
  margin-top: 10px;
  border-radius: 8px;
  overflow: hidden;
  border: 1px solid rgba(239, 68, 68, 0.25);
}

.ab-foot {
  margin-top: 8px;
  font-size: 10.5px;
  color: #94a3b8;
}
</style>

