<script setup lang="ts">
import { computed, onMounted, onUnmounted, reactive, ref } from "vue"
import { ElMessage } from "element-plus"
import { deleteFaqApi, exportFaqApi, getFaqListApi, getKnowledgeStatusApi } from "@@/apis/knowledge"
import type { Faq, FaqListParams, KnowledgeBuildTask, KnowledgeStatus } from "@@/apis/knowledge/types"
import { formatDateTime } from "@@/utils/datetime"
import FaqDialog from "./components/FaqDialog.vue"
import FaqSearch from "./components/FaqSearch.vue"
import FaqUploadDialog from "./components/FaqUploadDialog.vue"
import ConfirmDialog from "../../../components/ConfirmDialog/index.vue"

defineOptions({
  name: "KnowledgeFaq"
})

const loading = ref(false)
const dialogVisible = ref(false)
const uploadVisible = ref(false)
const confirmVisible = ref(false)
const deleteSubmitting = ref(false)
const dialogType = ref<"create" | "edit">("create")
const editId = ref<string>()
const editRow = ref<Faq | null>(null)
const tableData = ref<Faq[]>([])
const total = ref(0)
const pendingDeleteFaq = ref<Faq | null>(null)
const buildStatus = ref<KnowledgeStatus | null>(null)
const buildPollingTimer = ref<number | null>(null)

const searchForm = reactive<FaqListParams>({
  page: 1,
  page_size: 10
})

const latestFaqBuild = computed<KnowledgeBuildTask | null>(() => buildStatus.value?.recent_builds?.faq?.[0] ?? null)
const isFaqBuildRunning = computed(() => ["queued", "building", "activating"].includes(latestFaqBuild.value?.status ?? ""))
const tableBusy = computed(() => loading.value || deleteSubmitting.value || isFaqBuildRunning.value)

const deleteConfirmMessage = computed(() => {
  if (!pendingDeleteFaq.value) return "确认删除这条 FAQ 吗？"
  return `确认删除 FAQ“${pendingDeleteFaq.value.question}”吗？删除后不可恢复。`
})

const faqBuildAlertType = computed(() => {
  if (!latestFaqBuild.value) return "info"
  return latestFaqBuild.value.status === "failed" ? "error" : latestFaqBuild.value.status === "completed" ? "success" : "warning"
})

const faqBuildAlertTitle = computed(() => {
  const task = latestFaqBuild.value
  if (!task) return "当前暂无 FAQ 构建任务"
  if (task.status === "failed") return "FAQ 构建失败"
  if (task.status === "completed") return "FAQ 构建已完成"
  return "FAQ 构建进行中"
})

const faqBuildDescription = computed(() => {
  const task = latestFaqBuild.value
  if (!task) {
    return `当前 FAQ 数量 ${buildStatus.value?.faq_count ?? total.value}，活动版本 ${buildStatus.value?.faq_active_version ?? "-"}`
  }

  const activeVersion = buildStatus.value?.faq_active_version ?? "-"
  if (task.status === "failed") {
    return `${task.operation} 失败：${task.error || "未知错误"}`
  }
  if (task.status === "completed") {
    return `最近任务 ${task.operation} 已完成，活动版本 ${activeVersion}，FAQ 数量 ${buildStatus.value?.faq_count ?? total.value}`
  }
  return `正在执行 ${task.operation}，任务 ID ${task.task_id.slice(0, 8)}，活动版本 ${activeVersion}`
})

function getSourceMeta(source?: string) {
  if (!source) return { label: "未知来源", type: "info" as const, detail: "-" }
  if (source === "admin_backend") return { label: "后台新增", type: "success" as const, detail: source }
  if (source === "admin_backend_upload") return { label: "JSON 导入", type: "warning" as const, detail: source }
  if (source === "manual_input") return { label: "手工录入", type: "primary" as const, detail: source }
  if (source === "faq_database") return { label: "FAQ 基础库", type: "info" as const, detail: source }
  return {
    label: source.length > 12 ? `${source.slice(0, 12)}...` : source,
    type: "info" as const,
    detail: source
  }
}

function downloadJson(filename: string, payload: unknown) {
  const blob = new Blob([JSON.stringify(payload, null, 2)], { type: "application/json;charset=utf-8" })
  const url = URL.createObjectURL(blob)
  const link = document.createElement("a")
  link.href = url
  link.download = filename
  link.click()
  URL.revokeObjectURL(url)
}

