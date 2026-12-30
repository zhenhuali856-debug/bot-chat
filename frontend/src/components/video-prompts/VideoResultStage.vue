<script setup>
import { computed, ref, watch } from 'vue'
import { ElButton, ElTag } from '../../plugins/element'
import VideoShotCard from './VideoShotCard.vue'

const props = defineProps({
  activeChapterId: { type: String, default: '' },
  detailLoading: { type: Boolean, default: false },
  hasChapterContent: { type: Boolean, default: false },
  isImportedWork: { type: Boolean, default: false },
  isSynced: { type: Boolean, default: false },
  chapterExcerpt: { type: String, default: '' },
  truncated: { type: Boolean, default: false },
  contentLength: { type: Number, default: 0 },
  includedLength: { type: Number, default: 10000 },
  generating: { type: Boolean, default: false },
  streamRawText: { type: String, default: '' },
  errorMsg: { type: String, default: '' },
  aborted: { type: Boolean, default: false },
  shots: { type: Array, default: () => [] },
  rawMarkdown: { type: String, default: '' },
  shotCount: { type: Number, default: 5 },
  videoStyle: { type: String, default: '写实电影感' },
  actualUsedModel: { type: String, default: '' },
  charAnchorCount: { type: Number, default: 0 },
  matAnchorCount: { type: Number, default: 0 },
  savingEdit: { type: Boolean, default: false }
})

const emit = defineEmits([
  'generate',
  'go-workspace',
  'edit-source',
  'open-prompt',
  'copy-shot',
  'copy-all',
  'export-md',
  'save-edit',
  'delete-script',
  'sync-chapter'
])

const showRawMode = ref(false)
const forceExpandAll = ref(null)

watch(
  () => props.activeChapterId,
  () => {
    showRawMode.value = false
    forceExpandAll.value = null
  }
)

watch(
  () => props.generating,
  (val) => {
    if (val) {
      showRawMode.value = false
      forceExpandAll.value = null
    }
  }
)

const toggleAllCards = () => {
  forceExpandAll.value = forceExpandAll.value === true ? false : true
}

const totalDurationText = computed(() => {
  if (!props.shots || props.shots.length === 0) return ''
  let totalSec = 0
  for (const s of props.shots) {
    const nums = String(s.duration || '').match(/\d+(?:\.\d+)?/g)
    if (nums && nums.length >= 2) {
      totalSec += (parseFloat(nums[0]) + parseFloat(nums[1])) / 2
    } else if (nums && nums.length === 1) {
      totalSec += parseFloat(nums[0])
    } else {
      totalSec += 5
    }
  }
  const rounded = Math.round(totalSec)
  if (rounded < 60) return `${rounded} 秒`
  const m = Math.floor(rounded / 60)
  const sec = rounded % 60
  return sec > 0 ? `${m} 分 ${sec} 秒` : `${m} 分钟`
})
</script>

