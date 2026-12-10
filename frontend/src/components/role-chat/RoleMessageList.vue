<script setup>
import { nextTick, ref, watch } from 'vue'
import { isImageAvatar } from '../../utils/avatar'

const props = defineProps({
  messages: {
    type: Array,
    default: () => []
  },
  characterAvatar: {
    type: String,
    default: '🎭'
  },
  characterName: {
    type: String,
    default: '角色'
  },
  streaming: {
    type: Boolean,
    default: false
  }
})

const msgBoxRef = ref(null)

const scrollToBottom = async () => {
  await nextTick()
  if (msgBoxRef.value) {
    msgBoxRef.value.scrollTop = msgBoxRef.value.scrollHeight
  }
}

watch(
  () => [props.messages.length, props.messages[props.messages.length - 1]?.content],
  () => {
    scrollToBottom()
  }
)

const getRoleTagLabel = (tag) => {
  const name = props.characterName || '角色'
  if (tag === 'static') return `${name} · 引导`
  if (tag === 'fallback') return `${name} · 基于设定演绎`
  if (tag === 'error') return '系统 · 调用提示'
  return `${name}`
}

defineExpose({ scrollToBottom })
</script>

<template>
  <div ref="msgBoxRef" class="cc-msgs">
    <template v-for="(m, idx) in messages" :key="m.id || idx">
      <div v-if="m.sender === 'sys'" class="cc-day">
        {{ m.content }}
      </div>

      <div v-else-if="m.sender === 'user'" class="cc-msg mine">
        <div class="cc-msg-av">我</div>
        <div class="cc-bubble">{{ m.content }}</div>
      </div>

      <div v-else class="cc-msg role">
        <div class="cc-msg-av">
          <img v-if="isImageAvatar(characterAvatar)" :src="characterAvatar" class="cc-av-img" />
          <span v-else>{{ characterAvatar }}</span>
        </div>
        <div class="cc-msg-body">
          <div class="cc-msg-tag" :class="{ error: m.tag === 'error' }">
            <span class="dot"></span>
            <span>{{ getRoleTagLabel(m.tag) }}</span>
          </div>
          <div class="cc-bubble" :class="{ 'is-error': m.tag === 'error' }">
            <span v-if="!m.content && streaming" class="cc-typing">正在思索…</span>
            <span v-else>{{ m.content }}</span>
          </div>
        </div>
      </div>
    </template>
  </div>
</template>

<style scoped>
.cc-msgs {
  flex: 1;
  overflow-y: auto;
  padding: 20px 22px;
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.cc-day {
  text-align: center;
  font-size: 10.5px;
  color: var(--text-muted);
  margin: 2px 0;
}

.cc-msg {
  display: flex;
  gap: 9px;
  max-width: 78%;
}

.cc-msg.mine {
  align-self: flex-end;
  flex-direction: row-reverse;
}

.cc-msg-av {
  width: 31px;
  height: 31px;
  flex: none;
  border-radius: 10px;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 14px;
  font-weight: 700;
  color: #fff;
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

.cc-msg.mine .cc-msg-av {
  font-size: 12px;
  background: linear-gradient(135deg, #1d4ed8, #3b82f6);
  border-color: rgba(96, 165, 250, 0.35);
}

.cc-msg-body {
  min-width: 0;
}

.cc-msg-tag {
  font-size: 9.5px;
  color: #a78bfa;
  margin-bottom: 4px;
  display: flex;
  align-items: center;
  gap: 5px;
}

.cc-msg-tag .dot {
  width: 5px;
  height: 5px;
  border-radius: 50%;
  background: #a78bfa;
}

.cc-msg-tag.error {
  color: #fca5a5;
}

.cc-msg-tag.error .dot {
  background: #ef4444;
}

.cc-bubble {
  padding: 10px 13px;
  border-radius: 12px;
  font-size: 12.5px;
  line-height: 1.75;
  background: var(--bg-secondary);
  border: 1px solid var(--border-color);
  color: var(--text-primary);
  white-space: pre-wrap;
  word-break: break-word;
}

.cc-msg.role .cc-bubble {
  border-top-left-radius: 3px;
}

.cc-msg.mine .cc-bubble {
  border-top-right-radius: 3px;
  background: linear-gradient(135deg, #3b82f6, #2563eb);
  border-color: rgba(96, 165, 250, 0.3);
  color: #fff;
}

.cc-bubble.is-error {
  border-color: rgba(239, 68, 68, 0.45);
  background: rgba(127, 29, 29, 0.25);
  color: #fecaca;
}

.cc-typing {
  color: var(--text-muted);
  font-style: italic;
}
</style>

