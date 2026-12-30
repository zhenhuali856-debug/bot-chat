import request from '../utils/request'

/**
 * 短视频提示词平台 API（作品章节树、实时 Prompt 预览、SSE 流式分镜生成与逐镜编辑保存）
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

