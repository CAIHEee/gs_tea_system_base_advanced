<script setup lang="ts">
import { ref, watch } from "vue"
import { ElMessage } from "element-plus"
import { uploadFaqFileApi } from "@@/apis/knowledge"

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
const replaceAll = ref(false)
const MAX_FILE_SIZE = 5 * 1024 * 1024

watch(
  () => props.visible,
  (val) => {
    dialogVisible.value = val
    if (!val) {
      fileList.value = []
      replaceAll.value = false
    }
  }
)

watch(dialogVisible, (val) => {
  emit("update:visible", val)
})

function beforeUpload(rawFile: File) {
  const isJson = rawFile.name.toLowerCase().endsWith(".json")
  if (!isJson) {
    ElMessage.warning("仅支持上传 .json 文件")
    return false
  }
  if (rawFile.size > MAX_FILE_SIZE) {
    ElMessage.warning("JSON 文件不能超过 5MB")
    return false
  }
  return true
}

async function handleUpload() {
  if (!fileList.value.length) {
    ElMessage.warning("请先选择 JSON 文件")
    return
  }

  uploading.value = true
  try {
    const file = fileList.value[0]?.raw
    if (!file) {
      throw new Error("未找到待上传文件")
    }

    const res = await uploadFaqFileApi(file, undefined, replaceAll.value)
    ElMessage.success(replaceAll.value ? `FAQ 知识库已覆盖重建，当前共 ${res.data.total_count} 条` : `导入成功，当前 FAQ 共 ${res.data.total_count} 条`)
    emit("success")
    dialogVisible.value = false
  } catch (error) {
    ElMessage.error(error instanceof Error ? error.message : "JSON 导入失败")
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
    title="JSON 导入 FAQ"
    width="680px"
    @close="handleClose"
  >
    <el-alert
      type="info"
      :closable="false"
      title="JSON 格式说明"
      description="支持多问一答格式：q 为问题数组，a 为统一答案。"
    />

    <el-card shadow="never" class="json-example">
      <template #header>
        <span>参考格式示例</span>
      </template>
      <pre class="json-code">[
  {
    "q": ["什么是绿茶？", "绿茶的定义是什么？"],
    "a": "绿茶是不发酵茶。"
  }
]</pre>
    </el-card>

    <el-form label-width="90px" style="margin-top: 18px">
      <el-form-item label="JSON 文件">
        <el-upload
          v-model:file-list="fileList"
          :limit="1"
          :auto-upload="false"
          :before-upload="beforeUpload"
          accept=".json"
        >
          <template #trigger>
            <el-button type="primary">选择 JSON 文件</el-button>
          </template>
        </el-upload>
        <div class="upload-tip">支持 UTF-8 / UTF-8 BOM / GBK / GB18030 编码，单文件不超过 5MB。</div>
      </el-form-item>

      <el-form-item label="全量重建">
        <el-switch v-model="replaceAll" />
        <span class="option-tip">开启后会清空现有 FAQ 知识库，再仅保留本次 JSON 内容。</span>
      </el-form-item>
    </el-form>

    <template #footer>
      <el-button @click="handleClose">取消</el-button>
      <el-button type="primary" :loading="uploading" @click="handleUpload">
        开始导入
      </el-button>
    </template>
  </el-dialog>
</template>

<style scoped lang="scss">
.json-example {
  margin-top: 16px;
}

.json-code {
  margin: 0;
  padding: 16px;
  background: #f8fafc;
  border-radius: 8px;
  font-family: "Cascadia Code", "Fira Code", "Consolas", monospace;
  font-size: 13px;
  line-height: 1.6;
  color: #1e293b;
  white-space: pre;
  overflow-x: auto;
}

.upload-tip,
.option-tip {
  margin-top: 8px;
  font-size: 12px;
  color: #64748b;
}

.option-tip {
  margin-top: 0;
  margin-left: 12px;
}
</style>
