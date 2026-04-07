# 管理后台设计方案

茶叶知识问答系统 - 管理后台后端设计方案

---

## 1. 项目概述

### 1.1 项目背景

茶叶知识问答系统已具备完整的 RAG 服务能力，包括：
- FAQ 精确/模糊匹配
- 文档检索与重排序
- LLM 智能生成回答
- 对话历史管理

现需开发管理后台，实现知识库管理、用户管理、日志查看等功能。

### 1.2 开发约束

| 约束项 | 说明 |
|--------|------|
| 开发范围 | 仅限 `advanced_rag` 和 `admin_backend` 两个模块 |
| 开发重点 | 专注于 `admin_backend` 的开发 |
| 关联修改 | 可能需要修改 `advanced_rag` 的接口以支持管理功能 |

### 1.3 技术选型

| 组件 | 技术 | 说明 |
|------|------|------|
| Web框架 | FastAPI | 与 RAG 服务保持一致 |
| 数据库 | MySQL | 存储用户、日志、配置等业务数据 |
| 认证 | JWT Token | 无状态认证 |
| 向量库 | Chroma | 复用 RAG 服务的向量库 |

---

## 2. advanced_rag 模块分析

### 2.1 核心架构

```
advanced_rag/
├── src/
│   ├── config/           # 配置管理
│   │   └── config.py     # API密钥、路径、阈值配置
│   ├── data_process/     # 数据处理
│   │   ├── data_importer.py  # 数据导入器
│   │   ├── loader_impl.py    # 文档加载器
│   │   └── splitter_impl.py  # 文档分割器
│   ├── storage/          # 存储层
│   │   ├── embedding.py      # 嵌入模型管理
│   │   └── vector_db_impl.py # 向量数据库实现
│   ├── retrieval/        # 检索层
│   │   ├── hybrid_retriever_impl.py  # 混合检索器
│   │   ├── reranker_impl.py          # 重排序器
│   │   └── intent_recognition.py     # 意图识别
│   ├── generation/       # 生成层
│   │   └── llm_client_impl.py  # LLM客户端
│   └── pipeline/         # 管道层
│       ├── advanced_rag_impl.py    # RAG管道
│       └── dialogue_pipeline.py    # 对话管道
├── main/                 # 服务入口
│   ├── main.py           # FastAPI主服务
│   ├── monitoring.py     # 监控模块
│   ├── rate_limiter.py   # 限流模块
│   └── logging_config.py # 日志配置
├── database/             # 向量数据库
│   ├── FAQ_vectorstore/  # FAQ向量库
│   └── RAG_vectorstore/  # 文档向量库
└── data/                 # 原始数据
    ├── FAQ_data/         # FAQ数据
    └── raw_data/         # 文档数据
```

### 2.2 关键类与接口

#### 2.2.1 数据导入器 (DataImporter)

**路径**: `src/data_process/data_importer.py`

```python
class DataImporter:
    def import_faq(faq_file_path, force_rebuild) -> bool
        """导入FAQ数据到向量库"""
    
    def import_documents(directory, force_rebuild) -> bool
        """导入文档数据到向量库"""
    
    def import_all(force_rebuild) -> bool
        """导入所有数据"""
    
    def get_import_status() -> dict
        """获取导入状态"""
```

**管理后台需要调用的场景**:
- 知识库初始化
- FAQ/文档增量导入
- 强制重建向量库

#### 2.2.2 向量数据库 (VectorDatabase)

**路径**: `src/storage/vector_db_impl.py`

```python
class VectorDatabase:
    def add_documents(documents: List[Document]) -> bool
        """添加文档到向量库"""
    
    def search(query, top_k, filter_dict) -> List[Document]
        """搜索相关文档"""
    
    def delete(document_ids: List[str]) -> bool
        """删除文档"""
    
    def clear() -> bool
        """清空向量库"""
    
    def get_count() -> int
        """获取文档数量"""

class FAQVectorDatabase(VectorDatabase):
    def add_faq(question, answer, faq_id) -> bool
        """添加FAQ条目"""
    
    def search_faq(query, top_k) -> List[tuple]
        """搜索FAQ"""

class VectorDatabaseManager:
    @classmethod
    def get_faq_db() -> FAQVectorDatabase
    
    @classmethod
    def get_doc_db() -> DocumentVectorDatabase
```

**管理后台需要调用的场景**:
- 查看知识库内容
- 删除特定FAQ/文档
- 获取知识库统计

#### 2.2.3 配置管理 (config.py)

**路径**: `src/config/config.py`

