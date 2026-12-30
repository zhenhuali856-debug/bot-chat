<script setup>
import {
  ElInputNumber,
  ElOption,
  ElSelect,
  ElSwitch,
  ElTag
} from '../../plugins/element'

defineProps({
  workTitle: {
    type: String,
    default: ''
  },
  chapterTitle: {
    type: String,
    default: ''
  },
  wordCount: {
    type: Number,
    default: 0
  },
  hasContent: {
    type: Boolean,
    default: false
  },
  shotCount: {
    type: Number,
    default: 15
  },
  shotDuration: {
    type: String,
    default: '5~8 秒'
  },
  videoStyle: {
    type: String,
    default: '写实电影感'
  },
  temperature: {
    type: Number,
    default: 0.6
  },
  injectCharacters: {
    type: Boolean,
    default: true
  },
  injectMaterials: {
    type: Boolean,
    default: true
  },
  models: {
    type: Array,
    default: () => []
  },
  selectedModel: {
    type: String,
    default: ''
  },
  actualUsedModel: {
    type: String,
    default: ''
  },
  generating: {
    type: Boolean,
    default: false
  }
})

const emit = defineEmits([
  'update:shotCount',
  'update:shotDuration',
  'update:videoStyle',
  'update:temperature',
  'update:injectCharacters',
  'update:injectMaterials',
  'update:selectedModel',
  'generate',
  'stop',
  'open-prompt'
])

const TEMPERATURE_OPTIONS = [
  { label: '严谨忠实 (0.3)', value: 0.3 },
  { label: '均衡推荐 (0.6)', value: 0.6 },
  { label: '画面丰富 (0.85)', value: 0.85 }
]

const DURATION_PRESETS = [
  { label: '高光预告 (~30秒)', shots: 6, duration: '4~6 秒' },
  { label: '标准1分钟 (~60秒)', shots: 12, duration: '4~6 秒' },
  { label: '一分半钟 (~90秒)', shots: 15, duration: '5~8 秒' },
  { label: '长剧情 (~2分钟)', shots: 20, duration: '5~8 秒' }
]

const SHOT_DURATION_OPTIONS = [
  { label: '3~6 秒（快剪/可灵5s）', value: '3~6 秒' },
  { label: '4~6 秒（标准节奏）', value: '4~6 秒' },
  { label: '5~8 秒（连贯剧情推荐）', value: '5~8 秒' },
  { label: '5~10 秒（可灵10s/即梦）', value: '5~10 秒' },
  { label: '8~10 秒（长镜头/台词）', value: '8~10 秒' }
]

const applyPreset = (p) => {
  emit('update:shotCount', p.shots)
  emit('update:shotDuration', p.duration)
}

const estimateTotalText = (count, durStr) => {
  const nums = String(durStr || '').match(/\d+(?:\.\d+)?/g)
  let avg = 6
  if (nums && nums.length >= 2) {
    avg = (parseFloat(nums[0]) + parseFloat(nums[1])) / 2
  } else if (nums && nums.length === 1) {
    avg = parseFloat(nums[0])
  }
  const sec = Math.round((Number(count) || 0) * avg)
  if (sec < 60) return `约 ${sec} 秒`
  const m = Math.floor(sec / 60)
  const s = sec % 60
  return s > 0 ? `约 ${m} 分 ${s} 秒` : `约 ${m} 分钟`
}

const STYLE_OPTIONS = [
  '写实电影感',
  '古风写意',
  '冷调科幻',
  '国漫质感',
  '赛博霓虹',
  '暗黑悬疑'
]
</script>

