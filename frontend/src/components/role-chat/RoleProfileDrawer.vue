<script setup>
import { computed } from 'vue'
import { ElDrawer } from '../../plugins/element'

const props = defineProps({
  visible: {
    type: Boolean,
    default: false
  },
  character: {
    type: Object,
    default: () => ({})
  },
  factLayer: {
    type: String,
    default: ''
  }
})

const emit = defineEmits(['update:visible'])

const fields = computed(() => {
  const c = props.character || {}
  return [
    { label: '姓名', val: c.name, dim: !c.name },
    { label: '身份定位', val: c.role_type, dim: !c.role_type },
    { label: '性格特征 · traits', val: c.traits, dim: !c.traits },
    { label: '说话风格 · speech_style', val: c.speech_style, dim: !c.speech_style },
    { label: '身世背景 · background', val: c.background, dim: !c.background },
    { label: '人物关系 · relationships', val: c.relationships, dim: !c.relationships },
    { label: '外貌 · appearance', val: c.appearance, dim: !c.appearance },
    { label: '备注 · notes', val: c.notes, dim: !c.notes }
  ]
})
</script>

<template>
  <el-drawer
    :model-value="visible"
    :title="`👤 角色资料 · ${character?.name || ''}`"
    size="460px"
    append-to-body
    class="cc-el-drawer"
    @close="emit('update:visible', false)"
  >
    <div class="cc-dw-content">
      <div class="cc-sec-t">基础人格（来自 characters 角色卡 · 只读）</div>
      <div v-for="f in fields" :key="f.label" class="cc-field">
        <div class="cc-field-lb">{{ f.label }}</div>
        <div class="cc-field-val" :class="{ dim: f.dim }">
          {{ f.dim ? '（未详述，依背景谨慎推断）' : f.val }}
        </div>
      </div>

      <div class="cc-sec-t">注入 vs 明确不注入（§3.4 / §7.1）</div>
      <div class="cc-inject-grid">
        <div class="cc-inj yes">
          <h5>✓ 会注入角色态上下文</h5>
          <ul>
            <li>本角色人格定义（角色卡字段）</li>
            <li>锚点前与本角色相关的事实层</li>
            <li>三条边界规则 + 输出契约</li>
          </ul>
        </div>
        <div class="cc-inj no">
          <h5>✗ 明确不注入（防全知破功）</h5>
          <ul>
            <li>体裁 genre / 简介 / 大纲</li>
            <li>其他角色卡（上限 8 个）</li>
            <li>续写指引 / 创作教练人设</li>
          </ul>
        </div>
      </div>

      <div class="cc-sec-t">事实层 · 不可篡改（锚点前相关剧情切片）</div>
      <div class="cc-fact">{{ factLayer || '到此刻为止，尚无可确认的既往经历。' }}</div>

      <div class="cc-sec-t">三条不可让渡的边界</div>
      <div class="cc-boundary">
        <b>B-1 时间边界</b>
        <p>
          只活到认知锚点那一刻。
          <span class="bad-ex">反例：赤壁时说「后来我败走华容道」</span>
        </p>
      </div>
      <div class="cc-boundary">
        <b>B-2 信息边界</b>
        <p>
          只知道「我」在场/听闻/亲想的事。
          <span class="bad-ex">反例：说出周瑜帐中未通报的部署</span>
        </p>
      </div>
      <div class="cc-boundary">
        <b>B-3 元认知边界</b>
        <p>
          不知道自己是小说人物、不知道有作者/AI。
          <span class="bad-ex">反例：「根据原著第三十八回……」</span>
        </p>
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
  margin: 18px 0 10px;
  padding-left: 9px;
  border-left: 3px solid #8b5cf6;
  display: flex;
  align-items: center;
  gap: 7px;
}

.cc-sec-t:first-child {
  margin-top: 0;
}

.cc-field {
  margin-bottom: 12px;
}

.cc-field-lb {
  font-size: 10.5px;
  color: #a78bfa;
  font-weight: 600;
  margin-bottom: 5px;
}

.cc-field-val {
  font-size: 12px;
  line-height: 1.7;
  color: var(--text-primary);
  background: var(--bg-primary);
  border: 1px solid var(--border-color);
  border-radius: 8px;
  padding: 9px 11px;
  white-space: pre-wrap;
}

.cc-field-val.dim {
  color: var(--text-muted);
  font-style: italic;
}

.cc-inject-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 8px;
}

.cc-inj {
  border-radius: 9px;
  padding: 10px 11px;
  border: 1px solid var(--border-color);
}

.cc-inj.yes {
  background: rgba(16, 185, 129, 0.07);
  border-color: rgba(16, 185, 129, 0.3);
}

.cc-inj.no {
  background: rgba(239, 68, 68, 0.06);
  border-color: rgba(239, 68, 68, 0.25);
}

.cc-inj h5 {
  font-size: 10.5px;
  font-weight: 700;
  margin: 0 0 6px;
}

.cc-inj.yes h5 {
  color: #6ee7b7;
}

.cc-inj.no h5 {
  color: #fca5a5;
}

.cc-inj ul {
  list-style: none;
  padding: 0;
  margin: 0;
  font-size: 10.5px;
  color: var(--text-secondary);
  line-height: 1.8;
}

.cc-inj li::before {
  content: '· ';
  color: var(--text-muted);
}

.cc-fact {
  font-size: 11.5px;
  line-height: 1.75;
  color: #fbbf24;
  background: rgba(245, 158, 11, 0.07);
  border: 1px solid rgba(245, 158, 11, 0.25);
  border-radius: 8px;
  padding: 10px 12px;
  white-space: pre-wrap;
}

.cc-boundary {
  padding: 10px 12px;
  border-radius: 9px;
  background: var(--bg-primary);
  border: 1px solid var(--border-color);
  margin-bottom: 8px;
}

.cc-boundary b {
  font-size: 11.5px;
  color: #c4b5fd;
}

.cc-boundary p {
  font-size: 10.5px;
  color: var(--text-secondary);
  line-height: 1.65;
  margin: 4px 0 0;
}

.cc-boundary .bad-ex {
  color: #fca5a5;
}
</style>

