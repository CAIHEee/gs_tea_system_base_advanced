<script setup lang="ts">
import { reactive, ref, watch } from "vue"
import { ElMessage } from "element-plus"
import { createApiKeyApi, getApiKeyDetailApi, updateApiKeyApi } from "@/common/apis/apiKey"
import type { ApiKeyCreateParams, ApiKeyProvider, ApiKeyUpdateParams } from "@/common/apis/apiKey/types"
import { API_KEY_PROVIDERS } from "@/common/apis/apiKey/types"

interface Props {
  visible: boolean
  id?: number
}

interface Emits {
  (e: "update:visible", value: boolean): void
  (e: "success"): void
}

const props = withDefaults(defineProps<Props>(), {
  id: undefined
})

const emit = defineEmits<Emits>()

const dialogVisible = ref(false)
const formLoading = ref(false)
const formRef = ref()

const form = reactive({
  name: "",
  provider: "tongyi" as ApiKeyProvider,
  api_key: "",
  is_active: true
})

const rules = {
  name: [{ required: true, message: "请输入配置名称", trigger: "blur" }],
  provider: [{ required: true, message: "请选择服务商", trigger: "change" }],
  api_key: [{ required: true, message: "请输入 API Key", trigger: "blur" }]
}

watch(
  () => props.visible,
  (val) => {
    dialogVisible.value = val
    if (!val) return

    if (props.id) {
      loadDetail()
    } else {
      resetForm()
    }
  }
)

watch(dialogVisible, (val) => {
  emit("update:visible", val)
})

async function loadDetail() {
  if (!props.id) return
  formLoading.value = true
  try {
    const res = await getApiKeyDetailApi(props.id)
    form.name = res.data.name
    form.provider = res.data.provider as ApiKeyProvider
    form.is_active = res.data.is_active
    form.api_key = ""
  } catch (error) {
    ElMessage.error(error instanceof Error ? error.message : "获取详情失败")
  } finally {
    formLoading.value = false
  }
}

function resetForm() {
  form.name = ""
  form.provider = "tongyi"
  form.api_key = ""
  form.is_active = true
  formRef.value?.clearValidate()
}

function buildSubmitPayload() {
  if (props.id) {
    const data: ApiKeyUpdateParams = {
      name: form.name.trim(),
      is_active: form.is_active
    }

    if (form.api_key.trim()) {
      data.api_key = form.api_key.trim()
    }

    return data
  }

  const data: ApiKeyCreateParams = {
    name: form.name.trim(),
    provider: form.provider,
    api_key: form.api_key.trim()
  }
  return data
}

async function handleSubmit() {
  if (!formRef.value) return

  await formRef.value.validate(async (valid: boolean) => {
    if (!valid) return

    formLoading.value = true
    try {
      if (props.id) {
        await updateApiKeyApi(props.id, buildSubmitPayload() as ApiKeyUpdateParams)
        ElMessage.success("更新成功")
      } else {
        await createApiKeyApi(buildSubmitPayload() as ApiKeyCreateParams)
        ElMessage.success("创建成功")
      }
      emit("success")
    } catch (error) {
      ElMessage.error(error instanceof Error ? error.message : "提交失败")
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
    :title="id ? '编辑 API Key' : '新增 API Key'"
    width="620px"
    @close="handleClose"
  >
    <el-form
      ref="formRef"
      :model="form"
      :rules="rules"
      label-width="110px"
      :disabled="formLoading"
    >
      <el-form-item label="名称" prop="name">
        <el-input v-model="form.name" placeholder="例如：通义生产环境密钥" />
      </el-form-item>

      <el-form-item label="服务商" prop="provider">
        <el-select v-model="form.provider" placeholder="请选择服务商" style="width: 100%" :disabled="!!id">
          <el-option
            v-for="item in API_KEY_PROVIDERS"
            :key="item.value"
            :label="item.label"
            :value="item.value"
          />
        </el-select>
      </el-form-item>

      <el-form-item label="API Key" prop="api_key">
        <el-input
          v-model="form.api_key"
          type="password"
          show-password
          :placeholder="id ? '留空表示不修改当前密钥' : '请输入服务商 API Key'"
        />
      </el-form-item>

      <el-form-item v-if="id" label="激活状态">
        <el-switch v-model="form.is_active" />
      </el-form-item>

      <el-alert
        type="info"
        :closable="false"
        title="系统只会保留一个激活密钥，保存后会自动通知 RAG 服务重载配置。"
      />
    </el-form>

    <template #footer>
      <el-button @click="handleClose">取消</el-button>
      <el-button type="primary" :loading="formLoading" @click="handleSubmit">
        保存
      </el-button>
    </template>
  </el-dialog>
</template>
