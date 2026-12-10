import request from '../utils/request'

/**
 * 角色素材平台 API（微信式角色会话列表、角色态上下文、认知锚点切换与第一人称流式对话）
 */
export const getRoleContacts = () => request('/role-chat/contacts')

export const openRoleSession = (characterId) =>
  request(`/role-chat/sessions/${encodeURIComponent(characterId)}`)

export const switchRoleAnchor = (characterId, anchorChapterId = null) =>
  request(`/role-chat/sessions/${encodeURIComponent(characterId)}/anchor`, {
    method: 'PUT',
    body: JSON.stringify({ anchor_chapter_id: anchorChapterId })
  })

export const clearRoleSessionMessages = (characterId) =>
  request(`/role-chat/sessions/${encodeURIComponent(characterId)}/messages`, {
    method: 'DELETE'
  })

export const seedDemoRole = () =>
  request('/role-chat/seed-demo', {
    method: 'POST'
  })

export const sendRoleChatStream = (payload, signal) =>
  request('/role-chat/stream', {
    method: 'POST',
    body: JSON.stringify(payload),
    signal,
    responseType: 'raw'
  })

