<script setup>
import { computed, ref, watch } from 'vue'
import {
  ElPagination,
  ElTable,
  ElTableColumn,
  ElTag,
  ElTooltip
} from '../../../plugins/element'

const props = defineProps({
  slowCalls: {
    type: Array,
    default: () => []
  },
  userBreakdown: {
    type: Array,
    default: () => []
  },
  sessionBreakdown: {
    type: Array,
    default: () => []
  },
  thresholdMs: {
    type: Number,
    default: 3000
  },
  isAdmin: {
    type: Boolean,
    default: true
  },
  selectedUserId: {
    type: String,
    default: ''
  },
  selectedSessionId: {
    type: String,
    default: ''
  },
  loading: {
    type: Boolean,
    default: false
  }
})

const emit = defineEmits(['tab-change', 'select-user', 'select-session'])

const activeTab = ref('slow') // 'slow' | 'user' | 'session'
const currentPage = ref(1)
const pageSize = ref(10)

const currentListTotal = computed(() => {
  if (activeTab.value === 'slow') return (props.slowCalls || []).length
  if (activeTab.value === 'user') return (props.userBreakdown || []).length
  return (props.sessionBreakdown || []).length
})

const slicePage = (list) => {
  const start = (currentPage.value - 1) * pageSize.value
  return (list || []).slice(start, start + pageSize.value)
}

const pagedSlowCalls = computed(() => slicePage(props.slowCalls))
const pagedUserBreakdown = computed(() => slicePage(props.userBreakdown))
const pagedSessionBreakdown = computed(() => slicePage(props.sessionBreakdown))

const currentSourceUrl = computed(() => {
  if (activeTab.value === 'slow') return 'GET /api/monitor/slow-calls'
  if (activeTab.value === 'user') return 'GET /api/monitor/user-breakdown'
  return 'GET /api/monitor/session-breakdown'
})

const footNote = computed(() => {
  if (activeTab.value === 'slow') {
    return `数据源：/api/monitor/slow-calls · 按 duration_ms 降序 · 超 ${props.thresholdMs}ms 标红 · 纯 Token 指标无金额`
  }
  if (activeTab.value === 'user') {
    return '数据源：/api/monitor/user-breakdown · admin 可见全站 · 聚合指标仅 calls/tokens（无成本）· limit ≤50'
  }
  return '数据源：/api/monitor/session-breakdown · 展示会话标题与作品名 · 点行联动下方明细 · limit ≤50'
})

const handleSwitchTab = (tab) => {
  activeTab.value = tab
  currentPage.value = 1
  emit('tab-change', tab)
}

const handleSlowRowClick = (row) => {
  if (row?.session_id) {
    emit('select-session', row.session_id)
  }
}

const handleUserRowClick = (row) => {
  if (row?.user_id) {
    emit('select-user', row.user_id)
  }
}

const handleSessionRowClick = (row) => {
  if (row?.session_id) {
    emit('select-session', row.session_id)
  }
}

const getStatusTagType = (status) => {
  if (status === 'success') return 'success'
  if (status === 'error') return 'danger'
  if (status === 'aborted') return 'warning'
  return 'info'
}
</script>

