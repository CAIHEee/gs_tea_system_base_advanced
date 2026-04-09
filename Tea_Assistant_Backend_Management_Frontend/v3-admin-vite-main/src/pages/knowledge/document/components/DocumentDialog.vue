<script setup lang="ts">
import { reactive, ref, watch } from "vue"
import { ElMessage } from "element-plus"
import { importDocumentTextApi } from "@@/apis/knowledge"

interface Props {
  visible: boolean
  type: "create" | "edit"
  id?: string
}

interface Emits {
  (e: "update:visible", value: boolean): void
  (e: "success"): void
}

const props = withDefaults(defineProps<Props>(), {
  type: "create",
  id: undefined
})

const emit = defineEmits<Emits>()

const dialogVisible = ref(false)
const formLoading = ref(false)
const formRef = ref()

const form = reactive({
  text: "",
  source: "",
  replace_all: false
})

const rules = {
  text: [{ required: true, message: "请输入文档内容", trigger: "blur" }]
}

watch(
  () => props.visible,
  (val) => {
    dialogVisible.value = val
    if (val && props.type === "create") {
      resetForm()
    }
  }
)

watch(dialogVisible, (val) => {
  emit("update:visible", val)
})

function resetForm() {
  form.text = ""
  form.source = ""
  form.replace_all = false
  formRef.value?.clearValidate()
}

async function handleSubmit() {
  if (!formRef.value) return

  await formRef.value.validate(async (valid: boolean) => {
    if (!valid) return

    formLoading.value = true
    try {
      await importDocumentTextApi({
        text: form.text,
        source: form.source || undefined,
        replace_all: form.replace_all
      })
      ElMessage.success(form.replace_all ? "文档库已覆盖重建" : "文本导入成功")
      emit("success")
    } catch (error) {
      ElMessage.error(error instanceof Error ? error.message : "文本导入失败")
    } finally {
      formLoading.value = false
    }
  })
}

function handleClose() {
  dialogVisible.value = false
  resetForm()
}
</script>

<template>
  <el-dialog
    v-model="dialogVisible"
    title="文本导入文档"
    width="680px"
    @close="handleClose"
  >
    <el-form
      ref="formRef"
      :model="form"
      :rules="rules"
      label-width="96px"
      :disabled="formLoading"
    >
      <el-form-item label="内容" prop="text">
        <el-input
          v-model="form.text"
          type="textarea"
          :rows="10"
          placeholder="请输入需要写入文档知识库的正文内容"
        />
      </el-form-item>

      <el-form-item label="来源">
        <el-input v-model="form.source" placeholder="可选，例如：运营整理 / 培训资料 / 手工录入" />
      </el-form-item>

      <el-form-item label="全量重建">
        <el-switch v-model="form.replace_all" />
        <span class="option-tip">开启后会清空现有文档库，再仅保留本次导入内容。</span>
      </el-form-item>
    </el-form>

    <template #footer>
      <el-button @click="handleClose">取消</el-button>
      <el-button type="primary" :loading="formLoading" @click="handleSubmit">
        确认导入
      </el-button>
    </template>
  </el-dialog>
</template>

<style scoped lang="scss">
.option-tip {
  margin-left: 12px;
  font-size: 12px;
  color: var(--el-text-color-secondary);
}
</style>
