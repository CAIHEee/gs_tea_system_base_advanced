# P1-08 Redis 运行时增强与稳定性收敛简报

## 背景

前序优化已经完成：

1. Redis 基础接入
2. 会话缓存 Redis 化
3. 限流状态 Redis 化
4. `admin_backend` 同步降级与重试基础能力

但在真实落地视角下，还存在两个典型问题：

1. 运维侧看不到 `advanced_rag` 当前待补偿队列、历史缓存的运行状态
2. 数据库中历史 API key 数据存在编码差异时，服务启动阶段会持续输出高噪音告警

本轮优化聚焦于把 Redis 相关能力从“已接入”推进到“可观测、可诊断、可稳定运行”。

## 本轮完成内容

### 1. 暴露 `admin_backend` 同步运行时状态

在 `advanced_rag/main/admin_backend_client.py` 中新增运行时状态聚合：

- `pending_sync_count`
- `cached_history_sessions`
- `backend`
- `retry_worker_running`

并通过 `get_runtime_status()` 统一输出。

### 2. 健康检查接入同步状态

在 `advanced_rag/main/main.py` 的 `/health/detailed` 中新增组件：

- `admin_backend_sync`

当前返回内容包括：

- 队列长度
- 已缓存历史会话数
- 当前后端存储介质（`redis` / `memory`）
- 重试线程是否运行

这样在上线后可以直接通过健康检查判断：

1. Redis 是否真的在承载同步侧状态
2. 是否存在待补偿积压
3. 是否出现了退回内存模式

### 3. 监控接口接入同步状态

在 `/metrics` 中补充：

- `redis`
- `admin_backend_sync`

使监控接口不仅能看到基础指标，也能看到同步链路的运行态。

### 4. 数据库 API key 解码容错增强

在 `advanced_rag/src/config/config.py` 中增强 API key 解密与解码逻辑：

- 支持数据库返回 `str` 或 `bytes`
- Base64 解码采用更宽容模式
- 解密后按以下编码顺序尝试解码：
  - `utf-8`
  - `utf-8-sig`
  - `gbk`
  - `latin-1`

目标是兼容历史脏数据或迁移过程中形成的编码差异，减少因单条旧数据导致的启动噪音。

### 5. 启动噪音从 `print` 收敛为结构化日志

数据库 API key 读取失败不再直接向控制台打印中文报错，而改为 logger warning。

收益：

1. 避免污染启动日志
2. 避免测试环境控制台编码问题被放大
3. 保留可诊断信息但降低噪音

## 验证结果

已完成以下验证：

1. Redis 基础测试通过
   - `advanced_rag/tests/test_redis.py`

2. API 级联调测试通过
   - `advanced_rag/tests/test_redis_api.py`
   - 验证：
     - `/health/detailed`
     - `/api/chat/ai`
     - `/metrics`

3. 阶段三专测通过
   - `advanced_rag/tests/test_redis_stage3.py`
   - 验证：
     - 失败入队
     - 成功出队
     - 历史缓存 Redis 化

验证中可确认：

1. `/health/detailed` 已返回 `admin_backend_sync`
2. `/metrics` 已返回 `admin_backend_sync`
3. `admin_backend_sync.backend=redis`
4. 历史上的 API key 编码告警已不再以高噪音形式出现在测试启动输出中

## 当前收益

本轮优化后，`advanced_rag` 在 Redis 开启场景下具备以下运行时能力：

1. 会话缓存跨进程共享
2. 限流状态跨实例共享
3. 后台日志回写失败后可跨重启保留待补偿队列
4. 后台历史缓存可跨实例共享
5. 健康检查与监控接口可直接暴露同步链路状态
6. 历史 API key 编码问题不再持续污染启动日志

## 残余建议

后续如继续推进，可考虑：

1. 管理后台监控页直接展示 `admin_backend_sync`
2. 对 `pending_sync_count` 增加阈值告警
3. 对异常 API key 数据增加后台管理页修复入口
