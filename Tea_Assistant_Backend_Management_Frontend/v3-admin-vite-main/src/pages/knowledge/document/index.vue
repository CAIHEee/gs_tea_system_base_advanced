<script setup lang="ts">
import { computed, onMounted, onUnmounted, reactive, ref } from "vue"
import { ElMessage } from "element-plus"
import { deleteDocumentApi, deleteDocumentBySourceApi, exportDocumentsApi, getDocumentListApi, getKnowledgeStatusApi } from "@@/apis/knowledge"
import type { Document, DocumentListParams, KnowledgeBuildTask, KnowledgeStatus } from "@@/apis/knowledge/types"
import { formatDateTime } from "@@/utils/datetime"
import DocumentDialog from "./components/DocumentDialog.vue"
import DocumentSearch from "./components/DocumentSearch.vue"
import DocumentUpload from "./components/DocumentUpload.vue"
import ConfirmDialog from "../../../components/ConfirmDialog/index.vue"

defineOptions({
  name: "KnowledgeDocument"
})

const loading = ref(false)
const dialogVisible = ref(false)
const uploadVisible = ref(false)
const confirmVisible = ref(false)
const deleteSubmitting = ref(false)
const confirmMode = ref<"chunk" | "source">("chunk")
const tableData = ref<Document[]>([])
const total = ref(0)
const pendingDeleteDoc = ref<Document | null>(null)
const buildStatus = ref<KnowledgeStatus | null>(null)
const buildPollingTimer = ref<number | null>(null)

const searchForm = reactive<DocumentListParams>({
  page: 1,
  page_size: 10
})

const latestDocumentBuild = computed<KnowledgeBuildTask | null>(() => buildStatus.value?.recent_builds?.document?.[0] ?? null)
const isDocumentBuildRunning = computed(() => ["queued", "building", "activating"].includes(latestDocumentBuild.value?.status ?? ""))
const tableBusy = computed(() => loading.value || deleteSubmitting.value || isDocumentBuildRunning.value)

const deleteConfirmMessage = computed(() => {
  if (!pendingDeleteDoc.value) return "确认删除这条文档记录吗？"
  const name = pendingDeleteDoc.value.source || `ID: ${pendingDeleteDoc.value.id.slice(0, 8)}`
  if (confirmMode.value === "source") {
    return `确认删除整份文档“${name}”吗？会删除该文档的所有切片。`
  }
  return `确认删除文档切片“${name}”吗？删除后不可恢复。`
})

const documentBuildAlertType = computed(() => {
  if (!latestDocumentBuild.value) return "info"
  return latestDocumentBuild.value.status === "failed" ? "error" : latestDocumentBuild.value.status === "completed" ? "success" : "warning"
})

const documentBuildAlertTitle = computed(() => {
  const task = latestDocumentBuild.value
  if (!task) return "当前暂无文档构建任务"
  if (task.status === "failed") return "文档构建失败"
  if (task.status === "completed") return "文档构建已完成"
  return "文档构建进行中"
})

const documentBuildDescription = computed(() => {
  const task = latestDocumentBuild.value
  if (!task) {
    return `当前文档切片 ${buildStatus.value?.doc_count ?? total.value} 条，活动版本 ${buildStatus.value?.document_active_version ?? "-"}`
  }

  const activeVersion = buildStatus.value?.document_active_version ?? "-"
  if (task.status === "failed") {
    return `${task.operation} 失败：${task.error || "未知错误"}`
  }
  if (task.status === "completed") {
    return `最近任务 ${task.operation} 已完成，活动版本 ${activeVersion}，文档切片 ${buildStatus.value?.doc_count ?? total.value} 条`
  }
  return `正在执行 ${task.operation}，任务 ID ${task.task_id.slice(0, 8)}，活动版本 ${activeVersion}`
})

function getSourceMeta(source?: string) {
  if (!source) return { label: "未知来源", type: "info" as const, detail: "-" }
  if (source === "text_input") return { label: "文本导入", type: "primary" as const, detail: source }
  if (source === "manual_input") return { label: "手工录入", type: "success" as const, detail: source }
  return {
    label: source.length > 18 ? `${source.slice(0, 18)}...` : source,
    type: /\./.test(source) ? "warning" as const : "info" as const,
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
    const res = await getDocumentListApi(searchForm)
    tableData.value = Array.isArray(res.data) ? res.data : []
    total.value = res.total ?? 0
    searchForm.page = res.page ?? searchForm.page ?? 1
    searchForm.page_size = res.page_size ?? searchForm.page_size ?? 10
  } catch (error) {
    ElMessage.error(error instanceof Error ? error.message : "获取文档列表失败")
  } finally {
    loading.value = false
  }
}

