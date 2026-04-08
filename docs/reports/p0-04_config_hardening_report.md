# P0-04 配置安全与环境注入规范优化报告

## 任务信息

- 任务 ID：`P0-04`
- 当前状态：`待审查`
- 完成日期：`2026-04-07`

## 优化目标

降低项目因危险默认配置误进入生产环境的风险，建立“开发环境可运行、生产环境强校验失败”的基础配置治理机制。

## 本次使用的技术与方式

1. 环境分级控制
   - 新增 `APP_ENV` / `ENVIRONMENT` 识别逻辑，区分 `development / testing / production`。

2. 启动时配置校验
   - 在 `admin_backend` 使用 `Settings.validate_runtime()` 进行生产环境强校验。
   - 在 `advanced_rag` 新增 `runtime_env.py`，在启动阶段和模型配置阶段执行生产校验。

3. 安全默认值替换
   - 重写两端 `.env.example`，移除可直接上线的弱密码、弱 token、危险模板值。

4. 显式失败策略
   - 当生产环境仍使用危险默认值时，服务在启动阶段直接抛出 `RuntimeError`，避免“带病上线”。

## 代码改动范围

### 1. 管理后台配置加固

- 文件：[config.py](e:/A_GS_project/tea_bot_AdvancedRAG/admin_backend/app/config.py)

改动内容：

- 新增 `APP_ENV`
- 新增 `is_production`
- 新增 `validate_runtime()`
- 生产环境下校验：
  - `DEBUG` 不可为 `true`
  - 非 `DATABASE_URL` 模式下禁止 `root` 用户
  - 禁止弱数据库密码
  - `JWT_SECRET_KEY` 必须显式设置且长度达标
  - `ENCRYPTION_KEY` 必须显式设置
  - `RAG_INTERNAL_API_TOKEN` 必须显式设置

### 2. RAG 服务配置加固

- 文件：[runtime_env.py](e:/A_GS_project/tea_bot_AdvancedRAG/advanced_rag/main/runtime_env.py)
- 文件：[main.py](e:/A_GS_project/tea_bot_AdvancedRAG/advanced_rag/main/main.py)
- 文件：[config.py](e:/A_GS_project/tea_bot_AdvancedRAG/advanced_rag/src/config/config.py)

改动内容：

- 新增生产环境识别与校验模块
- 在服务启动早期校验：
  - `INTERNAL_API_TOKEN`
  - `ENCRYPTION_KEY / ENCRYPTION_SECRET`
  - 非 `DATABASE_URL` 模式下的数据库账号密码
- 在模型配置阶段补充校验：
  - 生产环境下要求“环境变量或数据库中至少存在一个可用 LLM API Key”

### 3. 环境变量模板规范化

- 文件：[.env.example](e:/A_GS_project/tea_bot_AdvancedRAG/admin_backend/.env.example)
- 文件：[.env.example](e:/A_GS_project/tea_bot_AdvancedRAG/advanced_rag/.env.example)

改动内容：

- 增加 `APP_ENV`
- 将弱密码、弱 token 改成明确的替换占位符
- 为 `advanced_rag` 补齐缺失的 `.env.example`

## 验证结果

已完成：

- 相关 Python 文件通过 `python -m py_compile`

本次未做：

- 未执行真实生产环境启动验证
- 未改动当前本地 `.env`
- 未开始收敛 `DEBUG` 绕过认证和 `CORS` 白名单，这部分属于 `P0-06`

## 风险与边界

1. 当前校验仅在 `production` 环境强制执行，不影响你现有本地联调。
2. 如果后续生产环境计划完全依赖数据库中的 API Key，本次实现已兼容，但前提是数据库连接配置本身必须有效。
3. 本次没有处理前端环境变量治理，也没有处理容器/CI 注入规范，这会在后续部署阶段补齐。

## 下一步建议

推荐直接进入 `P0-06`：

1. 禁止生产环境 `DEBUG` 认证绕过
2. 收敛 `CORS` 白名单
3. 统一内部接口 token 命名与注入方式
