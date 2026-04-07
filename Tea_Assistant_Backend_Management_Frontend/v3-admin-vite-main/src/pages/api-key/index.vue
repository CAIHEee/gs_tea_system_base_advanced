<script setup lang="ts">
import { computed, onMounted, reactive, ref } from "vue"
import { ElMessage } from "element-plus"
import { createApiKeyApi, deleteApiKeyApi, getApiKeyListApi, testApiKeyApi } from "@/common/apis/apiKey"
import type { ApiKey, ApiKeyCreateParams, ApiKeyListParams, ApiKeyProvider } from "@/common/apis/apiKey/types"
import { API_KEY_PROVIDERS } from "@/common/apis/apiKey/types"
import { formatDateTime } from "@@/utils/datetime"
import ApiKeyDialog from "./components/ApiKeyDialog.vue"
import ConfirmDialog from "../../components/ConfirmDialog/index.vue"

defineOptions({
  name: "ApiKey"
})

const loading = ref(false)
const dialogVisible = ref(false)
const confirmVisible = ref(false)
const editId = ref<number>()
const total = ref(0)
const tableData = ref<ApiKey[]>([])
const pendingDeleteKey = ref<ApiKey | null>(null)

const deleteConfirmMessage = computed(() => {
  if (!pendingDeleteKey.value) return "确认删除该 API Key 吗？"
  return `确认删除 API Key "${pendingDeleteKey.value.name}" 吗？`
})

const filters = reactive<ApiKeyListParams>({
  page: 1,
  page_size: 10,
  provider: undefined,
  is_active: undefined
})

const quickCreate = reactive<ApiKeyCreateParams>({
  name: "",
  provider: "tongyi",
  api_key: ""
})

const providerLabelMap = Object.fromEntries(API_KEY_PROVIDERS.map(item => [item.value, item.label])) as Record<ApiKeyProvider, string>

const activeCount = computed(() => tableData.value.filter(item => item.is_active).length)

function getProviderLabel(provider: ApiKeyProvider) {
  return providerLabelMap[provider] || provider
}

async function fetchData() {
  loading.value = true
  try {
    const res = await getApiKeyListApi(filters)
    tableData.value = res.data
    total.value = res.total
  } catch (error) {
    ElMessage.error(error instanceof Error ? error.message : "获取 API Key 列表失败")
  } finally {
    loading.value = false
  }
}

function handleCreate() {
  editId.value = undefined
  dialogVisible.value = true
}

function handleEdit(row: ApiKey) {
  editId.value = row.id
  dialogVisible.value = true
}

async function handleDelete(row: ApiKey) {
  pendingDeleteKey.value = row
  confirmVisible.value = true
}

async function handleConfirmDelete() {
  if (!pendingDeleteKey.value) return
  try {
    await deleteApiKeyApi(pendingDeleteKey.value.id)
    ElMessage.success("删除成功")
    fetchData()
  } catch (error) {
    ElMessage.error(error instanceof Error ? error.message : "删除失败")
  } finally {
    confirmVisible.value = false
    pendingDeleteKey.value = null
  }
}

function handleCancelDelete() {
  confirmVisible.value = false
  pendingDeleteKey.value = null
}

async function handleTest(row: ApiKey) {
  try {
    const res = await testApiKeyApi(row.id)
    ElMessage.success(res.data?.message || res.message || "测试通过")
  } catch (error) {
    ElMessage.error(error instanceof Error ? error.message : "测试失败")
  }
}

async function handleQuickCreate() {
  if (!quickCreate.name.trim() || !quickCreate.api_key.trim()) {
    ElMessage.warning("请填写名称和 API Key")
    return
  }

  loading.value = true
  try {
    await createApiKeyApi({
      name: quickCreate.name.trim(),
      provider: quickCreate.provider,
      api_key: quickCreate.api_key.trim()
    })
    ElMessage.success("保存成功，已通知 RAG 服务重载配置")
    quickCreate.name = ""
    quickCreate.api_key = ""
    await fetchData()
  } catch (error) {
    ElMessage.error(error instanceof Error ? error.message : "保存失败")
  } finally {
    loading.value = false
  }
}

function handleDialogSuccess() {
  dialogVisible.value = false
  fetchData()
}

function handleFilterReset() {
  filters.page = 1
  filters.page_size = 10
  filters.provider = undefined
  filters.is_active = undefined
  fetchData()
}

onMounted(() => {
  fetchData()
})
</script>

