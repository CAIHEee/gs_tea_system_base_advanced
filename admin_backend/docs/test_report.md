# 接口测试文档

茶叶知识问答系统 - 管理后台API测试记录

---

## 测试环境

- 服务地址: http://localhost:8001
- API文档: http://localhost:8001/docs
- 认证模式: DEBUG模式（跳过认证）

---

## 测试记录

### 1. 认证管理模块 `/api/auth`

| 接口 | 方法 | 测试状态 | 测试时间 | 备注 |
|------|------|----------|----------|------|
| `/api/auth/login` | POST | ✅ 通过 | 2026-03-29 | 登录成功，返回token |
| `/api/auth/logout` | POST | ✅ 通过 | 2026-03-29 | 登出成功 |
| `/api/auth/me` | GET | ✅ 通过 | 2026-03-29 | 获取当前用户信息 |
| `/api/auth/password` | PUT | ✅ 通过 | 2026-03-29 | 密码修改成功 |

### 2. 用户管理模块 `/api/users`

| 接口 | 方法 | 测试状态 | 测试时间 | 备注 |
|------|------|----------|----------|------|
| `/api/users` | GET | ✅ 通过 | 2026-03-29 | 返回用户列表 |
| `/api/users` | POST | ✅ 通过 | 2026-03-29 | 创建用户test_user2成功 |
| `/api/users/{id}` | GET | ✅ 通过 | 2026-03-29 | 获取用户详情成功 |
| `/api/users/{id}` | PUT | ✅ 通过 | 2026-03-29 | 更新用户成功 |
| `/api/users/{id}` | DELETE | ✅ 通过 | 2026-03-29 | 删除用户成功 |

### 3. 日志管理模块 `/api/logs`

| 接口 | 方法 | 测试状态 | 测试时间 | 备注 |
|------|------|----------|----------|------|
| `/api/logs` | GET | ✅ 通过 | 2026-03-29 | 返回9条日志 |
| `/api/logs/stats` | GET | ✅ 通过 | 2026-03-29 | 日志统计正常 |
| `/api/logs/{id}` | GET | ✅ 通过 | 2026-03-29 | 返回日志详情 |
| `/api/logs/{id}` | DELETE | ✅ 通过 | 2026-03-29 | 日志删除成功 |

### 4. 知识库管理模块 `/api/knowledge`

| 接口 | 方法 | 测试状态 | 测试时间 | 备注 |
|------|------|----------|----------|------|
| `/api/knowledge/status` | GET | ✅ 通过 | 2026-03-29 | FAQ:1030, DOC:95 |
| `/api/knowledge/faq` | GET | ✅ 通过 | 2026-03-29 | 返回FAQ列表 |
| `/api/knowledge/faq` | POST | ✅ 通过 | 2026-03-29 | 导入FAQ成功，total:1032 |
| `/api/knowledge/faq/upload` | POST | ✅ 通过 | 2026-03-29 | 导入210条FAQ |
| `/api/knowledge/faq/from-logs` | POST | ✅ 通过 | 2026-03-29 | 从日志导入1条FAQ |
| `/api/knowledge/faq/{id}` | DELETE | ✅ 通过 | 2026-03-29 | FAQ删除成功 |
| `/api/knowledge/documents` | GET | ✅ 通过 | 2026-03-29 | 返回文档列表 |
| `/api/knowledge/documents/upload` | POST | ✅ 通过 | 2026-03-29 | 单文件上传成功 |
| `/api/knowledge/documents/batch-upload` | POST | ✅ 通过 | 2026-03-29 | 批量上传2个文档成功 |
| `/api/knowledge/documents/text` | POST | ✅ 通过 | 2026-03-29 | 文本导入成功 |
| `/api/knowledge/versions` | GET | ✅ 通过 | 2026-03-29 | 版本历史 |
| `/api/knowledge/rebuild` | POST | ✅ 通过 | 2026-03-29 | 向量库重建成功 |

### 5. 系统监控模块 `/api/monitoring`

| 接口 | 方法 | 测试状态 | 测试时间 | 备注 |
|------|------|----------|----------|------|
| `/api/monitoring/metrics` | GET | ✅ 通过 | 2026-03-29 | 返回9项监控指标 |
| `/api/monitoring/alerts` | GET | ✅ 通过 | 2026-03-29 | 告警列表为空 |
| `/api/monitoring/health` | GET | ✅ 通过 | 2026-03-29 | 服务状态正常 |

