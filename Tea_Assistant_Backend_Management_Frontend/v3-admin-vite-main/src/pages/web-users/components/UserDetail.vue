<script setup lang="ts">
import { ref, watch } from "vue"
import { ElMessage } from "element-plus"
import { formatDateTime } from "@@/utils/datetime"
import { getSessionDetailApi, getUserSessionsApi } from "@@/apis/webUsers"
import type { Session, SessionMessage, WebUser } from "@@/apis/webUsers/types"

interface Props {
  visible: boolean
  user: WebUser | null
}

interface Emits {
  (e: "update:visible", value: boolean): void
}

const props = withDefaults(defineProps<Props>(), {
  user: null
})

const emit = defineEmits<Emits>()

const dialogVisible = ref(false)
const loading = ref(false)
const detailLoading = ref(false)
const sessions = ref<Session[]>([])
const messages = ref<SessionMessage[]>([])
const currentSession = ref<Session | null>(null)
const activeTab = ref("info")

watch(
  () => props.visible,
  async (val) => {
    dialogVisible.value = val
    if (!val) {
      activeTab.value = "info"
      sessions.value = []
      messages.value = []
      currentSession.value = null
      return
    }
    if (val && props.user) {
      await loadSessions()
    }
  }
)

watch(dialogVisible, (val) => {
  emit("update:visible", val)
})

async function loadSessions() {
  if (!props.user) return
  loading.value = true
  sessions.value = []
  messages.value = []
  currentSession.value = null
  try {
    const res = await getUserSessionsApi(props.user.id, { page: 1, page_size: 100 })
    sessions.value = Array.isArray(res.data) ? res.data : []
    if (sessions.value.length) {
      await handleSelectSession(sessions.value[0])
    }
  } catch (error) {
    sessions.value = []
    ElMessage.error(error instanceof Error ? error.message : "获取会话列表失败")
  } finally {
    loading.value = false
  }
}

async function handleSelectSession(session: Session) {
  currentSession.value = session
  messages.value = []
  detailLoading.value = true
  try {
    const res = await getSessionDetailApi(session.session_id)
    currentSession.value = res.data.session
    messages.value = res.data.messages || []
  } catch (error) {
    messages.value = []
    ElMessage.error(error instanceof Error ? error.message : "获取会话详情失败")
  } finally {
    detailLoading.value = false
  }
}

function formatSources(sources?: string[] | null) {
  return sources && sources.length ? sources.join("、") : "-"
}
</script>

