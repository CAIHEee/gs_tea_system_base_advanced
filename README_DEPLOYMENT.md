# Tea Bot 部署说明

## 1. 参数配置位置

### `advanced_rag/.env`
用于配置 AI 推理服务（进程、并发、限流、Redis、数据库、LLM 密钥）。

重点参数：
- `HOST` `PORT` `WORKERS` `BLOCKING_IO_MAX_WORKERS` `LIMIT_CONCURRENCY`
- `INTERNAL_API_TOKEN` `ADMIN_BACKEND_URL`
- `REDIS_*` `RATE_LIMIT_*`

### `admin_backend/.env`
用于配置管理后台 API 服务（数据库、鉴权、RAG 转发、Redis）。

重点参数：
- `MYSQL_*` `DB_POOL_*`
- `JWT_*` `ENCRYPTION_KEY`
- `RAG_INTERNAL_API_TOKEN` `RAG_SERVICE_URL`

### `deploy/nginx/tea_bot.conf`
用于配置统一入口和反向代理路由。

核心映射：
- `/admin/` -> 管理前端
- `/admin/api/` -> `admin_backend`
- `/rag/` -> `advanced_rag`
- `/` -> 用户前端

## 2. 启动顺序

建议顺序：
1. Redis
2. MySQL
3. `advanced_rag`
4. `admin_backend`
5. 管理前端
6. 用户前端
7. Nginx

## 3. 启动命令（Windows + conda）

### 第 1 步：激活环境

```powershell
conda activate rasa
```

### 第 2 步：启动 `advanced_rag`

```powershell
python advanced_rag/main/start_server.py --prod
```

可选：临时指定 worker 数量。

```powershell
python advanced_rag/main/start_server.py --prod --workers 4
```

### 第 3 步：启动 `admin_backend`

```powershell
python admin_backend/start_server.py
```

可选：临时指定端口。

```powershell
$env:ADMIN_PORT="8001"
python admin_backend/start_server.py
```

### 第 4 步：启动管理前端

```powershell
cd Tea_Assistant_Backend_Management_Frontend/v3-admin-vite-main
npm run dev -- --host 127.0.0.1 --port 3333
```

### 第 5 步：启动用户前端（Web）

```powershell
cd Web
python server.py
```

### 第 6 步：重载 Nginx

```powershell
nginx -s reload
```

## 4. 上线前检查

- `advanced_rag/.env -> INTERNAL_API_TOKEN`
- `admin_backend/.env -> RAG_INTERNAL_API_TOKEN`

以上两个值必须一致。

- `admin_backend/.env -> RAG_SERVICE_URL` 能访问 `advanced_rag`
- 管理前端构建基路径为 `/admin/`
- Nginx 中管理前端路由也为 `/admin/`

## 5. 100 并发起步建议（8 核）

```env
WORKERS=4
BLOCKING_IO_MAX_WORKERS=24
LIMIT_CONCURRENCY=40
TIMEOUT_KEEP_ALIVE=10
REDIS_ENABLED=true
```
