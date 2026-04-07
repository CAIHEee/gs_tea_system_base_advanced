<script setup lang="ts">
import type { ResourceUsage } from "@/common/apis/monitor/types"

interface Props {
  resource: ResourceUsage | null
}

const props = withDefaults(defineProps<Props>(), {
  resource: null
})
</script>

<template>
  <el-card shadow="never">
    <template #header>
      <span>资源图表</span>
    </template>
    
    <div v-if="resource" class="chart-container">
      <div class="chart-item">
        <div class="chart-label">CPU</div>
        <div class="chart-value" :class="{ 'warning': resource.cpu_percent > 80 }">
          {{ resource.cpu_percent.toFixed(1) }}%
        </div>
      </div>
      
      <div class="chart-item">
        <div class="chart-label">内存</div>
        <div class="chart-value" :class="{ 'warning': resource.memory_percent > 80 }">
          {{ resource.memory_percent.toFixed(1) }}%
        </div>
      </div>
      
      <div class="chart-item">
        <div class="chart-label">磁盘</div>
        <div class="chart-value" :class="{ 'warning': resource.disk_percent > 80 }">
          {{ resource.disk_percent.toFixed(1) }}%
        </div>
      </div>
    </div>
  </el-card>
</template>

<style scoped lang="scss">
.chart-container {
  display: flex;
  flex-direction: column;
  gap: 20px;
}

.chart-item {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 15px;
  background: #f5f7fa;
  border-radius: 8px;
}

.chart-label {
  font-size: 16px;
  font-weight: bold;
  color: #606266;
}

.chart-value {
  font-size: 24px;
  font-weight: bold;
  color: #67c23a;
  
  &.warning {
    color: #f56c6c;
  }
}
</style>