<template>
  <div class="sp-params">
    <div class="sp-params-row1">
      <div class="sp-params-title">
        <span>{{ chapterTitle || '未选择章节' }}</span>
        <small v-if="workTitle">《{{ workTitle }}》</small>
        <el-tag v-if="chapterTitle" size="small" :type="hasContent ? 'info' : 'warning'" effect="plain">
          {{ wordCount.toLocaleString() }} 字
        </el-tag>
        <el-tag
          v-if="actualUsedModel && selectedModel && actualUsedModel !== selectedModel"
          size="small"
          type="warning"
          effect="plain"
        >
          ⚡ 实际模型: {{ actualUsedModel }}
        </el-tag>
      </div>

      <div class="sp-params-right">
        <button
          v-if="chapterTitle"
          type="button"
          class="sp-ghost-btn"
          @click="emit('open-prompt')"
        >
          📜 查看提示词
        </button>

        <button
          v-if="generating"
          type="button"
          class="sp-gen-btn stop"
          @click="emit('stop')"
        >
          ⏹ 停止生成
        </button>
        <button
          v-else
          type="button"
          class="sp-gen-btn"
          :disabled="!chapterTitle || !hasContent"
          @click="emit('generate')"
        >
          ✨ 生成分镜提示词
        </button>
      </div>
    </div>

    <div class="sp-params-row2">
      <div class="sp-presets">
        <span class="sp-preset-lbl">时长档位</span>
        <button
          v-for="p in DURATION_PRESETS"
          :key="p.label"
          type="button"
          class="sp-preset-btn"
          :class="{ active: shotCount === p.shots && shotDuration === p.duration }"
          :disabled="generating"
          @click="applyPreset(p)"
        >
          {{ p.label }}
        </button>
        <el-tag size="small" type="success" effect="plain">
          ⏱ 目标成片 {{ estimateTotalText(shotCount, shotDuration) }}
        </el-tag>
      </div>
    </div>

    <div class="sp-params-row2">
      <div class="sp-ctrl">
        <span>镜头数</span>
        <el-input-number
          :model-value="shotCount"
          :min="1"
          :max="30"
          :step="1"
          size="small"
          style="width: 96px"
          :disabled="generating"
          @update:model-value="emit('update:shotCount', Number($event || 15))"
        />
      </div>

      <div class="sp-ctrl">
        <span>单镜时长</span>
        <el-select
          :model-value="shotDuration"
          size="small"
          style="width: 175px"
          :disabled="generating"
          @update:model-value="emit('update:shotDuration', $event)"
        >
          <el-option
            v-for="opt in SHOT_DURATION_OPTIONS"
            :key="opt.value"
            :label="opt.label"
            :value="opt.value"
          />
        </el-select>
      </div>

      <div class="sp-ctrl">
        <span>视觉基调</span>
        <el-select
          :model-value="videoStyle"
          size="small"
          filterable
          allow-create
          default-first-option
          style="width: 132px"
          :disabled="generating"
          @update:model-value="emit('update:videoStyle', $event)"
        >
          <el-option v-for="s in STYLE_OPTIONS" :key="s" :label="s" :value="s" />
        </el-select>
      </div>

      <div class="sp-ctrl">
        <span>画面创意度</span>
        <el-select
          :model-value="temperature"
          size="small"
          style="width: 136px"
          :disabled="generating"
          @update:model-value="emit('update:temperature', Number($event))"
        >
          <el-option
            v-for="opt in TEMPERATURE_OPTIONS"
            :key="opt.value"
            :label="opt.label"
            :value="opt.value"
          />
        </el-select>
      </div>

      <div v-if="models.length > 0" class="sp-ctrl">
        <span>模型</span>
        <el-select
          :model-value="selectedModel"
          size="small"
          style="width: 175px"
          :disabled="generating"
          @update:model-value="emit('update:selectedModel', $event)"
        >
          <el-option v-for="m in models" :key="m.id" :label="m.name || m.id" :value="m.id" />
        </el-select>
      </div>

      <div class="sp-ctrl">
        <span>注入角色卡</span>
        <el-switch
          :model-value="injectCharacters"
          size="small"
          :disabled="generating"
          @update:model-value="emit('update:injectCharacters', $event)"
        />
      </div>

      <div class="sp-ctrl">
        <span>注入场景素材</span>
        <el-switch
          :model-value="injectMaterials"
          size="small"
          :disabled="generating"
          @update:model-value="emit('update:injectMaterials', $event)"
        />
      </div>
    </div>
  </div>
</template>

<style scoped>
.sp-params {
  background: var(--bg-secondary);
  border: 1px solid var(--border-color);
  border-radius: 11px;
  padding: 12px 14px;
  margin-bottom: 12px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.sp-params-row1 {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  flex-wrap: wrap;
}

.sp-params-title {
  font-size: 13.5px;
  font-weight: 700;
  color: var(--text-primary);
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.sp-params-title small {
  font-size: 11px;
  font-weight: 400;
  color: var(--text-muted);
}

.sp-params-right {
  display: flex;
  align-items: center;
  gap: 8px;
}

.sp-params-row2 {
  display: flex;
  align-items: center;
  gap: 14px;
  flex-wrap: wrap;
  padding-top: 10px;
  border-top: 1px solid var(--border-color);
}

.sp-ctrl {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 11.5px;
  color: var(--text-secondary);
}

.sp-presets {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
}

.sp-preset-lbl {
  font-size: 11.5px;
  color: var(--text-secondary);
  margin-right: 2px;
}

.sp-preset-btn {
  font-size: 11px;
  color: var(--text-secondary);
  background: var(--bg-primary);
  border: 1px solid var(--border-color);
  padding: 4px 10px;
  border-radius: 99px;
  cursor: pointer;
  transition: all 0.14s ease;
}

.sp-preset-btn:hover:not(:disabled) {
  color: var(--text-primary);
  border-color: rgba(139, 92, 246, 0.5);
}

.sp-preset-btn.active {
  color: #c4b5fd;
  background: rgba(139, 92, 246, 0.18);
  border-color: rgba(139, 92, 246, 0.55);
  font-weight: 600;
}

.sp-preset-btn:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.sp-gen-btn {
  background: var(--accent-gradient, linear-gradient(135deg, #3b82f6, #8b5cf6));
  color: #fff;
  font-size: 12px;
  font-weight: 700;
  padding: 7px 14px;
  border-radius: 8px;
  border: none;
  cursor: pointer;
  box-shadow: 0 2px 8px rgba(59, 130, 246, 0.3);
  transition: all 0.16s ease;
}

.sp-gen-btn:hover:not(:disabled) {
  filter: brightness(1.08);
}

.sp-gen-btn:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.sp-gen-btn.stop {
  background: linear-gradient(135deg, #ef4444, #dc2626);
  box-shadow: 0 2px 8px rgba(239, 68, 68, 0.3);
}

.sp-ghost-btn {
  font-size: 11.5px;
  font-weight: 600;
  color: #c4b5fd;
  border: 1px solid rgba(139, 92, 246, 0.35);
  background: rgba(139, 92, 246, 0.1);
  padding: 6px 11px;
  border-radius: 8px;
  cursor: pointer;
  transition: all 0.15s ease;
}

.sp-ghost-btn:hover {
  background: rgba(139, 92, 246, 0.2);
}
</style>

