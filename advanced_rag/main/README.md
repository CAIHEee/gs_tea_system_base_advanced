# 茶叶知识问答系统 - AI服务启动文档

基于 Advanced RAG 技术的 FastAPI AI 推理服务。

---

## 快速启动

### 方式一：Windows 批处理启动（推荐）

```bash
# 默认单进程模式
cd e:\A_GS_project\tea_bot_AdvancedRAG\advanced_rag\main
start.bat

# 开发模式（支持热重载）
start_dev.bat

# 生产模式（多工作进程）
start_prod.bat
```

### 方式二：Python 命令启动

```bash
# 进入项目目录
cd e:\A_GS_project\tea_bot_AdvancedRAG\advanced_rag

# 方式1: 快捷启动（默认单进程）
python -m main.run

# 方式2: 高级启动脚本
python -m main.start_server              # 默认单进程
python -m main.start_server --dev        # 开发模式（热重载）
python -m main.start_server --prod       # 生产模式（高性能配置）

# 指定端口
python -m main.start_server --port 8080
python -m main.start_server --host 0.0.0.0 --port 8000
```

### 方式三：直接运行 main.py

```bash
cd e:\A_GS_project\tea_bot_AdvancedRAG\advanced_rag
python -m main.main
```

---

## 启动模式说明

| 模式 | 命令 | 适用场景 | 热重载 | 日志级别 | 并发限制 |
|------|------|----------|--------|----------|----------|
| **默认模式** | `start.bat` 或 `python -m main.run` | 本地测试、调试 | ❌ | debug | 无 |
| **开发模式** | `start_dev.bat` 或 `--dev` | 开发调试 | ✅ | debug | 无 |
| **生产模式** | `start_prod.bat` 或 `--prod` | 正式部署 | ❌ | info | 100 |

**注意**：由于模型加载占用大量内存（约900MB），所有模式均使用**单进程**，避免内存爆炸。如需扩展，请使用多个服务实例 + 负载均衡。

---

## 环境变量配置

在启动前可通过环境变量配置服务参数：

```bash
# Windows PowerShell
$env:HOST="0.0.0.0"
$env:PORT="8000"
$env:WORKERS="4"
$env:LOG_LEVEL="info"

# Windows CMD
set HOST=0.0.0.0
set PORT=8000
set WORKERS=4
```

| 环境变量 | 默认值 | 说明 |
|----------|--------|------|
| `HOST` | 0.0.0.0 | 服务监听地址 |
| `PORT` | 8000 | 服务端口 |
| `WORKERS` | 1 | 工作进程数（生产模式） |
| `LOG_LEVEL` | info | 日志级别（debug/info/warning/error） |
| `ACCESS_LOG` | true | 是否记录访问日志 |

---

## 服务访问

启动成功后，可通过以下地址访问：

| 地址 | 说明 |
|------|------|
| http://localhost:8000 | 服务根路径 |
| http://localhost:8000/docs | API 文档（Swagger UI） |
| http://localhost:8000/redoc | API 文档（ReDoc） |
| http://localhost:8000/health | 健康检查 |

---

## API 接口

### 1. 健康检查
```bash
curl http://localhost:8000/health
```

### 2. AI 对话（同步）
```bash
curl -X POST "http://localhost:8000/api/chat/ai" \
  -H "Content-Type: application/json" \
  -d '{
    "message": "什么是绿茶？",
    "sender": "user_001"
  }'
```

### 3. AI 对话（流式）
```bash
curl -X POST "http://localhost:8000/api/chat/ai/stream" \
  -H "Content-Type: application/json" \
  -d '{
    "message": "什么是绿茶？",
    "sender": "user_001"
  }'
```

### 4. 清除会话
```bash
curl -X POST "http://localhost:8000/api/session/clear" \
  -H "Content-Type: application/json" \
  -d '{
    "sender": "user_001"
  }'
```

### 5. 会话统计
```bash
curl http://localhost:8000/api/session/stats
```

### 6. 日志统计
```bash
curl http://localhost:8000/api/logs/stats
```

---

## 目录结构

```
main/
├── main.py              # 主服务入口
├── config.py            # 服务器配置
├── conversation_cache.py # 对话缓存管理
├── logger.py            # 日志管理
├── utils.py             # 工具函数
├── run.py               # 快捷启动脚本
├── start_server.py      # 高级启动脚本
├── start.bat            # Windows 启动脚本
├── start_dev.bat        # Windows 开发模式
├── start_prod.bat       # Windows 生产模式
├── logs/                # 日志目录（项目根目录）
└── README.md            # 本文档
```

---

## 日志文件

日志文件保存在项目根目录的 `logs/` 文件夹中：

```
advanced_rag/logs/
├── chat_log_2024-01-01.txt       # 当天日志
├── chat_log_2024-01-01_143022.txt # 轮转日志
└── ...
```

- 单个日志文件超过 10MB 自动轮转
- 日志保留 90 天自动清理

---

## 常见问题

### 1. 端口被占用
```bash
# 更换端口启动
python -m main.start_server --port 8080
```

### 2. 依赖缺失
```bash
# 安装依赖
pip install fastapi uvicorn pydantic
```

### 3. 权限不足（Linux/Mac）
```bash
# 使用 sudo 或更换高位端口（>1024）
sudo python -m main.run
# 或
python -m main.start_server --port 8080
```

---

## 停止服务

- **Windows**: 在命令行窗口按 `Ctrl + C`
- **后台进程**: 使用任务管理器结束 Python 进程

---

## 版本信息

- 服务版本: 2.0.0
- FastAPI + Uvicorn
- 基于 Advanced RAG 技术