<template>
  <div class="panel mon-drill-panel">
    <div class="panel-hd">
      <h3>下钻分析</h3>
      <span class="ph-sub">Token / 谁在用 / 哪里慢</span>
      <span class="ph-right" id="monDrillSrc">{{ currentSourceUrl }}</span>
    </div>

    <!-- 顶层子 Tab -->
    <div class="mon-subtabs" id="monDrillTabs">
      <button
        :class="{ active: activeTab === 'slow' }"
        @click="handleSwitchTab('slow')"
      >
        <span>🐢 慢调用排行</span>
        <span class="mst-badge p0">P0</span>
      </button>

      <button
        :class="{ active: activeTab === 'user' }"
        @click="handleSwitchTab('user')"
      >
        <span>👥 用户排行</span>
        <span class="mst-badge admin">admin</span>
      </button>

      <button
        :class="{ active: activeTab === 'session' }"
        @click="handleSwitchTab('session')"
      >
        <span>💬 会话排行</span>
      </button>

      <span class="drill-hint">点按排行行 → 联动筛选下方调用明细</span>
    </div>

    <!-- 表格容器 -->
    <div class="mon-table-wrap">
      <!-- 1. 慢调用排行表格 -->
      <el-table
        v-if="activeTab === 'slow'"
        v-loading="loading"
        :data="pagedSlowCalls"
        style="width: 100%"
        size="small"
        class="custom-el-table drill-table"
        @row-click="handleSlowRowClick"
      >
        <el-table-column label="#" width="50" align="center">
          <template #default="{ row }">
            <span class="rank-num" :class="{ top: row.rank <= 3 }">{{ row.rank }}</span>
          </template>
        </el-table-column>

        <el-table-column prop="time_str" label="时间" min-width="130">
          <template #default="{ row }">
            <span class="rt-mono">{{ row.time_str || '-' }}</span>
          </template>
        </el-table-column>

        <el-table-column prop="model" label="模型" min-width="130">
          <template #default="{ row }">
            <span class="rt-mono font-medium">{{ row.model }}</span>
          </template>
        </el-table-column>

        <el-table-column prop="duration_ms" label="耗时" min-width="95" align="right">
          <template #default="{ row }">
            <span
              class="rt-num"
              :class="{ 'rt-slow': row.is_slow }"
            >
              {{ (row.duration_ms / 1000).toFixed(1) }}s
              <span v-if="row.is_slow" class="slow-warn">⚠</span>
            </span>
          </template>
        </el-table-column>

        <el-table-column prop="total_tokens" label="Token" min-width="110" align="right">
          <template #default="{ row }">
            <span v-if="!row.total_tokens" class="tok-na">未取到用量</span>
            <span v-else class="rt-num">
              {{ row.total_tokens.toLocaleString('en-US') }}
            </span>
          </template>
        </el-table-column>

        <el-table-column prop="status" label="状态" min-width="90" align="center">
          <template #default="{ row }">
            <el-tag
              :type="getStatusTagType(row.status)"
              size="small"
              round
            >
              {{ row.status }}
            </el-tag>
          </template>
        </el-table-column>
      </el-table>

      <!-- 2. 用户排行表格 -->
      <el-table
        v-else-if="activeTab === 'user'"
        v-loading="loading"
        :data="pagedUserBreakdown"
        style="width: 100%"
        size="small"
        class="custom-el-table drill-table"
        @row-click="handleUserRowClick"
      >
        <el-table-column label="#" width="50" align="center">
          <template #default="{ row }">
            <span class="rank-num" :class="{ top: row.rank <= 3 }">{{ row.rank }}</span>
          </template>
        </el-table-column>

        <el-table-column label="用户" min-width="170">
          <template #default="{ row }">
            <div class="user-meta-cell">
              <span class="rn-name">{{ row.name }}</span>
              <span v-if="row.username && row.username !== row.name" class="rn-sub">
                ({{ row.username }})
              </span>
            </div>
          </template>
        </el-table-column>

        <el-table-column prop="calls" label="调用数" min-width="100" align="right">
          <template #default="{ row }">
            <span class="rt-num">{{ (row.calls || 0).toLocaleString('en-US') }}</span>
          </template>
        </el-table-column>

        <el-table-column prop="total_tokens" label="总 Token" min-width="110" align="right">
          <template #default="{ row }">
            <span class="rt-num rank-tok">
              {{ row.total_tokens >= 1000 ? `${(row.total_tokens / 1000).toFixed(0)}k` : row.total_tokens }}
            </span>
          </template>
        </el-table-column>

        <el-table-column label="Token 占比" min-width="140">
          <template #default="{ row }">
            <div class="rank-bar-wrap">
              <div class="rank-bar">
                <i :style="{ width: `${row.token_ratio || 0}%` }" />
              </div>
              <span class="rank-pct">{{ row.token_ratio }}%</span>
            </div>
          </template>
        </el-table-column>
      </el-table>

      <!-- 3. 会话排行表格 -->
      <el-table
        v-else
        v-loading="loading"
        :data="pagedSessionBreakdown"
        style="width: 100%"
        size="small"
        class="custom-el-table drill-table"
        @row-click="handleSessionRowClick"
      >
        <el-table-column label="#" width="50" align="center">
          <template #default="{ row }">
            <span class="rank-num" :class="{ top: row.rank <= 3 }">{{ row.rank }}</span>
          </template>
        </el-table-column>

        <el-table-column label="会话 / 所属作品" min-width="210">
          <template #default="{ row }">
            <div class="session-meta-cell">
              <span class="rn-name" :title="row.title">{{ row.title }}</span>
              <span class="rn-sub" :title="row.work_title"> · {{ row.work_title }}</span>
            </div>
          </template>
        </el-table-column>

        <el-table-column prop="calls" label="调用数" min-width="95" align="right">
          <template #default="{ row }">
            <span class="rt-num">{{ (row.calls || 0).toLocaleString('en-US') }}</span>
          </template>
        </el-table-column>

        <el-table-column prop="total_tokens" label="总 Token" min-width="110" align="right">
          <template #default="{ row }">
            <span class="rt-num rank-tok">
              {{ row.total_tokens >= 1000 ? `${(row.total_tokens / 1000).toFixed(0)}k` : row.total_tokens }}
            </span>
          </template>
        </el-table-column>

        <el-table-column label="Token 占比" min-width="140">
          <template #default="{ row }">
            <div class="rank-bar-wrap">
              <div class="rank-bar">
                <i :style="{ width: `${row.token_ratio || 0}%` }" />
              </div>
              <span class="rank-pct">{{ row.token_ratio }}%</span>
            </div>
          </template>
        </el-table-column>
      </el-table>
    </div>

    <!-- 分页器 -->
    <div v-if="currentListTotal > pageSize" class="drill-pager">
      <el-pagination
        v-model:current-page="currentPage"
        :page-size="pageSize"
        :total="currentListTotal"
        layout="total, prev, pager, next"
        size="small"
        background
      />
    </div>

    <!-- 底部数据源与说明 -->
    <div class="mon-model-foot">
      {{ footNote }}
    </div>
  </div>
