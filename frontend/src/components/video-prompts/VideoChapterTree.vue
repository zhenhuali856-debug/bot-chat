<script setup>
import { computed, ref } from 'vue'
import { ElButton, ElInput, ElTooltip, RefreshRight, Search } from '../../plugins/element'

const props = defineProps({
  works: {
    type: Array,
    default: () => []
  },
  activeChapterId: {
    type: String,
    default: ''
  },
  loading: {
    type: Boolean,
    default: false
  }
})

const emit = defineEmits(['select', 'refresh', 'go-workspace'])

const keyword = ref('')
const collapsedWorks = ref({})

const toggleWork = (wid) => {
  collapsedWorks.value[wid] = !collapsedWorks.value[wid]
}

const filteredWorks = computed(() => {
  const kw = keyword.value.trim().toLowerCase()
  if (!kw) return props.works || []
  return (props.works || [])
    .map((w) => {
      const workHit = (w.title || '').toLowerCase().includes(kw)
      const chaps = workHit
        ? w.chapters || []
        : (w.chapters || []).filter((c) => (c.title || '').toLowerCase().includes(kw))
      return { ...w, chapters: chaps }
    })
    .filter((w) => w.chapters.length > 0 || (w.title || '').toLowerCase().includes(kw))
})

const totalChapters = computed(() =>
  (props.works || []).reduce((sum, w) => sum + (w.chapters?.length || 0), 0)
)
</script>

<template>
  <aside class="sp-tree">
    <div class="sp-tree-hd">
      <div class="sp-th-left">
        <span>📚 作品 / 章节</span>
      </div>
      <el-tooltip content="同步创作台最新作品与章节" placement="bottom">
        <el-button
          circle
          size="small"
          :icon="RefreshRight"
          :loading="loading"
          @click="emit('refresh')"
        />
      </el-tooltip>
    </div>

    <div class="sp-tree-sub">
      复用创作台作品与章节数据（只读选择）；正文为空则拒绝生成（§7.5）。
    </div>

    <el-input
      v-model="keyword"
      clearable
      size="small"
      :prefix-icon="Search"
      placeholder="搜索作品或章节..."
      style="margin-bottom: 10px"
    />

    <div class="sp-tree-scroll">
      <template v-if="filteredWorks.length > 0">
        <div v-for="w in filteredWorks" :key="w.id" class="sp-work-group">
          <div class="sp-work" @click="toggleWork(w.id)">
            <span class="sp-warrow">{{ collapsedWorks[w.id] ? '▸' : '▾' }}</span>
            <span class="sp-wtitle" :title="w.title">📖 {{ w.title }}</span>
            <span class="sp-wcnt">{{ w.chapters?.length || 0 }}</span>
          </div>

          <div v-if="!collapsedWorks[w.id]" class="sp-chap-list">
            <div v-if="!w.chapters || !w.chapters.length" class="sp-chap-none">
              暂无章节，请先在写作台创建
            </div>
            <div
              v-for="(c, idx) in w.chapters"
              :key="c.id"
              class="sp-chap"
              :class="{ active: activeChapterId === c.id }"
              :title="`${c.title}（${c.word_count} 字）`"
              @click="emit('select', c.id)"
            >
              <span class="sp-cnum">{{ String(idx + 1).padStart(2, '0') }}</span>
              <span class="sp-ctitle">{{ c.title }}</span>
              <span v-if="c.has_script" class="sp-cbadge" title="已生成分镜提示词">
                {{ c.script_shots }}镜
              </span>
            </div>
          </div>
        </div>
      </template>

      <div v-else-if="totalChapters === 0 && !loading" class="sp-tree-empty">
        <p>当前还没有可改写的章节</p>
        <small>请先在「创作工作台」写好章节正文，再回到此处一键拆分分镜提示词</small>
        <el-button size="small" type="primary" plain @click="emit('go-workspace')">
          前往创作工作台
        </el-button>
      </div>

      <div v-else class="sp-tree-empty">
        <p>未找到匹配的作品或章节</p>
      </div>
    </div>

    <div class="sp-note">
      <b>数据来源</b>：<code>works.title/genre/summary</code>、<code>chapters.content</code>、<code>characters.*</code>、<code>materials.*</code>。明确<b>不注入</b> <code>works.outline</code>（防剧透后续剧情）。
    </div>
  </aside>
