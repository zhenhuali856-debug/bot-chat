<script setup>
import { ElButton, ElDrawer, ElTag } from '../../plugins/element'

defineProps({
  visible: {
    type: Boolean,
    default: false
  },
  loading: {
    type: Boolean,
    default: false
  },
  chapterTitle: {
    type: String,
    default: ''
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
  systemPrompt: {
    type: String,
    default: ''
  },
  truncated: {
    type: Boolean,
    default: false
  },
  contentLength: {
    type: Number,
    default: 0
  },
  includedLength: {
    type: Number,
    default: 10000
  },
  charAnchors: {
    type: Array,
    default: () => []
  },
  matAnchors: {
    type: Array,
    default: () => []
  }
})

const emit = defineEmits(['update:visible', 'copy-prompt'])

const GUIDE_LIST = [
  { icon: '🎬', title: '纯文本分镜提示词', text: '专注把章节改写为可直接粘贴到可灵、即梦、Sora、Runway 的分镜提示词，不直接出视频或图片。' },
  { icon: '🛡️', title: '忠实原文绝不剧透', text: '只读取当前章节正文与作品背景，严禁读取作品大纲与后续章节，不凭空编造剧情。' },
  { icon: '👤', title: '角色与场景外观统一', text: '自动抽取本章出场角色卡与场景素材作为固定锚点，在每个镜头中逐字复用，防止人物画风跳变。' },
  { icon: '🎞️', title: '连贯拆镜便于首尾帧衔接', text: '按时间顺序与景别递进拆镜，光线色调与动作方向前后连贯，支持单镜微调保存与独立复制。' },
  { icon: '📦', title: '灵活导出与复用', text: '支持自定义 1~30 镜与单镜时长，既可逐镜复制粘贴，也可一键复制全部或导出为 Markdown 文档。' }
]
</script>

<template>
  <el-drawer
    :model-value="visible"
    size="500px"
    append-to-body
    class="cc-el-drawer"
    @update:model-value="emit('update:visible', $event)"
  >
    <template #header>
      <div class="vp-drawer-hd">
        <div class="vp-drawer-title">📜 提示词与注入设定预览</div>
        <div class="vp-drawer-sub">
          <span v-if="chapterTitle">{{ chapterTitle }}</span>
          <el-tag size="small" type="info" effect="plain">{{ shotCount }} 镜</el-tag>
          <el-tag size="small" type="warning" effect="plain">单镜 {{ shotDuration }}</el-tag>
          <el-tag size="small" type="success" effect="plain">{{ videoStyle }}</el-tag>
        </div>
      </div>
    </template>

    <div class="vp-drawer-body">
      <!-- 1. 一致性锚注入概览 -->
      <section class="vp-sec">
        <div class="vp-sec-title">
          <span>🔒 本次注入的一致性锚与防剧透隔离</span>
          <el-tag size="small" type="warning" effect="plain">已隔离作品大纲与后文</el-tag>
        </div>

        <div v-if="truncated" class="vp-trunc-tip">
          ✂️ 本章正文共 {{ contentLength.toLocaleString() }} 字，当前已截取前 {{ includedLength.toLocaleString() }} 字送入模型。
        </div>

        <div class="vp-anchor-box">
          <div class="vp-anchor-group">
            <div class="vp-ag-hd">👤 人物设定锚点（{{ charAnchors.length }}）</div>
            <ul v-if="charAnchors.length > 0" class="vp-ag-list">
              <li v-for="c in charAnchors" :key="c.name">
                <b>{{ c.name }}</b>：{{ c.desc }}
              </li>
            </ul>
            <div v-else class="vp-ag-empty">未注入角色卡（按本章正文描写，禁止自造外貌）</div>
          </div>

          <div class="vp-anchor-group">
            <div class="vp-ag-hd">🏔️ 场景与道具素材锚点（{{ matAnchors.length }}）</div>
            <ul v-if="matAnchors.length > 0" class="vp-ag-list">
              <li v-for="m in matAnchors" :key="m.title">
                <b>{{ m.title }}</b>：{{ m.content }}
              </li>
            </ul>
            <div v-else class="vp-ag-empty">未注入补充素材</div>
          </div>
        </div>
      </section>

      <!-- 2. 实际发送给 AI 的完整指令 -->
      <section class="vp-sec">
        <div class="vp-sec-title">
          <span>🧠 实际送入 AI 的完整分镜指令</span>
          <el-button
            size="small"
            type="primary"
            plain
            :disabled="!systemPrompt"
            @click="emit('copy-prompt', systemPrompt)"
          >
            📋 复制指令
          </el-button>
        </div>
        <div v-if="loading" class="vp-loading">正在根据当前参数实时组装指令…</div>
        <pre v-else class="vp-prompt-pre">{{ systemPrompt || '请先在左侧选择一个章节' }}</pre>
      </section>

      <!-- 3. 功能说明与防崩坏保障 -->
      <section class="vp-sec">
        <div class="vp-sec-title">
          <span>💡 使用说明与生成保障</span>
        </div>
        <ul class="vp-ac-list">
          <li v-for="item in GUIDE_LIST" :key="item.title">
            <span class="guide-ic">{{ item.icon }}</span>
            <div class="guide-body">
              <b>{{ item.title }}</b>
              <p>{{ item.text }}</p>
            </div>
          </li>
        </ul>
      </section>
    </div>
  </el-drawer>
</template>

<style scoped>
.vp-drawer-hd {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.vp-drawer-title {
  font-size: 15px;
  font-weight: 700;
  color: var(--text-primary);
}

.vp-drawer-sub {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 12px;
  color: var(--text-muted);
  flex-wrap: wrap;
}

.vp-drawer-body {
  display: flex;
  flex-direction: column;
  gap: 18px;
  padding-bottom: 16px;
}

.vp-sec-title {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  font-size: 12.5px;
  font-weight: 700;
  color: var(--text-primary);
  margin-bottom: 8px;
}

.vp-anchor-box {
  background: var(--bg-primary);
  border: 1px solid var(--border-color);
  border-radius: 10px;
  padding: 10px 12px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.vp-ag-hd {
  font-size: 11.5px;
  font-weight: 600;
  color: #c4b5fd;
  margin-bottom: 4px;
}

.vp-ag-list {
  margin: 0;
  padding-left: 16px;
  font-size: 11.5px;
  color: var(--text-secondary);
  line-height: 1.65;
}

.vp-ag-list b {
  color: #fcd34d;
}

.vp-ag-empty {
  font-size: 11px;
  color: var(--text-muted);
  font-style: italic;
}

.vp-loading {
  font-size: 12px;
  color: var(--text-muted);
  padding: 16px;
  text-align: center;
}

.vp-prompt-pre {
  margin: 0;
  background: var(--bg-primary);
  border: 1px solid var(--border-color);
  border-radius: 10px;
  padding: 12px 14px;
  font-family: "Fira Code", Consolas, monospace;
  font-size: 11.5px;
  line-height: 1.72;
  color: #cbd5e1;
  white-space: pre-wrap;
  word-break: break-word;
  max-height: 360px;
  overflow-y: auto;
}

.vp-ac-list {
  margin: 0;
  padding: 0;
  list-style: none;
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.vp-ac-list li {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  font-size: 11.5px;
  line-height: 1.55;
  color: var(--text-secondary);
  background: var(--bg-primary);
  border: 1px solid var(--border-color);
  border-radius: 8px;
  padding: 7px 10px;
}

.vp-trunc-tip {
  font-size: 11.5px;
  color: #fcd34d;
  background: rgba(245, 158, 11, 0.1);
  border: 1px solid rgba(245, 158, 11, 0.3);
  border-radius: 8px;
  padding: 7px 10px;
  margin-bottom: 8px;
}

.guide-ic {
  font-size: 14px;
  flex: none;
  margin-top: 1px;
}

.guide-body {
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.guide-body b {
  font-size: 12px;
  color: var(--text-primary);
}

.guide-body p {
  margin: 0;
  font-size: 11px;
  color: var(--text-secondary);
  line-height: 1.55;
}
</style>

