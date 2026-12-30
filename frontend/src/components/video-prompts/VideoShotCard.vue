<script setup>
import { reactive, ref, watch } from 'vue'
import { ElButton, ElInput } from '../../plugins/element'

const props = defineProps({
  shot: {
    type: Object,
    required: true
  },
  defaultOpen: {
    type: Boolean,
    default: false
  },
  forceOpen: {
    type: Boolean,
    default: null
  },
  saving: {
    type: Boolean,
    default: false
  }
})

const emit = defineEmits(['copy', 'save-edit'])

const isOpen = ref(props.defaultOpen)
const isEditing = ref(false)

const form = reactive({
  shot_size: '',
  duration: '',
  camera: '',
  scene: '',
  pos: '',
  neg: '',
  anchor: '',
  voiceover: '',
  sfx: ''
})

watch(
  () => props.forceOpen,
  (val) => {
    if (typeof val === 'boolean') {
      isOpen.value = val
    }
  }
)

const syncFormFromShot = () => {
  form.shot_size = props.shot.shot_size || ''
  form.duration = props.shot.duration || ''
  form.camera = props.shot.camera || ''
  form.scene = props.shot.scene || ''
  form.pos = props.shot.pos || ''
  form.neg = props.shot.neg || ''
  form.anchor = props.shot.anchor || ''
  form.voiceover = props.shot.voiceover || '无'
  form.sfx = props.shot.sfx || '无'
}

const formatShotText = (s) =>
  [
    `【镜头 ${s.n}】`,
    `- 景别：${s.shot_size || '中景'}`,
    `- 时长：${s.duration || '4 秒'}`,
    `- 画面：${s.scene || ''}`,
    `- 运镜：${s.camera || '固定'}`,
    `- 画面提示词·正向：${s.pos || ''}`,
    `- 画面提示词·负向：${s.neg || '模糊、变形、多余肢体、文字水印、低画质'}`,
    `- 一致性锚：${s.anchor || '无'}`,
    `- 旁白/字幕：${s.voiceover || '无'}`,
    `- 音效建议：${s.sfx || '无'}`
  ].join('\n')

const toggleOpen = () => {
  if (isEditing.value) return
  isOpen.value = !isOpen.value
}

const handleCopy = () => {
  emit('copy', formatShotText(props.shot), props.shot.n)
}

const startEdit = () => {
  syncFormFromShot()
  isOpen.value = true
  isEditing.value = true
}

const cancelEdit = () => {
  isEditing.value = false
}

const submitEdit = () => {
  emit('save-edit', {
    ...props.shot,
    shot_size: form.shot_size.trim(),
    duration: form.duration.trim(),
    camera: form.camera.trim(),
    scene: form.scene.trim(),
    pos: form.pos.trim(),
    neg: form.neg.trim(),
    anchor: form.anchor.trim(),
    voiceover: form.voiceover.trim() || '无',
    sfx: form.sfx.trim() || '无'
  })
  isEditing.value = false
}
</script>

