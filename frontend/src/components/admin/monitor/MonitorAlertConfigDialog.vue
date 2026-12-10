<script setup>
import { reactive, watch } from 'vue'
import {
  ElAlert,
  ElButton,
  ElDialog,
  ElForm,
  ElFormItem,
  ElInputNumber
} from '../../../plugins/element'

const props = defineProps({
  visible: {
    type: Boolean,
    default: false
  },
  loading: {
    type: Boolean,
    default: false
  },
  config: {
    type: Object,
    default: () => ({ error_rate: 5.0, duration_ms: 8000 })
  }
})

const emit = defineEmits(['update:visible', 'save'])

const form = reactive({
  error_rate: 5.0,
  duration_ms: 8000
})

watch(
  () => props.visible,
  (val) => {
    if (val && props.config) {
      form.error_rate = Number(props.config.error_rate ?? 5.0)
      form.duration_ms = Number(props.config.duration_ms ?? 8000)
    }
  }
)

const handleClose = () => {
  emit('update:visible', false)
}

const handleSave = () => {
  emit('save', {
    error_rate: Number(form.error_rate),
    duration_ms: Number(form.duration_ms)
  })
}
</script>

<template>
  <el-dialog
    :model-value="visible"
    title="⚙️ 告警阈值配置（全站）"
    width="460px"
    class="custom-admin-dialog"
    destroy-on-close
    @close="handleClose"
  >
    <el-form label-position="top" class="thr-form">
      <el-form-item label="错误率告警阈值（%）">
        <el-input-number
          v-model="form.error_rate"
          :min="0"
          :max="100"
          :step="0.1"
          :precision="1"
          style="width: 100%"
        />
        <div class="thr-hint">默认 5.0%，范围 0–100%，严格大于阈值触发告警</div>
      </el-form-item>

      <el-form-item label="平均耗时告警阈值（ms）">
        <el-input-number
          v-model="form.duration_ms"
          :min="0"
          :max="120000"
          :step="500"
          style="width: 100%"
        />
        <div class="thr-hint">默认 8000ms（8秒），范围 1000–120000ms（0 表示关闭）</div>
      </el-form-item>

      <el-alert
        type="info"
        :closable="false"
        show-icon
        title="值为 0 表示关闭该指标告警。配置持久化于 bot_settings，保存后即时生效。"
      />
    </el-form>

    <template #footer>
      <el-button @click="handleClose">取消</el-button>
      <el-button type="primary" :loading="loading" @click="handleSave">
        保存配置
      </el-button>
    </template>
  </el-dialog>
</template>

<style scoped>
.thr-form {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.thr-hint {
  font-size: 11px;
  color: var(--text-muted, #64748b);
  margin-top: 4px;
  line-height: 1.4;
}
</style>

