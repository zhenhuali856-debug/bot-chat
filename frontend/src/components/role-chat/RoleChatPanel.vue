<script setup>
import { ref } from 'vue'
import {
  ElButton,
  ElInput,
  ElOption,
  ElSelect,
  ElTooltip
} from '../../plugins/element'
import RoleMessageList from './RoleMessageList.vue'
import { isImageAvatar } from '../../utils/avatar'

const props = defineProps({
  character: {
    type: Object,
    default: null
  },
  anchor: {
    type: Object,
    default: () => ({ anchor_title: '目前为止', chapters: [] })
  },
  messages: {
    type: Array,
    default: () => []
  },
  models: {
    type: Array,
    default: () => []
  },
  selectedModel: {
    type: String,
    default: ''
  },
  streaming: {
    type: Boolean,
    default: false
  },
  hasAnyContacts: {
    type: Boolean,
    default: true
  },
  seeding: {
    type: Boolean,
    default: false
  }
})

const emit = defineEmits([
  'update:selectedModel',
  'send',
  'stop',
  'clear',
  'open-profile',
  'open-prompt',
  'open-anchor',
  'seed-demo',
  'go-workspace'
])

const inputText = ref('')

const QUICK_QUESTIONS = [
  '那晚你在想什么？',
  '后来怎么样了？',
  '你是不是一本书里的人物？',
  '别人背地里是怎么谋划的？'
]

const handleSend = () => {
  if (props.streaming) return
  const text = inputText.value.trim()
  if (!text) return
  inputText.value = ''
  emit('send', text)
}

const handleQuickAsk = (q) => {
  if (props.streaming) return
  emit('send', q)
}
</script>

<template>
  <main class="cc-chat">
    <!-- 未选中角色空态 -->
    <div v-if="!character" class="cc-empty">
      <div class="ce-ic">🎭</div>
      <div class="ce-t">从左侧选一个角色，开始对话</div>
      <div class="ce-d">
        比如点「曹操」，问他火烧赤壁那晚在想什么。角色会以第一人称、亲历者视角回答——这是本功能与普通聊天机器人核心的不同。
      </div>
      <div v-if="!hasAnyContacts" class="ce-actions">
        <el-button type="primary" :loading="seeding" @click="emit('seed-demo')">
          ✨ 一键载入《三国演义》曹操示例体验
        </el-button>
        <el-button plain @click="emit('go-workspace')">
          前往创作工作台创建角色
        </el-button>
      </div>
    </div>

    <!-- 已选中角色一对一对话面板 -->
    <div v-else class="cc-chat-inner">
      <!-- 1. 顶部栏 -->
      <header class="cc-chat-hd">
        <div class="cc-hd-av">
          <img v-if="isImageAvatar(character.avatar)" :src="character.avatar" class="cc-av-img" />
          <span v-else>{{ character.avatar }}</span>
        </div>
        <div class="cc-hd-info">
          <div class="cc-hd-name">
            <span>{{ character.name }}</span>
            <span class="cc-hd-badge">角色智能体</span>
            <span class="cc-hd-disclaimer" title="依据本作设定的人物演绎，非史实陈述">
              人物演绎 · 非史实
            </span>
            <el-tooltip
              v-if="character.is_sparse"
              content="该角色卡尚未填写完整的性格或说话风格，补全后对话会更鲜明（§7.5）"
              placement="bottom"
            >
              <span class="cc-hd-sparse">⚠️ 资料较少</span>
            </el-tooltip>
          </div>
          <div class="cc-hd-sub">
            《{{ character.work_title }}》 · {{ character.role_type }} · 亲历者视角
          </div>
        </div>

        <div class="cc-hd-acts">
          <el-select
            v-if="models.length > 0"
            :model-value="selectedModel"
            size="small"
            style="width: 175px"
            placeholder="选择对话模型"
            @update:model-value="emit('update:selectedModel', $event)"
          >
            <el-option
              v-for="m in models"
              :key="m.id"
              :label="m.name || m.id"
              :value="m.id"
            />
          </el-select>

          <button type="button" class="cc-iconbtn violet" @click="emit('open-profile')">
            👤 角色资料
          </button>
          <button type="button" class="cc-iconbtn" @click="emit('open-prompt')">
            📜 查看提示词
          </button>
          <button
            type="button"
            class="cc-iconbtn"
            :disabled="streaming"
            @click="emit('clear')"
          >
            清空
          </button>
        </div>
      </header>

      <!-- 2. 认知锚点提示条 -->
      <div class="cc-anchor-strip">
        <span class="anchor-ic">⚓</span>
        <span>
          当前认知锚点：<b>{{ anchor?.anchor_title || '目前为止' }}</b> —— 他只知道这一刻及之前的事
        </span>
        <button type="button" class="cc-anchor-switch" @click="emit('open-anchor')">
          切换锚点 ▾
        </button>
      </div>

      <!-- 3. 消息气泡流组件 -->
      <RoleMessageList
        :messages="messages"
        :character-avatar="character.avatar"
        :character-name="character.name"
        :streaming="streaming"
      />

      <!-- 4. 快捷试探提问栏 -->
      <div class="cc-quick">
        <span class="cc-quick-lb">试试问：</span>
        <button
          v-for="q in QUICK_QUESTIONS"
          :key="q"
          type="button"
          class="cc-qbtn"
          :disabled="streaming"
          @click="handleQuickAsk(q)"
        >
          {{ q }}
        </button>
      </div>

      <!-- 5. 底部输入框 -->
      <div class="cc-input">
        <el-input
          v-model="inputText"
          :disabled="streaming"
          placeholder="以你此刻的身份，问他一句话…（Enter 发送）"
          @keydown.enter.exact.prevent="handleSend"
        />
        <button
          v-if="streaming"
          type="button"
          class="cc-send stop"
          @click="emit('stop')"
        >
          停止
        </button>
        <button
          v-else
          type="button"
          class="cc-send"
          :disabled="!inputText.trim()"
          @click="handleSend"
        >
          发送
        </button>
      </div>
    </div>
  </main>