<template>
  <el-dialog v-model="dialogVisible" title="用户详情" width="1100px">
    <el-tabs v-model="activeTab">
      <el-tab-pane label="基础信息" name="info">
        <el-descriptions v-if="user" :column="2" border>
          <el-descriptions-item label="ID">{{ user.id }}</el-descriptions-item>
          <el-descriptions-item label="账号">{{ user.username || "-" }}</el-descriptions-item>
          <el-descriptions-item label="昵称">{{ user.nickname || "-" }}</el-descriptions-item>
          <el-descriptions-item label="状态">
            <el-tag :type="user.is_active ? 'success' : 'danger'">
              {{ user.is_active ? "正常" : "禁用" }}
            </el-tag>
          </el-descriptions-item>
          <el-descriptions-item label="会话数">{{ user.session_count }}</el-descriptions-item>
          <el-descriptions-item label="消息数">{{ user.message_count ?? "-" }}</el-descriptions-item>
          <el-descriptions-item label="最后登录">{{ user.last_login || "从未登录" }}</el-descriptions-item>
          <el-descriptions-item label="注册时间">{{ formatDateTime(user.created_at) }}</el-descriptions-item>
        </el-descriptions>
      </el-tab-pane>

      <el-tab-pane label="会话记录" name="sessions">
        <div class="session-layout">
          <div class="session-list-panel">
            <div class="panel-title">会话列表</div>
            <el-scrollbar height="460px" v-loading="loading">
              <div v-if="!sessions.length" class="empty-text">暂无会话记录</div>
              <button
                v-for="session in sessions"
                :key="session.session_id"
                type="button"
                class="session-item"
                :class="{ active: currentSession?.session_id === session.session_id }"
                @click="handleSelectSession(session)"
              >
                <div class="session-item-title">{{ session.title || "未命名会话" }}</div>
                <div class="session-item-meta">{{ formatDateTime(session.updated_at) }}</div>
                <div class="session-item-summary">{{ session.last_user_message || session.last_ai_message || session.summary || "暂无摘要" }}</div>
              </button>
            </el-scrollbar>
          </div>

          <div class="session-detail-panel">
            <div class="panel-title">聊天记录</div>
            <div v-if="currentSession" class="session-header-card">
              <div class="session-header-title">{{ currentSession.title || "未命名会话" }}</div>
              <div class="session-header-meta">
                <span>消息数：{{ currentSession.message_count }}</span>
                <span>来源：{{ currentSession.source || "-" }}</span>
                <span>更新时间：{{ formatDateTime(currentSession.updated_at) }}</span>
              </div>
            </div>
            <el-scrollbar height="392px" v-loading="detailLoading">
              <div v-if="!currentSession" class="empty-text">请先选择一个会话</div>
              <div v-else-if="!messages.length" class="empty-text">该会话暂无消息</div>
              <div v-else class="message-list">
                <div
                  v-for="message in messages"
                  :key="message.id"
                  class="message-card"
                  :class="message.role === 'user' ? 'user-card' : 'assistant-card'"
                >
                  <div class="message-head">
                    <el-tag :type="message.role === 'user' ? 'primary' : 'success'" effect="light" round>
                      {{ message.role === 'user' ? '用户' : '助手' }}
                    </el-tag>
                    <span class="message-time">{{ formatDateTime(message.created_at) }}</span>
                  </div>
                  <div class="message-content">{{ message.content }}</div>
                  <div v-if="message.role !== 'user'" class="message-extra">
                    <span>策略：{{ message.strategy || '-' }}</span>
                    <span>来源：{{ formatSources(message.sources) }}</span>
                    <span>耗时：{{ message.response_time_ms ?? '-' }} ms</span>
                  </div>
                </div>
              </div>
            </el-scrollbar>
          </div>
        </div>
      </el-tab-pane>
    </el-tabs>
  </el-dialog>
</template>

<style scoped lang="scss">
.session-layout {
  display: grid;
  grid-template-columns: 320px 1fr;
  gap: 16px;
}

.session-list-panel,
.session-detail-panel {
  border: 1px solid var(--el-border-color-light);
  border-radius: 12px;
  padding: 14px;
  background: #fff;
}

.panel-title {
  margin-bottom: 12px;
  font-size: 15px;
  font-weight: 600;
  color: var(--el-text-color-primary);
}

.session-item {
  width: 100%;
  border: 1px solid var(--el-border-color-light);
  border-radius: 12px;
  padding: 12px;
  margin-bottom: 10px;
  text-align: left;
  background: #fff;
  cursor: pointer;
}

.session-item.active {
  border-color: var(--el-color-primary);
  background: var(--el-color-primary-light-9);
}

.session-item-title {
  font-size: 14px;
  font-weight: 600;
  color: var(--el-text-color-primary);
}

.session-item-meta,
.session-item-summary,
.message-time,
.message-extra {
  font-size: 12px;
  color: var(--el-text-color-secondary);
}

.session-item-meta,
.session-item-summary {
  margin-top: 6px;
}

.session-item-summary {
  line-height: 1.5;
}

.session-header-card {
  margin-bottom: 14px;
  padding: 12px 14px;
  border-radius: 12px;
  background: #f8fafc;
}

.session-header-title {
  font-size: 15px;
  font-weight: 600;
  color: var(--el-text-color-primary);
}

.session-header-meta {
  margin-top: 6px;
  display: flex;
  flex-wrap: wrap;
  gap: 14px;
  font-size: 12px;
  color: var(--el-text-color-secondary);
}

.message-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.message-card {
  border-radius: 12px;
  padding: 12px 14px;
}

.user-card {
  background: #f0f7ff;
}

.assistant-card {
  background: #f6fbf7;
}

.message-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
}

.message-content {
  margin-top: 10px;
  white-space: pre-wrap;
  line-height: 1.7;
  color: var(--el-text-color-primary);
}

.message-extra {
  margin-top: 10px;
  display: flex;
  flex-wrap: wrap;
  gap: 14px;
}

.empty-text {
  padding: 24px 8px;
  text-align: center;
  color: var(--el-text-color-secondary);
}

@media (max-width: 960px) {
  .session-layout {
    grid-template-columns: 1fr;
  }
}
</style>
