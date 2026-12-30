import request from '../utils/request'

/**
 * 短视频提示词平台 API（双分组章节树、实时指令预览、SSE 流式分镜、导入文章、编辑删除与本地自动同步）
 */
export const getVideoWorkTree = () => request('/video-prompts/tree')

export const getVideoChapterDetail = (chapterId) =>
  request(`/video-prompts/chapters/${encodeURIComponent(chapterId)}`)

export const previewVideoPrompt = (payload) =>
  request('/video-prompts/preview-prompt', {
    method: 'POST',
    body: JSON.stringify(payload)
  })

export const saveVideoShots = (chapterId, payload) =>
  request(`/video-prompts/chapters/${encodeURIComponent(chapterId)}`, {
    method: 'PUT',
    body: JSON.stringify(payload)
  })

export const generateVideoPromptStream = (payload, signal) =>
  request('/video-prompts/stream', {
    method: 'POST',
    body: JSON.stringify(payload),
    signal,
    responseType: 'raw'
  })

export const importVideoArticle = (payload) =>
  request('/video-prompts/import', {
    method: 'POST',
    body: JSON.stringify(payload)
  })

export const updateVideoSource = (chapterId, payload) =>
  request(`/video-prompts/chapters/${encodeURIComponent(chapterId)}/source`, {
    method: 'PUT',
    body: JSON.stringify(payload)
  })

export const deleteVideoScript = (chapterId) =>
  request(`/video-prompts/chapters/${encodeURIComponent(chapterId)}/script`, {
    method: 'DELETE'
  })

export const deleteVideoChapter = (chapterId) =>
  request(`/video-prompts/chapters/${encodeURIComponent(chapterId)}`, {
    method: 'DELETE'
  })

export const deleteVideoWork = (workId) =>
  request(`/video-prompts/works/${encodeURIComponent(workId)}`, {
    method: 'DELETE'
  })

export const syncVideoPrompts = (chapterId = null) =>
  request('/video-prompts/sync', {
    method: 'POST',
    body: JSON.stringify(chapterId ? { chapter_id: chapterId } : {})
  })
