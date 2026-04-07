<script setup lang="ts">
import { ref, watch } from "vue"
import { ElMessage } from "element-plus"
import { uploadDocumentApi } from "@@/apis/knowledge"

interface Props {
  visible: boolean
}

interface Emits {
  (e: "update:visible", value: boolean): void
  (e: "success"): void
}

const props = defineProps<Props>()
const emit = defineEmits<Emits>()

const dialogVisible = ref(false)
const uploading = ref(false)
const fileList = ref<any[]>([])

watch(
  () => props.visible,
  (val) => {
    dialogVisible.value = val
    if (!val) {
      fileList.value = []
    }
  }
)

watch(dialogVisible, (val) => {
  emit("update:visible", val)
})

async function handleUpload() {
  if (fileList.value.length === 0) {
    ElMessage.warning("请先选择要上传的文件")
    return
  }

  uploading.value = true
  try {
    const file = fileList.value[0]?.raw
    if (!file) {
      throw new Error("未找到待上传文件")
    }

    const res = await uploadDocumentApi(file)
    ElMessage.success(`上传成功，知识库当前共有 ${res.data.total_count} 条文档记录`)
    emit("success")
    dialogVisible.value = false
  } catch (error) {
    ElMessage.error(error instanceof Error ? error.message : "上传失败")
  } finally {
    uploading.value = false
  }
}

function handleClose() {
  dialogVisible.value = false
}
</script>

<template>
  <el-dialog
    v-model="dialogVisible"
    title="上传文档"
    width="600px"
    @close="handleClose"
  >
    <el-form label-width="90px">
      <el-form-item label="选择文件">
        <el-upload
          v-model:file-list="fileList"
          :limit="1"
          :auto-upload="false"
          accept=".pdf,.docx,.txt,.md"
        >
          <template #trigger>
            <el-button type="primary">选择文件</el-button>
          </template>
          <template #tip>
            <div class="el-upload__tip">
              支持 `pdf`、`docx`、`txt`、`md`，上传过程较长时页面会保持等待，不会再因为 5 秒超时误报失败。
            </div>
          </template>
        </el-upload>
      </el-form-item>
    </el-form>

    <template #footer>
      <el-button @click="handleClose">取消</el-button>
      <el-button type="primary" :loading="uploading" @click="handleUpload">
        开始上传
      </el-button>
    </template>
  </el-dialog>
</template>
