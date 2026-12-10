<script setup>
import { ref } from 'vue'
import {
  ElAlert,
  ElButton,
  ElDialog,
  ElOption,
  ElSelect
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
  totalLogs: {
    type: Number,
    default: 0
  }
})

const emit = defineEmits(['update:visible', 'confirm'])

const retentionDays = ref(90)

const handleClose = () => {
  emit('update:visible', false)
}

const handleConfirm = () => {
  emit('confirm', retentionDays.value)
}
</script>

<template>
  <el-dialog
    :model-value="visible"
    title="🧹 清理过期调用日志"
    width="480px"
    class="custom-admin-dialog"
    destroy-on-close
    @close="handleClose"
  >
    <div class="cleanup-dialog-body">
      <div class="cleanup-info-text">
        当前日志库共 <b class="highlight-num">{{ totalLogs.toLocaleString() }}</b> 条模型调用记录。
        执行清理可释放 SQLite 数据库存储空间并提升检索性能。
      </div>

      <div class="field-row">
        <label class="field-label">保留策略：</label>
        <el-select v-model="retentionDays" style="width: 100%">
          <el-option :value="90" label="保留最近 90 天（推荐默认）" />
          <el-option :value="30" label="保留最近 30 天" />
          <el-option :value="7" label="保留最近 7 天" />
          <el-option :value="0" label="0 = 关闭自动清理（暂不清理）" />
        </el-select>
      </div>

      <el-alert
        type="warning"
        :closable="false"
        show-icon
        style="margin-top: 14px"
      >
        <template #title>
          <span style="font-size: 11px; line-height: 1.5">
            ⚠️ 此操作不可撤销，确认后将物理删除指定天数之前的过期调用流水；每次服务启动前已自动执行 <code>chat_memory.db.bak</code> 备份保护。
          </span>
        </template>
      </el-alert>
    </div>

    <template #footer>
      <div class="dialog-footer">
        <el-button @click="handleClose">取消</el-button>
        <el-button
          type="danger"
          :loading="loading"
          @click="handleConfirm"
        >
          确认清理
        </el-button>
      </div>
    </template>
  </el-dialog>
</template>

<style scoped>
.cleanup-dialog-body {
  display: flex;
  flex-direction: column;
  gap: 12px;
  font-size: 13px;
  color: var(--text-secondary, #cbd5e1);
}

.cleanup-info-text {
  line-height: 1.6;
}

.highlight-num {
  color: var(--text-primary, #f8fafc);
  font-weight: 700;
}

.field-row {
  display: flex;
  flex-direction: column;
  gap: 6px;
  margin-top: 4px;
}

.field-label {
  font-size: 12px;
  font-weight: 600;
  color: var(--text-primary, #f8fafc);
}

.dialog-footer {
  display: flex;
  justify-content: flex-end;
  gap: 10px;
}
</style>

