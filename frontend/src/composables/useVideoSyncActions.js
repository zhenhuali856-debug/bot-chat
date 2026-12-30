import { ref } from 'vue'
import {
  deleteVideoChapter,
  deleteVideoScript,
  deleteVideoWork,
  getSyncSettings,
  syncVideoPrompts
} from '../api'
import { ElMessage, ElMessageBox } from '../plugins/element'

/**
 * 短视频提示词平台 · 同步与删除操作组合式函数
 */
export function useVideoSyncActions({
  activeChapterId,
  chapterDetail,
  currentChapterTitle,
  shots,
  rawMarkdown,
  isSynced,
  loadTree,
  selectChapter
}) {
  const autoSync = ref(false)
  const syncingAll = ref(false)

  const loadSyncStatus = async () => {
    try {
      const s = await getSyncSettings()
      autoSync.value = Boolean(s?.auto_sync)
    } catch {
      // ignore
    }
  }

  const handleSyncAll = async () => {
    syncingAll.value = true
    try {
      const res = await syncVideoPrompts()
      ElMessage.success(`已同步 ${res.synced_chapters || 0} 篇分镜到本地文件夹`)
      await loadTree(false)
      if (activeChapterId.value) await selectChapter(activeChapterId.value)
    } catch (e) {
      ElMessage.error(e.message || '同步失败，请先检查本地同步目录')
    } finally {
      syncingAll.value = false
    }
  }

  const handleSyncChapter = async () => {
    if (!activeChapterId.value) return
    try {
      await syncVideoPrompts(activeChapterId.value)
      isSynced.value = true
      ElMessage.success('本章分镜已同步到本地文件夹')
      loadTree(false)
    } catch (e) {
      ElMessage.error(e.message || '同步失败，请在同步设置中检查目录')
    }
  }

  const handleDeleteScript = async () => {
    if (!activeChapterId.value) return
    try {
      await ElMessageBox.confirm(
        `确认删除《${currentChapterTitle.value}》已生成的分镜提示词吗？章节正文会完整保留，电脑里本系统生成的对应分镜文件也会一并清理（你手动放的文件不受影响）。`,
        '确认删除分镜',
        { type: 'warning', confirmButtonText: '确认删除', cancelButtonText: '取消' }
      )
      await deleteVideoScript(activeChapterId.value)
      shots.value = []
      rawMarkdown.value = ''
      isSynced.value = false
      ElMessage.success('已删除本章分镜并清理对应本地文件')
      loadTree(false)
    } catch (e) {
      if (e !== 'cancel' && e !== 'close') ElMessage.error(e.message || '删除分镜失败')
    }
  }

  const handleDeleteChapter = async (chap) => {
    try {
      await ElMessageBox.confirm(
        `确认删除导入章节「${chap.title}」及其分镜结果吗？只会清理本系统生成的文件，你自己放进文件夹的其他文件不会被动到。`,
        '确认删除章节',
        { type: 'warning', confirmButtonText: '确认删除', cancelButtonText: '取消' }
      )
      await deleteVideoChapter(chap.id)
      if (activeChapterId.value === chap.id) {
        activeChapterId.value = ''
        chapterDetail.value = null
        shots.value = []
        rawMarkdown.value = ''
      }
      ElMessage.success('已删除导入章节并清理对应本地文件')
      await loadTree(true)
    } catch (e) {
      if (e !== 'cancel' && e !== 'close') ElMessage.error(e.message || '删除章节失败')
    }
  }

  const handleDeleteWork = async (work) => {
    try {
      await ElMessageBox.confirm(
        `确认删除导入作品《${work.title}》及其全部章节和分镜吗？只会清理本系统生成的文件，你自己放进文件夹的其他文件不会被动到。`,
        '确认删除导入文章',
        { type: 'warning', confirmButtonText: '确认删除', cancelButtonText: '取消' }
      )
      await deleteVideoWork(work.id)
      if (chapterDetail.value?.work?.id === work.id) {
        activeChapterId.value = ''
        chapterDetail.value = null
        shots.value = []
        rawMarkdown.value = ''
      }
      ElMessage.success(`已删除《${work.title}》并清理对应本地文件`)
      await loadTree(true)
    } catch (e) {
      if (e !== 'cancel' && e !== 'close') ElMessage.error(e.message || '删除作品失败')
    }
  }

  return {
    autoSync,
    syncingAll,
    loadSyncStatus,
    handleSyncAll,
    handleSyncChapter,
    handleDeleteScript,
    handleDeleteChapter,
    handleDeleteWork
  }
}

