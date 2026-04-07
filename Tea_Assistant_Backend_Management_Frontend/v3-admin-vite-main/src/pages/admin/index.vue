<script setup lang="ts">
import { ref, reactive, onMounted, computed } from "vue"
import { ElMessage } from "element-plus"
import { getUserListApi, deleteUserApi, updateUserApi } from "@/common/apis/admin"
import type { User, UserListParams } from "@/common/apis/admin/types"
import { formatDateTime } from "@@/utils/datetime"
import AdminDialog from "./components/AdminDialog.vue"
import AdminSearch from "./components/AdminSearch.vue"
import ConfirmDialog from "../../components/ConfirmDialog/index.vue"

import { useUserStore } from "@/pinia/stores/user"

defineOptions({
  name: "AdminIndex"
})

const userStore = useUserStore()
const loading = ref(false)
const dialogVisible = ref(false)
const confirmVisible = ref(false)
const dialogType = ref<"create" | "edit">("create")
const editId = ref<number>()
const pendingDeleteUser = ref<User | null>(null)

const deleteConfirmMessage = computed(() => {
  if (!pendingDeleteUser.value) return "确定要删除该管理员吗？"
  return `确定要删除管理员 "${pendingDeleteUser.value.username}" 吗？`
})

const searchForm = reactive<UserListParams>({
  page: 1,
  page_size: 10
})

const tableData = ref<User[]>([])
const total = ref(0)

const columns = [
  { prop: "id", label: "ID", width: 80 },
  { prop: "username", label: "用户名", minWidth: 120 },
  { prop: "role", label: "角色", width: 100 },
  {
    prop: "is_active",
    label: "状态",
    width: 100
  },
  { prop: "created_at", label: "创建时间", width: 180 },
  { prop: "last_login", label: "最后登录", width: 180 },
  {
    prop: "actions",
    label: "操作",
    width: 220,
    fixed: "right"
  }
]

const fetchData = async () => {
  loading.value = true
  try {
    const res = await getUserListApi(searchForm)
    tableData.value = res.data
    total.value = res.total
  } catch (error) {
    ElMessage.error("获取数据失败")
  } finally {
    loading.value = false
  }
}

const handleSearch = (params: UserListParams) => {
  Object.assign(searchForm, params)
  fetchData()
}

const handleReset = () => {
  searchForm.page = 1
  fetchData()
}

const handleCreate = () => {
  dialogType.value = "create"
  dialogVisible.value = true
}

const handleEdit = (row: User) => {
  dialogType.value = "edit"
  editId.value = row.id
  dialogVisible.value = true
}

const handleDelete = async (row: User) => {
  if (row.id === userStore.id) {
    ElMessage.warning("不能删除当前登录的管理员")
    return
  }
  pendingDeleteUser.value = row
  confirmVisible.value = true
}

const handleConfirmDelete = async () => {
  if (!pendingDeleteUser.value) return
  try {
    await deleteUserApi(pendingDeleteUser.value.id)
    ElMessage.success("删除成功")
    fetchData()
  } catch (error) {
    ElMessage.error("删除失败")
  } finally {
    confirmVisible.value = false
    pendingDeleteUser.value = null
  }
}

const handleCancelDelete = () => {
  confirmVisible.value = false
  pendingDeleteUser.value = null
}

const handleStatusChange = async (row: User) => {
  try {
    await updateUserApi(row.id, { is_active: row.is_active })
    ElMessage.success("状态更新成功")
  } catch (error) {
    row.is_active = !row.is_active
    ElMessage.error("状态更新失败")
  }
}

const handleDialogSuccess = () => {
  dialogVisible.value = false
  fetchData()
}

const handlePageChange = (page: number) => {
  searchForm.page = page
  fetchData()
}

const handlePageSizeChange = (pageSize: number) => {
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
      <AdminSearch
        :form="searchForm"
        @search="handleSearch"
        @reset="handleReset"
      />
    </el-card>

    <el-card shadow="never" class="table-card">
      <template #header>
        <div class="card-header">
          <span>管理员列表</span>
          <el-button type="primary" @click="handleCreate">
            <el-icon><Plus /></el-icon>
            新增管理员
          </el-button>
        </div>
      </template>

      <el-table
        v-loading="loading"
        :data="tableData"
        border
        style="width: 100%"
      >
        <el-table-column
          v-for="col in columns"
          :key="col.prop"
          :prop="col.prop"
          :label="col.label"
          :width="col.width"
          :min-width="col.minWidth"
          :fixed="col.fixed"
        >
          <template #default="{ row }" v-if="col.prop === 'is_active'">
            <el-switch
              v-model="row.is_active"
              @change="handleStatusChange(row)"
            />
          </template>
          <template #default="{ row }" v-if="col.prop === 'created_at'">
            {{ formatDateTime(row.created_at) }}
          </template>
          <template #default="{ row }" v-if="col.prop === 'last_login'">
            {{ row.last_login ? formatDateTime(row.last_login) : "-" }}
          </template>
          <template #default="{ row }" v-if="col.prop === 'actions'">
            <el-button type="primary" link @click="handleEdit(row)">
              编辑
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

    <AdminDialog
      v-model:visible="dialogVisible"
      :type="dialogType"
      :id="editId"
      @success="handleDialogSuccess"
    />

    <ConfirmDialog
      v-model:visible="confirmVisible"
      title="删除确认"
      :message="deleteConfirmMessage"
      type="warning"
      confirm-text="确定删除"
      @confirm="handleConfirmDelete"
      @cancel="handleCancelDelete"
    />

    <el-card shadow="never" class="perm-card">
      <template #header>
        <div class="card-header">
          <span>角色权限说明</span>
        </div>
      </template>
      <el-descriptions :column="2" border>
        <el-descriptions-item label="角色">
          <el-tag type="danger">admin（管理员）</el-tag>
        </el-descriptions-item>
        <el-descriptions-item label="角色">
          <el-tag type="success">operator（运营人员）</el-tag>
        </el-descriptions-item>
        <el-descriptions-item label="权限范围" :span="1">
          <ul class="perm-list">
            <li>所有模块的全部操作权限</li>
            <li>管理员管理（增删改查）</li>
            <li>API Key 管理（增删改查、测试）</li>
            <li>知识库管理（FAQ/文档上传、删除、重建向量库）</li>
            <li>日志管理（查看、删除、导出）</li>
            <li>系统监控（全部）</li>
            <li>Web 用户管理（增删改查、会话管理）</li>
          </ul>
        </el-descriptions-item>
        <el-descriptions-item label="权限范围" :span="1">
          <ul class="perm-list">
            <li>只读 + 部分操作权限</li>
            <li>Web 用户列表查看</li>
            <li>API Key 列表查看、测试</li>
            <li>知识库状态查看、FAQ/文档列表</li>
            <li>日志列表查看、统计、详情</li>
            <li>系统监控（全部）</li>
            <li><strong>不能</strong>创建/编辑/删除管理员</li>
            <li><strong>不能</strong>上传/删除知识库内容</li>
            <li><strong>不能</strong>删除日志</li>
          </ul>
        </el-descriptions-item>
      </el-descriptions>
    </el-card>
  </div>
</template>

<style scoped lang="scss">
.app-container {
  padding: 20px;
}

.mb-4 {
  margin-bottom: 20px;
}

.table-card {
  margin-top: 20px;
}

.perm-card {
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

.perm-list {
  margin: 0;
  padding-left: 20px;
  li {
    margin-bottom: 4px;
  }
}
</style>
