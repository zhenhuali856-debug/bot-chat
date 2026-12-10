<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  cleanupLogs,
  exportCallsCsv,
  exportReportMd,
  getAlertConfig,
  getMonitorCalls,
  getMonitorModelDistribution,
  getMonitorOverview,
  getSessionBreakdown,
  getSlowCalls,
  getTokenSummary,
  getUserBreakdown,
  updateAlertConfig
} from '../../api/monitor'
import MonitorAlertBanner from '../../components/admin/monitor/MonitorAlertBanner.vue'
import MonitorAlertConfigDialog from '../../components/admin/monitor/MonitorAlertConfigDialog.vue'
import MonitorCallTable from '../../components/admin/monitor/MonitorCallTable.vue'
import MonitorCleanupDialog from '../../components/admin/monitor/MonitorCleanupDialog.vue'
import MonitorDrilldownPanel from '../../components/admin/monitor/MonitorDrilldownPanel.vue'
import MonitorHealthLight from '../../components/admin/monitor/MonitorHealthLight.vue'
import MonitorModelDistribution from '../../components/admin/monitor/MonitorModelDistribution.vue'
import MonitorStatCards from '../../components/admin/monitor/MonitorStatCards.vue'
import MonitorTrendChart from '../../components/admin/monitor/MonitorTrendChart.vue'
import { ElMessage } from '../../plugins/element'
import { useAuthStore } from '../../stores/auth'

const props = defineProps({
  currentUser: {
    type: Object,
    default: () => ({})
  }
})

const { isAdmin } = useAuthStore()

const route = useRoute()
const router = useRouter()

// 状态筛选与控制
const activeSubTab = computed({
  get: () => {
    const t = route.query.tab
    if (t === 'drilldown' || t === 'calls') return t
    return 'overview'
  },
  set: (tab) => {
    router.replace({ query: { ...route.query, tab } })
  }
})
const rangeType = ref('7d') // '7d' | '30d'
const scopeType = ref(isAdmin.value ? 'all' : 'mine') // 'all' | 'mine'
const filterStatus = ref('all')
const filterModel = ref('all')
const filterUserId = ref('')
const filterSessionId = ref('')
const currentPage = ref(1)
const pageSize = ref(10)
const loading = ref(false)
const drillLoading = ref(false)
const refreshing = ref(false)
const cleanupDialogVisible = ref(false)
const cleanupLoading = ref(false)
const alertConfigDialogVisible = ref(false)
const alertConfigLoading = ref(false)
const alertConfig = ref({ error_rate: 5.0, duration_ms: 8000, using_default: false })

// 数据源
const overviewData = ref({
  total_calls: 0,
  success_calls: 0,
  error_calls: 0,
  failure_rate: 0,
  total_tokens: 0,
  avg_duration_ms: 0,
  trend: { labels: [], calls: [], success: [], tokens: [] }
})

const modelDistribution = ref([])
const tokenSummaryData = ref({
  total_tokens: 0,
  prompt_tokens: 0,
  completion_tokens: 0,
  by_model: []
})
const slowCallsData = ref([])
const slowThresholdMs = ref(3000)
const userBreakdownData = ref([])
const sessionBreakdownData = ref([])
const callLogs = ref({
  total: 0,
  page: 1,
  size: 10,
  total_pages: 1,
  items: []
})

const availableModels = ref(['deepseek-chat', 'glm-4-flash', 'gemini-2.5'])

// 计算属性
const monTitle = computed(() =>
  scopeType.value === 'all' ? '运营监控 · 全站汇总' : '运营监控 · 我的调用'
)

const trendRangeLabel = computed(() =>
  rangeType.value === '7d' ? '近 7 日' : '近 30 日'
)

const modelScopeLabel = computed(() =>
  (scopeType.value === 'all' ? '全站' : '我的') + '调用次数占比'
)

