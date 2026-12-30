<script setup>
import { computed, ref } from 'vue'
import { ElButton, ElInput, ElTooltip, RefreshRight, Search } from '../../plugins/element'

const props = defineProps({
  works: { type: Array, default: () => [] },
  activeChapterId: { type: String, default: '' },
  loading: { type: Boolean, default: false },
  autoSync: { type: Boolean, default: false },
  syncingAll: { type: Boolean, default: false }
})

const emit = defineEmits([
  'select',
  'refresh',
  'go-workspace',
  'open-import',
  'add-chapter',
  'open-sync',
  'sync-all',
  'edit-chapter',
  'delete-chapter',
  'delete-work'
])

const keyword = ref('')
const collapsedWorks = ref({})

const toggleWork = (wid) => {
  collapsedWorks.value[wid] = !collapsedWorks.value[wid]
}

const filterWorkList = (list) => {
  const kw = keyword.value.trim().toLowerCase()
  if (!kw) return list
  return list
    .map((w) => {
      const hit = (w.title || '').toLowerCase().includes(kw)
      const chaps = hit
        ? w.chapters || []
        : (w.chapters || []).filter((c) => (c.title || '').toLowerCase().includes(kw))
      return { ...w, chapters: chaps }
    })
    .filter((w) => w.chapters.length > 0 || (w.title || '').toLowerCase().includes(kw))
}

const treeGroups = computed(() => {
  const ws = filterWorkList((props.works || []).filter((w) => w.source !== 'video_import'))
  const imp = filterWorkList((props.works || []).filter((w) => w.source === 'video_import'))
  const groups = []
  if (ws.length > 0) {
    groups.push({ key: 'workspace', title: '📚 我的作品（创作台）', editable: false, icon: '📖', works: ws })
  }
  groups.push({ key: 'import', title: '📥 导入文章', editable: true, icon: '📘', works: imp })
  return groups
})

const totalWorks = computed(() => (props.works || []).length)
</script>

<template>
  <aside class="sp-tree">
    <div class="sp-tree-top">
      <button type="button" class="sp-tbtn primary" @click="emit('open-import')">＋ 导入文章</button>
      <button type="button" class="sp-tbtn" @click="emit('open-sync')">🔄 同步设置</button>
      <el-tooltip content="刷新作品与同步状态" placement="bottom">
        <el-button circle size="small" :icon="RefreshRight" :loading="loading" @click="emit('refresh')" />
      </el-tooltip>
    </div>

    <div class="sp-sync-bar">
      <button type="button" class="sp-sync-pill" :class="autoSync ? 'on' : 'off'" @click="emit('open-sync')">
        {{ autoSync ? '🟢 自动同步：开' : '🟡 自动同步：关' }}
      </button>
      <button type="button" class="sp-sync-now" :disabled="syncingAll" @click="emit('sync-all')">
        {{ syncingAll ? '同步中…' : '立即同步' }}
      </button>
    </div>

    <el-input
      v-model="keyword"
      clearable
      size="small"
      :prefix-icon="Search"
      placeholder="搜索书名或章节…"
      style="margin-bottom: 10px"
    />

    <div class="sp-tree-scroll">
      <section v-for="grp in treeGroups" :key="grp.key" class="sp-grp">
        <div class="sp-grp-hd">
          <span>{{ grp.title }}</span>
          <span class="sp-grp-cnt">{{ grp.works.length }}</span>
        </div>

        <template v-if="grp.works.length > 0">
          <div v-for="w in grp.works" :key="w.id" class="sp-work-group">
            <div class="sp-work" :class="{ imported: grp.editable }" @click="toggleWork(w.id)">
              <span class="sp-warrow">{{ collapsedWorks[w.id] ? '▸' : '▾' }}</span>
              <span class="sp-wtitle" :title="w.title">{{ grp.icon }} {{ w.title }}</span>
              <div v-if="grp.editable" class="sp-wops" @click.stop>
                <button type="button" class="sp-iop" title="新增章节" @click="emit('add-chapter', w)">＋</button>
                <button type="button" class="sp-iop del" title="删除导入文章" @click="emit('delete-work', w)">🗑</button>
              </div>
              <span v-else class="sp-wcnt">{{ w.chapters?.length || 0 }}</span>
            </div>

            <div v-if="!collapsedWorks[w.id]" class="sp-chap-list">
              <div v-if="!w.chapters || !w.chapters.length" class="sp-chap-none">
                {{ grp.editable ? '暂无章节，点右侧「＋」添加' : '暂无章节，请先在写作台创建' }}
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
                <span v-if="c.has_script && c.is_synced" class="sp-cbadge sync" title="已生成并同步到本地">已同步</span>
                <span v-else-if="c.has_script" class="sp-cbadge gen" title="已生成分镜，尚未同步到本地">{{ c.script_shots }}镜</span>
                <span v-else-if="!c.has_content" class="sp-cbadge empty">空</span>

                <div v-if="grp.editable" class="sp-cops" @click.stop>
                  <button type="button" class="sp-iop" title="编辑文章与正文" @click="emit('edit-chapter', c)">✎</button>
                  <button type="button" class="sp-iop del" title="删除这一章" @click="emit('delete-chapter', c)">🗑</button>
                </div>
              </div>
            </div>
          </div>
        </template>

        <div v-else class="sp-import-empty">
          还没有导入文章，点上方「＋ 导入文章」即可直接导入 .md / .txt 或粘贴正文。
        </div>
      </section>

      <div v-if="totalWorks === 0 && !loading" class="sp-tree-empty">
        <p>当前还没有作品或导入文章</p>
        <el-button size="small" type="primary" plain @click="emit('open-import')">＋ 导入第一篇文章</el-button>
      </div>
    </div>

    <div class="sp-note">
      <b>防剧透说明</b>：仅结合本章正文、作品背景、已启用角色卡与场景素材拆镜，<b>绝不读取</b>作品大纲与后续章节；分镜单独存放在同步目录的「短视频分镜」子文件夹，不会覆盖书稿正文。
    </div>
  </aside>