</template>

<style scoped>
.panel {
  background: var(--bg-secondary, #1e293b);
  border: 1px solid var(--border-color, rgba(255, 255, 255, 0.08));
  border-radius: 12px;
  padding: 16px 18px;
  margin-bottom: 4px;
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

.panel-hd .ph-right {
  margin-left: auto;
  font-size: 11px;
  color: var(--text-muted, #64748b);
}

/* 子 Tab 切换栏 */
.mon-subtabs {
  display: flex;
  align-items: center;
  gap: 6px;
  margin-bottom: 12px;
  border-bottom: 1px solid var(--border-color, rgba(255, 255, 255, 0.08));
  padding-bottom: 6px;
  flex-wrap: wrap;
}

.mon-subtabs button {
  font-size: 12px;
  font-weight: 600;
  color: var(--text-muted, #64748b);
  padding: 6px 12px;
  border-radius: 8px;
  border: 1px solid transparent;
  background: transparent;
  cursor: pointer;
  display: inline-flex;
  align-items: center;
  gap: 6px;
  transition: all 0.2s ease;
}

.mon-subtabs button:hover {
  color: var(--text-primary, #f8fafc);
  background: rgba(255, 255, 255, 0.04);
}

.mon-subtabs button.active {
  color: var(--accent-color, #3b82f6);
  background: rgba(59, 130, 246, 0.12);
  border-color: rgba(59, 130, 246, 0.3);
}

.mst-badge {
  font-size: 9.5px;
  font-weight: 700;
  padding: 1px 5px;
  border-radius: 99px;
  line-height: 1.2;
}

.mst-badge.p0 {
  background: rgba(239, 68, 68, 0.18);
  color: #f87171;
  border: 1px solid rgba(239, 68, 68, 0.35);
}

.mst-badge.admin {
  background: rgba(139, 92, 246, 0.18);
  color: #c4b5fd;
  border: 1px solid rgba(139, 92, 246, 0.35);
}

.drill-hint {
  margin-left: auto;
  font-size: 11px;
  color: var(--text-muted, #64748b);
}

.mon-table-wrap {
  overflow-x: auto;
}

.custom-el-table {
  --el-table-bg-color: transparent;
  --el-table-tr-bg-color: transparent;
  --el-table-header-bg-color: var(--bg-primary, #0f172a);
  --el-table-border-color: var(--border-color, rgba(255, 255, 255, 0.08));
  --el-table-text-color: var(--text-secondary, #cbd5e1);
  --el-table-header-text-color: var(--text-muted, #94a3b8);
  --el-table-row-hover-bg-color: rgba(59, 130, 246, 0.08);
}

:deep(.drill-table tbody tr) {
  cursor: pointer;
  transition: background-color 0.15s ease;
}

.rank-num {
  font-size: 11px;
  font-weight: 700;
  color: var(--text-muted, #64748b);
  display: inline-block;
  width: 20px;
  height: 20px;
  line-height: 20px;
  border-radius: 6px;
}

.rank-num.top {
  background: rgba(245, 158, 11, 0.16);
  color: #fbbf24;
  border: 1px solid rgba(245, 158, 11, 0.3);
}

.rt-mono {
  font-family: var(--font-mono, monospace);
  font-size: 11px;
}

.rt-num {
  font-variant-numeric: tabular-nums;
  color: var(--text-primary, #f8fafc);
  font-size: 11.5px;
}

.rt-num.rt-slow {
  color: var(--danger-color, #ef4444);
  font-weight: 700;
}

.slow-warn {
  margin-left: 2px;
  font-size: 11px;
}

.rank-tok {
  color: #c4b5fd;
  font-weight: 600;
}

.tok-na {
  font-size: 10px;
  color: var(--text-muted, #94a3b8);
  background: rgba(148, 163, 184, 0.12);
  border: 1px solid rgba(148, 163, 184, 0.25);
  padding: 1px 6px;
  border-radius: 99px;
  white-space: nowrap;
}

.user-meta-cell,
.session-meta-cell {
  display: flex;
  align-items: center;
  gap: 4px;
  min-width: 0;
}

.rn-name {
  font-size: 12px;
  color: var(--text-primary, #f8fafc);
  font-weight: 600;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.rn-sub {
  font-size: 11px;
  color: var(--text-muted, #64748b);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.rank-bar-wrap {
  display: flex;
  align-items: center;
  gap: 8px;
}

.rank-bar {
  flex: 1;
  height: 6px;
  border-radius: 99px;
  background: var(--bg-primary, #0f172a);
  overflow: hidden;
}

.rank-bar i {
  display: block;
  height: 100%;
  border-radius: 99px;
  background: linear-gradient(135deg, #3b82f6, #8b5cf6);
  transition: width 0.4s ease;
}

.rank-pct {
  font-size: 10.5px;
  font-variant-numeric: tabular-nums;
  color: var(--text-muted, #94a3b8);
  width: 32px;
  text-align: right;
}

.drill-pager {
  display: flex;
  justify-content: flex-end;
  margin-top: 12px;
}

.mon-model-foot {
  font-size: 10.5px;
  color: var(--text-muted, #64748b);
  margin-top: 12px;
  padding-top: 8px;
  border-top: 1px solid var(--border-color, rgba(255, 255, 255, 0.08));
}
</style>