const statCards = computed(() => {
  const ov = overviewData.value
  const callsFormatted = (ov.total_calls || 0).toLocaleString('en-US')
  const successFormatted = (ov.success_calls || 0).toLocaleString('en-US')
  const tokensVal =
    ov.total_tokens >= 1000
      ? (ov.total_tokens / 1000).toFixed(0) + 'k'
      : String(ov.total_tokens || 0)
  const durationVal = ((ov.avg_duration_ms || 0) / 1000).toFixed(1) + 's'

  const alerts = ov.alerts || []
  const isErrorAlert = alerts.some((a) => a.type === 'error_rate')
  const isDurationAlert = alerts.some((a) => a.type === 'duration_ms')

  return [
    {
      label: '调用总数',
      val: callsFormatted,
      ic: '📞',
      trend: trendRangeLabel.value,
      isSuccess: false,
      isFail: false
    },
    {
      label: '成功 / 失败',
      val: `${successFormatted} / ${ov.error_calls || 0}`,
      ic: '✅',
      trend: `失败率 ${ov.failure_rate || 0}%`,
      isSuccess: true,
      isFail: (ov.error_calls || 0) > 0,
      isAlertOver: isErrorAlert
    },
    {
      label: '总 Token',
      val: tokensVal,
      ic: '🔤',
      trend: '输入 + 输出',
      isSuccess: false,
      isFail: false
    },
    {
      label: '平均耗时',
      val: durationVal,
      ic: '⏱️',
      trend: '每次调用',
      isSuccess: false,
      isFail: false,
      isAlertOver: isDurationAlert
    },
    {
      label: 'Token 用量',
      val: tokenSummaryData.value.total_tokens >= 1000
        ? (tokenSummaryData.value.total_tokens / 1000).toFixed(1) + 'k'
        : String(tokenSummaryData.value.total_tokens || 0),
      ic: '🪙',
      isTokenCard: true,
      splitHtml: `输入 <b>${((tokenSummaryData.value.prompt_tokens || 0) / 1000).toFixed(1)}k</b> · 输出 <b>${((tokenSummaryData.value.completion_tokens || 0) / 1000).toFixed(1)}k</b>`,
      isSuccess: false,
      isFail: false
    }
  ]
})

// 数据加载方法
const loadOverview = async () => {
  try {
    const res = await getMonitorOverview(rangeType.value, scopeType.value)
    if (res) overviewData.value = res
  } catch (err) {
    console.error('获取运营监控概览失败:', err)
  }
}

const loadModelDistribution = async () => {
  try {
    const res = await getMonitorModelDistribution(rangeType.value, scopeType.value)
    if (res?.models) {
      modelDistribution.value = res.models
      res.models.forEach(m => {
        if (m.model && !availableModels.value.includes(m.model)) {
          availableModels.value.push(m.model)
        }
      })
    }
  } catch (err) {
    console.error('获取模型分布失败:', err)
  }
}

const loadCalls = async () => {
  loading.value = true
  try {
    const res = await getMonitorCalls({
      page: currentPage.value,
      size: pageSize.value,
      status: filterStatus.value,
      model: filterModel.value,
      scope: scopeType.value,
      user_id: filterUserId.value,
      session_id: filterSessionId.value
    })
    if (res) callLogs.value = res
  } catch (err) {
    console.error('获取调用流水失败:', err)
  } finally {
    loading.value = false
  }
}

const loadTokenSummary = async () => {
  try {
    const res = await getTokenSummary(rangeType.value, scopeType.value)
    if (res) tokenSummaryData.value = res
  } catch (err) {
    console.error('获取 Token 汇总失败:', err)
  }
}

const loadDrilldownData = async () => {
  drillLoading.value = true
  try {
    const [slowRes, userRes, sessionRes] = await Promise.allSettled([
      getSlowCalls({
        range: rangeType.value,
        scope: scopeType.value,
        limit: 50,
        threshold_ms: slowThresholdMs.value
      }),
      getUserBreakdown({ range: rangeType.value, limit: 50 }),
      getSessionBreakdown({
        range: rangeType.value,
        limit: 50,
        user_id: filterUserId.value
      })
    ])
    if (slowRes.status === 'fulfilled' && slowRes.value) {
      slowCallsData.value = slowRes.value.items || []
      if (slowRes.value.threshold_ms) slowThresholdMs.value = slowRes.value.threshold_ms
    }
    if (userRes.status === 'fulfilled' && userRes.value) {
      userBreakdownData.value = userRes.value.users || []
    }
    if (sessionRes.status === 'fulfilled' && sessionRes.value) {
      sessionBreakdownData.value = sessionRes.value.sessions || []
    }
  } catch (err) {
    console.error('获取下钻分析数据失败:', err)
  } finally {
    drillLoading.value = false
  }
}

