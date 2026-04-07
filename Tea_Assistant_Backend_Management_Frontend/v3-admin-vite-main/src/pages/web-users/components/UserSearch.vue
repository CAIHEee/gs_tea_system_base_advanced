<script setup lang="ts">
import { ref } from "vue"
import type { WebUserListParams } from "@@/apis/webUsers/types"

interface Props {
  form: WebUserListParams
}

interface Emits {
  (e: "search", params: WebUserListParams): void
  (e: "reset"): void
}

const props = defineProps<Props>()
const emit = defineEmits<Emits>()

const localForm = ref<WebUserListParams>({ ...props.form })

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
    <el-form-item label="关键词">
      <el-input
        v-model="localForm.keyword"
        placeholder="请输入用户名或昵称"
        clearable
        @keyup.enter="handleSearch"
      />
    </el-form-item>
    
    <el-form-item label="状态">
      <el-select
        v-model="localForm.is_active"
        placeholder="请选择状态"
        clearable
        style="width: 100px"
      >
        <el-option label="正常" :value="true" />
        <el-option label="禁用" :value="false" />
      </el-select>
    </el-form-item>
    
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
