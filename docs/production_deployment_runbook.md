# 生产部署 Runbook

## 1. 目标

本文档用于把 `tea_bot_AdvancedRAG` 项目部署为可持续运维的生产环境，而不是停留在“本地能跑”的状态。

覆盖范围：

- 管理后台后端 `admin_backend`
- RAG 服务 `advanced_rag`
- 管理后台前端 `Tea_Assistant_Backend_Management_Frontend/v3-admin-vite-main`
- MySQL
- 反向代理与健康检查

## 2. 推荐部署拓扑

建议至少拆为 4 个运行单元：

1. `nginx`
   - 对外暴露 80/443
   - 承载前端静态资源
   - 反向代理 `admin_backend` 与 `advanced_rag`

2. `admin_backend`
   - FastAPI 管理后台
   - 端口建议 `8001`

3. `advanced_rag`
   - 聊天与检索服务
   - 端口建议 `8000`

4. `mysql`
   - 持久化业务数据

生产环境建议关系：

- 前端只访问 `nginx`
- `nginx` 转发 `/api/admin/*` 到 `admin_backend`
- `nginx` 转发 `/api/rag/*` 或单独域名到 `advanced_rag`
- `admin_backend` 与 `advanced_rag` 通过内网地址互调

## 3. 上线前准备

### 3.1 主机与基础软件

- Linux x86_64，优先 Ubuntu 22.04 LTS 或 CentOS Stream 9
- Python 3.11+
- Node.js 20+
- MySQL 8.0+
- Nginx 1.24+

### 3.2 目录建议

```text
/opt/tea-bot/
  admin_backend/
  advanced_rag/
  frontend/
  shared/
    logs/
    backups/
```

### 3.3 账号与权限

- 为服务创建专用运行账号，例如 `tea-bot`
- 服务目录只给运行账号和运维账号最小权限
- 日志目录和上传目录单独授权
- 不要使用 `root` 直接运行应用进程

## 4. 环境变量基线

### 4.1 admin_backend

关键项：

- `APP_ENV=production`
- `MYSQL_HOST`
- `MYSQL_PORT`
- `MYSQL_USER`
- `MYSQL_PASSWORD`
- `MYSQL_DATABASE`
- `JWT_SECRET_KEY`
- `ENCRYPTION_KEY`
- `RAG_SERVICE_URL`
- `RAG_INTERNAL_API_TOKEN`
- `CORS_ALLOW_ORIGINS`
- `DB_POOL_SIZE`
- `DB_MAX_OVERFLOW`
- `DB_POOL_TIMEOUT`
- `DB_POOL_RECYCLE`
- `DB_CONNECT_TIMEOUT`
- `OBS_SLOW_REQUEST_THRESHOLD_MS`

要求：

- 禁止保留示例密码和默认 token
- `DEBUG=false`
- `DEV_AUTH_BYPASS_ENABLED=false`
- `CORS_ALLOW_ORIGINS` 必须为明确白名单

### 4.2 advanced_rag

关键项：

- `APP_ENV=production`
- `HOST`
- `PORT`
- `ADMIN_BACKEND_URL`
- `INTERNAL_API_TOKEN`
- `CORS_ALLOW_ORIGINS`
- `BLOCKING_IO_MAX_WORKERS`
- `ADMIN_BACKEND_TIMEOUT_SECONDS`
- `ADMIN_BACKEND_HISTORY_TIMEOUT_SECONDS`
- `ADMIN_BACKEND_RETRY_INTERVAL_SECONDS`
- `ADMIN_BACKEND_MAX_PENDING_SYNCS`
- `ADMIN_BACKEND_MAX_CACHED_HISTORY_MESSAGES`
- `TONGYI_API_KEY` 或 `SILICONFLOW_API_KEY`

要求：

- 与 `admin_backend` 的内部 token 保持一致
- 生产环境不要使用通配 CORS
- `WORKERS` 保持 `1`

说明：

- 当前 RAG 服务加载模型和本地向量库，生产建议单进程运行，通过多实例加负载均衡扩容，而不是在单机内开多个 worker

## 5. 标准部署顺序

### 5.1 部署数据库

1. 创建生产库和专用账号
2. 限制账号权限到业务库
3. 开启定时备份与 binlog

示例：

```sql
CREATE DATABASE tea_bot CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER 'tea_admin'@'%' IDENTIFIED BY 'replace-with-strong-password';
GRANT ALL PRIVILEGES ON tea_bot.* TO 'tea_admin'@'%';
FLUSH PRIVILEGES;
```

### 5.2 部署 admin_backend

1. 安装依赖