const loadAlertConfig = async () => {
  try {
    const res = await getAlertConfig()
    if (res) alertConfig.value = res
  } catch {
    alertConfig.value = { error_rate: 5.0, duration_ms: 8000, using_default: true }
  }
}

const fetchAll = async () => {
  await Promise.allSettled([
    loadOverview(),
    loadModelDistribution(),
    loadTokenSummary(),
    loadDrilldownData(),
    loadCalls(),
    loadAlertConfig()
  ])
}

const refreshMonitor = async () => {
  refreshing.value = true
  await fetchAll()
  refreshing.value = false
  ElMessage.success(`监控数据已刷新（${trendRangeLabel.value} · ${scopeType.value === 'all' ? '全站' : '仅我'}）`)
}

const setRange = (range) => {
  if (rangeType.value === range) return
  rangeType.value = range
  fetchAll()
}

const setScope = (scope) => {
  if (scopeType.value === scope) return
  if (scope === 'all' && !isAdmin.value) {
    ElMessage.warning('普通成员仅可查看个人调用数据')
    return
  }
  scopeType.value = scope
  currentPage.value = 1
  fetchAll()
}

const onFilterChange = () => {
  currentPage.value = 1
  loadCalls()
}

const onPageChange = (page) => {
  currentPage.value = page
  loadCalls()
}

const handleSelectUser = (userId) => {
  filterUserId.value = filterUserId.value === userId ? '' : userId
  filterSessionId.value = ''
  currentPage.value = 1
  activeSubTab.value = 'calls'
  loadCalls()
}

const handleSelectSession = (sessionId) => {
  filterSessionId.value = filterSessionId.value === sessionId ? '' : sessionId
  currentPage.value = 1
  activeSubTab.value = 'calls'
  loadCalls()
}

const handleClearDrillFilter = () => {
  filterUserId.value = ''
  filterSessionId.value = ''
  currentPage.value = 1
  loadCalls()
}

const handleExportCsv = () => {
  const rows = callLogs.value?.items || []
  if (!rows.length) {
    ElMessage.warning('当前筛选结果为空，暂无数据可导出')
    return
  }
  exportCallsCsv(rows)
  ElMessage.success(`已导出当前 ${rows.length} 条调用流水（不含金额）`)
}

const exportingMd = ref(false)
const handleExportReportMd = async () => {
  exportingMd.value = true
  try {
    const mdText = await exportReportMd(rangeType.value, scopeType.value)
    const blob = new Blob([mdText], { type: 'text/markdown;charset=utf-8' })
    const url = URL.createObjectURL(blob)
    const link = document.createElement('a')
    const days = rangeType.value === '30d' ? '30' : '7'
    const dateStr = new Date().toISOString().slice(0, 10).replace(/-/g, '')
    link.href = url
    link.download = `运营监控报告_近${days}日_${dateStr}.md`
    document.body.appendChild(link)
    link.click()
    document.body.removeChild(link)
    URL.revokeObjectURL(url)
    ElMessage.success(`已导出运营监控报告（近${days}日 Markdown，不含金额）`)
  } catch (err) {
    ElMessage.error('报表生成失败，请重试')
  } finally {
    exportingMd.value = false
  }
}

const handleSelectAlert = (alert) => {
  if (alert?.type === 'error_rate') {
    filterStatus.value = 'error'
    currentPage.value = 1
    activeSubTab.value = 'calls'
    loadCalls()
    ElMessage.info('已为您筛选 error 状态调用明细')
  } else if (alert?.type === 'duration_ms') {
    activeSubTab.value = 'drilldown'
    ElMessage.info('已为您切换至「下钻分析 · 慢调用排行」')
  }
}

const handleSaveAlertConfig = async (payload) => {
  alertConfigLoading.value = true
  try {
    const res = await updateAlertConfig(payload)
    if (res) alertConfig.value = res
    alertConfigDialogVisible.value = false
    ElMessage.success('告警阈值配置已保存并即时生效')
    await loadOverview()
  } catch (err) {
    ElMessage.error(`保存失败：${err?.response?.data?.detail || err.message || '参数不合法'}`)
  } finally {
    alertConfigLoading.value = false
  }
}

