<script setup>
import { computed, ref } from 'vue'
import { ElButton, ElInput, ElTooltip, RefreshRight, Search } from '../../plugins/element'
import { isImageAvatar } from '../../utils/avatar'

const props = defineProps({
  contacts: {
    type: Array,
    default: () => []
  },
  works: {
    type: Array,
    default: () => []
  },
  activeCharacterId: {
    type: String,
    default: ''
  },
  loading: {
    type: Boolean,
    default: false
  },
  seeding: {
    type: Boolean,
    default: false
  }
})

const emit = defineEmits(['select', 'refresh', 'seed-demo', 'go-workspace'])

const keyword = ref('')
const activeWorkId = ref('all')

const filteredContacts = computed(() => {
  const kw = keyword.value.trim().toLowerCase()
  return (props.contacts || []).filter((c) => {
    const matchWork = activeWorkId.value === 'all' || c.work_id === activeWorkId.value
    if (!matchWork) return false
    if (!kw) return true
    const haystack = `${c.name} ${c.work_title} ${c.role_type} ${c.traits}`.toLowerCase()
    return haystack.includes(kw)
  })
})

const shortWorkTitle = (title) => {
  if (!title) return '未命名'
  return title.length > 7 ? `${title.slice(0, 7)}…` : title
}

const formatRelativeTime = (ts, hasChat) => {
  if (!hasChat || !ts) return ''
  const diffSec = Math.max(0, Math.floor(Date.now() / 1000 - ts))
  if (diffSec < 60) return '刚刚'
  if (diffSec < 3600) return `${Math.floor(diffSec / 60)}分钟前`
  const d = new Date(ts * 1000)
  const now = new Date()
  if (d.toDateString() === now.toDateString()) {
    return `${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`
  }
  const yesterday = new Date(now)
  yesterday.setDate(now.getDate() - 1)
  if (d.toDateString() === yesterday.toDateString()) return '昨天'
  return `${d.getMonth() + 1}/${d.getDate()}`
}
</script>

<template>
  <aside class="cc-list">
    <div class="cc-list-hd">
      <div class="cc-lh-top">
        <div>
          <h2>
            <span class="cc-lh-ic">🎭</span>
            <span>角色素材</span>
          </h2>
          <div class="cc-lh-sub">和你笔下的角色，聊聊他当时在想什么</div>
        </div>
        <el-tooltip content="同步最新启用角色卡" placement="bottom">
          <el-button
            circle
            size="small"
            :icon="RefreshRight"
            :loading="loading"
            @click="emit('refresh')"
          />
        </el-tooltip>
      </div>

      <el-input
        v-model="keyword"
        clearable
        size="small"
        :prefix-icon="Search"
        placeholder="搜索角色 / 作品 / 性格..."
      />

      <div class="cc-hint">
        💡 每个角色都只记得「认知锚点」之前的事——他不知道后文，也不知道自己是书中人。
      </div>
    </div>

    <div v-if="works.length > 0" class="cc-filters">
      <button
        type="button"
        class="cc-chip"
        :class="{ active: activeWorkId === 'all' }"
        @click="activeWorkId = 'all'"
      >
        全部 ({{ contacts.length }})
      </button>
      <button
        v-for="w in works"
        :key="w.id"
        type="button"
        class="cc-chip"
        :class="{ active: activeWorkId === w.id }"
        :title="w.title"
        @click="activeWorkId = w.id"
      >
        {{ shortWorkTitle(w.title) }}
      </button>
    </div>

    <div class="cc-scroll">
      <template v-if="filteredContacts.length > 0">
        <div
          v-for="r in filteredContacts"
          :key="r.character_id"
          class="cc-sess"
          :class="{ active: activeCharacterId === r.character_id }"
          @click="emit('select', r.character_id)"
        >
          <div class="cc-av">
            <img v-if="isImageAvatar(r.avatar)" :src="r.avatar" class="cc-av-img" />
            <span v-else>{{ r.avatar }}</span>
          </div>
          <div class="cc-sb">
            <div class="cc-srow1">
              <span class="cc-sname">{{ r.name }}</span>
              <span class="cc-stime">{{ formatRelativeTime(r.updated_at, r.has_chat) }}</span>
            </div>
            <div class="cc-srow2">
              <span class="cc-slast">{{ r.last_message }}</span>
              <span v-if="r.unread_count > 0" class="cc-unread">{{ r.unread_count }}</span>
            </div>
            <div class="cc-swork" :title="`《${r.work_title}》 · 锚点：${r.anchor_title}`">
              《{{ r.work_title }}》 · 锚点：{{ r.anchor_title }}
            </div>
          </div>
        </div>
      </template>

      <div v-else-if="contacts.length === 0 && !loading" class="cc-list-empty">
        <p>当前暂无启用中的角色卡</p>
        <small>在创作工作台添加并启用的角色会自动同步到此处</small>
        <div class="cc-empty-btns">
          <el-button
            size="small"
            type="primary"
            :loading="seeding"
            @click="emit('seed-demo')"
          >
            ✨ 载入「曹操 · 赤壁」示例
          </el-button>
          <el-button size="small" plain @click="emit('go-workspace')">
            前往创作台
          </el-button>
        </div>
      </div>

      <div v-else class="cc-list-empty">
        <p>没有匹配的角色</p>
      </div>
    </div>
  </aside>
