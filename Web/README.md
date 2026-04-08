# 茶叶客服助手 Web 服务

基于 FastAPI + Uvicorn 的茶叶知识问答系统前端服务。

---

## 功能特性

- 🎯 **流式对话**：实时接收并展示 AI 回复，打字机效果
- 💬 **对话历史**：按时间顺序展示对话内容
- 📝 **智能输入**：支持 Enter 发送、Shift+Enter 换行
- 🎨 **响应式设计**：适配桌面和移动设备
- ⚡ **示例问题**：点击快速填充常见问题
- 🛡️ **错误处理**：友好的错误提示和重试机制
- 🔒 **API代理**：内置反向代理解决跨域问题

---

## 文件结构

```
Web/
├── index.html          # 主页面
├── styles.css          # 样式表
├── app.js              # 前端交互逻辑
├── server.py           # FastAPI服务（新增）
├── start.bat           # Windows启动脚本（新增）
├── requirements.txt    # Python依赖（新增）
├── .env.example        # 环境变量示例（新增）
├── img/                # 图片资源
│   ├── logo.ico
│   └── logo.png
└── README.md           # 本文档
```

---

## 快速开始

### 1. 安装依赖

```bash
cd e:\A_GS_project\tea_bot_AdvancedRAG\Web

# 使用 uv 安装（推荐）
uv pip install -r requirements.txt

# 或使用 pip
pip install -r requirements.txt
```

### 2. 配置环境变量（可选）

```bash
# 复制示例配置文件
copy .env.example .env

# 编辑 .env 文件修改配置
```

### 3. 启动服务

**方式一：使用启动脚本（Windows）**
```bash
start.bat
```

**方式二：直接运行**
```bash
python server.py
```

**方式三：使用 uvicorn 命令**
```bash
uvicorn server:app --host 0.0.0.0 --port 8080
```

### 4. 访问服务

打开浏览器访问：http://localhost:8080

---

## 配置说明

### 环境变量

| 变量名 | 默认值 | 说明 |
|--------|--------|------|
| `WEB_PORT` | 8080 | Web服务端口 |
| `RAG_API_URL` | http://localhost:8000 | RAG服务地址 |
| `ADMIN_API_URL` | http://localhost:8001 | Admin服务地址 |

### API 路由

服务启动后，以下路由可用：

| 路由 | 说明 |
|------|------|
| `/` | 前端页面 |
| `/health` | 健康检查 |
| `/rag/{path}` | 代理到 RAG 服务 |
| `/admin/{path}` | 代理到 Admin 服务 |

---

## 依赖要求

- Python 3.8+
- FastAPI 0.104+
- Uvicorn 0.24+
- HTTPX 0.25+

---

## 部署说明

### 生产环境部署

1. **使用 Gunicorn + Uvicorn Workers**
```bash
gunicorn server:app -w 4 -k uvicorn.workers.UvicornWorker --bind 0.0.0.0:8080
```

2. **使用 systemd 服务（Linux）**
创建 `/etc/systemd/system/tea-web.service`：
```ini
[Unit]
Description=Tea Assistant Web Service
After=network.target

[Service]
User=www-data
WorkingDirectory=/path/to/Web
Environment="WEB_PORT=8080"
Environment="RAG_API_URL=http://localhost:8000"
Environment="ADMIN_API_URL=http://localhost:8001"
ExecStart=/usr/local/bin/uvicorn server:app --host 0.0.0.0 --port 8080
Restart=always

[Install]
WantedBy=multi-user.target
```

启用服务：
```bash
sudo systemctl enable tea-web
sudo systemctl start tea-web
```

3. **使用 Docker**
```dockerfile
FROM python:3.11-slim

WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt

COPY . .

EXPOSE 8080

CMD ["python", "server.py"]
```

---

## 浏览器兼容性

| 浏览器 | 版本要求 |
|--------|----------|
| Chrome | 80+ |
| Firefox | 75+ |
| Safari | 13.1+ |
| Edge | 80+ |

**注意**：需要支持 Fetch API 和 ReadableStream。

---

## 使用说明

### 基本操作

1. **输入问题**：在底部输入框输入问题
2. **发送消息**：
   - 点击发送按钮
   - 或按 `Enter` 键
3. **换行**：按 `Shift + Enter`
4. **快速提问**：点击欢迎页面的示例问题标签

### 快捷键

| 快捷键 | 功能 |
|--------|------|
| `Enter` | 发送消息 |
| `Shift + Enter` | 换行 |

---

## 常见问题

### Q: 页面显示 "RAG服务不可用"
A: 检查后端 RAG 服务是否已启动（端口8000），以及 `RAG_API_URL` 配置是否正确。

### Q: 页面显示 "Admin服务不可用"
A: 检查后端 Admin 服务是否已启动（端口8001），以及 `ADMIN_API_URL` 配置是否正确。

### Q: 流式响应不显示
A: 检查浏览器是否支持 Fetch API 和 ReadableStream，建议使用最新版 Chrome。

### Q: 如何修改服务端口？
A: 修改 `start.bat` 中的 `WEB_PORT` 变量，或设置环境变量 `WEB_PORT`。

---

## 技术栈

- **前端**：HTML5, CSS3, JavaScript (ES6+)
- **后端**：Python, FastAPI, Uvicorn
- **HTTP客户端**：HTTPX

---

## 许可证

MIT License