```python
# API密钥配置（硬编码，需要改造）
SILICONFLOW_API_KEY = "sk-xxx"
TONGYI_API_KEY = "sk-xxx"

# 模型配置
EMBEDDING_PROVIDER = "local"
RERANKER_PROVIDER = "local"
LLM_PROVIDER = "tongyi"

# 路径配置
FAQ_DATA_PATH = "data/FAQ_data/changjian.json"
RAW_DATA_DIR = "data/raw_data"
FAQ_VECTORSTORE_PATH = "database/FAQ_vectorstore"
DOC_VECTORSTORE_PATH = "database/RAG_vectorstore"

# 检索参数
VECTOR_K = 8
FINAL_K = 5
FAQ_EXACT_MATCH_THRESHOLD = 0.80
FAQ_FUZZY_MATCH_THRESHOLD = 0.70
```

**管理后台需要管理的配置**:
- API密钥（需要加密存储）
- 检索阈值参数
- 模型选择

#### 2.2.4 RAG服务 (RAGService)

**路径**: `src/pipeline/advanced_rag_impl.py`

```python
class RAGService:
    @classmethod
    def query(query, **kwargs) -> Dict
        """执行查询"""
    
    @classmethod
    def get_stats() -> Dict
        """获取统计信息"""
    
    @classmethod
    def reset()
        """重置服务"""
```

### 2.3 主服务API

**路径**: `main/main.py`

| 端点 | 方法 | 说明 |
|------|------|------|
| `/api/chat/ai` | POST | 同步对话 |
| `/api/chat/ai/stream` | POST | 流式对话 |
| `/api/session/clear` | POST | 清除会话 |
| `/api/session/stats` | GET | 会话统计 |
| `/api/logs/stats` | GET | 日志统计 |
| `/health` | GET | 健康检查 |
| `/metrics` | GET | 监控指标 |
| `/alerts` | GET | 告警列表 |

---

## 3. admin_backend 架构设计

### 3.1 系统架构

```
┌─────────────────────────────────────────────────────────────────┐
│                        管理后台前端                               │
│                    (Vue.js / React)                             │
└─────────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│                    admin_backend (FastAPI)                       │
├─────────────────────────────────────────────────────────────────┤
│  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────┐        │
│  │ 认证模块  │  │ 用户管理  │  │ 日志管理  │  │ 知识库管理│        │
│  └──────────┘  └──────────┘  └──────────┘  └──────────┘        │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐                      │
│  │ API配置  │  │ 系统监控  │  │ 数据导出  │                      │
│  └──────────┘  └──────────┘  └──────────┘                      │
└─────────────────────────────────────────────────────────────────┘
         │                    │                    │
         ▼                    ▼                    ▼
   ┌──────────┐        ┌──────────┐        ┌──────────┐
   │  MySQL   │        │ Chroma   │        │advanced_rag│
   │ 业务数据  │        │ 向量库   │        │  RAG服务  │
   └──────────┘        └──────────┘        └──────────┘
```

### 3.2 目录结构

```
admin_backend/
├── app/
│   ├── __init__.py
│   ├── main.py                 # FastAPI入口
│   ├── config.py               # 配置管理
│   ├── database.py             # 数据库连接
│   ├── dependencies.py         # 依赖注入
│   │
│   ├── models/                 # 数据模型
│   │   ├── __init__.py
│   │   ├── user.py             # 用户模型
│   │   ├── api_key.py          # API密钥模型
│   │   ├── chat_log.py         # 对话日志模型
│   │   └── knowledge_version.py # 知识库版本模型
│   │
│   ├── schemas/                # Pydantic模型
│   │   ├── __init__.py
│   │   ├── user.py
│   │   ├── auth.py
│   │   ├── log.py
│   │   ├── knowledge.py
│   │   └── config.py
│   │
│   ├── api/                    # API路由
│   │   ├── __init__.py
│   │   ├── auth.py             # 认证接口
│   │   ├── users.py            # 用户管理
│   │   ├── logs.py             # 日志管理
│   │   ├── knowledge.py        # 知识库管理
│   │   ├── config.py           # 配置管理
│   │   └── monitoring.py       # 监控代理
│   │
│   ├── services/               # 业务逻辑
│   │   ├── __init__.py
│   │   ├── auth_service.py
│   │   ├── user_service.py
│   │   ├── log_service.py
│   │   ├── knowledge_service.py
│   │   └── config_service.py
│   │
│   └── utils/                  # 工具函数
│       ├── __init__.py
│       ├── security.py         # 密码加密、JWT
│       ├── response.py         # 统一响应格式
│       └── exceptions.py       # 异常处理
│
├── docs/                       # 文档
│   ├── design.md               # 设计文档
│   ├── progress.md             # 进度表
│   └── key_decisions.md        # 关键决策记录
│
├── tests/                      # 测试
│   ├── __init__.py
│   ├── test_auth.py
│   ├── test_users.py
│   └── test_knowledge.py
│
├── requirements.txt
├── .env.example
└── README.md
```

