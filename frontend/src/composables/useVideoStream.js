import { ref } from 'vue'
import { generateVideoPromptStream } from '../api'
import { ElMessage } from '../plugins/element'

/**
 * 短视频分镜 SSE 流式生成与文本复制/导出组合式函数
 */
export function useVideoStream() {
  const generating = ref(false)
  const streamRawText = ref('')
  const errorMsg = ref('')
  const aborted = ref(false)
  let abortController = null

  const stopGenerate = () => {
    if (abortController) abortController.abort()
  }

  const resetStreamState = () => {
    errorMsg.value = ''
    aborted.value = false
    streamRawText.value = ''
  }

  const runStreamGenerate = async (payload, callbacks = {}) => {
    generating.value = true
    resetStreamState()
    abortController = new AbortController()

    try {
      const response = await generateVideoPromptStream(payload, abortController.signal)
      if (!response.ok) {
        let msg = `生成失败（HTTP ${response.status}）`
        try {
          const errBody = await response.json()
          if (errBody?.detail) msg = errBody.detail
        } catch {
          // ignore
        }
        throw new Error(msg)
      }

      const reader = response.body.getReader()
      const decoder = new TextDecoder('utf-8')
      let buffer = ''

      while (true) {
        const { value, done } = await reader.read()
        if (done) break
        buffer += decoder.decode(value, { stream: true })
        const lines = buffer.split('\n')
        buffer = lines.pop() || ''

        for (const rawLine of lines) {
          const line = rawLine.trim()
          if (!line.startsWith('data:')) continue
          const dataStr = line.slice(5).trim()
          if (!dataStr || dataStr === '[DONE]') continue

          let evt
          try {
            evt = JSON.parse(dataStr)
          } catch {
            continue
          }

          if (evt.model || evt.prompt_preview || typeof evt.truncated === 'boolean') {
            callbacks.onMeta?.(evt)
          }
          if (evt.content) {
            streamRawText.value += evt.content
          }
          if (evt.error) {
            throw new Error(evt.error)
          }
          if (evt.done && evt.script) {
            callbacks.onDone?.(evt.script, evt.sync_status, streamRawText.value)
          }
        }
      }
    } catch (e) {
      if (e.name === 'AbortError') {
        aborted.value = true
        ElMessage.info('已停止分镜生成')
      } else {
        errorMsg.value = e.message || '模型上游服务异常，请稍后重试或切换模型'
        ElMessage.error(errorMsg.value)
      }
    } finally {
      generating.value = false
      abortController = null
    }
  }

  const copyText = async (text, label) => {
    if (!text) return
    try {
      await navigator.clipboard.writeText(text)
      ElMessage.success(label || '已复制到剪贴板')
    } catch {
      ElMessage.error('复制失败，请检查浏览器剪贴板权限')
    }
  }

  const exportMarkdownFile = (text, workTitle, chapterTitle) => {
    if (!text) return
    const safeName = `${workTitle || '作品'}-${chapterTitle || '分镜提示词'}`.replace(
      /[\\/:*?"<>|]/g,
      '_'
    )
    const blob = new Blob([text], { type: 'text/markdown;charset=utf-8' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `${safeName}.md`
    a.click()
    URL.revokeObjectURL(url)
    ElMessage.success(`已导出 ${safeName}.md`)
  }

  return {
    generating,
    streamRawText,
    errorMsg,
    aborted,
    stopGenerate,
    resetStreamState,
    runStreamGenerate,
    copyText,
    exportMarkdownFile
  }
}