### 6. Web用户管理模块 `/api/web-users`

| 接口 | 方法 | 测试状态 | 测试时间 | 备注 |
|------|------|----------|----------|------|
| `/api/web-users` | GET | ✅ 通过 | 2026-03-29 | 返回3个用户 |
| `/api/web-users` | POST | ✅ 通过 | 2026-03-29 | 创建用户成功 |
| `/api/web-users/statistics` | GET | ✅ 通过 | 2026-03-29 | 返回统计数据 |
| `/api/web-users/{id}` | GET | ✅ 通过 | 2026-03-29 | 返回用户详情 |
| `/api/web-users/{id}` | PUT | ✅ 通过 | 2026-03-29 | 更新用户成功 |
| `/api/web-users/{id}` | DELETE | ✅ 通过 | 2026-03-29 | 用户删除成功 |
| `/api/web-users/{id}/sessions` | GET | ✅ 通过 | 2026-03-29 | 返回2个会话 |
| `/api/web-users/sessions/{id}` | GET | ✅ 通过 | 2026-03-29 | 返回会话详情和3条消息 |

### 7. API配置管理模块 `/api/api-config`

| 接口 | 方法 | 测试状态 | 测试时间 | 备注 |
|------|------|----------|----------|------|
| `/api/api-config` | GET | ✅ 通过 | 2026-03-29 | API配置列表 |
| `/api/api-config` | POST | ✅ 通过 | 2026-03-29 | 创建API配置 |
| `/api/api-config/{id}` | GET | ✅ 通过 | 2026-03-29 | API配置详情 |
| `/api/api-config/{id}` | PUT | ✅ 通过 | 2026-03-29 | 更新API配置 |
| `/api/api-config/{id}` | DELETE | ✅ 通过 | 2026-03-29 | 删除API配置 |
| `/api/api-config/{id}/test` | POST | ✅ 通过 | 2026-03-29 | API测试成功，响应550ms |

---

## 测试详情

### 认证模块测试

#### POST /api/auth/login
```json
// 请求
{
  "username": "admin",
  "password": "admin123"
}

// 响应
{
  "code": 200,
  "message": "登录成功",
  "data": {
    "access_token": "eyJ...",
    "refresh_token": "eyJ...",
    "token_type": "bearer",
    "expires_in": 86400,
    "user_id": 1,
    "username": "admin",
    "role": "admin"
  }
}
```

### 知识库模块测试

#### GET /api/knowledge/status
```json
// 响应
{
  "code": 200,
  "message": "操作成功",
  "data": {
    "faq_count": 1030,
    "doc_count": 95,
    "last_faq_update": null,
    "last_doc_update": null
  }
}
```

### 监控模块测试

#### GET /api/monitoring/health
```json
// 响应
{
  "code": 200,
  "message": "操作成功",
  "data": {
    "admin_backend": "ok",
    "rag_service": "ok"
  }
}
```

### 知识库模块测试（新增接口）

#### POST /api/knowledge/faq
```json
// 请求
{
  "faqs": [
    {"question": "测试问题", "answer": "测试答案"}
  ]
}

// 响应
{
  "code": 200,
  "message": "FAQ导入成功",
  "data": {
    "version_id": 2,
    "version": "20260329154116",
    "imported_count": 1,
    "total_count": 1032
  }
}
```

#### POST /api/knowledge/documents/upload
```json
// 响应
{
  "code": 200,
  "message": "文档导入成功",
  "data": {
    "version_id": 3,
    "version": "20260329154225",
    "file_path": "D:\\TEMP\\tmpbtge9vr4.txt",
    "total_count": 119
  }
}
```

#### POST /api/knowledge/documents/batch-upload
```json
// 响应
{
  "code": 200,
  "message": "成功导入 2 个文档",
  "data": {
    "version_id": 4,
    "version": "20260329154316",
    "success_count": 2,
    "failed_count": 0,
    "total_count": 238
  }
}
```

### Web用户管理模块测试