```bash
cd /opt/tea-bot/admin_backend
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

2. 配置环境变量

```bash
cp .env.example .env
```

3. 执行数据库迁移

```bash
python scripts/migrate.py
```

首次初始化需要默认管理员时：

```bash
python scripts/init_db.py
```

4. 启动服务

```bash
.venv/bin/uvicorn app.main:app --host 0.0.0.0 --port 8001
```

说明：

- 生产模式不要带 `--reload`
- 服务启动前会校验 schema 是否已迁移完成

### 5.3 部署 advanced_rag

1. 安装依赖

```bash
cd /opt/tea-bot/advanced_rag
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

2. 配置环境变量

```bash
cp .env.example .env
```

3. 启动服务

```bash
.venv/bin/python -m main.start_server --prod
```

说明：

- 当前项目更适合单实例单进程运行
- 若需要扩容，优先起多个实例，由 nginx 或负载均衡器做流量分发

### 5.4 部署前端

1. 安装依赖并构建

```bash
cd /opt/tea-bot/frontend
npm install
npm run build
```

2. 将 `dist/` 发布到 nginx 静态目录

建议：

- 前端构建产物独立部署
- 使用单独的环境配置文件管理 API 基地址

## 6. systemd 示例

### 6.1 admin_backend

```ini
[Unit]
Description=Tea Bot Admin Backend
After=network.target mysql.service

[Service]
User=tea-bot
Group=tea-bot
WorkingDirectory=/opt/tea-bot/admin_backend
EnvironmentFile=/opt/tea-bot/admin_backend/.env
ExecStart=/opt/tea-bot/admin_backend/.venv/bin/uvicorn app.main:app --host 0.0.0.0 --port 8001
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
```

### 6.2 advanced_rag

```ini
[Unit]
Description=Tea Bot Advanced RAG
After=network.target mysql.service

[Service]
User=tea-bot
Group=tea-bot
WorkingDirectory=/opt/tea-bot/advanced_rag
EnvironmentFile=/opt/tea-bot/advanced_rag/.env
ExecStart=/opt/tea-bot/advanced_rag/.venv/bin/python -m main.start_server --prod
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
```

启用方式：

```bash
sudo systemctl daemon-reload
sudo systemctl enable tea-admin.service
sudo systemctl enable tea-rag.service
sudo systemctl start tea-admin.service
sudo systemctl start tea-rag.service
```

## 7. nginx 反向代理建议

```nginx
server {
    listen 80;
    server_name tea.example.com;

    root /opt/tea-bot/frontend/dist;
    index index.html;

    location / {
        try_files $uri $uri/ /index.html;
    }

    location /api/admin/ {
        proxy_pass http://127.0.0.1:8001/;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }

    location /api/rag/ {
        proxy_pass http://127.0.0.1:8000/;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

上线时请根据前端实际接口前缀调整路由映射。

## 8. 上线后验证

### 8.1 基础健康检查

```bash
curl http://127.0.0.1:8001/health
curl http://127.0.0.1:8000/health
curl http://127.0.0.1:8000/health/detailed
```

### 8.2 关键链路验证

1. 管理后台登录
2. FAQ 列表加载
3. 用户详情与会话记录加载
4. RAG 聊天接口单轮问答
5. 管理后台监控接口可返回数据

### 8.3 数据库验证

- `alembic_version` 存在且版本为最新
- 管理员账号可正常登录
- 聊天后 `chat_logs`、`user_sessions`、`session_messages` 有新增记录

## 9. 回滚策略

### 9.1 应用回滚

1. 保留上一个已验证版本目录
2. 回滚代码与前端静态资源
3. 重启 `admin_backend` 与 `advanced_rag`
4. 执行健康检查

### 9.2 数据库回滚

要求：

- 每次上线前必须先做数据库备份
- 对包含 schema 变更的版本，回滚前先确认数据兼容性

建议：

- 简单场景优先“应用回滚 + 数据保留”
- 涉及破坏性 schema 变更时，必须提前准备迁移回退方案

## 10. 运维基线建议

- 日志集中采集
- Nginx、admin_backend、advanced_rag 分开打点
- 每日数据库备份
- 监控以下指标：
  - RAG 服务健康状态
  - 管理后台 `/health`
  - 慢请求数
  - 数据库连接池使用情况
  - 待重试日志同步队列积压

## 11. 当前已知边界

- 前端全量 `vue-tsc` 仍有仓库历史遗留问题，正式上线前建议补一次完整前端构建验证
- 当前 RAG 向量库仍是本地持久化目录，在线更新机制还需继续优化
- 当前 Runbook 以单机或小规模部署为主，后续若上容器平台，可在此基础上补 Docker/Kubernetes 版本
