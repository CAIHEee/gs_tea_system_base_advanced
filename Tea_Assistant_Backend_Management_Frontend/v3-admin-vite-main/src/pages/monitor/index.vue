<script setup lang="ts">
import { ref, onMounted, onUnmounted } from "vue"
import { ElMessage } from "element-plus"
import { getMetricsApi, getAlertsApi, getHealthApi } from "@@/apis/monitor"
import type { Metrics, Alert, Health } from "@@/apis/monitor/types"

defineOptions({
  name: "MonitorIndex"
})

const loading = ref(false)
const metrics = ref<Metrics | null>(null)
const alerts = ref<Alert[]>([])
const health = ref<Health | null>(null)

const timer = ref<number>()

function normalizeHealth(payload: any): Health {
  const adminStatus = payload?.admin_backend?.status ?? payload?.admin_backend ?? "error"
  const ragStatus = payload?.rag_service?.data?.status ?? payload?.rag_service?.status ?? payload?.rag_service ?? "unknown"
  return {
    admin_backend: adminStatus === "healthy" ? "ok" : adminStatus,
    rag_service: ragStatus === "healthy" ? "ok" : ragStatus
  }
}

function normalizeAlerts(payload: any): Alert[] {
  const adminAlerts = Array.isArray(payload?.admin_backend) ? payload.admin_backend : []
  const ragAlerts = Array.isArray(payload?.rag_service) ? payload.rag_service : payload?.rag_service?.alerts ?? []
  return [...adminAlerts, ...ragAlerts]
}

function normalizeMetrics(payload: any): Metrics {
  const adminMetrics = payload?.admin_backend ?? {}
  const ragMetrics = payload?.rag_service ?? {}
  return {
    ...(ragMetrics || {}),
    requests_total: adminMetrics.request_total ?? ragMetrics.requests_total ?? 0,
    avg_latency_ms: payload?.rag_latency_ms ?? ragMetrics.avg_latency_ms ?? 0
  }
}

const fetchData = async () => {
  loading.value = true
  try {
    const [metricsRes, alertsRes, healthRes] = await Promise.all([
      getMetricsApi(),
      getAlertsApi(),
      getHealthApi()
    ])
    metrics.value = normalizeMetrics(metricsRes.data)
    alerts.value = normalizeAlerts(alertsRes.data)
    health.value = normalizeHealth(healthRes.data)
  } catch (error) {
    ElMessage.error("获取监控数据失败")
  } finally {
    loading.value = false
  }
}

const startAutoRefresh = () => {
  timer.value = window.setInterval(() => {
    fetchData()
  }, 30000)
}

const stopAutoRefresh = () => {
  if (timer.value) {
    clearInterval(timer.value)
  }
}

onMounted(() => {
  fetchData()
  startAutoRefresh()
})

onUnmounted(() => {
  stopAutoRefresh()
})
</script>

<template>
  <div class="app-container">
    <el-row :gutter="20">
      <el-col :span="24">
        <el-card shadow="never" v-loading="loading">
          <template #header>
            <div class="card-header">
              <span>系统监控</span>
              <el-tag :type="health?.admin_backend === 'ok' ? 'success' : 'danger'">
                {{ health?.admin_backend === 'ok' ? '运行中' : '异常' }}
              </el-tag>
            </div>
          </template>
          
          <el-descriptions :column="2" border v-if="metrics">
            <el-descriptions-item label="总请求数">
              {{ metrics.requests_total }}
            </el-descriptions-item>
            <el-descriptions-item label="平均延迟">
              {{ metrics.avg_latency_ms }}ms
            </el-descriptions-item>
          </el-descriptions>
        </el-card>
      </el-col>
    </el-row>

    <el-row :gutter="20" style="margin-top: 20px">
      <el-col :span="24">
        <el-card shadow="never">
          <template #header>
            <span>告警信息</span>
            <el-badge :value="alerts.length" type="warning" />
          </template>
          
          <el-table :data="alerts" border style="width: 100%">
            <el-table-column prop="level" label="级别" width="120">
              <template #default="{ row }">
                <el-tag :type="row.level === 'critical' ? 'danger' : row.level === 'error' ? 'danger' : 'warning'">
                  {{ row.level }}
                </el-tag>
              </template>
            </el-table-column>
            <el-table-column prop="message" label="消息" min-width="300" />
          </el-table>
        </el-card>
      </el-col>
    </el-row>

    <el-row :gutter="20" style="margin-top: 20px">
      <el-col :span="24">
        <el-card shadow="never">
          <template #header>
            <span>服务状态</span>
          </template>
          
          <el-descriptions :column="2" border v-if="health">
            <el-descriptions-item label="管理后台">
              <el-tag :type="health.admin_backend === 'ok' ? 'success' : 'danger'">
                {{ health.admin_backend }}
              </el-tag>
            </el-descriptions-item>
            <el-descriptions-item label="RAG 服务">
              <el-tag :type="health.rag_service === 'ok' ? 'success' : health.rag_service === 'degraded' ? 'warning' : 'danger'">
                {{ health.rag_service }}
              </el-tag>
            </el-descriptions-item>
          </el-descriptions>
        </el-card>
      </el-col>
    </el-row>
  </div>
</template>

<style scoped lang="scss">
.app-container {
  padding: 20px;
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}
</style>
