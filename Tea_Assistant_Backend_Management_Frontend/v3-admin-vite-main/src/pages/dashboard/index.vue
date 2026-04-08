<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref } from "vue"
import { ElMessage } from "element-plus"
import { getLogStatsApi } from "@@/apis/logs"
import { getAlertsApi, getHealthApi, getMetricsApi } from "@@/apis/monitor"
import { getUserStatisticsApi } from "@@/apis/webUsers"
import type { LogStats } from "@@/apis/logs/types"
import type { Alert, Health, MetricsSummary } from "@@/apis/monitor/types"
import type { Statistics } from "@@/apis/webUsers/types"

defineOptions({
  name: "Dashboard"
})

const loading = ref(false)
const logStats = ref<LogStats | null>(null)
const monitorSummary = ref<MetricsSummary | null>(null)
const alertList = ref<Alert[]>([])
const health = ref<Health | null>(null)
const userStats = ref<Statistics | null>(null)
const timer = ref<number>()

function getMetricValue(metricKey: string) {
  return monitorSummary.value?.metrics?.[metricKey]?.value ?? 0
}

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

function normalizeMetricsSummary(payload: any): MetricsSummary {
  return payload?.rag_service ?? payload
}

const cpuPercent = computed(() => Number(getMetricValue("system.cpu_percent").toFixed(1)))
const memoryPercent = computed(() => Number(getMetricValue("system.memory_percent").toFixed(1)))
const diskPercent = computed(() => Number(getMetricValue("system.disk_percent").toFixed(1)))
const totalApiRequests = computed(() => {
  const distribution = logStats.value?.strategy_distribution ?? {}
  return Object.values(distribution).reduce((sum, count) => sum + count, 0)
})
const avgResponseTime = computed(() => {
  const metric = monitorSummary.value?.metrics?.["api.response_time"]
  if (!metric || !metric.count) return Number(logStats.value?.avg_response_time_ms?.toFixed?.(0) ?? 0)
  return Number((metric.sum / metric.count).toFixed(0))
})

const systemStatusText = computed(() => {
  if (!health.value) return "未知"
  if (health.value.admin_backend === "ok" && health.value.rag_service === "ok") return "运行正常"
  if (health.value.rag_service === "degraded") return "部分降级"
  return "存在异常"
})

const healthTagType = computed(() => {
  if (!health.value) return "info"
  if (health.value.admin_backend === "ok" && health.value.rag_service === "ok") return "success"
  if (health.value.rag_service === "degraded") return "warning"
  return "danger"
})

const todayCalls = computed(() => logStats.value?.today_count ?? 0)
const totalCalls = computed(() => logStats.value?.total_count ?? 0)
const totalUsers = computed(() => userStats.value?.total_users ?? 0)
const totalSessions = computed(() => userStats.value?.total_sessions ?? 0)
const totalMessages = computed(() => userStats.value?.total_messages ?? 0)
const activeAlerts = computed(() => alertList.value.length)

const strategyRows = computed(() => {
  const distribution = logStats.value?.strategy_distribution ?? {}
  const labelMap: Record<string, string> = {
    faq_exact: "FAQ 精确匹配",
    faq_fuzzy: "FAQ 模糊匹配",
    doc_retrieval: "文档检索"
  }

  return (Object.entries(distribution) as Array<[string, number]>)
    .map(([key, value]) => ({
      key,
      label: labelMap[key] ?? key,
      value,
      percent: totalCalls.value ? Number(((value / totalCalls.value) * 100).toFixed(1)) : 0
    }))
    .sort((a, b) => b.value - a.value)
})

async function fetchData() {
  loading.value = true
  try {
    const [logStatsRes, metricsRes, alertsRes, healthRes, userStatsRes] = await Promise.all([
      getLogStatsApi(),
      getMetricsApi(),
      getAlertsApi(),
      getHealthApi(),
      getUserStatisticsApi()
    ])

    logStats.value = logStatsRes.data
    monitorSummary.value = normalizeMetricsSummary(metricsRes.data)
    alertList.value = normalizeAlerts(alertsRes.data)
    health.value = normalizeHealth(healthRes.data)
    userStats.value = userStatsRes.data
  } catch {
    ElMessage.error("获取首页统计信息失败")
  } finally {
    loading.value = false
  }
}

function startAutoRefresh() {
  timer.value = window.setInterval(() => {
    fetchData()
  }, 30000)
}

function stopAutoRefresh() {
  if (timer.value) {
    clearInterval(timer.value)
  }
}

function formatPercent(value: number) {
  return `${value}%`
}

function formatAlertLevel(level: string) {
  const map: Record<string, string> = {
    info: "提示",
    warning: "警告",
    error: "错误",
    critical: "严重"
  }
  return map[level] ?? level
}

