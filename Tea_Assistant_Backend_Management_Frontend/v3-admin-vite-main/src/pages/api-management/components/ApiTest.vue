<script setup lang="ts">
import { ref } from "vue"
import { ElMessage } from "element-plus"

const method = ref("GET")
const url = ref("/api/auth/login")
const headers = ref(`{
  "Content-Type": "application/json"
}`)
const body = ref(`{
  "username": "admin",
  "password": "admin123"
}`)
const response = ref("")
const sending = ref(false)

const methods = ["GET", "POST", "PUT", "DELETE", "PATCH"]

const handleSend = async () => {
  sending.value = true
  try {
    // 这里仅做示例，实际应该调用 API
    response.value = JSON.stringify({
      code: 200,
      message: "示例响应",
      data: {
        access_token: "eyJ...",
        refresh_token: "eyJ...",
        token_type: "bearer",
        expires_in: 86400
      }
    }, null, 2)
    ElMessage.success("请求已发送")
  } catch (error) {
    ElMessage.error("请求失败")
  } finally {
    sending.value = false
  }
}

const handleClear = () => {
  response.value = ""
}
</script>

<template>
  <div class="api-test">
    <el-form label-width="80px">
      <el-form-item label="请求方法">
        <el-select v-model="method" style="width: 150px">
          <el-option v-for="m in methods" :key="m" :label="m" :value="m" />
        </el-select>
      </el-form-item>
      
      <el-form-item label="请求 URL">
        <el-input v-model="url" placeholder="请输入 API 路径">
          <template #prepend>http://localhost:8001</template>
        </el-input>
      </el-form-item>
      
      <el-form-item label="请求头">
        <el-input
          v-model="headers"
          type="textarea"
          :rows="3"
          placeholder="JSON 格式的请求头"
        />
      </el-form-item>
      
      <el-form-item label="请求体" v-if="['POST', 'PUT', 'PATCH'].includes(method)">
        <el-input
          v-model="body"
          type="textarea"
          :rows="6"
          placeholder="JSON 格式的请求体"
        />
      </el-form-item>
      
      <el-form-item>
        <el-button type="primary" :loading="sending" @click="handleSend">
          发送请求
        </el-button>
        <el-button @click="handleClear">
          清空响应
        </el-button>
      </el-form-item>
    </el-form>
    
    <el-divider />
    
    <div class="response">
      <div class="response-title">响应结果</div>
      <pre v-if="response" class="response-content">{{ response }}</pre>
      <el-empty v-else description="暂无响应" />
    </div>
  </div>
</template>

<style scoped lang="scss">
.api-test {
  padding: 20px;
}

.response {
  margin-top: 20px;
  
  .response-title {
    font-size: 16px;
    font-weight: bold;
    margin-bottom: 10px;
  }
  
  .response-content {
    background: #f5f7fa;
    padding: 15px;
    border-radius: 4px;
    font-family: 'Courier New', monospace;
    font-size: 14px;
    line-height: 1.6;
    max-height: 500px;
    overflow: auto;
  }
}
</style>