### 3.3 数据库设计

#### 3.3.1 用户表 (users)

| 字段 | 类型 | 说明 |
|------|------|------|
| id | INT | 主键，自增 |
| username | VARCHAR(50) | 用户名，唯一 |
| password_hash | VARCHAR(255) | 密码哈希 |
| role | ENUM | 角色：admin/operator |
| is_active | BOOLEAN | 是否激活 |
| created_at | DATETIME | 创建时间 |
| updated_at | DATETIME | 更新时间 |
| last_login | DATETIME | 最后登录时间 |

#### 3.3.2 API密钥表 (api_keys)

| 字段 | 类型 | 说明 |
|------|------|------|
| id | INT | 主键 |
| name | VARCHAR(100) | 密钥名称 |
| provider | VARCHAR(50) | 提供商：tongyi/siliconflow |
| encrypted_key | TEXT | 加密后的密钥 |
| is_active | BOOLEAN | 是否启用 |
| created_at | DATETIME | 创建时间 |
| updated_at | DATETIME | 更新时间 |

#### 3.3.3 对话日志表 (chat_logs)

| 字段 | 类型 | 说明 |
|------|------|------|
| id | BIGINT | 主键 |
| user_query | TEXT | 用户问题 |
| ai_response | TEXT | AI回答 |
| strategy | VARCHAR(50) | 处理策略 |
| sources | JSON | 参考来源 |
| sender | VARCHAR(100) | 发送者标识 |
| response_time_ms | INT | 响应时间(毫秒) |
| created_at | DATETIME | 创建时间 |

#### 3.3.4 知识库版本表 (knowledge_versions)

| 字段 | 类型 | 说明 |
|------|------|------|
| id | INT | 主键 |
| version | VARCHAR(20) | 版本号 |
| type | ENUM | 类型：faq/document |
| file_path | VARCHAR(500) | 文件路径 |
| record_count | INT | 记录数量 |
| operator_id | INT | 操作人ID |
| created_at | DATETIME | 创建时间 |

---

## 4. API接口设计

### 4.1 认证接口

| 端点 | 方法 | 说明 | 权限 |
|------|------|------|------|
| `/api/auth/login` | POST | 登录 | 无 |
| `/api/auth/logout` | POST | 登出 | 已登录 |
| `/api/auth/me` | GET | 获取当前用户 | 已登录 |
| `/api/auth/password` | PUT | 修改密码 | 已登录 |

### 4.2 用户管理接口

| 端点 | 方法 | 说明 | 权限 |
|------|------|------|------|
| `/api/users` | GET | 用户列表 | admin |
| `/api/users` | POST | 创建用户 | admin |
| `/api/users/{id}` | PUT | 更新用户 | admin |
| `/api/users/{id}` | DELETE | 删除用户 | admin |

### 4.3 日志管理接口

| 端点 | 方法 | 说明 | 权限 |
|------|------|------|------|
| `/api/logs` | GET | 日志列表(分页) | operator/admin |
| `/api/logs/{id}` | GET | 日志详情 | operator/admin |
| `/api/logs/stats` | GET | 日志统计 | operator/admin |
| `/api/logs/export` | GET | 导出日志 | admin |
| `/api/logs/{id}` | DELETE | 删除日志 | admin |

### 4.4 知识库管理接口

| 端点 | 方法 | 说明 | 权限 |
|------|------|------|------|
| `/api/knowledge/status` | GET | 知识库状态 | operator/admin |
| `/api/knowledge/faq` | GET | FAQ列表 | operator/admin |
| `/api/knowledge/faq` | POST | 导入FAQ | admin |
| `/api/knowledge/faq/{id}` | DELETE | 删除FAQ | admin |
| `/api/knowledge/documents` | GET | 文档列表 | operator/admin |
| `/api/knowledge/documents` | POST | 上传文档 | admin |
| `/api/knowledge/documents/{id}` | DELETE | 删除文档 | admin |
| `/api/knowledge/versions` | GET | 版本历史 | operator/admin |
| `/api/knowledge/rebuild` | POST | 重建向量库 | admin |

### 4.5 配置管理接口