async function fetchData() {
  loading.value = true
  try {
    const res = await getFaqListApi(searchForm)
    tableData.value = Array.isArray(res.data) ? res.data : []
    total.value = res.total ?? 0
    searchForm.page = res.page ?? searchForm.page ?? 1
    searchForm.page_size = res.page_size ?? searchForm.page_size ?? 10
  } catch (error) {
    ElMessage.error(error instanceof Error ? error.message : "获取 FAQ 列表失败")
  } finally {
    loading.value = false
  }
}

async function fetchBuildStatus() {
  try {
    const res = await getKnowledgeStatusApi()
    buildStatus.value = res.data
  } catch (error) {
    console.warn("Get FAQ build status failed", error)
  }
}

function stopBuildPolling() {
  if (buildPollingTimer.value !== null) {
    window.clearInterval(buildPollingTimer.value)
    buildPollingTimer.value = null
  }
}

function startBuildPolling() {
  if (buildPollingTimer.value !== null) return
  buildPollingTimer.value = window.setInterval(async () => {
    await fetchBuildStatus()
    if (!isFaqBuildRunning.value) {
      stopBuildPolling()
      await fetchData()
    }
  }, 3000)
}

async function refreshPageState() {
  await Promise.all([fetchData(), fetchBuildStatus()])
  if (isFaqBuildRunning.value) {
    startBuildPolling()
  } else {
    stopBuildPolling()
  }
}

function handleSearch(params: FaqListParams) {
  searchForm.page = params.page ?? 1
  searchForm.page_size = params.page_size ?? searchForm.page_size ?? 10
  refreshPageState()
}

function handleReset() {
  searchForm.page = 1
  searchForm.page_size = 10
  refreshPageState()
}

function handleCreate() {
  dialogType.value = "create"
  editId.value = undefined
  editRow.value = null
  dialogVisible.value = true
}

function handleUpload() {
  uploadVisible.value = true
}

async function handleExport() {
  try {
    const res = await exportFaqApi()
    downloadJson(`faq_export_${Date.now()}.json`, res.data)
    ElMessage.success(`已导出 ${res.data.total_count} 条 FAQ`)
  } catch (error) {
    ElMessage.error(error instanceof Error ? error.message : "导出失败")
  }
}

function handleEdit(row: Faq) {
  dialogType.value = "edit"
  editId.value = row.id
  editRow.value = row
  dialogVisible.value = true
}

function handleDelete(row: Faq) {
  pendingDeleteFaq.value = row
  confirmVisible.value = true
}

async function handleConfirmDelete() {
  if (!pendingDeleteFaq.value || deleteSubmitting.value) return
  deleteSubmitting.value = true
  try {
    await deleteFaqApi(pendingDeleteFaq.value.id)
    ElMessage.success("删除成功")
    if (tableData.value.length === 1 && (searchForm.page ?? 1) > 1) {
      searchForm.page = (searchForm.page ?? 1) - 1
    }
    await refreshPageState()
  } catch (error) {
    const message = error instanceof Error ? error.message : "删除失败"
    if (message.includes("vector store build already in progress")) {
      ElMessage.warning("后台仍在处理上一次 FAQ 构建任务，请稍候刷新列表查看结果")
    } else if (message.includes("timeout") || message.includes("Timeout")) {
      ElMessage.warning("后台仍在处理 FAQ 删除任务，已延长等待时间；如仍未完成，请稍后刷新列表确认结果")
    } else {
      ElMessage.error(message)
    }
  } finally {
    deleteSubmitting.value = false
    confirmVisible.value = false
    pendingDeleteFaq.value = null
  }
}

function handleCancelDelete() {
  if (deleteSubmitting.value) return
  confirmVisible.value = false
  pendingDeleteFaq.value = null
}

function handlePageChange(page: number) {
  searchForm.page = page
  refreshPageState()
}

function handleSizeChange(pageSize: number) {
  searchForm.page = 1
  searchForm.page_size = pageSize
  refreshPageState()
}

async function handleDialogSuccess() {
  dialogVisible.value = false
  uploadVisible.value = false
  searchForm.page = 1
  await refreshPageState()
}

onMounted(async () => {
  await refreshPageState()
})

onUnmounted(() => {
  stopBuildPolling()
})
</script>

