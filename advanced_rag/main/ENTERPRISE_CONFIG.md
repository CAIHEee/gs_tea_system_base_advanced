# 企业级配置文档

茶叶知识问答系统 - 企业级部署配置指南

---

## 一、日志规范配置

### 1.1 日志级别划分

| 级别 | 用途 | 示例场景 |
|------|------|----------|
| DEBUG | 调试信息 | 开发环境详细日志 |
| INFO | 正常业务信息 | 请求处理、服务启动 |
| WARNING | 警告信息 | 性能下降、资源接近上限 |
| ERROR | 错误信息 | 请求失败、异常处理 |
| CRITICAL | 严重错误 | 服务不可用、数据丢失 |

### 1.2 日志格式配置

```bash
# 环境变量配置
LOG_LEVEL=INFO                    # 日志级别
LOG_FORMAT=json                   # 日志格式 (json/text)
LOG_DIR=/var/log/tea-rag          # 日志目录
```

### 1.3 JSON日志格式示例

```json
{
  "timestamp": "2024-01-15T10:30:00.123456",
  "level": "INFO",
  "message": "Request processed successfully",
  "logger": "tea-rag",
  "module": "main",
  "function": "ai_chat_sync",
  "line": 245,
  "service": "tea-rag-service",
  "environment": "production",
  "thread_id": 12345,
  "request_id": "abc-123-def",
  "extra": {
    "type": "response",
    "status_code": 200,
    "duration_ms": 156.78
  }
}
```

### 1.4 日志存储策略

| 日志类型 | 文件名 | 轮转策略 | 保留周期 |
|----------|--------|----------|----------|
| 应用日志 | app.log | 10MB轮转 | 90天 |
| 错误日志 | error.log | 10MB轮转 | 90天 |
| 对话日志 | chat_log_YYYY-MM-DD.txt | 按天分割 | 90天 |

---

## 二、监控告警配置

### 2.1 默认告警规则

| 规则名称 | 指标 | 条件 | 持续时间 | 级别 |
|----------|------|------|----------|------|
| high_cpu | CPU使用率 | > 80% | 60秒 | WARNING |
| critical_cpu | CPU使用率 | > 95% | 30秒 | CRITICAL |
| high_memory | 内存使用率 | > 85% | 60秒 | WARNING |
| high_error_rate | API错误率 | > 5% | 60秒 | ERROR |
| slow_response | P95响应时间 | > 5秒 | 120秒 | WARNING |

### 2.2 自定义告警规则

```python
from main.monitoring import AlertRule, AlertLevel, monitoring_service

# 添加自定义规则
monitoring_service.alert_manager.add_rule(
    AlertRule(
        name="high_latency",
        metric_name="api.response_time_p95",
        operator=">",
        threshold=3000,  # 3秒
        duration_seconds=120,
        level=AlertLevel.WARNING,
        message="API响应延迟过高"
    )
)
```

### 2.3 告警通知配置

#### Webhook通知

```python
from main.monitoring import WebhookNotifier, monitoring_service

# 配置Webhook通知
webhook_notifier = WebhookNotifier(
    webhook_url="https://your-alert-system.com/webhook",
    headers={"Authorization": "Bearer your-token"}
)
monitoring_service.alert_manager.add_notifier(webhook_notifier)
```

#### 邮件通知

```python
from main.monitoring import EmailNotifier

email_notifier = EmailNotifier(
    smtp_server="smtp.example.com",
    smtp_port=587,
    sender="alerts@tea-rag.com",
    recipients=["admin@example.com", "ops@example.com"]
)
monitoring_service.alert_manager.add_notifier(email_notifier)
```

### 2.4 监控指标端点

| 端点 | 说明 |
|------|------|
| GET /metrics | 获取所有监控指标 |
| GET /alerts | 获取活跃告警列表 |
| GET /health/detailed | 详细健康检查 |

---

## 三、请求超时配置

### 3.1 超时参数

| 参数 | 默认值 | 说明 |
|------|--------|------|
| connect_timeout | 5秒 | 连接超时 |
| read_timeout | 30秒 | 读取超时 |
| write_timeout | 30秒 | 写入超时 |
| total_timeout | 60秒 | 总超时 |
| llm_timeout | 120秒 | LLM调用超时 |
| retrieval_timeout | 10秒 | 检索超时 |

### 3.2 环境变量配置

```bash
# 超时配置（秒）
CONNECT_TIMEOUT=5
READ_TIMEOUT=30
TOTAL_TIMEOUT=60
LLM_TIMEOUT=120
RETRIEVAL_TIMEOUT=10
```

### 3.3 代码中使用

```python
from main.rate_limiter import TimeoutConfig, TimeoutHandler

# 自定义超时配置
config = TimeoutConfig(
    connect_timeout=5.0,
    read_timeout=30.0,
    total_timeout=60.0,
    llm_timeout=120.0
)

handler = TimeoutHandler(config)

# 异步超时控制
result = await handler.with_timeout(
    some_async_operation(),
    timeout=30.0,
    timeout_message="操作超时，请稍后重试"
)
```

---

## 四、限流配置

### 4.1 限流策略