<template>
  <article class="sp-shot" :class="{ open: isOpen || isEditing, editing: isEditing }">
    <header class="sp-shot-hd" @click="toggleOpen">
      <span class="sp-shot-no">镜头 {{ shot.n }}</span>
      <span class="sp-shot-title">{{ shot.title || shot.scene || `镜头 ${shot.n}` }}</span>
      <span class="sp-shot-meta">{{ shot.meta || '分镜' }}</span>

      <button
        v-if="!isEditing"
        type="button"
        class="sp-shot-btn"
        title="微调本镜内容"
        @click.stop="startEdit"
      >
        ✏️ 编辑
      </button>
      <button
        type="button"
        class="sp-shot-btn primary"
        title="复制本镜完整提示词（含正向、负向与一致性锚）"
        @click.stop="handleCopy"
      >
        📋 复制单镜
      </button>
      <span class="sp-shot-arrow">{{ isOpen || isEditing ? '▾' : '▸' }}</span>
    </header>

    <div v-if="isOpen || isEditing" class="sp-shot-body">
      <template v-if="!isEditing">
        <div class="sp-kv-grid">
          <div class="sp-kv-chip">
            <span class="k">景别</span>
            <span class="v">{{ shot.shot_size || '—' }}</span>
          </div>
          <div class="sp-kv-chip">
            <span class="k">时长</span>
            <span class="v">{{ shot.duration || '—' }}</span>
          </div>
          <div class="sp-kv-chip">
            <span class="k">运镜</span>
            <span class="v">{{ shot.camera || '—' }}</span>
          </div>
        </div>

        <div class="sp-kv">
          <span class="k">画面</span>
          <span class="v">{{ shot.scene || '—' }}</span>
        </div>

        <div class="sp-kv">
          <span class="k">正向提示词</span>
          <span class="v pos">{{ shot.pos || '—' }}</span>
        </div>

        <div class="sp-kv">
          <span class="k">负向提示词</span>
          <span class="v neg">{{ shot.neg || '—' }}</span>
        </div>

        <div class="sp-kv">
          <span class="k">一致性锚</span>
          <span class="v anchor">{{ shot.anchor || '无' }}</span>
        </div>

        <div class="sp-kv">
          <span class="k">旁白 / 字幕</span>
          <span class="v">{{ shot.voiceover || '无' }}</span>
        </div>

        <div class="sp-kv">
          <span class="k">音效建议</span>
          <span class="v">{{ shot.sfx || '无' }}</span>
        </div>
      </template>

      <div v-else class="sp-edit-form">
        <div class="sp-edit-row3">
          <div class="sp-edit-field">
            <label>景别</label>
            <el-input v-model="form.shot_size" size="small" placeholder="特写 / 近景 / 中景 / 全景 / 远景" />
          </div>
          <div class="sp-edit-field">
            <label>时长</label>
            <el-input v-model="form.duration" size="small" placeholder="如 6 秒 / 8 秒" />
          </div>
          <div class="sp-edit-field">
            <label>运镜</label>
            <el-input v-model="form.camera" size="small" placeholder="固定 / 推 / 拉 / 摇 / 移 / 跟" />
          </div>
        </div>

        <div class="sp-edit-field">
          <label>画面（主体 + 动作 + 场景）</label>
          <el-input v-model="form.scene" size="small" />
        </div>

        <div class="sp-edit-field">
          <label class="lbl-pos">画面提示词·正向</label>
          <el-input v-model="form.pos" type="textarea" :rows="3" size="small" />
        </div>

        <div class="sp-edit-field">
          <label class="lbl-neg">画面提示词·负向</label>
          <el-input v-model="form.neg" size="small" />
        </div>

        <div class="sp-edit-field">
          <label class="lbl-anchor">一致性锚（逐字复用角色/场景设定）</label>
          <el-input v-model="form.anchor" type="textarea" :rows="2" size="small" />
        </div>

        <div class="sp-edit-row2">
          <div class="sp-edit-field">
            <label>旁白 / 字幕</label>
            <el-input v-model="form.voiceover" size="small" />
          </div>
          <div class="sp-edit-field">
            <label>音效建议</label>
            <el-input v-model="form.sfx" size="small" />
          </div>
        </div>

        <div class="sp-edit-ops">
          <el-button size="small" @click="cancelEdit">取消</el-button>
          <el-button size="small" type="primary" :loading="saving" @click="submitEdit">
            保存本镜修改
          </el-button>
        </div>
      </div>
    </div>
  </article>
</template>

<style scoped>
.sp-shot {
  background: var(--bg-secondary);
  border: 1px solid var(--border-color);
  border-radius: 10px;
  margin-bottom: 10px;
  overflow: hidden;
  transition: border-color 0.16s ease;
}

.sp-shot.open {
  border-color: rgba(139, 92, 246, 0.4);
}

.sp-shot.editing {
  border-color: rgba(59, 130, 246, 0.65);
}

.sp-shot-hd {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 10px 14px;
  cursor: pointer;
  user-select: none;
  background: rgba(255, 255, 255, 0.015);
}

.sp-shot-hd:hover {
  background: rgba(255, 255, 255, 0.035);
}

