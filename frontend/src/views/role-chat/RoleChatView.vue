<script setup>
import { onActivated, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import {
  checkHealth,
  clearRoleSessionMessages,
  getModels,
  getRoleContacts,
  openRoleSession,
  seedDemoRole,
  sendRoleChatStream,
  switchRoleAnchor
} from '../../api'
import RoleAnchorDrawer from '../../components/role-chat/RoleAnchorDrawer.vue'
import RoleChatPanel from '../../components/role-chat/RoleChatPanel.vue'
import RoleProfileDrawer from '../../components/role-chat/RoleProfileDrawer.vue'
import RolePromptDrawer from '../../components/role-chat/RolePromptDrawer.vue'
import RoleSessionList from '../../components/role-chat/RoleSessionList.vue'
import { ElMessage, ElMessageBox } from '../../plugins/element'

defineOptions({ name: 'RoleChatView' })

const router = useRouter()

// 列表与模型状态
const contacts = ref([])
const works = ref([])
const models = ref([])
const selectedModel = ref('')
const listLoading = ref(false)
const seeding = ref(false)

// 当前打开的角色会话状态
const activeCharacterId = ref('')
const currentCharacter = ref(null)
const currentAnchor = ref({ anchor_title: '目前为止', chapters: [], is_custom_anchor: false })
const currentFactLayer = ref('')
const currentSystemPrompt = ref('')
const messages = ref([])

// 流式对话与抽屉控制
const streaming = ref(false)
const switchingAnchor = ref(false)
const profileDrawerVisible = ref(false)
const promptDrawerVisible = ref(false)
const anchorDrawerVisible = ref(false)
let abortController = null

const formatRoleError = (rawError) => {
  const errStr = String(rawError || '未知错误')
  if (errStr.includes('429')) {
    return `模型请求过于频繁或当前模型配额不足（429），请在右上角切换其他可用模型（如 gemini-3.5-flash-lite / glm-4-flash / deepseek-chat）。[${errStr}]`
  }
  if (errStr.includes('503') || errStr.includes('502') || errStr.includes('504')) {
    return `当前模型上游服务高负载或暂不可用（50x），请稍后再试或切换其他模型。[${errStr}]`
  }
  if (errStr.includes('401') || errStr.includes('403')) {
    return `模型 API 密钥无效或未配置（401/403），请检查后端 .env 配置。[${errStr}]`
  }
  return `模型服务暂时无法响应，请稍后重试或切换模型。[${errStr}]`
}

const initModelSelection = async () => {
  try {
    const [modelsRes, healthRes] = await Promise.all([getModels(), checkHealth()])
    const list = modelsRes?.models || []
    models.value = list
    if (!selectedModel.value && list.length > 0) {
      if (healthRes?.has_gemini_key) {
        const gem =
          list.find((m) => m.id === healthRes.default_model) ||
          list.find((m) => m.id === 'gemini-helium') ||
          list.find((m) => m.id.includes('gemini'))
        selectedModel.value = gem ? gem.id : list[0].id
      } else if (healthRes?.has_deepseek_key) {
        selectedModel.value = healthRes.default_model || list[0].id
      } else if (healthRes?.has_zhipu_key) {
        const glm = list.find((m) => m.id.includes('glm'))
        selectedModel.value = glm ? glm.id : list[0].id
      } else {
        selectedModel.value = list[0].id
      }
    }
  } catch (err) {
    console.error('加载模型配置失败:', err)
  }
}

const loadContacts = async (autoOpenFirst = false) => {
  listLoading.value = true
  try {
    const res = await getRoleContacts()
    contacts.value = res?.contacts || []
    works.value = res?.works || []

    // 若当前选中的角色已被删除或停用，重置右侧面板
    if (
      activeCharacterId.value &&
      !contacts.value.some((c) => c.character_id === activeCharacterId.value)
    ) {
      activeCharacterId.value = ''
      currentCharacter.value = null
      messages.value = []
    } else if (autoOpenFirst && !activeCharacterId.value && contacts.value.length > 0) {
      await handleSelectCharacter(contacts.value[0].character_id)
    }
  } catch (err) {
    console.error('获取角色列表失败:', err)
  } finally {
    listLoading.value = false
  }
}

const applySessionDetail = (detail) => {
  if (!detail) return
  currentCharacter.value = detail.character
  currentAnchor.value = detail.anchor
  currentFactLayer.value = detail.fact_layer || ''
  currentSystemPrompt.value = detail.system_prompt || ''
  messages.value = detail.messages || []
}

const handleSelectCharacter = async (characterId) => {
  if (streaming.value && abortController) {
    abortController.abort()
  }
  activeCharacterId.value = characterId
  try {
    const detail = await openRoleSession(characterId)
    applySessionDetail(detail)
    // 清除列表上的未读红点
    const target = contacts.value.find((c) => c.character_id === characterId)
    if (target) target.unread_count = 0
  } catch (err) {
    ElMessage.error(`打开角色会话失败：${err.message || '请重试'}`)
  }
}

const handleSend = async (text) => {
  if (!activeCharacterId.value || streaming.value) return
  const charId = activeCharacterId.value

  messages.value.push({
    id: `u_${Date.now()}`,
    sender: 'user',
    content: text,
    tag: ''
  })

  const roleMsgIndex =
    messages.value.push({
      id: `r_${Date.now()}`,
      sender: 'role',
      content: '',
      tag: 'role'
    }) - 1

  streaming.value = true
  abortController = new AbortController()

  try {
    const response = await sendRoleChatStream(
      {
        character_id: charId,
        message: text,
        model: selectedModel.value || null
      },
      abortController.signal
    )

    const reader = response.body.getReader()
    const decoder = new TextDecoder('utf-8')
    let buffer = ''

    while (true) {
      const { done, value } = await reader.read()
      if (done) break

      buffer += decoder.decode(value, { stream: true })
      const lines = buffer.split('\n')
      buffer = lines.pop()

      for (const line of lines) {
        const trimmed = line.trim()
        if (!trimmed || !trimmed.startsWith('data: ')) continue
        const dataStr = trimmed.slice(6)
        if (dataStr === '[DONE]') break

        try {
          const parsed = JSON.parse(dataStr)
          if (parsed.tag && messages.value[roleMsgIndex]) {
            messages.value[roleMsgIndex].tag = parsed.tag
          }
          if (parsed.content && messages.value[roleMsgIndex]) {
            messages.value[roleMsgIndex].content += parsed.content
          }
          if (parsed.error && messages.value[roleMsgIndex]) {
            // §7.5 模型失败不伪装成角色说话，标记为 error 系统提示
            messages.value[roleMsgIndex].tag = 'error'
            messages.value[roleMsgIndex].content = formatRoleError(parsed.error)
            ElMessage.error(`调用失败：${parsed.error}`)
          }
        } catch (e) {
          console.error('解析角色对话流失败:', e)
        }
      }
    }

    // 更新左侧微信列表的最后一句摘要与时间置顶
    const finalContent = messages.value[roleMsgIndex]?.content || ''
    if (finalContent && messages.value[roleMsgIndex]?.tag !== 'error') {
      await loadContacts(false)
    }
  } catch (err) {
    if (err.name === 'AbortError') {
      if (messages.value[roleMsgIndex] && !messages.value[roleMsgIndex].content) {
        messages.value.splice(roleMsgIndex, 1)
      }
    } else if (messages.value[roleMsgIndex]) {
      messages.value[roleMsgIndex].tag = 'error'
      messages.value[roleMsgIndex].content = formatRoleError(err.message)
      ElMessage.error(`请求异常：${err.message}`)
    }
  } finally {
    streaming.value = false
    abortController = null
  }
}

const handleStop = () => {
  if (abortController) {
    abortController.abort()
  }
}

const handleClear = async () => {
  if (!activeCharacterId.value) return
  try {
    await ElMessageBox.confirm(
      '清空当前角色的对话记录？（当前认知锚点将保持不变）',
      '清空会话',
      { confirmButtonText: '确认清空', cancelButtonText: '取消', type: 'warning' }
    )
    const detail = await clearRoleSessionMessages(activeCharacterId.value)
    applySessionDetail(detail)
    await loadContacts(false)
    ElMessage.success('会话已清空（锚点保持不变）')
  } catch (err) {
    if (err !== 'cancel') {
      ElMessage.error(`清空失败：${err.message || '请重试'}`)
    }
  }
}

const handleSwitchAnchor = async (anchorChapterId) => {
  if (!activeCharacterId.value) return
  switchingAnchor.value = true
  try {
    const detail = await switchRoleAnchor(activeCharacterId.value, anchorChapterId)
    applySessionDetail(detail)
    anchorDrawerVisible.value = false
    await loadContacts(false)
    ElMessage.success(`认知锚点已切换为：${detail.anchor.anchor_title}`)
  } catch (err) {
    ElMessage.error(`切换锚点失败：${err.message || '请重试'}`)
  } finally {
    switchingAnchor.value = false
  }
}

const handleSeedDemo = async () => {
  seeding.value = true
  try {
    const res = await seedDemoRole()
    await loadContacts(false)
    if (res?.character_id) {
      await handleSelectCharacter(res.character_id)
    }
    ElMessage.success('已载入《三国演义》曹操示例角色（锚点锁定：第四十九回 · 火烧赤壁）')
  } catch (err) {
    ElMessage.error(`载入示例失败：${err.message || '请重试'}`)
  } finally {
    seeding.value = false
  }
}

onMounted(async () => {
  await Promise.all([initModelSelection(), loadContacts(true)])
})

onActivated(async () => {
  await loadContacts(false)
  if (activeCharacterId.value) {
    try {
      const detail = await openRoleSession(activeCharacterId.value)
      applySessionDetail(detail)
    } catch {
      // 忽略静默同步错误
    }
  }
})
</script>

<template>
  <div class="cc-view">
    <RoleSessionList
      :contacts="contacts"
      :works="works"
      :active-character-id="activeCharacterId"
      :loading="listLoading"
      :seeding="seeding"
      @select="handleSelectCharacter"
      @refresh="loadContacts(false)"
      @seed-demo="handleSeedDemo"
      @go-workspace="router.push('/workspace')"
    />

    <RoleChatPanel
      v-model:selected-model="selectedModel"
      :character="currentCharacter"
      :anchor="currentAnchor"
      :messages="messages"
      :models="models"
      :streaming="streaming"
      :has-any-contacts="contacts.length > 0"
      :seeding="seeding"
      @send="handleSend"
      @stop="handleStop"
      @clear="handleClear"
      @open-profile="profileDrawerVisible = true"
      @open-prompt="promptDrawerVisible = true"
      @open-anchor="anchorDrawerVisible = true"
      @seed-demo="handleSeedDemo"
      @go-workspace="router.push('/workspace')"
    />

    <!-- 抽屉 1：角色资料与三条边界（只读） -->
    <RoleProfileDrawer
      v-model:visible="profileDrawerVisible"
      :character="currentCharacter"
      :fact-layer="currentFactLayer"
    />

    <!-- 抽屉 2：System Prompt 实时预览与验收样本 -->
    <RolePromptDrawer
      v-model:visible="promptDrawerVisible"
      :character-name="currentCharacter?.name || ''"
      :anchor-title="currentAnchor?.anchor_title || ''"
      :system-prompt="currentSystemPrompt"
    />

    <!-- 抽屉 3：认知锚点时期切换 -->
    <RoleAnchorDrawer
      v-model:visible="anchorDrawerVisible"
      :chapters="currentAnchor?.chapters || []"
      :active-anchor-id="currentAnchor?.anchor_chapter_id || ''"
      :is-custom-anchor="Boolean(currentAnchor?.is_custom_anchor)"
      :switching="switchingAnchor"
      @select-anchor="handleSwitchAnchor"
    />
  </div>
</template>

<style scoped>
.cc-view {
  display: flex;
  width: 100%;
  height: 100%;
  overflow: hidden;
  background: var(--bg-primary);
}
</style>

