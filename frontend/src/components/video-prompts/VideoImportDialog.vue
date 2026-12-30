<script setup>
import { reactive, ref, watch } from 'vue'
import { ElButton, ElDialog, ElInput, ElMessage, Upload } from '../../plugins/element'
import { importVideoArticle } from '../../api'

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  presetWork: { type: Object, default: null }
})

const emit = defineEmits(['update:modelValue', 'imported'])

const fileInputRef = ref(null)
const pickedFileName = ref('')
const sourceFormat = ref('paste')
const submitting = ref(false)

const form = reactive({
  book_title: '',
  chapter_title: '',
  content: ''
})

watch(
  () => props.modelValue,
  (visible) => {
    if (visible) {
      form.book_title = props.presetWork?.title || ''
      form.chapter_title = ''
      form.content = ''
      pickedFileName.value = ''
      sourceFormat.value = 'paste'
    }
  }
)

const triggerFilePick = () => {
  fileInputRef.value?.click()
}

const handleFileChange = (e) => {
  const file = e.target?.files?.[0]
  if (e.target) e.target.value = ''
  if (!file) return

  const lower = (file.name || '').toLowerCase()
  if (!lower.endsWith('.md') && !lower.endsWith('.txt')) {
    ElMessage.warning('仅支持导入 .md 或 .txt 纯文本文件，或直接粘贴正文')
    return
  }

  const reader = new FileReader()
  reader.onload = () => {
    const text = typeof reader.result === 'string' ? reader.result : ''
    form.content = text
    pickedFileName.value = file.name
    sourceFormat.value = lower.endsWith('.md') ? 'md' : 'txt'
    const baseName = file.name.replace(/\.(md|txt)$/i, '').trim()
    if (!form.chapter_title.trim() && baseName) {
      form.chapter_title = baseName
    }
    if (!form.book_title.trim() && baseName) {
      form.book_title = '我的导入文章'
    }
    ElMessage.success(`已读取文件「${file.name}」`)
  }
  reader.onerror = () => {
    ElMessage.error('读取文件失败，请确认文件为 UTF-8 编码文本')
  }
  reader.readAsText(file, 'utf-8')
}

const handleSubmit = async () => {
  const book = form.book_title.trim()
  const chap = form.chapter_title.trim()
  if (!book) {
    ElMessage.warning('请填写书名')
    return
  }
  if (!chap) {
    ElMessage.warning('请填写章节名')
    return
  }

  submitting.value = true
  try {
    const res = await importVideoArticle({
      book_title: book,
      chapter_title: chap,
      content: form.content || '',
      work_id: props.presetWork?.id || undefined,
      source_format: sourceFormat.value
    })
    ElMessage.success(
      res.synced ? '文章已导入并自动同步到本地文件夹' : '文章已导入，可立即拆分短视频分镜'
    )
    emit('imported', res)
    emit('update:modelValue', false)
  } catch (err) {
    ElMessage.error(err.message || '导入文章失败')
  } finally {
    submitting.value = false
  }
}
</script>

<template>
  <el-dialog
    :model-value="modelValue"
    width="560px"
    destroy-on-close
    @update:model-value="emit('update:modelValue', $event)"
  >
    <template #header>
      <div class="vi-hd">
        <span>{{ presetWork ? `＋ 新增章节 · 《${presetWork.title}》` : '＋ 导入外部文章' }}</span>
      </div>
    </template>

    <div class="vi-body">
      <div class="vi-field">
        <label>书名 <span class="req">*</span></label>
        <el-input
          v-model="form.book_title"
          :disabled="Boolean(presetWork)"
          maxlength="80"
          placeholder="例如：我的故事集（同名会自动归入同一本书）"
        />
      </div>

      <div class="vi-field">
        <label>章节名 <span class="req">*</span></label>
        <el-input
          v-model="form.chapter_title"
          maxlength="120"
          placeholder="例如：第一章 · 雨夜初见"
        />
      </div>

      <div class="vi-field">
        <div class="vi-label-row">
          <label>正文内容（可直接粘贴，或选 .md / .txt 文件；也可先留空，之后补）</label>
        </div>
        <el-input
          v-model="form.content"
          type="textarea"
          :rows="7"
          placeholder="把这一章的正文粘贴在这里…"
        />
        <div class="vi-file-row">
          <input
            ref="fileInputRef"
            type="file"
            accept=".md,.txt,text/markdown,text/plain"
            class="vi-hidden-input"
            @change="handleFileChange"
          />
          <el-button size="small" plain :icon="Upload" @click="triggerFilePick">
            选择 .md / .txt 文件
          </el-button>
          <span v-if="pickedFileName" class="vi-fname">已选：{{ pickedFileName }}</span>
          <span v-else class="vi-fhint">仅支持纯文本 .md / .txt</span>
        </div>
      </div>

      <div class="vi-tip">
        导入后会自动归类到左侧「导入文章」分组，不会混入创作工作台的「我的作品」；开启自动同步时会按「书名 / 章节」自动保存到电脑文件夹。
      </div>
    </div>

    <template #footer>
      <el-button @click="emit('update:modelValue', false)">取消</el-button>
      <el-button type="primary" :loading="submitting" @click="handleSubmit">
        导入并保存
      </el-button>
    </template>
  </el-dialog>
</template>

<style scoped>
.vi-hd {
  font-size: 15px;
  font-weight: 700;
  color: var(--text-primary);
}

.vi-body {
  display: flex;
  flex-direction: column;
  gap: 13px;
}

.vi-field {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.vi-field label {
  font-size: 12px;
  font-weight: 600;
  color: var(--text-secondary);
}

.req {
  color: #f87171;
}

.vi-hidden-input {
  display: none;
}

.vi-file-row {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-top: 2px;
}

.vi-fname {
  font-size: 11.5px;
  color: #6ee7b7;
}

.vi-fhint {
  font-size: 11px;
  color: var(--text-muted);
}

.vi-tip {
  font-size: 11.5px;
  color: var(--text-muted);
  line-height: 1.65;
  background: var(--bg-primary);
  border: 1px solid var(--border-color);
  border-radius: 8px;
  padding: 9px 11px;
}
</style>