<template>
  <div class="app-container api-key-page">
    <div class="hero-grid">
      <el-card shadow="never" class="hero-card">
        <div class="hero-eyebrow">运行时配置</div>
        <div class="hero-title">API Key 管理</div>
        <div class="hero-text">
          密钥会加密存储在 MySQL 中。当前全系统只允许一个激活密钥，保存后会自动通知 RAG
          服务热重载。
        </div>
        <div class="hero-metrics">
          <div class="metric-card">
            <div class="metric-label">密钥总数</div>
            <div class="metric-value">{{ total }}</div>
          </div>
          <div class="metric-card">
            <div class="metric-label">当前激活</div>
            <div class="metric-value">{{ activeCount }}</div>
          </div>
        </div>
      </el-card>

      <el-card shadow="never" class="quick-card">
        <template #header>
          <div class="panel-header">
            <span>快速新增</span>
          </div>
        </template>

        <div class="quick-form">
          <el-input v-model="quickCreate.name" placeholder="配置名称" />
          <el-select v-model="quickCreate.provider" placeholder="选择服务商">
            <el-option
              v-for="item in API_KEY_PROVIDERS"
              :key="item.value"
              :label="item.label"
              :value="item.value"
            />
          </el-select>
          <el-input
            v-model="quickCreate.api_key"
            type="password"
            show-password
            placeholder="请输入 API Key"
          />
          <div class="quick-actions">
            <el-button @click="handleCreate">高级表单</el-button>
            <el-button type="primary" :loading="loading" @click="handleQuickCreate">保存密钥</el-button>
          </div>
        </div>
      </el-card>
    </div>

    <el-card shadow="never" class="table-card">
      <template #header>
        <div class="panel-header">
          <span>密钥列表</span>
          <div class="filter-actions">
            <el-select v-model="filters.provider" clearable placeholder="服务商" style="width: 140px" @change="fetchData">
              <el-option
                v-for="item in API_KEY_PROVIDERS"
                :key="item.value"
                :label="item.label"
                :value="item.value"
              />
            </el-select>
            <el-select v-model="filters.is_active" clearable placeholder="状态" style="width: 120px" @change="fetchData">
              <el-option label="激活" :value="true" />
              <el-option label="停用" :value="false" />
            </el-select>
            <el-button @click="handleFilterReset">重置</el-button>
          </div>
        </div>
      </template>

      <el-table v-loading="loading" :data="tableData" border>
        <el-table-column prop="name" label="名称" min-width="180" />
        <el-table-column prop="provider" label="服务商" width="140">
          <template #default="{ row }">
            <el-tag effect="plain">{{ getProviderLabel(row.provider as ApiKeyProvider) }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="is_active" label="状态" width="110">
          <template #default="{ row }">
            <el-tag :type="row.is_active ? 'success' : 'info'">
              {{ row.is_active ? "激活" : "停用" }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="created_at" label="创建时间" width="180">
          <template #default="{ row }">
            {{ formatDateTime(row.created_at) }}
          </template>
        </el-table-column>
        <el-table-column prop="updated_at" label="更新时间" width="180">
          <template #default="{ row }">
            {{ formatDateTime(row.updated_at) }}
          </template>
        </el-table-column>
        <el-table-column label="操作" width="200" fixed="right">
          <template #default="{ row }">
            <el-button type="primary" link @click="handleEdit(row)">编辑</el-button>
            <el-button type="success" link @click="handleTest(row)">测试</el-button>
            <el-button type="danger" link @click="handleDelete(row)">删除</el-button>
          </template>
        </el-table-column>
      </el-table>

      <div class="pagination-container">
        <el-pagination
          v-model:current-page="filters.page"
          v-model:page-size="filters.page_size"
          :page-sizes="[10, 20, 50, 100]"
          :total="total"
          background
          layout="total, sizes, prev, pager, next, jumper"
          @size-change="fetchData"
          @current-change="fetchData"
        />
      </div>
    </el-card>

    <ApiKeyDialog v-model:visible="dialogVisible" :id="editId" @success="handleDialogSuccess" />
    <ConfirmDialog
      v-model:visible="confirmVisible"
      title="删除确认"
      :message="deleteConfirmMessage"
      type="warning"
      confirm-text="确认删除"
      @confirm="handleConfirmDelete"
      @cancel="handleCancelDelete"
    />
  </div>
</template>

<style scoped lang="scss">
.api-key-page {
  display: grid;
  gap: 20px;
}

.hero-grid {
  display: grid;
  grid-template-columns: 1.6fr 1fr;
  gap: 20px;
}

.hero-card {
  background:
    radial-gradient(circle at top left, rgba(39, 110, 241, 0.14), transparent 34%),
    linear-gradient(135deg, #f7fbff 0%, #f3f7f2 100%);
  border: 1px solid rgba(39, 110, 241, 0.08);
}

.hero-eyebrow {
  font-size: 12px;
  font-weight: 700;
  letter-spacing: 0.08em;
  text-transform: uppercase;
  color: #276ef1;
}

.hero-title {
  margin-top: 10px;
  font-size: 28px;
  font-weight: 700;
  color: #14213d;
}

.hero-text {
  margin-top: 10px;
  max-width: 640px;
  line-height: 1.75;
  color: #516070;
}

.hero-metrics {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 14px;
  margin-top: 22px;
}

.metric-card {
  padding: 16px 18px;
  border-radius: 14px;
  background: rgba(255, 255, 255, 0.9);
  border: 1px solid var(--el-border-color-lighter);
}

.metric-label {
  font-size: 12px;
  color: var(--el-text-color-secondary);
}

.metric-value {
  margin-top: 6px;
  font-size: 26px;
  font-weight: 700;
  color: #1d3557;
}

.quick-card,
.table-card {
  border-radius: 18px;
}

.quick-form {
  display: grid;
  gap: 14px;
}

.panel-header,
.filter-actions,
.quick-actions {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}

.filter-actions {
  justify-content: flex-end;
}

.pagination-container {
  display: flex;
  justify-content: flex-end;
  margin-top: 20px;
}

@media (max-width: 960px) {
  .hero-grid {
    grid-template-columns: 1fr;
  }

  .panel-header {
    align-items: flex-start;
    flex-direction: column;
  }

  .filter-actions {
    width: 100%;
    flex-wrap: wrap;
    justify-content: flex-start;
  }
}
</style>