| 端点 | 方法 | 说明 | 权限 |
|------|------|------|------|
| `/api/config/api-keys` | GET | API密钥列表 | admin |
| `/api/config/api-keys` | POST | 新增密钥 | admin |
| `/api/config/api-keys/{id}` | PUT | 更新密钥 | admin |
| `/api/config/api-keys/{id}` | DELETE | 删除密钥 | admin |
| `/api/config/api-keys/{id}/test` | POST | 测试密钥 | admin |
| `/api/config/parameters` | GET | 获取参数配置 | admin |
| `/api/config/parameters` | PUT | 更新参数配置 | admin |

### 4.6 监控代理接口

| 端点 | 方法 | 说明 | 权限 |
|------|------|------|------|
| `/api/monitoring/metrics` | GET | 获取监控指标 | operator/admin |
| `/api/monitoring/alerts` | GET | 获取告警列表 | operator/admin |
| `/api/monitoring/alerts/{id}/acknowledge` | PUT | 确认告警 | admin |

---

## 5. 知识库热更新方案

### 5.1 更新流程

```
┌─────────────┐     ┌─────────────┐     ┌─────────────┐
│  上传文件   │ ──► │  验证格式   │ ──► │  创建版本   │
└─────────────┘     └─────────────┘     └─────────────┘
                                               │
                                               ▼
┌─────────────┐     ┌─────────────┐     ┌─────────────┐
│  更新完成   │ ◄── │  更新向量库 │ ◄── │  备份当前库 │
└─────────────┘     └─────────────┘     └─────────────┘
```

### 5.2 实现策略

#### 5.2.1 增量更新

```python
class KnowledgeService:
    def add_faq(self, question: str, answer: str) -> bool:
        """增量添加FAQ"""
        faq_db = VectorDatabaseManager.get_faq_db()
        faq_id = self._generate_faq_id()
        return faq_db.add_faq(question, answer, faq_id)
    
    def delete_faq(self, faq_id: str) -> bool:
        """删除指定FAQ"""
        faq_db = VectorDatabaseManager.get_faq_db()
        return faq_db.delete([faq_id])
    
    def add_document(self, file_path: str) -> bool:
        """增量添加文档"""
        doc_db = VectorDatabaseManager.get_doc_db()
        processor = DocumentProcessor()
        documents = processor.process_file(file_path)
        return doc_db.add_documents(documents)
```

#### 5.2.2 全量重建

```python
class KnowledgeService:
    def rebuild_faq(self, faq_file_path: str) -> bool:
        """重建FAQ向量库"""
        importer = DataImporter()
        return importer.import_faq(faq_file_path, force_rebuild=True)
    
    def rebuild_documents(self, directory: str) -> bool:
        """重建文档向量库"""
        importer = DataImporter()
        return importer.import_documents(directory, force_rebuild=True)
```

### 5.3 版本管理

- 每次更新操作记录到 `knowledge_versions` 表
- 支持查看历史版本
- 保留原始文件备份

---

## 6. 安全设计

### 6.1 认证机制

- JWT Token 认证
- Token 有效期：24小时
- 刷新机制：7天内可刷新

### 6.2 密码安全

- bcrypt 加密存储
- 密码强度要求：至少8位，包含字母和数字

### 6.3 API密钥管理

- AES-256 加密存储
- 环境变量管理加密密钥
- 前端显示时脱敏处理

### 6.4 权限控制

| 角色 | 权限 |
|------|------|
| operator | 查看日志、查看知识库、查看监控 |
| admin | 所有权限，包括增删改操作 |

---

## 7. 部署方案

### 7.1 开发环境

```bash
# 安装依赖
pip install -r requirements.txt

# 初始化数据库
python scripts/init_db.py

# 启动服务
uvicorn app.main:app --reload --port 8001
```

### 7.2 生产环境

```bash
# 使用 Gunicorn + Uvicorn
gunicorn app.main:app -w 4 -k uvicorn.workers.UvicornWorker -b 0.0.0.0:8001
```

### 7.3 环境变量

```env
# 数据库配置
DATABASE_URL=mysql+pymysql://user:password@localhost:3306/tea_admin

# JWT配置
JWT_SECRET_KEY=your-secret-key
JWT_ALGORITHM=HS256
JWT_EXPIRE_HOURS=24

# 加密密钥
ENCRYPTION_KEY=your-encryption-key

# RAG服务地址
RAG_SERVICE_URL=http://localhost:8000
```

---

## 8. 开发计划

详见 [progress.md](./progress.md)

---

## 更新日志

### 2024-01-15
- 创建设计方案文档
- 完成 advanced_rag 模块分析
- 设计数据库结构
- 设计API接口