| 策略 | 说明 | 适用场景 |
|------|------|----------|
| TOKEN_BUCKET | 令牌桶 | 允许突发流量 |
| SLIDING_WINDOW | 滑动窗口 | 精确控制 |
| LEAKY_BUCKET | 漏桶 | 平滑流量 |
| FIXED_WINDOW | 固定窗口 | 简单控制 |

### 4.2 默认限流配置

| 维度 | 限制 |
|------|------|
| IP级别 | 5请求/秒，60请求/分钟，突发10 |
| 用户级别 | 10请求/秒，100请求/分钟，突发20 |
| 全局级别 | 100请求/秒，1000请求/分钟 |

### 4.3 环境变量配置

```bash
# 限流配置
RATE_LIMIT_STRATEGY=token_bucket
RATE_LIMIT_RPS=10              # 每秒请求数
RATE_LIMIT_RPM=100             # 每分钟请求数
RATE_LIMIT_BURST=20            # 突发流量大小
```

### 4.4 限流响应

当触发限流时，返回 HTTP 429：

```json
{
  "success": false,
  "error": "请求过于频繁，请稍后重试",
  "retry_after": 1,
  "detail": {
    "allowed": false,
    "ip_remaining": 0,
    "retry_after": 1
  }
}
```

响应头包含限流信息：
- `X-RateLimit-Remaining`: 剩余配额
- `Retry-After`: 重试等待时间（秒）

---

## 五、生产环境部署配置

### 5.1 推荐环境变量

```bash
# .env 文件示例

# 服务配置
HOST=0.0.0.0
PORT=8000
WORKERS=1

# 日志配置
LOG_LEVEL=INFO
LOG_FORMAT=json
LOG_DIR=/var/log/tea-rag

# 限流配置
RATE_LIMIT_RPS=10
RATE_LIMIT_RPM=100
RATE_LIMIT_BURST=20

# 超时配置
CONNECT_TIMEOUT=5
READ_TIMEOUT=30
TOTAL_TIMEOUT=60
LLM_TIMEOUT=120

# API密钥（使用环境变量，不要硬编码）
DASHSCOPE_API_KEY=your-api-key-here

# 环境
ENVIRONMENT=production
```

### 5.2 Nginx配置示例

```nginx
upstream tea_rag_backend {
    server 127.0.0.1:8000;
    keepalive 32;
}

server {
    listen 80;
    server_name tea-rag.example.com;
    
    # 请求体大小限制
    client_max_body_size 10M;
    
    # 超时配置
    proxy_connect_timeout 5s;
    proxy_read_timeout 120s;
    proxy_send_timeout 30s;
    
    location / {
        proxy_pass http://tea_rag_backend;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Request-ID $request_id;
        
        # 禁用缓冲（支持流式响应）
        proxy_buffering off;
    }
    
    # 健康检查
    location /health {
        proxy_pass http://tea_rag_backend/health;
        access_log off;
    }
}
```

### 5.3 Systemd服务配置

```ini
# /etc/systemd/system/tea-rag.service
[Unit]
Description=Tea RAG AI Service
After=network.target

[Service]
Type=simple
User=tea-rag
Group=tea-rag
WorkingDirectory=/opt/tea-rag/advanced_rag
Environment="PATH=/opt/tea-rag/venv/bin"
EnvironmentFile=/opt/tea-rag/.env
ExecStart=/opt/tea-rag/venv/bin/python -m main.start_server --prod
Restart=always
RestartSec=5
StandardOutput=journal
StandardError=journal

[Install]
WantedBy=multi-user.target
```

---

## 六、测试验证

### 6.1 健康检查测试

```bash
# 基础健康检查
curl http://localhost:8000/health

# 详细健康检查
curl http://localhost:8000/health/detailed
```

### 6.2 限流测试

```bash
# 快速发送多个请求测试限流
for i in {1..20}; do
  curl -X POST http://localhost:8000/api/chat/ai \
    -H "Content-Type: application/json" \
    -d '{"message": "测试", "sender": "test"}' \
    -w "\nHTTP Status: %{http_code}\n"
done
```

### 6.3 监控指标测试

```bash
# 获取监控指标
curl http://localhost:8000/metrics

# 获取告警列表
curl http://localhost:8000/alerts
```

### 6.4 日志验证

```bash
# 查看应用日志
tail -f logs/app.log

# 查看错误日志
tail -f logs/error.log

# 查看对话日志
tail -f logs/chat_log_$(date +%Y-%m-%d).txt
```

---

## 七、运维检查清单

### 部署前检查

- [ ] 环境变量已正确配置
- [ ] API密钥已设置为环境变量
- [ ] 日志目录已创建并有写权限
- [ ] 依赖包已安装完整

### 部署后验证

- [ ] 健康检查端点返回正常
- [ ] 监控指标正常上报
- [ ] 日志正常写入
- [ ] 限流功能正常工作
- [ ] 告警通知正常触发

### 定期维护

- [ ] 检查日志文件大小和轮转
- [ ] 检查监控告警历史
- [ ] 检查系统资源使用情况
- [ ] 检查API错误率趋势
