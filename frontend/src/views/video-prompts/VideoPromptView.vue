<script setup>
import { computed, onActivated, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import {
  checkHealth,
  getModels,
  getVideoChapterDetail,
  getVideoWorkTree,
  previewVideoPrompt,
  saveVideoShots
} from '../../api'
import { useVideoStream } from '../../composables/useVideoStream'
import { useVideoSyncActions } from '../../composables/useVideoSyncActions'
import { ElMessage } from '../../plugins/element'
import LocalSyncModal from '../../components/modals/LocalSyncModal.vue'
import VideoChapterTree from '../../components/video-prompts/VideoChapterTree.vue'
import VideoEditSourceDialog from '../../components/video-prompts/VideoEditSourceDialog.vue'
import VideoImportDialog from '../../components/video-prompts/VideoImportDialog.vue'
import VideoParamBar from '../../components/video-prompts/VideoParamBar.vue'
import VideoPromptDrawer from '../../components/video-prompts/VideoPromptDrawer.vue'
import VideoResultStage from '../../components/video-prompts/VideoResultStage.vue'

defineOptions({ name: 'VideoPromptView' })

const router = useRouter()
const {
  generating,
  streamRawText,
  errorMsg,
  aborted,
  stopGenerate,
  resetStreamState,
  runStreamGenerate,
  copyText,
  exportMarkdownFile
} = useVideoStream()

// 双分组树与当前选中章节
const works = ref([])
const treeLoading = ref(false)
const activeChapterId = ref('')
const chapterDetail = ref(null)
const detailLoading = ref(false)

// 弹窗状态
const syncModalVisible = ref(false)
const importDialogVisible = ref(false)
const importPresetWork = ref(null)
const editSourceVisible = ref(false)
const editSourceChapterId = ref('')

// 生成参数（默认 15 镜 × 5~8 秒 ≈ 1 分 30 秒完整短视频）
const shotCount = ref(15)
const shotDuration = ref('5~8 秒')
const videoStyle = ref('写实电影感')
const temperature = ref(0.6)
const injectCharacters = ref(true)
const injectMaterials = ref(true)
const models = ref([])
const selectedModel = ref('')
const actualUsedModel = ref('')

// 分镜结果与提示词抽屉
const shots = ref([])
const rawMarkdown = ref('')
const isSynced = ref(false)
const savingEdit = ref(false)
const promptDrawerVisible = ref(false)
const promptPreviewLoading = ref(false)
const promptPreviewText = ref('')
const promptCharAnchors = ref([])
const promptMatAnchors = ref([])

const currentWorkTitle = computed(() => chapterDetail.value?.work?.title || '')
const isImportedWork = computed(() => chapterDetail.value?.work?.source === 'video_import')
const currentChapterTitle = computed(() => chapterDetail.value?.chapter?.title || '')
const currentWordCount = computed(() => chapterDetail.value?.chapter?.word_count || 0)
const hasChapterContent = computed(() => Boolean(chapterDetail.value?.chapter?.has_content))
const currentExcerpt = computed(() => chapterDetail.value?.chapter?.excerpt || '')
const isTruncated = computed(() => Boolean(chapterDetail.value?.chapter?.truncated))
const contentLength = computed(() => Number(chapterDetail.value?.chapter?.content_length || 0))
const includedLength = computed(() => Number(chapterDetail.value?.chapter?.included_length || 10000))

const loadModels = async () => {
  try {
    const [modelsRes, healthRes] = await Promise.all([getModels(), checkHealth()])
    const list = modelsRes?.models || []
    models.value = list
    if (!selectedModel.value && list.length > 0) {
      let preferred = ''
      if (healthRes?.has_gemini_key) {
        const def = healthRes.default_model || 'gemini-helium'
        preferred = list.find((m) => m.id === def)?.id || list.find((m) => m.id.includes('gemini'))?.id || ''
      }
      if (!preferred && healthRes?.has_deepseek_key) {
        preferred = list.find((m) => m.id.includes('deepseek'))?.id || ''
      }
      selectedModel.value = preferred || list[0].id
    }
  } catch (e) {
    console.warn('获取模型列表失败', e)
  }
}

const loadTree = async (autoSelectFirst = false) => {
  treeLoading.value = true
  try {
    const res = await getVideoWorkTree()
    works.value = res?.works || []
    if (autoSelectFirst && !activeChapterId.value) {
      for (const w of works.value) {
        if (w.chapters && w.chapters.length > 0) {
          await selectChapter(w.chapters[0].id)
          break
        }
      }
    }
  } catch (e) {
    ElMessage.error(e.message || '加载作品章节树失败')
  } finally {
    treeLoading.value = false
  }
}

const selectChapter = async (chapterId) => {
  if (!chapterId) return
  if (generating.value) stopGenerate()
  activeChapterId.value = chapterId
  detailLoading.value = true
  resetStreamState()

  try {
    const detail = await getVideoChapterDetail(chapterId)
    chapterDetail.value = detail
    shotCount.value = detail.params?.requested_shot_count || detail.params?.shot_count || 15
    shotDuration.value = detail.params?.shot_duration || '5~8 秒'
    videoStyle.value = detail.params?.video_style || '写实电影感'
    temperature.value = detail.params?.temperature ?? 0.6
    injectCharacters.value = detail.params?.inject_characters ?? true
    injectMaterials.value = detail.params?.inject_materials ?? true
    shots.value = detail.script?.shots || []
    rawMarkdown.value = detail.script?.raw_markdown || ''
    isSynced.value = Boolean(detail.script?.is_synced)
    actualUsedModel.value = detail.script?.model || ''
    promptPreviewText.value = detail.prompt_preview || ''
    promptCharAnchors.value = detail.char_anchors || []
    promptMatAnchors.value = detail.mat_anchors || []
  } catch (e) {
    ElMessage.error(e.message || '加载章节详情失败')
  } finally {
    detailLoading.value = false
  }
}

const {
  autoSync,
  syncingAll,
  loadSyncStatus,
  handleSyncAll,
  handleSyncChapter,
  handleDeleteScript,
  handleDeleteChapter,
  handleDeleteWork
} = useVideoSyncActions({
  activeChapterId,
  chapterDetail,
  currentChapterTitle,
  shots,
  rawMarkdown,
  isSynced,
  loadTree,
  selectChapter
})

const openPromptDrawer = async () => {
  if (!activeChapterId.value) return
  promptDrawerVisible.value = true
  promptPreviewLoading.value = true
  try {
    const res = await previewVideoPrompt({
      chapter_id: activeChapterId.value,
      shot_count: shotCount.value,
      shot_duration: shotDuration.value,
      video_style: videoStyle.value,
      inject_characters: injectCharacters.value,
      inject_materials: injectMaterials.value
    })
    promptPreviewText.value = res.system_prompt || ''
    promptCharAnchors.value = res.char_anchors || []
    promptMatAnchors.value = res.mat_anchors || []
  } catch (e) {
    ElMessage.error(e.message || '获取分镜指令预览失败')
  } finally {
    promptPreviewLoading.value = false
  }
}

const handleGenerate = async () => {
  if (!activeChapterId.value) return
  if (!hasChapterContent.value) {
    ElMessage.warning('请先补充本章正文后再生成分镜提示词')
    return
  }

  await runStreamGenerate(
    {
      chapter_id: activeChapterId.value,
      shot_count: shotCount.value,
      shot_duration: shotDuration.value,
      video_style: videoStyle.value,
      temperature: temperature.value,
      inject_characters: injectCharacters.value,
      inject_materials: injectMaterials.value,
      model: selectedModel.value || undefined
    },
    {
      onMeta(evt) {
        if (evt.model) actualUsedModel.value = evt.model
        if (evt.prompt_preview) promptPreviewText.value = evt.prompt_preview
        if (typeof evt.truncated === 'boolean' && chapterDetail.value?.chapter) {
          chapterDetail.value.chapter.truncated = evt.truncated
          chapterDetail.value.chapter.content_length = evt.content_length || 0
          chapterDetail.value.chapter.included_length = evt.included_length || 10000
        }
      },
      onDone(script, syncStatus, raw) {
        shots.value = script.shots || []
        rawMarkdown.value = script.raw_markdown || raw
        isSynced.value = Boolean(script.is_synced || syncStatus?.synced)
        if (syncStatus?.error) {
          ElMessage.warning('分镜已生成并保存，但自动同步到本地失败，请在同步设置中检查目录或点立即同步')
        } else if (syncStatus?.synced) {
          ElMessage.success(`已生成 ${shots.value.length} 镜分镜提示词，并自动保存到本地文件夹`)
        } else {
          ElMessage.success(`已生成 ${shots.value.length || shotCount.value} 镜分镜提示词`)
        }
        loadTree(false)
      }
    }
  )
}

const handleSaveShotEdit = async (updatedShot) => {
  if (!activeChapterId.value) return
  savingEdit.value = true
  try {
    const nextShots = shots.value.map((s) => (s.n === updatedShot.n ? updatedShot : s))
    const res = await saveVideoShots(activeChapterId.value, {
      shots: nextShots,
      requested_shot_count: shotCount.value,
      shot_duration: shotDuration.value,
      video_style: videoStyle.value,
      temperature: temperature.value,
      inject_characters: injectCharacters.value,
      inject_materials: injectMaterials.value
    })
    if (res?.script) {
      shots.value = res.script.shots || nextShots
      rawMarkdown.value = res.script.raw_markdown || ''
      isSynced.value = Boolean(res.script.is_synced)
    }
    ElMessage.success(
      res?.sync_status?.synced
        ? `已保存「镜头 ${updatedShot.n}」修改并同步到本地`
        : `已保存「镜头 ${updatedShot.n}」修改`
    )
    loadTree(false)
  } catch (e) {
    ElMessage.error(e.message || '保存单镜修改失败')
  } finally {
    savingEdit.value = false
  }
}

const handleImported = async (res) => {
  await loadTree(false)
  if (res?.chapter?.id) await selectChapter(res.chapter.id)
}

const handleSourceSaved = async () => {
  await loadTree(false)
  if (activeChapterId.value) await selectChapter(activeChapterId.value)
}

onMounted(async () => {
  await Promise.all([loadModels(), loadSyncStatus(), loadTree(true)])
})

onActivated(() => {
  loadSyncStatus()
  loadTree(false)
})
</script>

<template>
  <div class="sp-page">
    <div class="sp-subbar">
      <div class="sp-sb-left">
        <span class="sp-sb-title">🎬 短视频提示词平台</span>
        <span class="sp-sb-desc">导入文章或选择章节 → 生成纯文本分镜提示词 → 自动同步到本地文件夹</span>
      </div>
      <div class="sp-sb-badges">
        <span class="sp-pill">纯文本分镜</span>
        <span class="sp-pill">忠实原文不剧透</span>
        <span class="sp-pill">角色/场景一致锚</span>
        <span class="sp-pill">自动同步本地</span>
      </div>
    </div>

    <div class="sp-ws">
      <VideoChapterTree
        :works="works"
        :active-chapter-id="activeChapterId"
        :loading="treeLoading"
        :auto-sync="autoSync"
        :syncing-all="syncingAll"
        @select="selectChapter"
        @refresh="loadTree(false)"
        @go-workspace="router.push('/workspace')"
        @open-import="importPresetWork = null; importDialogVisible = true"
        @add-chapter="(w) => { importPresetWork = w; importDialogVisible = true }"
        @open-sync="syncModalVisible = true"
        @sync-all="handleSyncAll"
        @edit-chapter="(c) => { editSourceChapterId = c.id; editSourceVisible = true }"
        @delete-chapter="handleDeleteChapter"
        @delete-work="handleDeleteWork"
      />

      <main class="sp-main">
        <VideoParamBar
          v-model:shot-count="shotCount"
          v-model:shot-duration="shotDuration"
          v-model:video-style="videoStyle"
          v-model:temperature="temperature"
          v-model:inject-characters="injectCharacters"
          v-model:inject-materials="injectMaterials"
          v-model:selected-model="selectedModel"
          :work-title="currentWorkTitle"
          :chapter-title="currentChapterTitle"
          :word-count="currentWordCount"
          :has-content="hasChapterContent"
          :models="models"
          :actual-used-model="actualUsedModel"
          :generating="generating"
          @generate="handleGenerate"
          @stop="stopGenerate"
          @open-prompt="openPromptDrawer"
        />

        <VideoResultStage
          :active-chapter-id="activeChapterId"
          :detail-loading="detailLoading"
          :has-chapter-content="hasChapterContent"
          :is-imported-work="isImportedWork"
          :is-synced="isSynced"
          :chapter-excerpt="currentExcerpt"
          :truncated="isTruncated"
          :content-length="contentLength"
          :included-length="includedLength"
          :generating="generating"
          :stream-raw-text="streamRawText"
          :error-msg="errorMsg"
          :aborted="aborted"
          :shots="shots"
          :raw-markdown="rawMarkdown"
          :shot-count="shotCount"
          :video-style="videoStyle"
          :actual-used-model="actualUsedModel"
          :char-anchor-count="promptCharAnchors.length"
          :mat-anchor-count="promptMatAnchors.length"
          :saving-edit="savingEdit"
          @generate="handleGenerate"
          @go-workspace="router.push('/workspace')"
          @edit-source="editSourceChapterId = activeChapterId; editSourceVisible = true"
          @open-prompt="openPromptDrawer"
          @copy-shot="(txt, n) => copyText(txt, `已复制「镜头 ${n}」提示词`)"
          @copy-all="copyText(rawMarkdown || streamRawText, `已复制全部 ${shots.length} 镜分镜提示词`)"
          @export-md="exportMarkdownFile(rawMarkdown || streamRawText, currentWorkTitle, currentChapterTitle)"
          @save-edit="handleSaveShotEdit"
          @delete-script="handleDeleteScript"
          @sync-chapter="handleSyncChapter"
        />
      </main>
    </div>

    <VideoPromptDrawer
      v-model:visible="promptDrawerVisible"
      :loading="promptPreviewLoading"
      :chapter-title="currentChapterTitle"
      :shot-count="shotCount"
      :shot-duration="shotDuration"
      :video-style="videoStyle"
      :truncated="isTruncated"
      :content-length="contentLength"
      :included-length="includedLength"
      :system-prompt="promptPreviewText"
      :char-anchors="promptCharAnchors"
      :mat-anchors="promptMatAnchors"
      @copy-prompt="(txt) => copyText(txt, '已复制完整分镜指令')"
    />

    <VideoImportDialog
      v-model="importDialogVisible"
      :preset-work="importPresetWork"
      @imported="handleImported"
    />

    <VideoEditSourceDialog
      v-model="editSourceVisible"
      :chapter-id="editSourceChapterId"
      @saved="handleSourceSaved"
    />

    <LocalSyncModal
      v-model="syncModalVisible"
      :works="works"
      mode="video"
      @synced="(s) => { autoSync = Boolean(s?.auto_sync); loadTree(false); if (activeChapterId) selectChapter(activeChapterId) }"
    />
  </div>
</template>

<style scoped>
.sp-page {
  flex: 1;
  min-height: 0;
  display: flex;
  flex-direction: column;
  background: var(--bg-primary);
  overflow: hidden;
}

.sp-subbar {
  flex: none;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 9px 18px;
  background: var(--bg-secondary);
  border-bottom: 1px solid var(--border-color);
  flex-wrap: wrap;
}

.sp-sb-left {
  display: flex;
  align-items: baseline;
  gap: 10px;
  flex-wrap: wrap;
}

.sp-sb-title {
  font-size: 13.5px;
  font-weight: 700;
  color: var(--text-primary);
}

.sp-sb-desc {
  font-size: 11.5px;
  color: var(--text-muted);
}

.sp-sb-badges {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
}

.sp-pill {
  font-size: 10.5px;
  color: #c4b5fd;
  background: rgba(139, 92, 246, 0.12);
  border: 1px solid rgba(139, 92, 246, 0.28);
  padding: 2px 8px;
  border-radius: 99px;
}

.sp-ws {
  flex: 1;
  min-height: 0;
  display: flex;
  gap: 14px;
  padding: 14px 18px;
  overflow: hidden;
}

.sp-main {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  overflow: hidden;
}
</style>