async function fetchBuildStatus() {
  try {
    const res = await getKnowledgeStatusApi()
    buildStatus.value = res.data
  } catch (error) {
    console.warn("Get document build status failed", error)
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
    if (!isDocumentBuildRunning.value) {
      stopBuildPolling()
      await fetchData()
    }
  }, 3000)
}

async function refreshPageState() {
  await Promise.all([fetchData(), fetchBuildStatus()])
  if (isDocumentBuildRunning.value) {
    startBuildPolling()
  } else {
    stopBuildPolling()
  }
}

function handleSearch(params: DocumentListParams) {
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
  dialogVisible.value = true
}

function handleUpload() {
  uploadVisible.value = true
}

async function handleExport() {
  try {
    const res = await exportDocumentsApi()
    downloadJson(`documents_export_${Date.now()}.json`, res.data)
    ElMessage.success(`已导出 ${res.data.total_count} 条文档记录`)
  } catch (error) {
    ElMessage.error(error instanceof Error ? error.message : "导出失败")
  }
}

function handleDelete(row: Document) {
  confirmMode.value = "chunk"
  pendingDeleteDoc.value = row
  confirmVisible.value = true
}

function handleDeleteSource(row: Document) {
  confirmMode.value = "source"
  pendingDeleteDoc.value = row
  confirmVisible.value = true
}

async function handleConfirmDelete() {
  if (!pendingDeleteDoc.value || deleteSubmitting.value) return
  deleteSubmitting.value = true
  try {
    if (confirmMode.value === "source") {
      await deleteDocumentBySourceApi(pendingDeleteDoc.value.source)
      ElMessage.success("整份文档删除成功")
    } else {
      await deleteDocumentApi(pendingDeleteDoc.value.id)
      ElMessage.success("切片删除成功")
    }
    if (tableData.value.length === 1 && (searchForm.page ?? 1) > 1) {
      searchForm.page = (searchForm.page ?? 1) - 1
    }
    await refreshPageState()
  } catch (error) {
    const message = error instanceof Error ? error.message : "删除失败"
    if (message.includes("vector store build already in progress")) {
      ElMessage.warning("后台仍在处理上一次文档构建任务，请稍候刷新列表查看结果")
    } else if (message.includes("timeout") || message.includes("Timeout")) {
      ElMessage.warning("后台仍在处理删除任务，已延长等待时间；如仍未完成，请稍后刷新列表确认结果")
    } else {
      ElMessage.error(message)
    }
  } finally {
    deleteSubmitting.value = false
    confirmVisible.value = false
    pendingDeleteDoc.value = null
  }
}

function handleCancelDelete() {
  if (deleteSubmitting.value) return
  confirmVisible.value = false
  pendingDeleteDoc.value = null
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
      <DocumentSearch :form="searchForm" @search="handleSearch" @reset="handleReset" />
    </el-card>

    <el-alert
      class="build-alert"
      :title="documentBuildAlertTitle"
      :description="documentBuildDescription"
      :type="documentBuildAlertType"
      :closable="false"
      show-icon
    />

    <el-card v-loading="deleteSubmitting" shadow="never" class="table-card">
      <template #header>
        <div class="card-header">
          <div>
            <div class="card-title">文档知识库</div>
            <div class="card-subtitle">支持增量导入、全量覆盖重建、JSON 导出，以及按整份文档删除。</div>
          </div>
          <div class="header-actions">
            <el-button :disabled="tableBusy" @click="handleExport">导出数据</el-button>
            <el-button type="success" :disabled="tableBusy" @click="handleUpload">
              <el-icon><Upload /></el-icon>
              上传文档
            </el-button>
            <el-button type="primary" :disabled="tableBusy" @click="handleCreate">
              <el-icon><Plus /></el-icon>
              文本导入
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
        <el-table-column prop="content" label="内容片段" min-width="360" show-overflow-tooltip />
        <el-table-column prop="source" label="来源" width="190">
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
        <el-table-column label="操作" width="220" fixed="right">
          <template #default="{ row }">
            <el-button type="warning" link :disabled="tableBusy" @click="handleDeleteSource(row)">删除整份文档</el-button>
            <el-button type="danger" link :disabled="tableBusy" @click="handleDelete(row)">删除切片</el-button>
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

    <DocumentDialog v-model:visible="dialogVisible" type="create" @success="handleDialogSuccess" />
    <DocumentUpload v-model:visible="uploadVisible" @success="handleDialogSuccess" />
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
