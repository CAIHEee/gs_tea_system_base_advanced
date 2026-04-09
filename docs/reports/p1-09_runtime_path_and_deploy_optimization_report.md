# P1-09 部署路径与主链路优化报告

## 本轮检查结论

针对以下 4 个怀疑点进行了核查：

1. 管理前端与 Nginx 路径耦合较重
2. `advanced_rag` 主请求路径仍有不必要阻塞
3. 限流阈值偏保守且缺少总开关
4. RAG 主链路同步步骤较多

结论如下：

- 问题 1：确认存在。虽然 Nginx 已支持 `/admin/` 与 `/admin/api/`，但前端构建环境仍默认指向 `/api`，部署时容易出现静态资源路径和接口基路径错位。
- 问题 2：确认存在。`/api/chat/ai` 与流式接口在响应前仍等待日志持久化与后台同步，导致主请求路径多承担了一段非必要等待。
- 问题 3：确认存在。默认限流值偏紧，在压测和联调阶段容易先把吞吐卡死，且缺少显式关闭开关。
- 问题 4：部分成立。`dialogue_pipeline.py` 的主链路确实以串行为主，但短期最安全的收益点不在“大改编排”，而在于把外围同步等待从请求路径中移走，并提高历史缓存命中率。

## 已完成优化

### 1. 固化管理前端生产前缀

调整文件：

- `Tea_Assistant_Backend_Management_Frontend/v3-admin-vite-main/.env.production`
- `Tea_Assistant_Backend_Management_Frontend/v3-admin-vite-main/.env.development`
- `Tea_Assistant_Backend_Management_Frontend/v3-admin-vite-main/vite.config.ts`

变更内容：

- 将 `VITE_PUBLIC_PATH` 统一保持为 `/admin/`
- 将 `VITE_BASE_URL` 固定为 `/admin/api`
- Vite 构建时统一规范化 `base`，避免缺失结尾 `/` 时产物路径异常
- 开发环境同时代理 `/admin/api`，保留 `/api` 兼容代理，降低联调切换成本

收益：

- 前端构建结果与 Nginx 正式部署前缀一致
- 避免不同环境下重复修改 base path
- 降低后台页面白屏、资源 404、接口路径错配的概率

### 2. 主请求路径移除同步持久化等待

调整文件：

- `advanced_rag/main/main.py`

变更内容：

- 新增 `schedule_background_task(...)`
- `/api/chat/ai` 在返回响应前不再等待 `persist_chat_artifacts_async(...)`
- `/api/chat/ai/stream` 在流式输出结束后也改为后台调度持久化
- 后台任务失败会进入结构化日志，而不是静默丢失

收益：

- 用户响应时间不再被“日志保存 + admin_backend 回写”串行拖慢
- 外部依赖偶发抖动时，对主回答延迟影响更小

### 3. 历史加载改为缓存优先

调整文件：

- `advanced_rag/main/main.py`

变更内容：

`load_session_history()` 的读取顺序调整为：

1. `AdminBackendClient.get_cached_history(...)`
2. `conversation_cache.get_history(...)`
3. `AdminBackendClient.get_session_history(...)`

收益：

- 在 Redis 或本地缓存已命中时，不再优先等待远端后台接口
- 减少每轮对话前的额外网络等待
- 更适合多实例与 Redis 打开后的部署形态

### 4. 限流改为可控且默认更贴近联调/上线阶段

调整文件：

- `advanced_rag/main/rate_limiter.py`
- `advanced_rag/main/main.py`

变更内容：

- 新增 `RATE_LIMIT_ENABLED` 开关
- 放宽默认阈值：
  - 全局默认：`20 rps / 600 rpm / 10000 rph / burst 40`
  - IP 默认：`10 rps / 240 rpm / 4000 rph / burst 20`
  - 用户默认：`20 rps / 600 rpm / 10000 rph / burst 40`
- 响应头增加 `X-RateLimit-Backend`

收益：

- 限流不再过早成为吞吐瓶颈
- 可以快速区分当前使用的是 `redis`、`memory` 还是 `disabled`
- 联调、压测、生产切换更方便

## 新增验证

新增/调整测试：

- `advanced_rag/tests/test_redis_api.py`
  - 适配后台持久化异步化后的检查方式
  - 校验 `X-RateLimit-Backend`
- `advanced_rag/tests/test_runtime_optimizations.py`
  - 校验缓存优先命中
  - 校验远端历史接口在命中缓存时不会被调用
  - 校验主接口不会等待慢速持久化逻辑再返回

## 暂未做的大改动

本轮没有直接重写 `dialogue_pipeline.py` 的执行模型，例如：

- 意图识别与检索并行
- 检索与重排改造为更细粒度异步任务图
- LLM 生成前的多阶段流水线拆分

原因：

- 这类改造会触及召回质量、上下文一致性和调试复杂度
- 在落地前最后阶段，优先做“低风险、收益直接、便于验证”的优化更稳妥

## 后续建议

如果继续推进，可按优先级考虑：

1. 将 `X-RateLimit-Backend` 和 `admin_backend_sync` 展示到管理后台监控页
2. 为 `start_server.py` / `main.config` 增加生产环境自动 worker 建议值或显式 `WEB_CONCURRENCY` 支持
3. 为检索、重排、LLM 各阶段分别埋点，明确真正的耗时大头后再做链路重构