<template>
  <div class="sp-stage">
    <!-- 状态 1：未选章节 / 加载详情 / 正文为空 -->
    <div v-if="!activeChapterId" class="sp-empty">
      <div class="sp-empty-ic">🎬</div>
      <h3>请从左侧选择一章小说正文</h3>
      <p>我们将自动抽取本章角色外貌与场景素材作为一致性锚，按时间顺序拆分为可直接粘贴到视频工具的分镜提示词。</p>
    </div>

    <div v-else-if="detailLoading" class="sp-empty">
      <p>正在加载章节数据…</p>
    </div>

    <div v-else-if="!hasChapterContent" class="sp-empty warn">
      <div class="sp-empty-ic">📝</div>
      <h3>本章正文为空，无法拆分分镜</h3>
      <p>为保证忠实原文、绝不凭空编造剧情，请先补充本章正文后再来生成分镜提示词。</p>
      <div class="sp-empty-ops">
        <el-button v-if="isImportedWork" type="primary" size="small" @click="emit('edit-source')">
          ✎ 立即补写本章正文
        </el-button>
        <el-button v-else type="primary" size="small" @click="emit('go-workspace')">
          前往创作工作台写本章
        </el-button>
      </div>
    </div>

    <!-- 超长章节截断提醒（G-02：透明告知，不静默截断） -->
    <div v-if="truncated && hasChapterContent" class="sp-alert-box warn">
      <div class="sp-alert-main">
        <b>✂️ 超长章节提醒（已截取前 {{ includedLength.toLocaleString() }} 字）</b>
        <p>
          本章正文共 {{ contentLength.toLocaleString() }} 字，超出单次处理的 {{ includedLength.toLocaleString() }} 字上限，后半段未参与本次拆镜；如需覆盖全章，建议拆分为两章后分别生成。
        </p>
      </div>
    </div>

    <!-- 状态 2：流式生成中 -->
    <div v-else-if="generating" class="sp-streaming">
      <div class="sp-stream-hd">
        <span class="sp-pulse"></span>
        <span>正在按时间顺序拆分 {{ shotCount }} 镜分镜提示词（{{ videoStyle }}）…</span>
        <el-tag v-if="actualUsedModel" size="small" type="info" effect="plain">
          {{ actualUsedModel }}
        </el-tag>
      </div>
      <pre class="sp-stream-pre">{{ streamRawText || '正在连接模型并组装一致性锚点，等待首字输出…' }}</pre>
    </div>

    <!-- 状态 3：报错或中断提示（绝不伪装成正常分镜） -->
    <div v-if="errorMsg && !generating" class="sp-alert-box err">
      <div class="sp-alert-main">
        <b>⚠️ 本次分镜生成失败</b>
        <p>{{ errorMsg }}</p>
      </div>
      <el-button size="small" type="danger" plain @click="emit('generate')">重试生成</el-button>
    </div>

    <div v-else-if="aborted && !generating" class="sp-alert-box warn">
      <div class="sp-alert-main">
        <b>⏹ 已手动停止生成</b>
        <p>未写入不完整的分镜脚本，下方保留上次成功生成的结果（如有）。</p>
      </div>
      <el-button size="small" type="warning" plain @click="emit('generate')">重新生成</el-button>
    </div>

    <!-- 状态 4：已有生成结果 -->
    <template v-if="!generating && hasChapterContent && (shots.length > 0 || rawMarkdown)">
      <div class="sp-res-bar">
        <div class="sp-res-left">
          <span class="sp-res-cnt">
            共 {{ shots.length }} 镜<small v-if="shots.length > 0 && shots.length !== shotCount" class="sp-res-target">（设定 {{ shotCount }} 镜）</small>
          </span>
          <el-tag v-if="totalDurationText" size="small" type="success" effect="plain">
            ⏱ 预计总时长 {{ totalDurationText }}
          </el-tag>
          <el-tag v-if="isSynced" size="small" type="success" effect="plain">
            ✔ 已同步到本地
          </el-tag>
          <span v-if="actualUsedModel" class="sp-res-meta">模型：{{ actualUsedModel }}</span>
        </div>
        <div class="sp-res-right">
          <button
            v-if="!isSynced"
            type="button"
            class="sp-mini-btn sync"
            @click="emit('sync-chapter')"
          >
            🔄 同步到本地
          </button>
          <button v-if="shots.length > 0" type="button" class="sp-mini-btn" @click="toggleAllCards">
            {{ forceExpandAll ? '折叠全部' : '展开全部' }}
          </button>
          <button type="button" class="sp-mini-btn" @click="showRawMode = !showRawMode">
            {{ showRawMode ? '卡片视图' : '原始 Markdown' }}
          </button>
          <button type="button" class="sp-mini-btn danger" @click="emit('delete-script')">
            🗑 删除分镜
          </button>
        </div>
      </div>

      <div v-if="!showRawMode && shots.length > 0" class="sp-shots-list">
        <VideoShotCard
          v-for="(shot, idx) in shots"
          :key="`${activeChapterId}-${shot.n}-${idx}`"
          :shot="shot"
          :default-open="idx === 0"
          :force-open="forceExpandAll"
          :saving="savingEdit"
          @copy="(txt, n) => emit('copy-shot', txt, n)"
          @save-edit="(s) => emit('save-edit', s)"
        />
      </div>

      <pre v-else class="sp-stream-pre">{{ rawMarkdown }}</pre>

      <div class="sp-actions">
        <button type="button" class="sp-act-btn primary" @click="emit('copy-all')">
          📋 一键复制全部
        </button>
        <button type="button" class="sp-act-btn" @click="emit('export-md')">
          ⬇️ 导出 .md
        </button>
        <span class="sp-foot-note">
          —— 以上共 {{ shots.length || shotCount }} 镜{{ totalDurationText ? `（预计 ${totalDurationText}）` : '' }}，均依据本章正文改编 ——
        </span>
      </div>
    </template>

    <!-- 状态 5：章节有正文，但尚未生成过分镜 -->
    <div
      v-else-if="!generating && hasChapterContent && !shots.length && !rawMarkdown && !errorMsg"
      class="sp-ready-card"
    >
      <div class="sp-ready-hd">✨ 本章已就绪，尚未生成短视频分镜</div>
      <p class="sp-ready-excerpt">{{ chapterExcerpt }}…</p>
      <div class="sp-ready-meta">
        已匹配启用角色锚 <b>{{ charAnchorCount }}</b> 个 ·
        场景素材锚 <b>{{ matAnchorCount }}</b> 条 ·
        已隔离作品大纲防剧透
      </div>
      <div class="sp-ready-ops">
        <el-button type="primary" @click="emit('generate')">✨ 立即生成分镜提示词</el-button>
        <el-button plain @click="emit('open-prompt')">📜 先预览分镜指令</el-button>
      </div>
    </div>
  </div>
</template>

<style scoped>
.sp-stage {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  padding-right: 2px;
}

.sp-empty,
.sp-ready-card {
  background: var(--bg-secondary);
  border: 1px dashed var(--border-color);
  border-radius: 12px;
  padding: 36px 24px;
  text-align: center;
  color: var(--text-secondary);
}