<template>
  <div class="app-container">
    <el-card shadow="never">
      <FaqSearch :form="searchForm" @search="handleSearch" @reset="handleReset" />
    </el-card>

    <el-alert
      class="build-alert"
      :title="faqBuildAlertTitle"
      :description="faqBuildDescription"
      :type="faqBuildAlertType"
      :closable="false"
      show-icon
    />

    <el-card shadow="never" class="table-card">
      <template #header>
        <div class="card-header">
          <div>
            <div class="card-title">FAQ 知识库</div>
            <div class="card-subtitle">支持增量导入、全量覆盖重建、JSON 导出和单条 FAQ 删除。</div>
          </div>
          <div class="header-actions">
            <el-button :disabled="tableBusy" @click="handleExport">导出数据</el-button>
            <el-button type="success" :disabled="tableBusy" @click="handleUpload">
              <el-icon><Upload /></el-icon>
              JSON 导入
            </el-button>
            <el-button type="primary" :disabled="tableBusy" @click="handleCreate">
              <el-icon><Plus /></el-icon>
              新增 FAQ
            </el-button>
          </div>
        </div>
      </template>

      <el-table v-loading="tableBusy" :data="tableData" border style="width: 100%">
        <el-table-column prop="id" label="ID" width="120">
          <template #default="{ row }">
            {{ row.id.length > 8 ? `${row.id.slice(0, 4)}...${row.id.slice(-4)}` : row.id }}
          </template>
        </el-table-column>
        <el-table-column prop="question" label="问题" min-width="260" />
        <el-table-column prop="answer" label="答案" min-width="340" show-overflow-tooltip />
        <el-table-column prop="source" label="来源" width="160">
          <template #default="{ row }">
            <el-tooltip :content="getSourceMeta(row.source).detail" placement="top">
              <el-tag :type="getSourceMeta(row.source).type" effect="light" round>
                {{ getSourceMeta(row.source).label }}
              </el-tag>
            </el-tooltip>
          </template>
        </el-table-column>
        <el-table-column prop="created_at" label="创建时间" width="180">
          <template #default="{ row }">
            {{ row.created_at ? formatDateTime(row.created_at) : "-" }}
          </template>
        </el-table-column>
        <el-table-column label="操作" width="160" fixed="right">
          <template #default="{ row }">
            <el-button type="primary" link :disabled="tableBusy" @click="handleEdit(row)">编辑</el-button>
            <el-button type="danger" link :disabled="tableBusy" @click="handleDelete(row)">删除</el-button>
          </template>
        </el-table-column>
      </el-table>

      <div class="pagination-container">
        <el-pagination
          v-model:current-page="searchForm.page"
          v-model:page-size="searchForm.page_size"
          :page-sizes="[10, 20, 50, 100]"
          :total="total"
          background
          layout="total, sizes, prev, pager, next, jumper"
          @current-change="handlePageChange"
          @size-change="handleSizeChange"
        />
      </div>
    </el-card>

    <FaqDialog v-model:visible="dialogVisible" :type="dialogType" :id="editId" :row-data="editRow" @success="handleDialogSuccess" />
    <FaqUploadDialog v-model:visible="uploadVisible" @success="handleDialogSuccess" />
    <ConfirmDialog
      v-model:visible="confirmVisible"
      title="确认删除"
      :message="deleteConfirmMessage"
      :pending="deleteSubmitting"
      :confirm-text="deleteSubmitting ? '删除中...' : '确认删除'"
      :cancel-text="deleteSubmitting ? '处理中' : '取消'"
      @confirm="handleConfirmDelete"
      @cancel="handleCancelDelete"
    />
  </div>
</template>

<style scoped lang="scss">
.app-container {
  padding: 20px;
}

.build-alert {
  margin-top: 20px;
}

.table-card {
  margin-top: 20px;
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 16px;
}

.card-title {
  font-size: 18px;
  font-weight: 600;
  color: var(--el-text-color-primary);
}

.card-subtitle {
  margin-top: 4px;
  font-size: 13px;
  color: var(--el-text-color-secondary);
}

.header-actions {
  display: flex;
  gap: 12px;
  flex-wrap: wrap;
}

.pagination-container {
  display: flex;
  justify-content: flex-end;
  margin-top: 20px;
}

@media (max-width: 960px) {
  .card-header {
    align-items: flex-start;
    flex-direction: column;
  }

  .header-actions {
    width: 100%;
  }
}
</style>