const handleCleanupConfirm = async (retentionDays) => {
  if (retentionDays === 0) {
    cleanupDialogVisible.value = false
    ElMessage.info('已设为 0：关闭自动清理，未删除任何记录')
    return
  }
  cleanupLoading.value = true
  try {
    const res = await cleanupLogs({ retention_days: retentionDays, confirm: true })
    cleanupDialogVisible.value = false
    ElMessage.success(
      `清理完成：删除 ${res?.deleted ?? 0} 条过期日志（保留最近 ${retentionDays} 天）`
    )
    await fetchAll()
  } catch (err) {
    ElMessage.error(`清理失败：${err?.response?.data?.detail || err.message || '未知错误'}`)
  } finally {
    cleanupLoading.value = false
  }
}

watch(isAdmin, (newVal) => {
  if (!newVal && scopeType.value === 'all') {
    scopeType.value = 'mine'
    currentPage.value = 1
    fetchAll()
  }
})

onMounted(() => {
  fetchAll()
})
</script>

<template>
  <section class="admin-page monitor-view">
    <!-- 顶部状态栏 -->
    <div class="ap-head">
      <span class="aph-icon">🩺</span>
      <div>
        <h1 id="monTitle">{{ monTitle }}</h1>
        <p>看系统健康：调用量 / Token / 错误率 / 平均耗时 · ECharts + Element Plus 架构</p>
      </div>
      <div class="aph-right">
        <!-- 时间范围切换 (7d / 30d) -->
        <div class="seg" id="monRangeSeg">
          <button
            :class="{ active: rangeType === '7d' }"
            @click="setRange('7d')"
          >
            近 7 日
          </button>
          <button
            :class="{ active: rangeType === '30d' }"
            @click="setRange('30d')"
          >
            近 30 日
          </button>
        </div>

        <!-- 权限范围切换 (仅管理员可见「全站」) -->
        <div class="seg" id="monScopeSeg" title="仅管理员可切换数据范围">
          <button
            v-if="isAdmin"
            :class="{ active: scopeType === 'all' }"
            @click="setScope('all')"
          >
            全站
          </button>
          <button
            :class="{ active: scopeType === 'mine' }"
            @click="setScope('mine')"
          >
            仅我
          </button>
        </div>

        <!-- 导出 MD 周期报表 -->
        <button
          class="btn-ghost-sm"
          :disabled="exportingMd"
          title="导出当前窗口 Markdown 周期报告（不含金额）"
          @click="handleExportReportMd"
        >
          <span>{{ exportingMd ? '导出中...' : '📄 导出 MD 报表' }}</span>
        </button>

        <!-- 管理员：告警阈值配置 -->
        <button
          v-if="isAdmin"
          class="btn-ghost-sm"
          title="配置错误率与耗时告警阈值"
          @click="alertConfigDialogVisible = true"
        >
          <span>⚙️ 告警阈值</span>
        </button>

        <!-- 管理员：清理过期日志 -->
        <button
          v-if="isAdmin"
          class="btn-ghost-sm"
          title="清理过期调用日志"
          @click="cleanupDialogVisible = true"
        >
          <span>🧹 清理日志</span>
        </button>

        <!-- 刷新按钮 -->
        <button
          class="btn-primary-sm mon-refresh-btn"
          :class="{ spinning: refreshing }"
          :disabled="refreshing"
          @click="refreshMonitor"
        >
          <span class="refresh-icon">↻</span>
          <span>{{ refreshing ? '刷新中' : '刷新' }}</span>
        </button>
      </div>
    </div>

    <!-- -1. 迭代4：健康状态灯详情条 -->
    <div class="mon-subbar">
      <MonitorHealthLight
        :alerts="overviewData.alerts || []"
        :total-calls="overviewData.total_calls || 0"
        :range-label="trendRangeLabel"
        :is-admin="isAdmin"
        :scope="scopeType"
        size="lg"
      />
    </div>

    <!-- Tab 1：概览与趋势 -->
    <div v-show="activeSubTab === 'overview'" class="mon-tab-pane">
      <!-- 0. 迭代3：阈值告警横幅（仅 admin 全站视图且有超标项时展示） -->
    <MonitorAlertBanner
      v-if="isAdmin && scopeType === 'all'"
      :alerts="overviewData.alerts || []"
      :using-default="Boolean(alertConfig.using_default)"
      @select-alert="handleSelectAlert"
    />

    <!-- 1. 概览指标卡组件 -->
    <MonitorStatCards :cards="statCards" @export-csv="handleExportCsv" />

    <!-- 2. 中部图表区：趋势折线图 (ECharts) + 模型分布条 -->
    <div class="mon-chart-grid">
      <MonitorTrendChart
        :trend-data="overviewData.trend"
        :range-label="trendRangeLabel"
        :loading="refreshing"
      />
      <MonitorModelDistribution
        :models="modelDistribution"
        :scope-label="modelScopeLabel"
      />
      </div>
    </div>

    <!-- Tab 2：多维下钻分析 (慢调用 / 用户 / 会话) -->
    <div v-show="activeSubTab === 'drilldown'" class="mon-tab-pane">
      <MonitorDrilldownPanel
      :slow-calls="slowCallsData"
      :user-breakdown="userBreakdownData"
      :session-breakdown="sessionBreakdownData"
      :threshold-ms="slowThresholdMs"
      :is-admin="isAdmin"
      :selected-user-id="filterUserId"
      :selected-session-id="filterSessionId"
      :loading="drillLoading"
      @select-user="handleSelectUser"
      @select-session="handleSelectSession"
      />
    </div>

    <!-- Tab 3：底部流水表格组件 -->
    <div v-show="activeSubTab === 'calls'" class="mon-tab-pane">
      <MonitorCallTable
      v-model:status-filter="filterStatus"
      v-model:model-filter="filterModel"
      :call-logs="callLogs"
      :available-models="availableModels"
      :filter-user-id="filterUserId"
      :filter-session-id="filterSessionId"
      :loading="loading"
      @filter-change="onFilterChange"
      @page-change="onPageChange"
      @clear-drill-filter="handleClearDrillFilter"
      @export-csv="handleExportCsv"
    />

    </div>

    <!-- 日志清理二次确认弹窗 -->
    <MonitorCleanupDialog
      v-model:visible="cleanupDialogVisible"
      :loading="cleanupLoading"
      :total-logs="overviewData.total_calls"
      @confirm="handleCleanupConfirm"
    />

    <!-- 迭代3：告警阈值设置弹窗 -->
    <MonitorAlertConfigDialog
      v-model:visible="alertConfigDialogVisible"
      :loading="alertConfigLoading"
      :config="alertConfig"
      @save="handleSaveAlertConfig"
    />

    <!-- 4. 底部权限说明 -->
    <div class="dash-note" id="monNote">
      <template v-if="scopeType === 'all'">
        💡 当前全站视角（仅 admin 可选）：所有查询按 scope=all 聚合；member 打开此页会被强制为个人视角，看不到全站数据与「全站」切换。对应验收 AC-1 / AC-2。
      </template>
      <template v-else>
        💡 当前个人视角：概览、趋势、模型分布、明细均按 user_id 过滤为当前登录用户自己的调用数据（scope=mine），符合写作/监控场景的数据隔离要求。
      </template>
    </div>
  </section>
