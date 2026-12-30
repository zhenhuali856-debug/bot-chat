<script setup>
import { reactive, ref, watch } from 'vue'
import { ElButton, ElDialog, ElInput, ElMessage } from '../../plugins/element'
import { getVideoChapterDetail, updateVideoSource } from '../../api'

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  chapterId: { type: String, default: '' }
})

const emit = defineEmits(['update:modelValue', 'saved'])

const loading = ref(false)
const saving = ref(false)

const form = reactive({
  book_title: '',
  chapter_title: '',
  content: ''
})

watch(
  () => [props.modelValue, props.chapterId],
  async ([visible, cid]) => {
    if (!visible || !cid) return
    loading.value = true
    try {
      const detail = await getVideoChapterDetail(cid)
      form.book_title = detail.work?.title || ''
      form.chapter_title = detail.chapter?.title || ''
      form.content = detail.chapter?.content || ''
    } catch (err) {
      ElMessage.error(err.message || '加载文章内容失败')
    } finally {
      loading.value = false
    }
  }
)

const handleSave = async () => {
  if (!props.chapterId) return
  const book = form.book_title.trim()
  const chap = form.chapter_title.trim()
  if (!book || !chap) {
    ElMessage.warning('书名与章节名均不能为空')
    return
  }

  saving.value = true
  try {
    const res = await updateVideoSource(props.chapterId, {
      book_title: book,
      chapter_title: chap,
      content: form.content
    })
    ElMessage.success(res.synced ? '已保存并自动同步最新文件名与正文' : '文章信息与正文已保存')
    emit('saved', res)
    emit('update:modelValue', false)
  } catch (err) {
    ElMessage.error(err.message || '保存文章修改失败')
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <el-dialog
    :model-value="modelValue"
    width="580px"
    destroy-on-close
    @update:model-value="emit('update:modelValue', $event)"
  >
    <template #header>
      <div class="ve-hd">✎ 编辑文章信息与正文</div>
    </template>

    <div v-if="loading" class="ve-loading">正在加载章节正文…</div>
    <div v-else class="ve-body">
      <div class="ve-field">
        <label>书名 <span class="req">*</span></label>
        <el-input v-model="form.book_title" maxlength="80" />
      </div>

      <div class="ve-field">
        <label>章节名 <span class="req">*</span></label>
        <el-input v-model="form.chapter_title" maxlength="120" />
      </div>

      <div class="ve-field">
        <label>正文内容</label>
        <el-input
          v-model="form.content"
          type="textarea"
          :rows="9"
          placeholder="在这里补充或修改本章正文…"
        />
      </div>

      <div class="ve-tip">
        保存后左侧树会立即刷新；若开启了自动同步，电脑文件夹里对应的正文与分镜文件也会自动按新名字迁移并清理旧文件。
      </div>
    </div>

    <template #footer>
      <el-button @click="emit('update:modelValue', false)">取消</el-button>
      <el-button type="primary" :loading="saving" :disabled="loading" @click="handleSave">
        保存并同步
      </el-button>
    </template>
  </el-dialog>
</template>

<style scoped>
.ve-hd {
  font-size: 15px;
  font-weight: 700;
  color: var(--text-primary);
}

.ve-loading {
  padding: 28px 0;
  text-align: center;
  color: var(--text-muted);
  font-size: 12.5px;
}

.ve-body {
  display: flex;
  flex-direction: column;
  gap: 13px;
}

.ve-field {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.ve-field label {
  font-size: 12px;
  font-weight: 600;
  color: var(--text-secondary);
}

.req {
  color: #f87171;
}

.ve-tip {
  font-size: 11.5px;
  color: var(--text-muted);
  line-height: 1.65;
  background: var(--bg-primary);
  border: 1px solid var(--border-color);
  border-radius: 8px;
  padding: 9px 11px;
}
</style>

