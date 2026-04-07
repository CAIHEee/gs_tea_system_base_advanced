<script setup lang="ts">
import { ref } from "vue"
import type { UserListParams } from "@/common/apis/admin/types"

interface Props {
  form: UserListParams
}

interface Emits {
  (e: "search", params: UserListParams): void
  (e: "reset"): void
}

const props = defineProps<Props>()
const emit = defineEmits<Emits>()

const localForm = ref<UserListParams>({ ...props.form })

const handleSearch = () => {
  emit("search", localForm.value)
}

const handleReset = () => {
  localForm.value = {
    page: 1,
    page_size: 10
  }
  emit("reset")
}
</script>

<template>
  <el-form :inline="true" :model="localForm" class="search-form">
    <el-form-item>
      <el-button type="primary" @click="handleSearch">
        <el-icon><Search /></el-icon>
        搜索
      </el-button>
      <el-button @click="handleReset">
        <el-icon><Refresh /></el-icon>
        重置
      </el-button>
    </el-form-item>
  </el-form>
</template>

<style scoped lang="scss">
.search-form {
  margin-bottom: 0;
}
</style>
