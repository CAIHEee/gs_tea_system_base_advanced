<script setup lang="ts">
import { reactive, watch } from "vue"
import type { DocumentListParams } from "@@/apis/knowledge/types"

interface Props {
  form: DocumentListParams
}

interface Emits {
  (e: "search", params: DocumentListParams): void
  (e: "reset"): void
}

const props = defineProps<Props>()
const emit = defineEmits<Emits>()

const localForm = reactive<DocumentListParams>({
  page: props.form.page ?? 1,
  page_size: props.form.page_size ?? 10
})

watch(
  () => props.form,
  (value) => {
    localForm.page = value.page ?? 1
    localForm.page_size = value.page_size ?? 10
  },
  { deep: true }
)

function handleSearch() {
  emit("search", {
    page: 1,
    page_size: localForm.page_size
  })
}

function handleReset() {
  localForm.page = 1
  localForm.page_size = 10
  emit("reset")
}
</script>

<template>
  <el-form :inline="true" :model="localForm" class="search-form">
    <el-form-item label="每页条数">
      <el-select v-model="localForm.page_size" style="width: 140px">
        <el-option label="10 条" :value="10" />
        <el-option label="20 条" :value="20" />
        <el-option label="50 条" :value="50" />
        <el-option label="100 条" :value="100" />
      </el-select>
    </el-form-item>

    <el-form-item>
      <el-button type="primary" @click="handleSearch">
        <el-icon><Search /></el-icon>
        刷新列表
      </el-button>
      <el-button @click="handleReset">
        <el-icon><Refresh /></el-icon>
        恢复默认
      </el-button>
    </el-form-item>
  </el-form>
</template>

<style scoped lang="scss">
.search-form {
  margin-bottom: 0;
}
</style>
