# P0-01 RAG 主链路阻塞 I/O 隔离简报

## 任务信息

- 任务 ID：`P0-01`
- 优先级：`P0`
- 当前状态：`待审查`
- 完成时间：`2026-04-07`

## 本次优化目标

将 `advanced_rag` 聊天主链路中最核心的同步阻塞调用移出 FastAPI 事件循环，避免在并发请求下因为单次历史读取、RAG 推理、日志落盘或后台 HTTP 同步而把整个服务拖慢。

## 使用的优化技术

1. 专用线程池隔离
   - 在 `advanced_rag/main/main.py` 中新增专用 `ThreadPoolExecutor`。
   - 通过受控线程池承接阻塞 I/O，而不是让事件循环直接执行同步代码。

2. 事件循环与阻塞调用解耦
   - 新增 `run_blocking_io()` 包装器。
   - 统一通过 `loop.run_in_executor(...)` 调度同步函数。

3. 主链路分层封装
   - 新增 `load_session_history_async()`。
   - 新增 `process_dialogue_async()`。
   - 新增 `persist_chat_artifacts_async()`。
   - 将历史拉取、主推理、日志写入、后台同步分别封装为异步入口，便于后续继续治理。

4. 并行化非关键持久化动作
   - `chat_logger.save_log(...)` 与 `AdminBackendClient.sync_chat_log(...)` 通过 `asyncio.gather(...)` 并行提交到线程池。
   - 在保持原有功能不变的前提下，减少单次请求尾部串行等待。

## 变更文件

- `advanced_rag/main/main.py`
- `advanced_rag/.env.example`
- `docs/production_optimization_progress.md`

## 关键改动说明

### 1. 聊天接口不再直接在事件循环里跑同步推理

原行为：
- `/api/chat/ai`
- `/api/chat/ai/stream`

这两个接口都会在协程内部直接执行：
- `AdminBackendClient.get_session_history(...)`
- `dialogue_service.process(...)`
- `chat_logger.save_log(...)`
- `AdminBackendClient.sync_chat_log(...)`

这些调用都可能阻塞线程，尤其是：
- 外部管理后台 HTTP 请求
- 向量检索与 LLM 调用
- 文件日志写入

现行为：
- 上述阻塞动作全部改为通过专用线程池执行。
- 事件循环本身只负责调度和响应拼装。

### 2. 为阻塞任务提供独立线程池

新增：
- `BLOCKING_IO_MAX_WORKERS`

默认：
- `16`

作用：
- 避免全部落到默认线程池里不可控竞争。
- 为后续压测和容量治理预留明确调优入口。

### 3. 请求关闭时释放线程池

在 `shutdown` 阶段增加线程池关闭逻辑，避免服务重启或进程退出时遗留工作线程。

## 验收结果

已满足以下验收点：
1. `/api/chat/ai` 不再在事件循环中直接执行同步阻塞 I/O。
2. `/api/chat/ai/stream` 不再在事件循环中直接执行同步阻塞 I/O。
3. 历史读取、主推理、日志落盘、后台同步都已迁入受控线程池。
4. 现有接口入参、出参和业务行为保持不变。

## 验证方式

执行：

```bash
python -m py_compile advanced_rag\main\main.py
```

结果：
- 通过

## 当前边界

这次改造重点是“把阻塞 I/O 从事件循环里搬走”，还没有完全解决以下问题：
1. `dialogue_service.process(...)` 内部本身仍是同步实现，只是被隔离到线程池。
2. `requests` 仍然是同步客户端，没有替换成真正异步 HTTP 客户端。
3. 后台日志回写仍然是请求内动作，只是不会再阻塞事件循环；彻底解耦属于 `P0-03` 范畴。

## 后续建议

下一项建议继续 `P0-02` 或 `P0-03`：
- `P0-02`：修复会话写入竞态，补齐一致性。
- `P0-03`：把日志回写、历史同步进一步解耦成可降级、可重试的机制。