</template>

<style scoped>
.sp-tree {
  width: 300px;
  flex: none;
  background: var(--bg-secondary);
  border: 1px solid var(--border-color);
  border-radius: 11px;
  padding: 12px;
  display: flex;
  flex-direction: column;
  max-height: calc(100vh - 138px);
}

.sp-tree-top { display: flex; align-items: center; gap: 6px; margin-bottom: 8px; }

.sp-tbtn {
  flex: 1;
  font-size: 11.5px;
  font-weight: 600;
  padding: 6px 8px;
  border-radius: 7px;
  border: 1px solid var(--border-color);
  background: var(--bg-primary);
  color: var(--text-secondary);
  cursor: pointer;
  white-space: nowrap;
}

.sp-tbtn:hover { color: var(--text-primary); border-color: rgba(139, 92, 246, 0.45); }
.sp-tbtn.primary { background: var(--accent-gradient, linear-gradient(135deg, #3b82f6, #8b5cf6)); color: #fff; border-color: transparent; }

.sp-sync-bar { display: flex; align-items: center; justify-content: space-between; gap: 6px; margin-bottom: 9px; }

.sp-sync-pill {
  font-size: 10.5px;
  font-weight: 600;
  padding: 3px 8px;
  border-radius: 6px;
  cursor: pointer;
  border: 1px solid var(--border-color);
  background: var(--bg-primary);
}
.sp-sync-pill.on { color: #6ee7b7; border-color: rgba(16, 185, 129, 0.32); background: rgba(16, 185, 129, 0.1); }
.sp-sync-pill.off { color: #fcd34d; border-color: rgba(245, 158, 11, 0.3); background: rgba(245, 158, 11, 0.08); }

.sp-sync-now { font-size: 10.5px; color: #93c5fd; background: transparent; border: none; cursor: pointer; padding: 2px 4px; }
.sp-sync-now:hover:not(:disabled) { text-decoration: underline; }
.sp-sync-now:disabled { opacity: 0.5; cursor: not-allowed; }

.sp-tree-scroll { flex: 1; overflow-y: auto; min-height: 120px; }
.sp-grp { margin-bottom: 12px; }
.sp-grp-hd {
  display: flex;
  align-items: center;
  justify-content: space-between;
  font-size: 11px;
  font-weight: 700;
  color: #c4b5fd;
  padding: 3px 2px 6px;
  border-bottom: 1px solid var(--border-color);
  margin-bottom: 6px;
}
.sp-grp-cnt, .sp-wcnt, .sp-cnum { font-family: "Fira Code", Consolas, monospace; font-size: 10px; color: var(--text-muted); }

.sp-work-group { margin-bottom: 6px; }
.sp-work {
  font-size: 11.5px;
  font-weight: 700;
  color: var(--text-primary);
  padding: 6px 7px;
  background: rgba(139, 92, 246, 0.08);
  border-radius: 7px;
  margin-bottom: 3px;
  display: flex;
  align-items: center;
  gap: 5px;
  cursor: pointer;
  user-select: none;
}
.sp-work.imported { background: rgba(16, 185, 129, 0.08); }
.sp-warrow { font-size: 10px; color: var(--text-muted); width: 10px; }
.sp-wtitle, .sp-ctitle { flex: 1; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }

.sp-wops, .sp-cops { display: flex; align-items: center; gap: 2px; flex: none; }
.sp-cops { opacity: 0; transition: opacity 0.14s ease; }
.sp-chap:hover .sp-cops, .sp-chap.active .sp-cops { opacity: 1; }

.sp-iop {
  width: 20px;
  height: 20px;
  border-radius: 5px;
  border: 1px solid transparent;
  background: transparent;
  color: var(--text-muted);
  font-size: 10.5px;
  cursor: pointer;
  display: inline-flex;
  align-items: center;
  justify-content: center;
}
.sp-iop:hover { color: #c4b5fd; background: rgba(139, 92, 246, 0.16); border-color: rgba(139, 92, 246, 0.3); }
.sp-iop.del:hover { color: #fca5a5; background: rgba(239, 68, 68, 0.14); border-color: rgba(239, 68, 68, 0.3); }

.sp-chap-none { font-size: 10.5px; color: var(--text-muted); padding: 5px 14px; font-style: italic; }
.sp-chap {
  font-size: 11.5px;
  color: var(--text-secondary);
  padding: 6px 6px 6px 12px;
  border-radius: 7px;
  cursor: pointer;
  display: flex;
  align-items: center;
  gap: 5px;
  line-height: 1.4;
  margin-bottom: 2px;
}
.sp-chap:hover { background: rgba(255, 255, 255, 0.05); color: var(--text-primary); }
.sp-chap.active { background: rgba(139, 92, 246, 0.18); color: #c4b5fd; font-weight: 600; }

.sp-cbadge { flex: none; font-size: 9.5px; padding: 1px 5px; border-radius: 5px; white-space: nowrap; }
.sp-cbadge.sync { background: rgba(16, 185, 129, 0.14); color: #6ee7b7; border: 1px solid rgba(16, 185, 129, 0.3); }
.sp-cbadge.gen { background: rgba(245, 158, 11, 0.14); color: #fbbf24; border: 1px solid rgba(245, 158, 11, 0.3); }
.sp-cbadge.empty { background: rgba(255, 255, 255, 0.05); color: var(--text-muted); }

.sp-import-empty { font-size: 10.5px; color: var(--text-muted); line-height: 1.6; padding: 6px 4px; }
.sp-tree-empty { padding: 20px 10px; text-align: center; color: var(--text-muted); }
.sp-tree-empty p { font-size: 12px; color: var(--text-secondary); margin: 0 0 10px; }

.sp-note {
  font-size: 10px;
  color: var(--text-muted);
  background: rgba(139, 92, 246, 0.05);
  border: 1px solid rgba(139, 92, 246, 0.18);
  border-radius: 8px;
  padding: 8px 10px;
  line-height: 1.65;
  margin-top: 8px;
}
.sp-note b { color: #c4b5fd; }
</style>
