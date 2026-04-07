<script setup lang="ts">
import { ref, reactive, watch } from "vue"
import { ElMessage } from "element-plus"
import { createUserApi, updateUserApi, getUserDetailApi } from "@/common/apis/admin"
import type { UserCreateParams, UserUpdateParams } from "@/common/apis/admin/types"

interface Props {
  visible: boolean
  type: "create" | "edit"
  id?: number
}

interface Emits {
  (e: "update:visible", value: boolean): void
  (e: "success"): void
}

const props = withDefaults(defineProps<Props>(), {
  type: "create",
  id: undefined
})

const emit = defineEmits<Emits>()

const dialogVisible = ref(false)
const formLoading = ref(false)
const formRef = ref()

const form = reactive({
  username: "",
  password: "",
  role: "admin"
})

const validatePassword = (_rule: any, value: string, callback: any) => {
  if (!value) {
    callback(new Error("请输入密码"))
    return
  }
  if (value.length < 8) {
    callback(new Error("密码长度不能少于 8 位"))
    return
  }
  if (!/[a-zA-Z]/.test(value)) {
    callback(new Error("密码必须包含字母"))
    return
  }
  if (!/\d/.test(value)) {
    callback(new Error("密码必须包含数字"))
    return
  }
  callback()
}

const validateEditPassword = (_rule: any, value: string, callback: any) => {
  if (!value) {
    callback()
    return
  }
  if (value.length < 8) {
    callback(new Error("密码长度不能少于 8 位"))
    return
  }
  if (!/[a-zA-Z]/.test(value)) {
    callback(new Error("密码必须包含字母"))
    return
  }
  if (!/\d/.test(value)) {
    callback(new Error("密码必须包含数字"))
    return
  }
  callback()
}

const rules = {
  username: [{ required: true, message: "请输入用户名", trigger: "blur" }],
  password: [{ required: true, validator: validatePassword, trigger: "blur" }],
  role: [{ required: true, message: "请选择角色", trigger: "change" }]
}

const editRules = {
  username: [{ required: true, message: "请输入用户名", trigger: "blur" }],
  password: [{ validator: validateEditPassword, trigger: "blur" }],
  role: [{ required: true, message: "请选择角色", trigger: "change" }]
}

const currentRules = ref(rules)

watch(() => props.visible, (val) => {
  dialogVisible.value = val
  if (val && props.type === "edit" && props.id) {
    currentRules.value = editRules
    loadDetail()
  } else if (val && props.type === "create") {
    currentRules.value = rules
    resetForm()
  }
})

watch(dialogVisible, (val) => {
  emit("update:visible", val)
})

const loadDetail = async () => {
  if (!props.id) return
  formLoading.value = true
  try {
    const res = await getUserDetailApi(props.id)
    form.username = res.data.username
    form.role = res.data.role
    form.password = ""
  } catch (error) {
    ElMessage.error("获取管理员详情失败")
  } finally {
    formLoading.value = false
  }
}

const resetForm = () => {
  form.username = ""
  form.password = ""
  form.role = "admin"
  formRef.value?.clearValidate()
}

const handleSubmit = async () => {
  if (!formRef.value) return
  
  await formRef.value.validate(async (valid: boolean) => {
    if (!valid) return
    
    formLoading.value = true
    try {
      if (props.type === "create") {
        await createUserApi(form as UserCreateParams)
        ElMessage.success("创建成功")
      } else {
        const data: UserUpdateParams = {
          username: form.username,
          role: form.role
        }
        if (form.password) {
          data.password = form.password
        }
        await updateUserApi(props.id!, data)
        ElMessage.success("更新成功")
      }
      emit("success")
    } catch (error) {
      ElMessage.error(props.type === "create" ? "创建失败" : "更新失败")
    } finally {
      formLoading.value = false
    }
  })
}

const handleClose = () => {
  dialogVisible.value = false
  resetForm()
}
</script>

<template>
  <el-dialog
    v-model="dialogVisible"
    :title="type === 'create' ? '新增管理员' : '编辑管理员'"
    width="500px"
    @close="handleClose"
  >
    <el-form
      ref="formRef"
      :model="form"
      :rules="currentRules"
      label-width="80px"
      :disabled="formLoading"
    >
      <el-form-item label="用户名" prop="username">
        <el-input v-model="form.username" placeholder="请输入用户名" />
      </el-form-item>
      
      <el-form-item label="密码" prop="password" v-if="type === 'create'">
        <el-input
          v-model="form.password"
          type="password"
          placeholder="请输入密码（至少8位，必须包含字母和数字）"
          show-password
        />
      </el-form-item>
      
      <el-form-item label="密码" prop="password" v-else>
        <el-input
          v-model="form.password"
          type="password"
          placeholder="留空则不修改密码（至少8位，必须包含字母和数字）"
          show-password
        />
      </el-form-item>
      
      <el-form-item label="角色" prop="role">
        <el-select v-model="form.role" placeholder="请选择角色" style="width: 100%">
          <el-option label="管理员" value="admin" />
          <el-option label="运营人员" value="operator" />
        </el-select>
      </el-form-item>
    </el-form>
    
    <template #footer>
      <el-button @click="handleClose">取消</el-button>
      <el-button type="primary" :loading="formLoading" @click="handleSubmit">
        确定
      </el-button>
    </template>
  </el-dialog>
</template>