</template>

<style scoped>
.cc-list {
  width: 310px;
  flex: none;
  display: flex;
  flex-direction: column;
  border-right: 1px solid var(--border-color);
  background: var(--bg-secondary);
}

.cc-list-hd {
  padding: 16px 16px 12px;
  border-bottom: 1px solid var(--border-color);
}

.cc-lh-top {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  margin-bottom: 11px;
}

.cc-lh-top h2 {
  font-size: 16px;
  font-weight: 700;
  color: var(--text-primary);
  display: flex;
  align-items: center;
  gap: 7px;
  margin: 0;
}

.cc-lh-ic {
  width: 26px;
  height: 26px;
  border-radius: 8px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  background: linear-gradient(135deg, #7c3aed, #3b82f6);
  font-size: 14px;
}

.cc-lh-sub {
  font-size: 10.5px;
  color: var(--text-muted);
  margin-top: 3px;
}

.cc-hint {
  font-size: 10px;
  color: #a78bfa;
  background: rgba(139, 92, 246, 0.1);
  border: 1px solid rgba(139, 92, 246, 0.25);
  border-radius: 7px;
  padding: 6px 8px;
  margin-top: 9px;
  line-height: 1.5;
}

.cc-filters {
  display: flex;
  gap: 5px;
  padding: 10px 12px;
  flex-wrap: wrap;
  border-bottom: 1px solid var(--border-color);
}

.cc-chip {
  font-size: 10.5px;
  padding: 4px 10px;
  border-radius: 99px;
  border: 1px solid var(--border-color);
  background: var(--bg-primary);
  color: var(--text-secondary);
  cursor: pointer;
  transition: all 0.15s ease;
}

.cc-chip:hover {
  color: var(--text-primary);
  border-color: #8b5cf6;
}

.cc-chip.active {
  background: rgba(139, 92, 246, 0.18);
  border-color: #8b5cf6;
  color: #c4b5fd;
  font-weight: 600;
}

.cc-scroll {
  flex: 1;
  overflow-y: auto;
}

.cc-sess {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 11px 13px;
  cursor: pointer;
  border-bottom: 1px solid rgba(255, 255, 255, 0.04);
  transition: background 0.14s ease;
  position: relative;
}

.cc-sess:hover {
  background: rgba(139, 92, 246, 0.06);
}

.cc-sess.active {
  background: linear-gradient(135deg, rgba(139, 92, 246, 0.16), rgba(59, 130, 246, 0.06));
}

.cc-sess.active::before {
  content: '';
  position: absolute;
  left: 0;
  top: 0;
  bottom: 0;
  width: 3px;
  background: linear-gradient(180deg, #8b5cf6, #3b82f6);
}

.cc-av {
  width: 42px;
  height: 42px;
  flex: none;
  border-radius: 13px;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 20px;
  font-weight: 700;
  color: #f8fafc;
  background: linear-gradient(135deg, #4c1d95, #1e3a8a);
  border: 1px solid rgba(167, 139, 250, 0.3);
  overflow: hidden;
}

.cc-av-img {
  width: 100%;
  height: 100%;
  object-fit: cover;
  display: block;
}

.cc-sess.active .cc-av {
  box-shadow: 0 0 0 2px rgba(139, 92, 246, 0.5);
}

.cc-sb {
  flex: 1;
  min-width: 0;
}

.cc-srow1 {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 6px;
}

.cc-sname {
  font-size: 13px;
  font-weight: 600;
  color: var(--text-primary);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.cc-stime {
  font-size: 9.5px;
  color: var(--text-muted);
  flex: none;
}

.cc-srow2 {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 6px;
  margin-top: 4px;
}

.cc-slast {
  font-size: 11px;
  color: var(--text-secondary);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.cc-unread {
  min-width: 17px;
  height: 17px;
  padding: 0 5px;
  border-radius: 99px;
  background: #8b5cf6;
  color: #fff;
  font-size: 10px;
  font-weight: 700;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex: none;
}

.cc-swork {
  font-size: 9.5px;
  color: #7c8db5;
  margin-top: 3px;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.cc-list-empty {
  padding: 30px 18px;
  text-align: center;
  color: var(--text-muted);
}

.cc-list-empty p {
  font-size: 12.5px;
  color: var(--text-secondary);
  margin: 0 0 6px;
}

.cc-list-empty small {
  font-size: 11px;
  display: block;
  line-height: 1.5;
  margin-bottom: 14px;
}

.cc-empty-btns {
  display: flex;
  flex-direction: column;
  gap: 8px;
  align-items: center;
}
</style>

