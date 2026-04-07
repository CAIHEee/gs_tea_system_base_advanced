<script setup lang="ts">
import { ref, reactive } from "vue"
import { ElMessage } from "element-plus"
import ApiTest from "./components/ApiTest.vue"
import ApiList from "./components/ApiList.vue"

defineOptions({
  name: "ApiManagement"
})

const activeTab = ref("list")

const modules = [
  { label: "认证模块", value: "auth", count: 4 },
  { label: "用户管理", value: "users", count: 6 },
  { label: "日志管理", value: "logs", count: 5 },
  { label: "知识库管理", value: "knowledge", count: 12 },
  { label: "系统监控", value: "monitoring", count: 3 },
  { label: "Web 用户管理", value: "web-users", count: 8 }
]

const apiStats = reactive({
  total: 38,
  tested: 28,
  pending: 10
})
</script>

<template>
  <div class="app-container">
    <el-card shadow="never" class="mb-4">
      <template #header>
        <div class="card-header">
          <span>API 管理</span>
          <el-tag type="success">后端地址：http://localhost:8001</el-tag>
        </div>
      </template>
      
      <el-row :gutter="20">
        <el-col :span="6">
          <el-statistic title="总接口数" :value="apiStats.total" />
        </el-col>
        <el-col :span="6">
          <el-statistic title="已测试" :value="apiStats.tested">
            <template #suffix>
              <el-tag type="success" size="small">{{ Math.round(apiStats.tested / apiStats.total * 100) }}%</el-tag>
            </template>
          </el-statistic>
        </el-col>
        <el-col :span="6">
          <el-statistic title="待测试" :value="apiStats.pending" />
        </el-col>
        <el-col :span="6">
          <el-statistic title="模块数" :value="modules.length" />
        </el-col>
      </el-row>
    </el-card>

    <el-card shadow="never">
      <el-tabs v-model="activeTab" type="border-card">
        <el-tab-pane label="接口列表" name="list">
          <ApiList />
        </el-tab-pane>
        <el-tab-pane label="接口调试" name="test">
          <ApiTest />
        </el-tab-pane>
      </el-tabs>
    </el-card>
  </div>
</template>

<style scoped lang="scss">
.app-container {
  padding: 20px;
}

.mb-4 {
  margin-bottom: 20px;
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}
</style>