#### GET /api/web-users
```json
// 响应
{
  "code": 200,
  "message": "查询成功",
  "data": [
    {
      "id": 1,
      "username": "test_user",
      "phone": "13800138001",
      "nickname": "测试用户",
      "avatar_url": null,
      "is_active": 1,
      "last_login": null,
      "created_at": "2026-03-29T16:08:19",
      "session_count": 0
    }
  ],
  "total": 3,
  "page": 1,
  "page_size": 20
}
```

#### POST /api/web-users
```json
// 请求
{
  "username": "测试用户1",
  "nickname": "string",
  "password": "123456"
}

// 响应
{
  "code": 200,
  "message": "用户创建成功",
  "data": {
    "id": 4,
    "username": "测试用户1",
    "nickname": "string",
    "created_at": "2026-03-29T16:17:19"
  }
}
```

#### GET /api/web-users/statistics
```json
// 响应
{
  "code": 200,
  "message": "操作成功",
  "data": {
    "total_users": 4,
    "active_users": 4,
    "total_sessions": 0,
    "total_messages": 0,
    "today_new_users": 4,
    "today_new_sessions": 0
  }
}
```

#### GET /api/web-users/{id}
```json
// 响应
{
  "code": 200,
  "message": "操作成功",
  "data": {
    "id": 1,
    "username": "test_user",
    "phone": "13800138001",
    "openid": null,
    "nickname": "测试用户",
    "avatar_url": null,
    "is_active": 1,
    "last_login": null,
    "created_at": "2026-03-29T16:08:19",
    "updated_at": "2026-03-29T16:08:19",
    "session_count": 0,
    "message_count": 0
  }
}
```

#### GET /api/web-users/{id}/sessions
```json
// 响应
{
  "code": 200,
  "message": "查询成功",
  "data": [],
  "total": 0,
  "page": 1,
  "page_size": 20
}
```

---

## 已修复问题

| 问题 | 接口 | 修复内容 | 修复时间 |
|------|------|----------|----------|
| Enum类型映射错误 | 多个接口 | 改用String类型存储role/type | 2026-03-29 |
| FAQ列表返回空 | /api/knowledge/faq | 使用collection.get()替代search() | 2026-03-29 |
| 版本历史500错误 | /api/knowledge/versions | 修复Enum值比较 | 2026-03-29 |
| 日志统计500错误 | /api/logs/stats | 修复ResponseModel类型 | 2026-03-29 |
| 用户接口500错误 | /api/users | 修复schema和response类型 | 2026-03-29 |

---

## 待测试接口

所有核心接口已测试通过！ ✅

---

## 更新日志

### 2026-03-29 (API配置模块更新)
- 完成API配置管理模块开发
  - 实现API密钥CRUD接口
  - 实现API测试功能
  - 实现密钥加密存储（XOR+Base64）
- 修复 provider 枚举类型问题（改为字符串类型）
- 所有接口测试通过
- **联动 advanced_rag 系统**：
  - 修复 rebuild 接口，确保正确清空向量数据库磁盘文件
  - 修改 advanced_rag 配置，从数据库获取 API key
  - 新增 `reload_api_keys()` 函数支持运行时重载密钥

### 2026-03-29 (Web用户模块更新)
- 完成Web用户管理模块开发
  - 新增 web_users 表和 user_sessions 表
  - 实现用户CRUD接口
  - 实现用户统计接口
  - 实现会话列表接口
- 修复 datetime 序列化问题（转换为 ISO 格式字符串）
- 更新数据库初始化脚本，添加示例数据

### 2026-03-29 (下午更新)
- 完成知识库管理模块核心接口测试
  - POST /api/knowledge/faq - FAQ导入 ✅
  - POST /api/knowledge/documents/upload - 单文件上传 ✅
  - POST /api/knowledge/documents/batch-upload - 批量上传 ✅
- 新增接口：
  - POST /api/knowledge/documents/text - 文本导入
  - POST /api/knowledge/faq/from-logs - 从日志导入FAQ
- 修改 advanced_rag DataImporter，新增单文件/批量/文本导入方法
- 修改 knowledge_service.py，完善文档导入逻辑

### 2026-03-29
- 完成认证模块测试
- 完成知识库状态、列表接口测试
- 完成监控模块测试
- 修复多个500错误
- 创建测试文档
- 移除调试代码，优化代码结构
