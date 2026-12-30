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

const ACCEPTANCE_LIST = [
  { code: 'AC-01', text: '产品定位清晰：仅改写章节为纯文本分镜提示词，不生成视频/图片/音频。' },
  { code: 'AC-02', text: '忠实原文防剧透：严禁注入 works.outline 与后续章节，不编造情节。' },
  { code: 'AC-03', text: '外貌与场景一致锚：自动提取启用角色卡与场景素材，在各镜头逐字复用。' },
  { code: 'AC-04', text: '一镜一块完整 9 字段：景别、时长、画面、运镜、正向、负向、锚点、旁白、音效。' },
  { code: 'AC-05', text: '支持时长档位、镜头数（1~30）、单镜时长规格、视觉基调、锚点开关与模型切换。' },
  { code: 'AC-06', text: '空章节拦截：chapters.content 为空时拒绝生成并引导前往创作工作台。' },
  { code: 'AC-07', text: '单镜独立复制、单镜在线编辑落库、一键复制全部与导出 .md 文件。' },
  { code: 'AC-08', text: '流式生成实时输出，支持中途停止，失败时明确报错且不伪造分镜结果。' },
  { code: 'AC-09', text: '独立 video_prompt_scripts 表持久化，支持章节删除级联清理。' },
  { code: 'AC-10', text: '全链路零金额约束，Token 与耗时三态埋点归因至运营监控中心。' }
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
        <div class="vp-drawer-title">📜 核心 System Prompt · 实时预览</div>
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
          <span>🔒 本次注入的一致性锚与隔离规则</span>
          <el-tag size="small" type="warning" effect="plain">已隔离 works.outline</el-tag>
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

      <!-- 2. System Prompt 全文 -->
      <section class="vp-sec">
        <div class="vp-sec-title">
          <span>🧠 实际送入模型的 System Prompt（§7.2）</span>
          <el-button
            size="small"
            type="primary"
            plain
            :disabled="!systemPrompt"
            @click="emit('copy-prompt', systemPrompt)"
          >
            📋 复制提示词
          </el-button>
        </div>
        <div v-if="loading" class="vp-loading">正在根据当前参数实时组装提示词…</div>
        <pre v-else class="vp-prompt-pre">{{ systemPrompt || '请先在左侧选择一个章节' }}</pre>
      </section>

      <!-- 3. 验收标准清单 -->
      <section class="vp-sec">
        <div class="vp-sec-title">
          <span>✅ 第 1 期验收清单（AC-01 ~ AC-10）</span>
        </div>
        <ul class="vp-ac-list">
          <li v-for="item in ACCEPTANCE_LIST" :key="item.code">
            <span class="ac-code">{{ item.code }}</span>
            <span>{{ item.text }}</span>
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

.ac-code {
  font-family: "Fira Code", Consolas, monospace;
  font-size: 10.5px;
  font-weight: 700;
  color: #4ade80;
  background: rgba(16, 185, 129, 0.14);
  border: 1px solid rgba(16, 185, 129, 0.3);
  border-radius: 5px;
  padding: 1px 6px;
  flex: none;
}
</style>