function alertTagType(level: string) {
  const map: Record<string, "info" | "warning" | "danger" | "success"> = {
    info: "info",
    warning: "warning",
    error: "danger",
    critical: "danger"
  }
  return map[level] ?? "info"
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
  <div class="dashboard-page" v-loading="loading">
    <section class="hero-panel">
      <div>
        <div class="hero-eyebrow">运营总览</div>
        <h2 class="hero-title">茶知识管理后台</h2>
        <p class="hero-desc">
          首页已接入日志统计、用户统计和系统监控接口，默认每 30 秒自动刷新一次。
        </p>
      </div>
      <div class="hero-status">
        <span class="status-label">系统状态</span>
        <el-tag size="large" :type="healthTagType">{{ systemStatusText }}</el-tag>
      </div>
    </section>

    <section class="summary-grid">
      <el-card shadow="never" class="summary-card accent-blue">
        <div class="summary-label">今日总调用次数</div>
        <div class="summary-value">{{ todayCalls }}</div>
        <div class="summary-foot">累计调用 {{ totalCalls }} 次</div>
      </el-card>

      <el-card shadow="never" class="summary-card accent-green">
        <div class="summary-label">用户总数</div>
        <div class="summary-value">{{ totalUsers }}</div>
        <div class="summary-foot">今日新增 {{ userStats?.today_new_users ?? 0 }} 位</div>
      </el-card>

      <el-card shadow="never" class="summary-card accent-orange">
        <div class="summary-label">会话总数</div>
        <div class="summary-value">{{ totalSessions }}</div>
        <div class="summary-foot">今日新增 {{ userStats?.today_new_sessions ?? 0 }} 个</div>
      </el-card>

      <el-card shadow="never" class="summary-card accent-slate">
        <div class="summary-label">告警数量</div>
        <div class="summary-value">{{ activeAlerts }}</div>
        <div class="summary-foot">累计消息 {{ totalMessages }}</div>
      </el-card>
    </section>

    <section class="alert-grid">
      <el-card shadow="never" class="panel-card">
        <template #header>
          <div class="panel-header">
            <span>系统监控</span>
            <span class="panel-tip">来源：RAG `/metrics` 与 `/health`</span>
          </div>
        </template>

        <div class="monitor-grid">
          <div class="monitor-item">
            <div class="monitor-top">
              <span>CPU 使用率</span>
              <strong>{{ formatPercent(cpuPercent) }}</strong>
            </div>
            <el-progress :percentage="cpuPercent" :stroke-width="10" :show-text="false" />
          </div>

          <div class="monitor-item">
            <div class="monitor-top">
              <span>内存使用率</span>
              <strong>{{ formatPercent(memoryPercent) }}</strong>
            </div>
            <el-progress :percentage="memoryPercent" status="success" :stroke-width="10" :show-text="false" />
          </div>

          <div class="monitor-item">
            <div class="monitor-top">
              <span>磁盘使用率</span>
              <strong>{{ formatPercent(diskPercent) }}</strong>
            </div>
            <el-progress :percentage="diskPercent" status="warning" :stroke-width="10" :show-text="false" />
          </div>

          <div class="monitor-item metric-box">
            <span>监控指标总数</span>
            <strong>{{ monitorSummary?.metrics_count ?? 0 }}</strong>
          </div>

          <div class="monitor-item metric-box">
            <span>累计 API 请求</span>
            <strong>{{ totalApiRequests }}</strong>
          </div>

          <div class="monitor-item metric-box">
            <span>平均响应耗时</span>
            <strong>{{ avgResponseTime }} ms</strong>
          </div>
        </div>

        <div class="service-status">
          <div class="service-item">
            <span>管理后台</span>
            <el-tag :type="health?.admin_backend === 'ok' ? 'success' : 'danger'">
              {{ health?.admin_backend === "ok" ? "正常" : "异常" }}
            </el-tag>
          </div>
          <div class="service-item">
            <span>RAG 服务</span>
            <el-tag :type="health?.rag_service === 'ok' ? 'success' : health?.rag_service === 'degraded' ? 'warning' : 'danger'">
              {{
                health?.rag_service === "ok"
                  ? "正常"
                  : health?.rag_service === "degraded"
                    ? "降级"
                    : health?.rag_service === "unknown"
                      ? "未知"
                      : "异常"
              }}
            </el-tag>
          </div>
        </div>
      </el-card>

      <el-card shadow="never" class="panel-card">
        <template #header>
          <div class="panel-header">
            <span>调用策略分布</span>
            <span class="panel-tip">来源：日志统计接口</span>
          </div>
        </template>

        <div class="strategy-list">
          <div v-for="item in strategyRows" :key="item.key" class="strategy-item">
            <div class="strategy-line">
              <span>{{ item.label }}</span>
              <strong>{{ item.value }} 次</strong>
            </div>
            <el-progress :percentage="item.percent" :stroke-width="10" />
          </div>
          <el-empty v-if="!strategyRows.length" description="暂无策略统计数据" :image-size="84" />
        </div>
      </el-card>
    </section>

    <section class="content-grid">
      <el-card shadow="never" class="panel-card">
        <template #header>
          <div class="panel-header">
            <span>当前告警</span>
            <span class="panel-tip">来源：RAG `/alerts`</span>
          </div>
        </template>

        <el-table :data="alertList" border style="width: 100%">
          <el-table-column label="级别" width="100">
            <template #default="{ row }">
              <el-tag :type="alertTagType(row.level)">
                {{ formatAlertLevel(row.level) }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column prop="rule" label="规则" width="160" />
          <el-table-column prop="message" label="说明" min-width="280" />
          <el-table-column label="触发值 / 阈值" width="180">
            <template #default="{ row }">
              {{ row.metric_value ?? row.value ?? "-" }} / {{ row.threshold ?? "-" }}
            </template>
          </el-table-column>
          <el-table-column prop="timestamp" label="时间" width="180" />
        </el-table>

        <el-empty v-if="!alertList.length" description="当前没有活跃告警" :image-size="84" />
      </el-card>
    </section>
  </div>
</template>

<style scoped lang="scss">
.dashboard-page {
  display: grid;
  gap: 20px;
  padding: 20px;
}

.hero-panel {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 20px;
  padding: 28px 30px;
  border-radius: 24px;
  background:
    radial-gradient(circle at top left, rgba(43, 108, 176, 0.24), transparent 28%),
    radial-gradient(circle at right bottom, rgba(56, 161, 105, 0.18), transparent 32%),
    linear-gradient(135deg, #f8fbff 0%, #f3f8f1 100%);
  border: 1px solid rgba(43, 108, 176, 0.1);
}

.hero-eyebrow {
  font-size: 12px;
  font-weight: 700;
  letter-spacing: 0.12em;
  color: #2b6cb0;
  text-transform: uppercase;
}

.hero-title {
  margin: 10px 0 8px;
  font-size: 30px;
  color: #1a365d;
}

.hero-desc {
  margin: 0;
  max-width: 720px;
  line-height: 1.8;
  color: #4a5568;
}

.hero-status {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 14px 16px;
  border-radius: 16px;
  background: rgba(255, 255, 255, 0.78);
}

.status-label {
  color: #4a5568;
}

.summary-grid,
.content-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 20px;
}

.content-grid {
  grid-template-columns: 1fr;
}

.alert-grid {
  display: grid;
  grid-template-columns: 1fr;
  gap: 20px;
}

.summary-card {
  border-radius: 20px;
  overflow: hidden;
}

.summary-card :deep(.el-card__body) {
  padding: 22px;
}

.accent-blue {
  background: linear-gradient(135deg, #eff6ff 0%, #ffffff 100%);
}

.accent-green {
  background: linear-gradient(135deg, #edfdf4 0%, #ffffff 100%);
}

.accent-orange {
  background: linear-gradient(135deg, #fff7ed 0%, #ffffff 100%);
}

.accent-slate {
  background: linear-gradient(135deg, #f8fafc 0%, #ffffff 100%);
}

.summary-label {
  font-size: 13px;
  color: #64748b;
}

.summary-value {
  margin-top: 12px;
  font-size: 32px;
  font-weight: 700;
  color: #0f172a;
}

.summary-foot {
  margin-top: 8px;
  font-size: 13px;
  color: #475569;
}

.panel-card {
  border-radius: 20px;
}

.panel-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
}

.panel-tip {
  font-size: 12px;
  color: #94a3b8;
}

.monitor-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 16px;
}

.monitor-item {
  padding: 16px;
  border-radius: 16px;
  background: #f8fafc;
  border: 1px solid #e2e8f0;
}

.monitor-top,
.strategy-line,
.service-item {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
}

.metric-box {
  display: grid;
  gap: 8px;
}

.metric-box strong {
  font-size: 28px;
  color: #1e293b;
}

.service-status {
  display: grid;
  gap: 12px;
  margin-top: 16px;
}

.strategy-list {
  display: grid;
  gap: 16px;
}

.strategy-item {
  padding: 16px;
  border-radius: 16px;
  background: #f8fafc;
  border: 1px solid #e2e8f0;
}

@media (max-width: 1280px) {
  .summary-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

@media (max-width: 960px) {
  .hero-panel,
  .content-grid,
  .summary-grid,
  .monitor-grid {
    grid-template-columns: 1fr;
  }

  .hero-panel {
    flex-direction: column;
  }

  .panel-header {
    align-items: flex-start;
    flex-direction: column;
  }
}
</style>
