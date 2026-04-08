<script setup lang="ts">
import { reactive, ref, watch } from "vue"
import { ElMessage } from "element-plus"
import { importFaqApi, updateFaqApi } from "@@/apis/knowledge"
import type { Faq } from "@@/apis/knowledge/types"

interface Props {
  visible: boolean
  type: "create" | "edit"
  id?: string
  rowData?: Faq | null
}

interface Emits {
  (e: "update:visible", value: boolean): void
  (e: "success"): void
}

const props = withDefaults(defineProps<Props>(), {
  type: "create",
  id: undefined,
  rowData: null
})

const emit = defineEmits<Emits>()

const dialogVisible = ref(false)
const formLoading = ref(false)
const formRef = ref()

const form = reactive({
  questionsText: "",
  answer: "",
  source: ""
})

const rules = {
  questionsText: [{ required: true, message: "请输入问题内容", trigger: "blur" }],
  answer: [{ required: true, message: "请输入答案内容", trigger: "blur" }]
}

watch(
  () => props.visible,
  (val) => {
    dialogVisible.value = val
    if (val && props.type === "edit" && props.rowData) {
      form.questionsText = props.rowData.question
      form.answer = props.rowData.answer
      form.source = props.rowData.source || ""
      formRef.value?.clearValidate()
    } else if (val) {
      resetForm()
    }
  }
)

watch(dialogVisible, (val) => {
  emit("update:visible", val)
})

function resetForm() {
  form.questionsText = ""
  form.answer = ""
  form.source = ""
  formRef.value?.clearValidate()
}

function parseQuestions() {
  return form.questionsText
    .split(/\r?\n/)
    .map(item => item.trim())
    .filter(Boolean)
}

async function handleSubmit() {
  if (!formRef.value) return

  await formRef.value.validate(async (valid: boolean) => {
    if (!valid) return

    const questions = parseQuestions()
    if (!questions.length) {
      ElMessage.warning("请至少填写一个问题")
      return
    }

    formLoading.value = true
    try {
      if (props.type === "edit") {
        if (!props.id) {
          throw new Error("FAQ ID 缺失，无法更新")
        }

        await updateFaqApi(props.id, {
          question: questions[0],
          answer: form.answer,
          source: form.source || undefined,
          description: "FAQ edited from admin panel"
        })
        ElMessage.success("FAQ 更新成功")
      } else {
        await importFaqApi({
          faqs: questions.map(question => ({
            question,
            answer: form.answer
          })),
          description: form.source || undefined
        })
        ElMessage.success(`导入成功，已写入 ${questions.length} 条问答`)
      }

      emit("success")
    } catch (error) {
      ElMessage.error(error instanceof Error ? error.message : props.type === "edit" ? "FAQ 更新失败" : "FAQ 导入失败")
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
    :title="type === 'edit' ? '编辑 FAQ' : '新增 FAQ'"
    width="720px"
    @close="handleClose"
  >
    <el-alert
      type="info"
      :closable="false"
      :title="type === 'edit' ? '修改说明' : '录入说明'"
      :description="type === 'edit' ? '编辑时会直接更新当前 FAQ 内容，不会再额外新增重复记录。' : '支持多问一答：在问题列表中每行输入一个问题，导入时共用同一个答案。'"
    />

    <el-form
      ref="formRef"
      :model="form"
      :rules="rules"
      label-width="90px"
      :disabled="formLoading"
      style="margin-top: 16px"
    >
      <el-form-item label="问题列表" prop="questionsText">
        <el-input
          v-model="form.questionsText"
          type="textarea"
          :rows="5"
          placeholder="每行一个问题，例如：&#10;什么是绿茶？&#10;绿茶的定义是什么？&#10;绿茶属于什么茶？"
        />
      </el-form-item>

      <el-form-item label="统一答案" prop="answer">
        <el-input
          v-model="form.answer"
          type="textarea"
          :rows="5"
          placeholder="请输入这组问题对应的统一答案，例如：&#10;绿茶是不发酵茶，核心工艺在于杀青，保留了茶叶的天然绿色。"
        />
      </el-form-item>

      <el-form-item label="来源说明">
        <el-input
          v-model="form.source"
          placeholder="可选，例如：运营整理 / 人工录入 / 培训资料"
        />
      </el-form-item>
    </el-form>

    <template #footer>
      <el-button @click="handleClose">取消</el-button>
      <el-button type="primary" :loading="formLoading" @click="handleSubmit">
        {{ type === "edit" ? "确认修改" : "确认导入" }}
      </el-button>
    </template>
  </el-dialog>
</template>
