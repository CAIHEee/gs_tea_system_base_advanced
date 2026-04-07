<script setup lang="ts">
import type { Service } from "@/common/apis/monitor/types"

interface Props {
  services: Service[]
}

const props = withDefaults(defineProps<Props>(), {
  services: () => []
})

const statusMap: Record<string, "success" | "info" | "danger" | "warning"> = {
  running: "success",
  stopped: "info",
  error: "danger"
}

const statusTextMap: Record<string, string> = {
  running: "运行中",
  stopped: "已停止",
  error: "异常"
}
</script>

<template>
  <el-card shadow="never">
    <template #header>
      <span>服务状态</span>
    </template>
    
    <el-table :data="services" style="width: 100%">
      <el-table-column prop="name" label="服务名称" />
      <el-table-column prop="port" label="端口" width="80" />
      <el-table-column label="状态" width="100">
        <template #default="{ row }">
          <el-tag :type="statusMap[row.status]">
            {{ statusTextMap[row.status] }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column label="运行时间" width="120">
        <template #default="{ row }">
          {{ row.uptime ? `${Math.floor(row.uptime / 60)}分钟` : "-" }}
        </template>
      </el-table-column>
      <el-table-column label="最后检查" width="180">
        <template #default="{ row }">
          {{ row.last_check }}
        </template>
      </el-table-column>
    </el-table>
  </el-card>
</template>
