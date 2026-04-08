# P1-03 可观测性基线简报

## 任务信息

- 任务 ID：`P1-03`
- 优先级：`P1`
- 当前状态：`待审查`
- 完成时间：`2026-04-07`

## 本次优化目标

为 `admin_backend` 建立第一版可观测性基线，让线上问题至少具备以下可见性：

1. 每个请求都有唯一请求 ID
2. 请求时延、慢请求和错误量有基础统计
3. 管理后台对 RAG 依赖的健康与延迟可被看见
4. 监控接口能同时返回本端和依赖端的关键状态

## 使用的优化技术

1. 请求观测中间件
   - 为每个请求生成或透传 `X-Request-ID`
   - 统计请求耗时
   - 回写 `X-Response-Time`

2. 进程内指标聚合
   - 新增 `MonitoringRuntime`
   - 记录请求总数、错误数、慢请求数、热点接口统计、依赖状态

3. 慢请求日志
   - 新增 `OBS_SLOW_REQUEST_THRESHOLD_MS`
   - 超过阈值的请求会单独打 warning 日志

4. 依赖探测
   - 监控接口访问 RAG 时会记录依赖健康状态和延迟
   - 失败时会把状态写入本地依赖快照

## 变更文件

- `admin_backend/app/config.py`
- `admin_backend/app/main.py`
- `admin_backend/app/api/monitoring.py`
- `admin_backend/app/monitoring_runtime.py`
- `admin_backend/.env.example`
- `docs/production_optimization_progress.md`

## 关键改动说明

### 1. 请求全链路有了请求 ID

原行为：
- 请求日志和异常日志之间缺少稳定关联键。

现行为：
- 每个请求都会生成或继承 `X-Request-ID`
- 异常响应也会带上 `request_id`
- 日志里可按 `request_id` 串联排查

### 2. 健康检查不再只是静态 OK

原行为：
- `/health` 只返回简单的固定状态。

现行为：
- `/health` 会返回：
  - `uptime_seconds`
  - `request_total`
  - `error_total`
  - `slow_request_total`

### 3. 监控接口聚合了本端和 RAG 依赖

原行为：
- `/api/monitoring/*` 只简单代理 RAG 数据。

现行为：
- `/api/monitoring/metrics` 同时返回：
  - `admin_backend` 本地指标
  - `rag_service` 远端指标
  - `rag_latency_ms`

- `/api/monitoring/alerts` 增加了本端慢请求和错误量的基础告警项
- `/api/monitoring/health` 同时返回本端运行状态、RAG 健康和依赖快照

## 验收结果

已满足以下验收点：
1. 关键请求具备请求 ID。
2. 请求总量、错误量、慢请求量具备基础统计。
3. 管理后台具备本端运行指标快照。
4. 对 RAG 的依赖健康与延迟具备基础探测能力。

## 验证方式

执行：

```bash
python -m py_compile admin_backend\app\config.py admin_backend\app\main.py admin_backend\app\api\monitoring.py admin_backend\app\monitoring_runtime.py
```

结果：
- 通过

## 当前边界

这次完成的是“代码内可观测性基线”，还没有做到完整平台化：

1. 指标当前是进程内内存统计，重启后会清零
2. 还没有接 Prometheus / Grafana / ELK 等外部观测系统
3. 还没有为数据库连接池、SQL 慢查询等打更细粒度指标

## 后续建议

下一项建议继续：
- `P1-05` 生产改造回归测试基线

这样已经做的配置、安全、迁移、索引、连接池、可观测性改造，才会更容易持续验证。