</template>

<style scoped>
.monitor-view {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.ap-head {
  display: flex;
  align-items: center;
  gap: 14px;
  padding: 16px 20px;
  background: var(--bg-secondary, #1e293b);
  border: 1px solid var(--border-color, rgba(255, 255, 255, 0.08));
  border-radius: 12px;
}

.aph-icon {
  font-size: 28px;
  line-height: 1;
}

.ap-head h1 {
  font-size: 17px;
  font-weight: 700;
  color: var(--text-primary, #f8fafc);
  margin: 0 0 4px 0;
}

.ap-head p {
  font-size: 11.5px;
  color: var(--text-muted, #64748b);
  margin: 0;
}

.aph-right {
  margin-left: auto;
  display: flex;
  align-items: center;
  gap: 10px;
}

.seg {
  display: inline-flex;
  padding: 3px;
  background: var(--bg-primary, #0f172a);
  border: 1px solid var(--border-color, rgba(255, 255, 255, 0.08));
  border-radius: 9px;
  gap: 3px;
}

.seg button {
  background: transparent;
  border: none;
  font-size: 11.5px;
  font-weight: 500;
  color: var(--text-secondary, #94a3b8);
  padding: 4px 10px;
  border-radius: 6px;
  cursor: pointer;
  transition: all 0.2s ease;
}

.seg button.active {
  background: var(--bg-tertiary, rgba(255, 255, 255, 0.08));
  color: var(--accent-color, #3b82f6);
  font-weight: 600;
}

.btn-primary-sm {
  background: var(--accent-gradient, linear-gradient(135deg, #3b82f6, #6366f1));
  color: #fff;
  font-size: 12px;
  font-weight: 600;
  padding: 7px 13px;
  border-radius: 8px;
  border: none;
  display: inline-flex;
  align-items: center;
  gap: 6px;
  cursor: pointer;
  box-shadow: 0 2px 8px rgba(59, 130, 246, 0.25);
  transition: all 0.2s;
}

.btn-primary-sm:hover:not(:disabled) {
  filter: brightness(1.1);
}

.btn-primary-sm:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}

.btn-ghost-sm {
  background: transparent;
  color: var(--text-secondary, #94a3b8);
  font-size: 12px;
  font-weight: 600;
  padding: 6px 12px;
  border-radius: 8px;
  border: 1px solid var(--border-color, rgba(255, 255, 255, 0.08));
  display: inline-flex;
  align-items: center;
  gap: 5px;
  cursor: pointer;
  transition: all 0.2s;
}

.btn-ghost-sm:hover {
  background: var(--bg-tertiary, #334155);
  color: var(--text-primary, #f8fafc);
}

.refresh-icon {
  display: inline-block;
  font-size: 13px;
}

.spinning .refresh-icon {
  animation: idspin 0.7s linear infinite;
}

@keyframes idspin {
  from {
    transform: rotate(0deg);
  }
  to {
    transform: rotate(360deg);
  }
}

.mon-subbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
}

.mon-subtabs {
  display: inline-flex;
  padding: 4px;
  background: var(--bg-secondary, #1e293b);
  border: 1px solid var(--border-color, rgba(255, 255, 255, 0.08));
  border-radius: 10px;
  gap: 4px;
}

.mon-subtabs button {
  position: relative;
  background: transparent;
  border: none;
  font-size: 12.5px;
  font-weight: 600;
  color: var(--text-secondary, #94a3b8);
  padding: 6px 14px;
  border-radius: 7px;
  cursor: pointer;
  transition: all 0.2s ease;
  display: inline-flex;
  align-items: center;
  gap: 6px;
}

.mon-subtabs button:hover {
  color: var(--text-primary, #f8fafc);
}

.mon-subtabs button.active {
  background: var(--accent-gradient, linear-gradient(135deg, #3b82f6, #8b5cf6));
  color: #fff;
  box-shadow: 0 2px 8px rgba(59, 130, 246, 0.25);
}

.subtab-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: #f59e0b;
}

.mon-tab-pane {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.mon-chart-grid {
  display: grid;
  grid-template-columns: 1.6fr 1fr;
  gap: 14px;
}

@media (max-width: 1000px) {
  .mon-subbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
}

.mon-subtabs {
  display: inline-flex;
  padding: 4px;
  background: var(--bg-secondary, #1e293b);
  border: 1px solid var(--border-color, rgba(255, 255, 255, 0.08));
  border-radius: 10px;
  gap: 4px;
}

.mon-subtabs button {
  position: relative;
  background: transparent;
  border: none;
  font-size: 12.5px;
  font-weight: 600;
  color: var(--text-secondary, #94a3b8);
  padding: 6px 14px;
  border-radius: 7px;
  cursor: pointer;
  transition: all 0.2s ease;
  display: inline-flex;
  align-items: center;
  gap: 6px;
}

.mon-subtabs button:hover {
  color: var(--text-primary, #f8fafc);
}

.mon-subtabs button.active {
  background: var(--accent-gradient, linear-gradient(135deg, #3b82f6, #8b5cf6));
  color: #fff;
  box-shadow: 0 2px 8px rgba(59, 130, 246, 0.25);
}

.subtab-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: #f59e0b;
}

.mon-tab-pane {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.mon-chart-grid {
    grid-template-columns: 1fr;
  }
}

.dash-note {
  margin-top: 4px;
  font-size: 11px;
  color: var(--text-muted, #64748b);
  line-height: 1.6;
  background: var(--bg-secondary, #1e293b);
  border: 1px solid var(--border-color, rgba(255, 255, 255, 0.08));
  border-left: 3px solid var(--accent-color, #3b82f6);
  border-radius: 8px;
  padding: 10px 14px;
}
</style>

