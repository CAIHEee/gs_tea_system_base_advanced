<script setup lang="ts">
import { computed, onMounted, reactive, ref } from "vue"
import { ElMessage } from "element-plus"
import { deleteDocumentApi, getDocumentListApi } from "@@/apis/knowledge"
import type { Document, DocumentListParams } from "@@/apis/knowledge/types"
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
const tableData = ref<Document[]>([])
const total = ref(0)
const pendingDeleteDoc = ref<Document | null>(null)

const searchForm = reactive<DocumentListParams>({
  page: 1,
  page_size: 10
})

const deleteConfirmMessage = computed(() => {
  if (!pendingDeleteDoc.value) return "确认删除这条文档记录吗？"
  const name = pendingDeleteDoc.value.source || `ID: ${pendingDeleteDoc.value.id.slice(0, 8)}`
  return `确认删除文档“${name}”吗？删除后不可恢复。`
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

function handleSearch(params: DocumentListParams) {
  searchForm.page = params.page ?? 1
  searchForm.page_size = params.page_size ?? searchForm.page_size ?? 10
  fetchData()
}

function handleReset() {
  searchForm.page = 1
  searchForm.page_size = 10
  fetchData()
}

function handleCreate() {
  dialogVisible.value = true
}

function handleUpload() {
  uploadVisible.value = true
}

function handleDelete(row: Document) {
  pendingDeleteDoc.value = row
  confirmVisible.value = true
}

async function handleConfirmDelete() {
  if (!pendingDeleteDoc.value) return
  try {
    await deleteDocumentApi(pendingDeleteDoc.value.id)
    ElMessage.success("删除成功")
    if (tableData.value.length === 1 && (searchForm.page ?? 1) > 1) {
      searchForm.page = (searchForm.page ?? 1) - 1
    }
    await fetchData()
  } catch (error) {
    ElMessage.error(error instanceof Error ? error.message : "删除失败")
  } finally {
    confirmVisible.value = false
    pendingDeleteDoc.value = null
  }
}

function handleCancelDelete() {
  confirmVisible.value = false
  pendingDeleteDoc.value = null
}

function handlePageChange(page: number) {
  searchForm.page = page
  fetchData()
}

function handleSizeChange(pageSize: number) {
  searchForm.page = 1
  searchForm.page_size = pageSize
  fetchData()
}

function handleDialogSuccess() {
  dialogVisible.value = false
  uploadVisible.value = false
  searchForm.page = 1
  fetchData()
}

onMounted(() => {
  fetchData()
})
</script>

<template>
  <div class="app-container">
    <el-card shadow="never">
      <DocumentSearch :form="searchForm" @search="handleSearch" @reset="handleReset" />
    </el-card>

    <el-card shadow="never" class="table-card">
      <template #header>
        <div class="card-header">
          <div>
            <div class="card-title">文档知识库</div>
            <div class="card-subtitle">支持分页查看文档切片，最新导入内容会优先显示在最前面。</div>
          </div>
          <div class="header-actions">
            <el-button type="success" @click="handleUpload">
              <el-icon><Upload /></el-icon>
              上传文档
            </el-button>
            <el-button type="primary" @click="handleCreate">
              <el-icon><Plus /></el-icon>
              文本导入
            </el-button>
          </div>
        </div>
      </template>

      <el-table v-loading="loading" :data="tableData" border style="width: 100%">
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
        <el-table-column label="操作" width="120" fixed="right">
          <template #default="{ row }">
            <el-button type="danger" link @click="handleDelete(row)">删除</el-button>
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
      confirm-text="确认删除"
      cancel-text="取消"
      @confirm="handleConfirmDelete"
      @cancel="handleCancelDelete"
    />
  </div>
</template>

<style scoped lang="scss">
.app-container {
  padding: 20px;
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
    flex-wrap: wrap;
  }
}
</style>