.sp-empty.warn {
  border-color: rgba(245, 158, 11, 0.4);
}

.sp-empty-ic {
  font-size: 32px;
  margin-bottom: 8px;
}

.sp-empty h3 {
  margin: 0 0 8px;
  font-size: 15px;
  color: var(--text-primary);
}

.sp-empty p {
  margin: 0 auto 14px;
  max-width: 480px;
  font-size: 12.5px;
  color: var(--text-muted);
  line-height: 1.65;
}

.sp-ready-card {
  border-style: solid;
  text-align: left;
  padding: 20px 22px;
}

.sp-ready-hd {
  font-size: 14px;
  font-weight: 700;
  color: var(--text-primary);
  margin-bottom: 10px;
}

.sp-ready-excerpt {
  margin: 0 0 12px;
  font-size: 12.5px;
  line-height: 1.75;
  color: var(--text-secondary);
  background: var(--bg-primary);
  border: 1px solid var(--border-color);
  border-radius: 8px;
  padding: 12px 14px;
}

.sp-ready-meta {
  font-size: 11.5px;
  color: var(--text-muted);
  margin-bottom: 14px;
}

.sp-ready-meta b {
  color: #c4b5fd;
}

.sp-ready-ops {
  display: flex;
  gap: 10px;
  flex-wrap: wrap;
}

.sp-streaming {
  background: var(--bg-secondary);
  border: 1px solid rgba(139, 92, 246, 0.4);
  border-radius: 11px;
  padding: 14px;
}

.sp-stream-hd {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 12.5px;
  font-weight: 600;
  color: #c4b5fd;
  margin-bottom: 10px;
}

.sp-pulse {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: #a78bfa;
  animation: spPulse 1.2s ease-in-out infinite;
}

@keyframes spPulse {
  0%, 100% { opacity: 0.35; transform: scale(0.85); }
  50% { opacity: 1; transform: scale(1.15); }
}

.sp-stream-pre {
  margin: 0;
  background: var(--bg-primary);
  border: 1px solid var(--border-color);
  border-radius: 9px;
  padding: 12px 14px;
  font-family: "Fira Code", Consolas, monospace;
  font-size: 12px;
  line-height: 1.75;
  color: #cbd5e1;
  white-space: pre-wrap;
  word-break: break-word;
}

.sp-alert-box {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  border-radius: 10px;
  padding: 11px 14px;
  margin-bottom: 12px;
}

.sp-alert-box.err {
  background: rgba(239, 68, 68, 0.1);
  border: 1px solid rgba(239, 68, 68, 0.35);
  color: #fca5a5;
}

.sp-alert-box.warn {
  background: rgba(245, 158, 11, 0.1);
  border: 1px solid rgba(245, 158, 11, 0.35);
  color: #fcd34d;
}

.sp-alert-main b {
  font-size: 12.5px;
}

.sp-alert-main p {
  margin: 3px 0 0;
  font-size: 11.5px;
  opacity: 0.9;
}

.sp-res-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  margin-bottom: 10px;
  flex-wrap: wrap;
}

.sp-res-left {
  display: flex;
  align-items: center;
  gap: 10px;
  font-size: 12px;
}

.sp-res-cnt {
  font-weight: 700;
  color: #4ade80;
}

.sp-res-target {
  font-weight: 400;
  font-size: 11px;
  color: var(--text-muted);
  margin-left: 4px;
}

.sp-res-meta {
  font-size: 11.5px;
  color: var(--text-muted);
}

.sp-res-right {
  display: flex;
  gap: 6px;
}

.sp-mini-btn {
  font-size: 11px;
  color: var(--text-secondary);
  background: var(--bg-secondary);
  border: 1px solid var(--border-color);
  padding: 4px 10px;
  border-radius: 6px;
  cursor: pointer;
}

.sp-mini-btn:hover {
  color: var(--text-primary);
  border-color: rgba(139, 92, 246, 0.45);
}

.sp-mini-btn.sync {
  color: #6ee7b7;
  border-color: rgba(16, 185, 129, 0.35);
}

.sp-mini-btn.danger:hover {
  color: #fca5a5;
  border-color: rgba(239, 68, 68, 0.45);
}

.sp-actions {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-top: 12px;
  padding-top: 12px;
  border-top: 1px solid var(--border-color);
  flex-wrap: wrap;
}

.sp-act-btn {
  font-size: 12px;
  font-weight: 600;
  color: var(--text-primary);
  background: var(--bg-secondary);
  border: 1px solid var(--border-color);
  padding: 7px 14px;
  border-radius: 8px;
  cursor: pointer;
}

.sp-act-btn:hover {
  border-color: rgba(139, 92, 246, 0.5);
}

.sp-act-btn.primary {
  color: #fff;
  border: none;
  background: var(--accent-gradient, linear-gradient(135deg, #3b82f6, #8b5cf6));
}

.sp-foot-note {
  margin-left: auto;
  font-size: 11px;
  color: var(--text-muted);
}
</style>

