<script setup lang="ts">
import { ref, watch } from "vue"

interface Props {
  visible: boolean
  title?: string
  message?: string
  type?: "warning" | "info" | "error" | "success"
  confirmText?: string
  cancelText?: string
  showCancel?: boolean
  pending?: boolean
}

interface Emits {
  (e: "update:visible", value: boolean): void
  (e: "confirm"): void
  (e: "cancel"): void
}

const props = withDefaults(defineProps<Props>(), {
  title: "提示",
  message: "",
  type: "warning",
  confirmText: "确定",
  cancelText: "取消",
  showCancel: true,
  pending: false
})

const emit = defineEmits<Emits>()

const dialogVisible = ref(false)

watch(() => props.visible, (val) => {
  dialogVisible.value = val
})

watch(dialogVisible, (val) => {
  emit("update:visible", val)
})

function handleConfirm() {
  if (props.pending) return
  emit("confirm")
  dialogVisible.value = false
}

function handleCancel() {
  if (props.pending) return
  emit("cancel")
  dialogVisible.value = false
}
</script>

<template>
  <Teleport to="body">
    <div v-if="dialogVisible" class="confirm-backdrop">
      <div class="confirm-dialog" :class="type">
        <div class="confirm-header">
          <span class="confirm-title">{{ title }}</span>
        </div>
        <div class="confirm-body">
          <p>{{ message }}</p>
        </div>
        <div class="confirm-footer">
          <button v-if="showCancel" class="btn-cancel" :disabled="pending" @click="handleCancel">
            {{ cancelText }}
          </button>
          <button class="btn-confirm" :class="type" :disabled="pending" @click="handleConfirm">
            {{ confirmText }}
          </button>
        </div>
      </div>
    </div>
  </Teleport>
</template>

<style>
.confirm-backdrop {
  position: fixed;
  top: 0;
  left: 0;
  right: 0;
  bottom: 0;
  background: rgba(0, 0, 0, 0.5);
  display: flex;
  justify-content: center;
  align-items: center;
  z-index: 9999;
}

.confirm-dialog {
  background: #fff;
  border-radius: 8px;
  width: 420px;
  max-width: 90vw;
  box-shadow: 0 12px 40px rgba(0, 0, 0, 0.15);
}

.confirm-header {
  padding: 20px 24px 0;
}

.confirm-title {
  font-size: 18px;
  font-weight: 600;
  color: #303133;
}

.confirm-body {
  padding: 16px 24px 24px;
}

.confirm-body p {
  margin: 0;
  font-size: 14px;
  color: #606266;
  line-height: 1.6;
}

.confirm-footer {
  padding: 0 24px 20px;
  display: flex;
  justify-content: flex-end;
  gap: 12px;
}

.btn-cancel {
  padding: 8px 20px;
  border: 1px solid #dcdfe6;
  border-radius: 6px;
  background: #fff;
  color: #606266;
  font-size: 14px;
  cursor: pointer;
}

.btn-cancel:hover {
  background: #f5f7fa;
  border-color: #c6e2ff;
  color: #409eff;
}

.btn-cancel:disabled,
.btn-confirm:disabled {
  cursor: not-allowed;
  opacity: 0.68;
}

.btn-confirm {
  padding: 8px 20px;
  border: none;
  border-radius: 6px;
  font-size: 14px;
  color: #fff;
  cursor: pointer;
}

.btn-confirm.warning {
  background: #e6a23c;
}

.btn-confirm.warning:hover {
  background: #cf9236;
}

.btn-confirm.error {
  background: #f56c6c;
}

.btn-confirm.error:hover {
  background: #dd6161;
}

.btn-confirm.info {
  background: #409eff;
}

.btn-confirm.info:hover {
  background: #66b1ff;
}

.btn-confirm.success {
  background: #67c23a;
}

.btn-confirm.success:hover {
  background: #85ce61;
}
</style>
