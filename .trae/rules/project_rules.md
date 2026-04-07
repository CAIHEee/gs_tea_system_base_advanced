# 项目规则

## 开发规范

### 1. 文档更新要求

每完成一个功能模块或任务后，必须更新以下文档：

| 文档 | 路径 | 更新内容 |
|------|------|----------|
| 进度表 | `docs/progress.md` | 更新任务状态、完成时间 |
| 测试报告 | `docs/test_report.md` | 记录接口测试结果 |
| 关键决策 | `docs/key_decisions.md` | 记录重要决策和约束 |

### 2. 测试规范

每完成一个模块后，需要进行接口测试：
1. 在 Swagger UI (`/docs`) 中测试接口
2. 记录测试结果到 `test_report.md`
3. 发现问题立即修复

### 3. 代码规范

- 使用统一的响应格式 (`ResponseModel`, `PaginatedResponse`)
- 使用状态码常量 (`app/utils/code.py`)
- 所有API接口添加中文 `summary` 和 `description`

### 4. 开发环境

| 项目 | 配置 |
|------|------|
| Conda环境 | `conda activate rasa` |
| 包管理器 | `uv` |
| 数据库 | MySQL (GS_database) |
| 服务端口 | 8001 |

### 5. 认证模式

- DEBUG=true: 跳过认证（开发阶段）
- DEBUG=false: 开启认证（联调阶段）
