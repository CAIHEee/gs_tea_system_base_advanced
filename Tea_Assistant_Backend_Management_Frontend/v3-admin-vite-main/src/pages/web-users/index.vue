<script setup lang="ts">
import { onMounted, reactive, ref, computed } from "vue"
import { ElMessage } from "element-plus"
import { getWebUserListApi, updateWebUserApi, deleteWebUserApi } from "@@/apis/webUsers"
import type { WebUser, WebUserListParams } from "@@/apis/webUsers/types"
import { formatDateTime } from "@@/utils/datetime"
import UserDetail from "./components/UserDetail.vue"
import UserSearch from "./components/UserSearch.vue"
import ConfirmDialog from "../../components/ConfirmDialog/index.vue"

defineOptions({
  name: "WebUsersIndex"
})

const loading = ref(false)
const detailVisible = ref(false)
const confirmVisible = ref(false)
const currentUser = ref<WebUser | null>(null)
const pendingDeleteUser = ref<WebUser | null>(null)

const deleteConfirmMessage = computed(() => {
  if (!pendingDeleteUser.value) return "确认删除该用户吗？"
  const name = pendingDeleteUser.value.username || pendingDeleteUser.value.nickname || `ID: ${pendingDeleteUser.value.id}`
  return `确认删除用户 "${name}" 吗？删除后不可恢复。`
})

const searchForm = reactive<WebUserListParams>({
  page: 1,
  page_size: 10
})

const tableData = ref<WebUser[]>([])
const total = ref(0)

async function fetchData() {
  loading.value = true
  try {
    const params: WebUserListParams = {
      page: searchForm.page,
      page_size: searchForm.page_size
    }
    if (searchForm.keyword) params.keyword = searchForm.keyword
    if (searchForm.is_active !== undefined) params.is_active = searchForm.is_active

    const res = await getWebUserListApi(params)
    tableData.value = res.data
    total.value = res.total
  } catch (error) {
    ElMessage.error(error instanceof Error ? error.message : "获取用户列表失败")
  } finally {
    loading.value = false
  }
}

function handleSearch() {
  searchForm.page = 1
  fetchData()
}

function handleReset() {
  searchForm.page = 1
  searchForm.keyword = undefined
  searchForm.is_active = undefined
  fetchData()
}

function handleViewDetail(row: WebUser) {
  currentUser.value = row
  detailVisible.value = true
}

async function handleDelete(row: WebUser) {
  pendingDeleteUser.value = row
  confirmVisible.value = true
}

async function handleConfirmDelete() {
  if (!pendingDeleteUser.value) return
  try {
    await deleteWebUserApi(pendingDeleteUser.value.id)
    ElMessage.success("删除成功")
    if (tableData.value.length === 1 && (searchForm.page ?? 1) > 1) {
      searchForm.page = (searchForm.page ?? 1) - 1
    }
    fetchData()
  } catch (error) {
    ElMessage.error(error instanceof Error ? error.message : "删除失败")
  } finally {
    confirmVisible.value = false
    pendingDeleteUser.value = null
  }
}

function handleCancelDelete() {
  confirmVisible.value = false
  pendingDeleteUser.value = null
}

async function handleStatusChange(row: WebUser) {
  try {
    await updateWebUserApi(row.id, { is_active: row.is_active })
    ElMessage.success("用户状态更新成功")
  } catch (error) {
    row.is_active = !row.is_active
    ElMessage.error(error instanceof Error ? error.message : "状态更新失败")
  }
}

function handlePageChange(page: number) {
  searchForm.page = page
  fetchData()
}

function handlePageSizeChange(pageSize: number) {
  searchForm.page = 1
  searchForm.page_size = pageSize
  fetchData()
}

onMounted(() => {
  fetchData()
})
</script>

<template>
  <div class="app-container">
    <el-card shadow="never">
      <UserSearch
        :form="searchForm"
        @search="handleSearch"
        @reset="handleReset"
      />
    </el-card>

    <el-card shadow="never" class="table-card">
      <template #header>
        <div class="card-header">
          <span>用户列表</span>
        </div>
      </template>

      <el-table
        v-loading="loading"
        :data="tableData"
        border
        style="width: 100%"
      >
        <el-table-column prop="id" label="ID" width="80" />
        <el-table-column prop="username" label="账号" min-width="180">
          <template #default="{ row }">
            {{ row.username || "-" }}
          </template>
        </el-table-column>
        <el-table-column prop="nickname" label="昵称" min-width="160">
          <template #default="{ row }">
            {{ row.nickname || "-" }}
          </template>
        </el-table-column>
        <el-table-column prop="is_active" label="状态" width="100">
          <template #default="{ row }">
            <el-switch
              v-model="row.is_active"
              @change="handleStatusChange(row)"
            />
          </template>
        </el-table-column>
        <el-table-column prop="session_count" label="会话数" width="100" />
        <el-table-column prop="last_login" label="最后登录" width="180">
          <template #default="{ row }">
            {{ row.last_login ? formatDateTime(row.last_login) : "-" }}
          </template>
        </el-table-column>
        <el-table-column prop="created_at" label="注册时间" width="180">
          <template #default="{ row }">
            {{ formatDateTime(row.created_at) }}
          </template>
        </el-table-column>
        <el-table-column label="操作" width="160" fixed="right">
          <template #default="{ row }">
            <el-button type="primary" link @click="handleViewDetail(row)">
              详情
            </el-button>
            <el-button type="danger" link @click="handleDelete(row)">
              删除
            </el-button>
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
          @size-change="handlePageSizeChange"
          @current-change="handlePageChange"
        />
      </div>
    </el-card>

    <UserDetail
      v-model:visible="detailVisible"
      :user="currentUser"
    />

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
}

.pagination-container {
  display: flex;
  justify-content: flex-end;
  margin-top: 20px;
}
</style>
