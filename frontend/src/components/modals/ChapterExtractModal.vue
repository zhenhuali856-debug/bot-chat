<script setup>
import { ref, watch } from 'vue'
import { ElButton, ElDialog, ElEmpty, ElMessage, ElTag } from '../../plugins/element'
import * as api from '../../api'

const props = defineProps({
  modelValue: {
    type: Boolean,
    default: false
  },
  workId: {
    type: String,
    default: ''
  },
  characters: {
    type: Array,
    default: () => []
  },
  materials: {
    type: Array,
    default: () => []
  }
})

const emit = defineEmits(['update:modelValue', 'imported'])

const selectedCharIndices = ref([])
const selectedMatIndices = ref([])
const importing = ref(false)

watch(
  () => [props.modelValue, props.characters, props.materials],
  ([visible]) => {
    if (visible) {
      selectedCharIndices.value = (props.characters || []).map((_, idx) => idx)
      selectedMatIndices.value = (props.materials || []).map((_, idx) => idx)
    }
  },
  { immediate: true }
)

const toggleChar = (idx) => {
  const pos = selectedCharIndices.value.indexOf(idx)
  if (pos >= 0) selectedCharIndices.value.splice(pos, 1)
  else selectedCharIndices.value.push(idx)
}

const toggleMat = (idx) => {
  const pos = selectedMatIndices.value.indexOf(idx)
  if (pos >= 0) selectedMatIndices.value.splice(pos, 1)
  else selectedMatIndices.value.push(idx)
}

const handleConfirm = async () => {
  if (!props.workId) return
  const charsToImport = selectedCharIndices.value.map((i) => props.characters[i]).filter(Boolean)
  const matsToImport = selectedMatIndices.value.map((i) => props.materials[i]).filter(Boolean)

  if (!charsToImport.length && !matsToImport.length) {
    ElMessage.warning('请至少勾选一项要入库的角色或素材')
    return
  }

  importing.value = true
  try {
    const tasks = [
      ...charsToImport.map((c) =>
        api.createCharacter(props.workId, {
          name: c.name,
          personality: c.role_desc || '',
          speaking_style: c.speaking_style || '',
          is_active: true
        })
      ),
      ...matsToImport.map((m) =>
        api.createMaterial(props.workId, {
          type: m.type || '设定片段',
          title: m.title,
          content: m.content || '',
          tags: m.tags || ''
        })
      )
    ]
    await Promise.all(tasks)
    ElMessage.success(`已成功入库 ${charsToImport.length} 个角色、${matsToImport.length} 条素材`)
    emit('imported')
    emit('update:modelValue', false)
  } catch (err) {
    ElMessage.error(`入库失败：${err.message || '请重试'}`)
  } finally {
    importing.value = false
  }
}
</script>

<template>
  <el-dialog
    :model-value="modelValue"
    title="✨ AI 提取结果预览（勾选入库）"
    width="620px"
    class="custom-admin-dialog"
    destroy-on-close
    @close="emit('update:modelValue', false)"
  >
    <div v-if="!characters.length && !materials.length" class="extract-empty">
      <el-empty description="本章未检测到新的角色或可沉淀素材" :image-size="64" />
    </div>

    <div v-else class="extract-body">
      <!-- 新角色列表 -->
      <div v-if="characters.length" class="extract-section">
        <div class="es-title">👥 检测到新角色（{{ selectedCharIndices.length }} / {{ characters.length }}）</div>
        <div class="es-list">
          <div
            v-for="(c, idx) in characters"
            :key="idx"
            class="es-card"
            :class="{ checked: selectedCharIndices.includes(idx) }"
            @click="toggleChar(idx)"
          >
            <input
              type="checkbox"
              :checked="selectedCharIndices.includes(idx)"
              @click.stop="toggleChar(idx)"
            />
            <div class="esc-info">
              <div class="esc-head">
                <b>{{ c.name }}</b>
                <el-tag v-if="c.speaking_style" size="small" type="info">{{ c.speaking_style }}</el-tag>
              </div>
              <div class="esc-desc">{{ c.role_desc || '暂无简述' }}</div>
            </div>
          </div>
        </div>
      </div>

      <!-- 新素材列表 -->
      <div v-if="materials.length" class="extract-section">
        <div class="es-title">📎 检测到可沉淀素材（{{ selectedMatIndices.length }} / {{ materials.length }}）</div>
        <div class="es-list">
          <div
            v-for="(m, idx) in materials"
            :key="idx"
            class="es-card"
            :class="{ checked: selectedMatIndices.includes(idx) }"
            @click="toggleMat(idx)"
          >
            <input
              type="checkbox"
              :checked="selectedMatIndices.includes(idx)"
              @click.stop="toggleMat(idx)"
            />
            <div class="esc-info">
              <div class="esc-head">
                <el-tag size="small" type="warning">{{ m.type || '设定片段' }}</el-tag>
                <b>{{ m.title }}</b>
              </div>
              <div class="esc-desc">{{ m.content }}</div>
            </div>
          </div>
        </div>
      </div>
    </div>

    <template #footer>
      <el-button @click="emit('update:modelValue', false)">取消</el-button>
      <el-button
        type="primary"
        :loading="importing"
        :disabled="!selectedCharIndices.length && !selectedMatIndices.length"
        @click="handleConfirm"
      >
        确认入库
      </el-button>
    </template>
  </el-dialog>
</template>

<style scoped>
.extract-body {
  display: flex;
  flex-direction: column;
  gap: 16px;
  max-height: 60vh;
  overflow-y: auto;
}

.es-title {
  font-size: 13px;
  font-weight: 700;
  color: var(--text-primary, #f8fafc);
  margin-bottom: 8px;
}

.es-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.es-card {
  display: flex;
  align-items: flex-start;
  gap: 10px;
  padding: 10px 12px;
  border-radius: 9px;
  background: var(--bg-primary, #0f172a);
  border: 1px solid var(--border-color, rgba(255, 255, 255, 0.08));
  cursor: pointer;
  transition: all 0.15s ease;
}

.es-card.checked {
  border-color: rgba(59, 130, 246, 0.55);
  background: rgba(59, 130, 246, 0.08);
}

.esc-info {
  flex: 1;
  min-width: 0;
}

.esc-head {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 4px;
  font-size: 13px;
  color: var(--text-primary, #f8fafc);
}

.esc-desc {
  font-size: 12px;
  color: var(--text-secondary, #94a3b8);
  line-height: 1.5;
}
</style>

