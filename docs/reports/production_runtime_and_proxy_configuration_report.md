# 生产环境配置与反向代理方案简报

## 本次目标

将项目当前实际运行配置从开发态切换为生产态默认值，并补一份可直接落地的 nginx 反向代理配置模板。

## 使用的技术与策略

1. 环境变量生产化收敛
   - 两端 `.env` 切换为 `APP_ENV=production`
   - 去除 `root/123456`、默认 token、`DEBUG=true`
   - 默认采用“同机部署 + 内网回环地址互调”

2. 前端反代接入
   - 前端生产构建改为使用相对路径 `VITE_BASE_URL=/api`
   - 避免浏览器直接跨域访问后台

3. nginx 反向代理模板
   - `/` 提供前端静态资源
   - `/api/` 转发到 `admin_backend`
   - `/rag/` 转发到 `advanced_rag`
   - 提供独立健康检查代理入口
   - 为 RAG 流式接口关闭代理缓冲

## 变更文件

- `admin_backend/.env`
- `advanced_rag/.env`
- `Tea_Assistant_Backend_Management_Frontend/v3-admin-vite-main/.env.production`
- `deploy/nginx/tea_bot.conf`

## 关键说明

### 1. 当前默认部署形态

采用：

- `nginx` 对外
- `admin_backend` 监听 `127.0.0.1:8001`
- `advanced_rag` 监听 `127.0.0.1:8000`
- 前端静态资源由 `nginx` 承载

### 2. 启动前必须替换的值

以下值仍需要你按真实环境替换：

- `replace-with-strong-db-password`
- `replace-with-32-plus-char-jwt-secret-key`
- `replace-with-strong-encryption-key`
- `replace-with-long-internal-token`
- `replace-with-real-tongyi-api-key`
- `tea.example.com`

### 3. 反向代理访问方案

- 管理后台前端：`https://tea.example.com/`
- 管理后台 API：`https://tea.example.com/api/...`
- RAG 对外接口：`https://tea.example.com/rag/...`
- 管理后台健康检查：`https://tea.example.com/health/admin`
- RAG 健康检查：`https://tea.example.com/health/rag`

## 验证建议

部署后建议依次验证：

1. `curl http://127.0.0.1:8001/health`
2. `curl http://127.0.0.1:8000/health`
3. `curl http://127.0.0.1/health/admin`
4. `curl http://127.0.0.1/health/rag`
5. 打开前端页面，确认登录、FAQ、用户详情、会话记录均正常