</template>

<style scoped>
.sp-tree {
  width: 280px;
  flex: none;
  background: var(--bg-secondary);
  border: 1px solid var(--border-color);
  border-radius: 11px;
  padding: 12px;
  display: flex;
  flex-direction: column;
  max-height: calc(100vh - 138px);
}

.sp-tree-hd {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 4px;
}

.sp-th-left {
  font-size: 12.5px;
  font-weight: 700;
  color: var(--text-primary);
}

.sp-tree-sub {
  font-size: 10.5px;
  color: var(--text-muted);
  line-height: 1.55;
  margin-bottom: 10px;
}

.sp-tree-scroll {
  flex: 1;
  overflow-y: auto;
  min-height: 120px;
}

.sp-work-group {
  margin-bottom: 8px;
}

.sp-work {
  font-size: 11.5px;
  font-weight: 700;
  color: var(--text-primary);
  padding: 6px 8px;
  background: rgba(139, 92, 246, 0.09);
  border-radius: 7px;
  margin-bottom: 4px;
  display: flex;
  align-items: center;
  gap: 5px;
  cursor: pointer;
  user-select: none;
}

.sp-warrow {
  font-size: 10px;
  color: var(--text-muted);
  width: 10px;
}

.sp-wtitle {
  flex: 1;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.sp-wcnt {
  font-family: "Fira Code", Consolas, monospace;
  font-size: 10px;
  color: var(--text-muted);
}

.sp-chap-none {
  font-size: 10.5px;
  color: var(--text-muted);
  padding: 6px 14px;
  font-style: italic;
}

.sp-chap {
  font-size: 11.5px;
  color: var(--text-secondary);
  padding: 7px 9px 7px 14px;
  border-radius: 7px;
  cursor: pointer;
  display: flex;
  align-items: center;
  gap: 6px;
  line-height: 1.4;
  margin-bottom: 2px;
  transition: all 0.14s ease;
}

.sp-chap:hover {
  background: rgba(255, 255, 255, 0.05);
  color: var(--text-primary);
}

.sp-chap.active {
  background: rgba(139, 92, 246, 0.18);
  color: #c4b5fd;
  font-weight: 600;
}

.sp-cnum {
  font-family: "Fira Code", Consolas, monospace;
  font-size: 10px;
  color: var(--text-muted);
  flex: none;
}

.sp-ctitle {
  flex: 1;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.sp-cbadge {
  flex: none;
  font-family: "Fira Code", Consolas, monospace;
  font-size: 9.5px;
  padding: 1px 6px;
  border-radius: 99px;
  background: rgba(16, 185, 129, 0.14);
  color: #4ade80;
  border: 1px solid rgba(16, 185, 129, 0.3);
}

.sp-tree-empty {
  padding: 24px 10px;
  text-align: center;
  color: var(--text-muted);
}

.sp-tree-empty p {
  font-size: 12px;
  color: var(--text-secondary);
  margin: 0 0 6px;
}

.sp-tree-empty small {
  display: block;
  font-size: 10.5px;
  line-height: 1.55;
  margin-bottom: 12px;
}

.sp-note {
  font-size: 10px;
  color: var(--text-muted);
  background: rgba(139, 92, 246, 0.05);
  border: 1px solid rgba(139, 92, 246, 0.18);
  border-radius: 8px;
  padding: 8px 10px;
  line-height: 1.65;
  margin-top: 10px;
}

.sp-note b {
  color: #c4b5fd;
}

.sp-note code {
  font-family: "Fira Code", Consolas, monospace;
  color: #a78bfa;
}
</style>