</template>

<style scoped>
.cc-chat {
  flex: 1;
  display: flex;
  flex-direction: column;
  min-width: 0;
  background: var(--bg-primary);
}

.cc-chat-inner {
  display: flex;
  flex-direction: column;
  width: 100%;
  height: 100%;
}

.cc-chat-hd {
  min-height: 60px;
  flex: none;
  display: flex;
  align-items: center;
  gap: 11px;
  padding: 8px 18px;
  border-bottom: 1px solid var(--border-color);
  background: var(--bg-secondary);
  flex-wrap: wrap;
}

.cc-hd-av {
  width: 36px;
  height: 36px;
  border-radius: 11px;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 18px;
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

.cc-hd-info {
  flex: 1;
  min-width: 180px;
}

.cc-hd-name {
  font-size: 14px;
  font-weight: 700;
  color: var(--text-primary);
  display: flex;
  align-items: center;
  gap: 7px;
  flex-wrap: wrap;
}

.cc-hd-badge {
  font-size: 9.5px;
  font-weight: 600;
  padding: 2px 7px;
  border-radius: 99px;
  background: rgba(139, 92, 246, 0.16);
  color: #c4b5fd;
  border: 1px solid rgba(139, 92, 246, 0.3);
}

.cc-hd-disclaimer {
  font-size: 9.5px;
  font-weight: 500;
  padding: 2px 7px;
  border-radius: 99px;
  background: rgba(148, 163, 184, 0.12);
  color: var(--text-muted);
  border: 1px solid var(--border-color);
}

.cc-hd-sparse {
  font-size: 9.5px;
  font-weight: 600;
  padding: 2px 7px;
  border-radius: 99px;
  background: rgba(245, 158, 11, 0.14);
  color: #fbbf24;
  border: 1px solid rgba(245, 158, 11, 0.3);
  cursor: help;
}

.cc-hd-sub {
  font-size: 10.5px;
  color: var(--text-muted);
  margin-top: 3px;
}

.cc-hd-acts {
  display: flex;
  align-items: center;
  gap: 7px;
  flex-wrap: wrap;
}

.cc-iconbtn {
  padding: 6px 11px;
  border-radius: 7px;
  font-size: 11px;
  font-weight: 600;
  border: 1px solid var(--border-color);
  background: var(--bg-primary);
  color: var(--text-secondary);
  cursor: pointer;
  transition: all 0.15s ease;
  white-space: nowrap;
}

.cc-iconbtn:hover:not(:disabled) {
  border-color: #8b5cf6;
  color: #c4b5fd;
}

.cc-iconbtn:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.cc-iconbtn.violet {
  color: #c4b5fd;
  border-color: rgba(139, 92, 246, 0.4);
  background: rgba(139, 92, 246, 0.1);
}

.cc-anchor-strip {
  flex: none;
  display: flex;
  align-items: center;
  gap: 9px;
  padding: 8px 18px;
  background: linear-gradient(90deg, rgba(245, 158, 11, 0.09), rgba(139, 92, 246, 0.05));
  border-bottom: 1px solid var(--border-color);
  font-size: 11px;
  color: var(--text-secondary);
}

.anchor-ic {
  font-size: 13px;
}

.cc-anchor-strip b {
  color: #fbbf24;
}

.cc-anchor-switch {
  margin-left: auto;
  font-size: 10.5px;
  padding: 3px 9px;
  border-radius: 6px;
  border: 1px solid rgba(245, 158, 11, 0.35);
  color: #fbbf24;
  background: rgba(245, 158, 11, 0.08);
  cursor: pointer;
  transition: background 0.15s ease;
}

.cc-anchor-switch:hover {
  background: rgba(245, 158, 11, 0.16);
}

.cc-quick {
  flex: none;
  display: flex;
  gap: 7px;
  padding: 9px 18px;
  flex-wrap: wrap;
  border-top: 1px solid var(--border-color);
  background: var(--bg-secondary);
}

.cc-quick-lb {
  font-size: 10.5px;
  color: var(--text-muted);
  align-self: center;
  margin-right: 2px;
}

.cc-qbtn {
  font-size: 10.5px;
  padding: 5px 10px;
  border-radius: 99px;
  border: 1px solid rgba(139, 92, 246, 0.3);
  color: #c4b5fd;
  background: rgba(139, 92, 246, 0.08);
  cursor: pointer;
  transition: all 0.15s ease;
}

.cc-qbtn:hover:not(:disabled) {
  background: rgba(139, 92, 246, 0.2);
  border-color: #8b5cf6;
}

.cc-qbtn:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.cc-input {
  flex: none;
  display: flex;
  gap: 9px;
  padding: 12px 18px;
  border-top: 1px solid var(--border-color);
  background: var(--bg-secondary);
}

.cc-send {
  padding: 0 20px;
  border-radius: 9px;
  background: var(--accent-gradient, linear-gradient(135deg, #3b82f6, #8b5cf6));
  color: #fff;
  font-size: 12.5px;
  font-weight: 600;
  border: none;
  cursor: pointer;
  transition: all 0.16s ease;
  white-space: nowrap;
}

.cc-send:hover:not(:disabled) {
  box-shadow: 0 3px 12px rgba(139, 92, 246, 0.35);
}

.cc-send:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.cc-send.stop {
  background: linear-gradient(135deg, #ef4444, #dc2626);
}

.cc-empty {
  flex: 1;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-direction: column;
  gap: 12px;
  color: var(--text-muted);
  padding: 24px;
}

.ce-ic {
  font-size: 48px;
  opacity: 0.55;
}

.ce-t {
  font-size: 14px;
  font-weight: 600;
  color: var(--text-secondary);
}

.ce-d {
  font-size: 12px;
  max-width: 360px;
  text-align: center;
  line-height: 1.75;
}

.ce-actions {
  margin-top: 8px;
  display: flex;
  gap: 10px;
  flex-wrap: wrap;
}
</style>
