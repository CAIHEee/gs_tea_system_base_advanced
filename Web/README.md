# 茶叶客服助手 Web 前端

基于 `FastAPI + 静态页面 + JS` 的用户端页面，负责：
- 聊天页面展示
- 调用 RAG 流式接口
- 用户登录/注册入口
- 会话列表管理

## 功能说明

### 核心功能
- 流式聊天输出
- 会话列表创建、切换、重命名、删除
- 登录/注册与会话归档
- Markdown 回答渲染

### 本次 UI 优化
- 功能按钮改为“图标 + 文案”：
  - 新建会话
  - 重命名会话
  - 发送
  - 删除会话
- 移动端适配：
  - 侧边栏改为抽屉面板
  - 顶部新增“打开会话面板”按钮
  - 遮罩点击关闭
  - 选择会话后自动收起侧栏

## 目录结构

```text
Web/
├─ index.html
├─ styles.css
├─ app.js
├─ server.py
├─ requirements.txt
└─ img/
```

## 启动方式

在仓库根目录执行：

```powershell
cd Web
python server.py
```

或使用 uvicorn：

```powershell
cd Web
uvicorn server:app --host 0.0.0.0 --port 8080
```

默认访问地址：

- `http://localhost:8080`

## 环境变量

`server.py` 侧可通过环境变量覆盖：
- `WEB_PORT`（默认 `8080`）
- `RAG_API_URL`（默认 `http://localhost:8000`）
- `ADMIN_API_URL`（默认 `http://localhost:8001`）

## 反向代理说明

生产环境建议通过 Nginx 统一入口，常见映射：
- `/rag/` -> `advanced_rag`
- `/admin/api/` -> `admin_backend`
- `/` -> `Web`

## 常见问题

1. 页面能打开但无法对话  
检查 `advanced_rag` 是否已启动，且 `/rag/api/chat/ai/stream` 可访问。

2. 登录失败或会话列表空白  
检查 `admin_backend` 是否已启动，且 `/admin/api/web-auth/*`、`/admin/api/chat-sessions/*` 可访问。
