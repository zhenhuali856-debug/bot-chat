<script setup>
import { ElDrawer, ElEmpty } from '../../plugins/element'

defineProps({
  visible: {
    type: Boolean,
    default: false
  },
  chapters: {
    type: Array,
    default: () => []
  },
  activeAnchorId: {
    type: String,
    default: ''
  },
  isCustomAnchor: {
    type: Boolean,
    default: false
  },
  switching: {
    type: Boolean,
    default: false
  }
})

const emit = defineEmits(['update:visible', 'select-anchor'])
</script>

<template>
  <el-drawer
    :model-value="visible"
    title="⚓ 认知锚点 · 时期切换"
    size="440px"
    append-to-body
    class="cc-el-drawer"
    @close="emit('update:visible', false)"
  >
    <div class="cc-dw-content">
      <!-- 方案 A 默认选项：自动跟随最新章节 -->
      <div
        class="anchor-card"
        :class="{ active: !isCustomAnchor, disabled: switching }"
        @click="!switching && emit('select-anchor', null)"
      >
        <h5>
          {{ !isCustomAnchor ? '✓ 当前生效 · ' : '切换为 · ' }}最新已写章节（默认自动跟随）
        </h5>
        <ul>
          <li>方案 A（默认）：随创作进度自动推进角色记忆至最新一章</li>
          <li>{{ !isCustomAnchor ? '当前历史消息按此锚点保留' : '切换后将重建上下文并清空当前会话' }}</li>
        </ul>
      </div>

      <div class="cc-sec-t">按具体章节锁定时期（方案 B · 历史切片）</div>

      <el-empty
        v-if="!chapters || !chapters.length"
        description="所属作品尚无正文章节，角色将仅依基础设定对话"
        :image-size="60"
      />

      <div v-else class="anchor-list">
        <div
          v-for="(ch, idx) in chapters"
          :key="ch.id"
          class="anchor-card"
          :class="{
            active: isCustomAnchor && activeAnchorId === ch.id,
            disabled: switching
          }"
          @click="!switching && emit('select-anchor', ch.id)"
        >
          <h5>
            {{ isCustomAnchor && activeAnchorId === ch.id ? '✓ 当前锚点 · ' : `切换至第 ${idx + 1} 章 · ` }}
            {{ ch.title }}
          </h5>
          <ul>
            <li>角色只知道《{{ ch.title }}》及之前发生的事，之后剧情一律未知</li>
            <li>
              {{
                isCustomAnchor && activeAnchorId === ch.id
                  ? '历史消息按此锚点保留'
                  : '切换后重建角色态事实层，超锚点旧对话将被清空'
              }}
            </li>
          </ul>
        </div>
      </div>

      <div class="cc-hint">
        💡 为什么切换锚点要清空旧对话？防止旧对话中已经聊到过的后文信息残留在上下文中，导致时间边界（B-1）破功。
      </div>
    </div>
  </el-drawer>
</template>

<style scoped>
.cc-dw-content {
  padding-bottom: 16px;
}

.cc-sec-t {
  font-size: 12px;
  font-weight: 700;
  color: var(--text-primary);
  margin: 16px 0 10px;
  padding-left: 9px;
  border-left: 3px solid #f59e0b;
}

.anchor-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.anchor-card {
  border-radius: 9px;
  padding: 11px 12px;
  border: 1px solid var(--border-color);
  background: var(--bg-primary);
  cursor: pointer;
  transition: all 0.16s ease;
}

.anchor-card:hover {
  border-color: rgba(139, 92, 246, 0.55);
}

.anchor-card.active {
  background: rgba(16, 185, 129, 0.08);
  border-color: rgba(16, 185, 129, 0.4);
}

.anchor-card.disabled {
  opacity: 0.6;
  pointer-events: none;
}

.anchor-card h5 {
  font-size: 12px;
  font-weight: 700;
  color: var(--text-primary);
  margin: 0 0 6px;
}

.anchor-card.active h5 {
  color: #6ee7b7;
}

.anchor-card ul {
  list-style: none;
  padding: 0;
  margin: 0;
  font-size: 10.5px;
  color: var(--text-secondary);
  line-height: 1.75;
}

.anchor-card li::before {
  content: '· ';
  color: var(--text-muted);
}

.cc-hint {
  font-size: 10.5px;
  color: #a78bfa;
  background: rgba(139, 92, 246, 0.1);
  border: 1px solid rgba(139, 92, 246, 0.25);
  border-radius: 8px;
  padding: 9px 11px;
  margin-top: 14px;
  line-height: 1.6;
}
</style>

