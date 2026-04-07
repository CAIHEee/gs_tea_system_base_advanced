# 茶叶知识问答系统 - Web 前端

基于 Advanced RAG 技术的智能问答系统前端界面。

---

## 功能特性

- 🎯 **流式对话**：实时接收并展示 AI 回复，打字机效果
- 💬 **对话历史**：按时间顺序展示对话内容
- 📝 **智能输入**：支持 Enter 发送、Shift+Enter 换行
- 🎨 **响应式设计**：适配桌面和移动设备
- ⚡ **示例问题**：点击快速填充常见问题
- 🛡️ **错误处理**：友好的错误提示和重试机制

---

## 文件结构

```
Web/
├── index.html      # 主页面
├── styles.css      # 样式表
├── app.js          # 交互逻辑
└── README.md       # 本文档
```

---

## 快速开始

### 1. 启动后端服务

确保后端服务已启动：

```bash
cd e:\A_GS_project\tea_bot_AdvancedRAG\advanced_rag
python -m main.start_server
```

### 2. 打开前端页面

**方式一：直接打开**
- 双击 `index.html` 文件
- 或使用浏览器打开 `file:///path/to/Web/index.html`

**方式二：使用本地服务器（推荐）**

```bash
# 进入 Web 目录
cd e:\A_GS_project\tea_bot_AdvancedRAG\advanced_rag\Web

# Python 3
python -m http.server 8080

# 然后访问 http://localhost:8080
```

---

## 配置说明

### API 地址配置

在 `app.js` 中修改 `CONFIG.API_BASE_URL`：

```javascript
const CONFIG = {
    API_BASE_URL: 'http://localhost:8000',  // 后端服务地址
    // ...
};
```

### 跨域问题

如果前端和后端不在同一域名，需要确保后端 CORS 配置正确：

```python
# main/main.py 中已配置
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # 生产环境应限制为特定域名
    ...
)
```

---

## 接口说明

### 流式对话接口

```http
POST /api/chat/ai/stream
Content-Type: application/json

{
    "message": "用户输入内容",
    "sender": "用户标识",
    "stream": true
}
```

**响应**：text/plain 流式文本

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

### Q: 页面显示 "请求失败"
A: 检查后端服务是否已启动，以及 `CONFIG.API_BASE_URL` 配置是否正确。

### Q: 跨域错误 (CORS)
A: 确保后端服务已正确配置 CORS，允许前端域名访问。

### Q: 流式响应不显示
A: 检查浏览器是否支持 Fetch API 和 ReadableStream，建议使用最新版 Chrome。

---

## 技术栈

- **HTML5**：语义化结构
- **CSS3**：Flexbox 布局、动画、响应式设计
- **JavaScript (ES6+)**：Fetch API、Async/Await、ReadableStream

---

## 开发计划

- [ ] 支持 Markdown 渲染
- [ ] 代码高亮显示
- [ ] 对话历史导出
- [ ] 深色模式
- [ ] 语音输入

---

## 许可证

MIT License
