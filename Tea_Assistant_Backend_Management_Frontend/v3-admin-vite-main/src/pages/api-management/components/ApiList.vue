<script setup lang="ts">
import { ref } from "vue"

interface ApiModule {
  name: string
  path: string
  method: string
  description: string
  status: "tested" | "pending" | "error"
}

const modules = ref<ApiModule[]>([
  // 认证模块
  { name: "认证模块", path: "/api/auth/login", method: "POST", description: "用户登录", status: "tested" },
  { name: "认证模块", path: "/api/auth/logout", method: "POST", description: "用户登出", status: "tested" },
  { name: "认证模块", path: "/api/auth/me", method: "GET", description: "获取当前用户", status: "tested" },
  { name: "认证模块", path: "/api/auth/password", method: "PUT", description: "修改密码", status: "pending" },
  // 用户管理
  { name: "用户管理", path: "/api/users", method: "GET", description: "用户列表", status: "tested" },
  { name: "用户管理", path: "/api/users", method: "POST", description: "创建用户", status: "tested" },
  { name: "用户管理", path: "/api/users/{id}", method: "GET", description: "用户详情", status: "tested" },
  { name: "用户管理", path: "/api/users/{id}", method: "PUT", description: "更新用户", status: "pending" },
  { name: "用户管理", path: "/api/users/{id}", method: "DELETE", description: "删除用户", status: "pending" },
  // 日志管理
  { name: "日志管理", path: "/api/logs", method: "GET", description: "日志列表", status: "pending" },
  { name: "日志管理", path: "/api/logs/stats", method: "GET", description: "日志统计", status: "tested" },
  { name: "日志管理", path: "/api/logs/{id}", method: "GET", description: "日志详情", status: "pending" },
  { name: "日志管理", path: "/api/logs/{id}", method: "DELETE", description: "删除日志", status: "pending" },
  // 知识库管理
  { name: "知识库管理", path: "/api/knowledge/status", method: "GET", description: "知识库状态", status: "tested" },
  { name: "知识库管理", path: "/api/knowledge/faq", method: "GET", description: "FAQ 列表", status: "tested" },
  { name: "知识库管理", path: "/api/knowledge/faq", method: "POST", description: "导入 FAQ", status: "tested" },
  { name: "知识库管理", path: "/api/knowledge/faq/upload", method: "POST", description: "上传 FAQ 文件", status: "pending" },
  { name: "知识库管理", path: "/api/knowledge/faq/from-logs", method: "POST", description: "从日志导入", status: "pending" },
  { name: "知识库管理", path: "/api/knowledge/faq/{id}", method: "DELETE", description: "删除 FAQ", status: "pending" },
  { name: "知识库管理", path: "/api/knowledge/documents", method: "GET", description: "文档列表", status: "tested" },
  { name: "知识库管理", path: "/api/knowledge/documents/upload", method: "POST", description: "单文件上传", status: "tested" },
  { name: "知识库管理", path: "/api/knowledge/documents/batch-upload", method: "POST", description: "批量上传", status: "tested" },
  { name: "知识库管理", path: "/api/knowledge/documents/text", method: "POST", description: "文本导入", status: "pending" },
  { name: "知识库管理", path: "/api/knowledge/versions", method: "GET", description: "版本历史", status: "tested" },
  { name: "知识库管理", path: "/api/knowledge/rebuild", method: "POST", description: "重建向量库", status: "pending" },
  // 系统监控
  { name: "系统监控", path: "/api/monitoring/metrics", method: "GET", description: "监控指标", status: "tested" },
  { name: "系统监控", path: "/api/monitoring/alerts", method: "GET", description: "告警列表", status: "tested" },
  { name: "系统监控", path: "/api/monitoring/health", method: "GET", description: "健康检查", status: "tested" },
  // Web 用户管理
  { name: "Web 用户管理", path: "/api/web-users", method: "GET", description: "用户列表", status: "tested" },
  { name: "Web 用户管理", path: "/api/web-users", method: "POST", description: "创建用户", status: "tested" },
  { name: "Web 用户管理", path: "/api/web-users/statistics", method: "GET", description: "统计数据", status: "tested" },
  { name: "Web 用户管理", path: "/api/web-users/{id}", method: "GET", description: "用户详情", status: "tested" },
  { name: "Web 用户管理", path: "/api/web-users/{id}", method: "PUT", description: "更新用户", status: "pending" },
  { name: "Web 用户管理", path: "/api/web-users/{id}", method: "DELETE", description: "删除用户", status: "pending" },
  { name: "Web 用户管理", path: "/api/web-users/{id}/sessions", method: "GET", description: "会话列表", status: "tested" },
  { name: "Web 用户管理", path: "/api/web-users/sessions/{id}", method: "GET", description: "会话详情", status: "pending" }
])

const methodColors: Record<string, string> = {
  GET: "success",
  POST: "primary",
  PUT: "warning",
  DELETE: "danger",
  PATCH: "info"
}

const statusColors: Record<string, string> = {
  tested: "success",
  pending: "warning",
  error: "danger"
}

const statusTexts: Record<string, string> = {
  tested: "已测试",
  pending: "待测试",
  error: "错误"
}
</script>

<template>
  <div>
    <el-table :data="modules" style="width: 100%">
      <el-table-column prop="name" label="模块" width="120" />
      <el-table-column label="方法" width="100">
        <template #default="{ row }">
          <el-tag :type="methodColors[row.method]" size="small">{{ row.method }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column prop="path" label="路径" min-width="250" />
      <el-table-column prop="description" label="描述" min-width="150" />
      <el-table-column label="状态" width="100">
        <template #default="{ row }">
          <el-tag :type="statusColors[row.status]" size="small">
            {{ statusTexts[row.status] }}
          </el-tag>
        </template>
      </el-table-column>
    </el-table>
  </div>
</template>
