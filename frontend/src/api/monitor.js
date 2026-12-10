import request from '../utils/request'

/**
 * 运营监控中心 API (迭代 2 修订 · 去金额化)
 */

export const getMonitorOverview = (range = '7d', scope = 'auto') =>
  request(`/monitor/overview?range=${encodeURIComponent(range)}&scope=${encodeURIComponent(scope)}`)

export const getMonitorModelDistribution = (range = '7d', scope = 'auto') =>
  request(`/monitor/model-distribution?range=${encodeURIComponent(range)}&scope=${encodeURIComponent(scope)}`)

export const getTokenSummary = (range = '7d', scope = 'auto') =>
  request(`/monitor/token-summary?range=${encodeURIComponent(range)}&scope=${encodeURIComponent(scope)}`)

export const getSlowCalls = ({
  range = '7d',
  threshold_ms = 3000,
  limit = 20,
  scope = 'auto'
} = {}) => {
  const params = new URLSearchParams()
  params.set('range', range)
  params.set('threshold_ms', String(threshold_ms))
  params.set('limit', String(limit))
  if (scope) params.set('scope', scope)
  return request(`/monitor/slow-calls?${params.toString()}`)
}

export const getUserBreakdown = ({ range = '7d', limit = 20 } = {}) => {
  const params = new URLSearchParams()
  params.set('range', range)
  params.set('limit', String(limit))
  return request(`/monitor/user-breakdown?${params.toString()}`)
}

export const getSessionBreakdown = ({
  range = '7d',
  limit = 20,
  user_id = '',
  scope = 'auto'
} = {}) => {
  const params = new URLSearchParams()
  params.set('range', range)
  params.set('limit', String(limit))
  if (user_id) params.set('user_id', user_id)
  if (scope) params.set('scope', scope)
  return request(`/monitor/session-breakdown?${params.toString()}`)
}

export const cleanupLogs = ({ retention_days = 90, confirm = true } = {}) =>
  request('/monitor/cleanup', {
    method: 'POST',
    body: JSON.stringify({ retention_days, confirm })
  })

export const getAlertConfig = () => request('/monitor/alert-config')

export const updateAlertConfig = ({ error_rate, duration_ms } = {}) =>
  request('/monitor/alert-config', {
    method: 'PUT',
    body: JSON.stringify({ error_rate, duration_ms })
  })

export const exportReportMd = (range = '7d', scope = 'auto') =>
  request(`/monitor/report?range=${encodeURIComponent(range)}&scope=${encodeURIComponent(scope)}`, {
    responseType: 'text'
  })

export const getMonitorCalls = ({
  page = 1,
  size = 20,
  status = '',
  model = '',
  user_id = '',
  session_id = '',
  scope = 'auto'
} = {}) => {
  const params = new URLSearchParams()
  params.set('page', String(page))
  params.set('size', String(size))
  if (status && status !== 'all') {
    params.set('status', status)
  }
  if (model && model !== 'all') {
    params.set('model', model)
  }
  if (user_id) {
    params.set('user_id', user_id)
  }
  if (session_id) {
    params.set('session_id', session_id)
  }
  if (scope) {
    params.set('scope', scope)
  }
  return request(`/monitor/calls?${params.toString()}`)
}

/**
 * 纯前端 CSV 明细导出（带 UTF-8 BOM，不含任何金额或单价，对应验收 7）
 */
export function exportCallsCsv(rows, filename = '') {
  if (!rows || !rows.length) return false
  const head = '时间,模型,状态,耗时(ms),输入Token,输出Token,总Token,用户ID,会话ID\n'
  const body = rows.map((r) => [
    `"${r.time_str || r.created_at || ''}"`,
    `"${r.model || ''}"`,
    `"${r.status || ''}"`,
    r.duration_ms || 0,
    r.prompt_tokens || 0,
    r.completion_tokens || 0,
    r.total_tokens || 0,
    `"${r.user_id || ''}"`,
    `"${r.session_id || ''}"`
  ].join(','))

  const blob = new Blob(['\ufeff' + head + body.join('\n')], { type: 'text/csv;charset=utf-8' })
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  const nowStr = new Date().toISOString().slice(0, 10).replace(/-/g, '')
  a.href = url
  a.download = filename || `monitor-calls-${nowStr}.csv`
  document.body.appendChild(a)
  a.click()
  document.body.removeChild(a)
  URL.revokeObjectURL(url)
  return true
}