.sp-shot-no {
  font-family: "Fira Code", Consolas, monospace;
  font-size: 11px;
  font-weight: 700;
  color: #c4b5fd;
  background: rgba(139, 92, 246, 0.16);
  border: 1px solid rgba(139, 92, 246, 0.35);
  padding: 2px 8px;
  border-radius: 6px;
  flex: none;
}

.sp-shot-title {
  font-size: 12.5px;
  font-weight: 600;
  color: var(--text-primary);
  flex: 1;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.sp-shot-meta {
  font-size: 11px;
  color: var(--text-muted);
  font-family: "Fira Code", Consolas, monospace;
  flex: none;
}

.sp-shot-btn {
  font-size: 11px;
  color: var(--text-secondary);
  background: var(--bg-primary);
  border: 1px solid var(--border-color);
  padding: 3px 9px;
  border-radius: 6px;
  cursor: pointer;
  flex: none;
  transition: all 0.14s ease;
}

.sp-shot-btn:hover {
  color: var(--text-primary);
  border-color: rgba(139, 92, 246, 0.45);
}

.sp-shot-btn.primary {
  color: #93c5fd;
  background: rgba(59, 130, 246, 0.1);
  border-color: rgba(59, 130, 246, 0.32);
}

.sp-shot-btn.primary:hover {
  background: rgba(59, 130, 246, 0.22);
}

.sp-shot-arrow {
  color: var(--text-muted);
  font-size: 11px;
  width: 12px;
  text-align: center;
  flex: none;
}

.sp-shot-body {
  padding: 12px 14px 14px;
  border-top: 1px solid var(--border-color);
  background: var(--bg-primary);
  font-size: 12px;
  line-height: 1.7;
}

.sp-kv-grid {
  display: flex;
  gap: 10px;
  flex-wrap: wrap;
  margin-bottom: 10px;
}

.sp-kv-chip {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  background: var(--bg-secondary);
  border: 1px solid var(--border-color);
  border-radius: 6px;
  padding: 3px 10px;
  font-size: 11.5px;
}

.sp-kv-chip .k {
  color: var(--text-muted);
  font-weight: 600;
}

.sp-kv-chip .v {
  color: var(--text-primary);
  font-family: "Fira Code", Consolas, monospace;
}

.sp-kv {
  display: grid;
  grid-template-columns: 88px 1fr;
  gap: 10px;
  margin-bottom: 8px;
  align-items: start;
}

.sp-kv:last-child {
  margin-bottom: 0;
}

.sp-kv .k {
  color: var(--text-muted);
  font-weight: 600;
  font-size: 11.5px;
  padding-top: 3px;
}

.sp-kv .v {
  color: var(--text-primary);
  word-break: break-word;
}

.sp-kv .v.pos {
  color: #4ade80;
  background: rgba(16, 185, 129, 0.08);
  border: 1px solid rgba(16, 185, 129, 0.24);
  padding: 6px 10px;
  border-radius: 7px;
  font-size: 11.8px;
}

.sp-kv .v.neg {
  color: #f87171;
  background: rgba(239, 68, 68, 0.07);
  border: 1px solid rgba(239, 68, 68, 0.22);
  padding: 5px 10px;
  border-radius: 7px;
  font-size: 11.5px;
}

.sp-kv .v.anchor {
  color: #fcd34d;
  background: rgba(245, 158, 11, 0.08);
  border: 1px solid rgba(245, 158, 11, 0.25);
  padding: 5px 10px;
  border-radius: 7px;
  font-size: 11.5px;
}

.sp-edit-form {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.sp-edit-row3 {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 10px;
}

.sp-edit-row2 {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 10px;
}

.sp-edit-field {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.sp-edit-field label {
  font-size: 11px;
  font-weight: 600;
  color: var(--text-muted);
}

.sp-edit-field label.lbl-pos {
  color: #4ade80;
}

.sp-edit-field label.lbl-neg {
  color: #f87171;
}

.sp-edit-field label.lbl-anchor {
  color: #fcd34d;
}

.sp-edit-ops {
  display: flex;
  justify-content: flex-end;
  gap: 8px;
  padding-top: 6px;
}
</style>

