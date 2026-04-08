# P0-02 会话写入竞态与事务一致性修复简报

## 任务信息

- 任务 ID：`P0-02`
- 优先级：`P0`
- 当前状态：`待审查`
- 完成时间：`2026-04-07`

## 本次优化目标

修复 `admin_backend` 在接收 RAG 回写日志时的并发写入问题，避免同一 `session_id` 在高并发下出现：

1. `message_index` 重复
2. `message_count` / `turn_count` 被并发覆盖
3. 首次创建会话时出现竞争写入失败

## 使用的优化技术

1. 事务内串行化写入
   - 以 `user_sessions` 中对应 `session_id` 的会话行为串行锁点。
   - 同一会话的写入操作在事务内先锁会话，再计算下一个消息序号。

2. 行级锁
   - 对已存在会话使用 `SELECT ... FOR UPDATE`。
   - 保证同一 `session_id` 的多个并发写入不会同时计算 `next_message_index`。

3. 可重试事务
   - 新增 `IntegrityError` 重试机制。
   - 在首次建会话并发竞争或唯一性冲突时自动回滚重试。

4. 写入步骤原子化
   - 将“建/取会话、更新计数、写 user message、写 assistant message、写 chat log”收敛到同一次事务提交中。

## 变更文件

- `admin_backend/app/services/chat_log_service.py`
- `docs/production_optimization_progress.md`

## 关键改动说明

### 1. 会话写入改为可重试事务

原行为：
- `create_from_rag()` 内部直接顺序执行所有数据库操作。
- 中间任何一步发生竞争或唯一性冲突，整次写入会失败。

现行为：
- `create_from_rag()` 增加最多 3 次重试。
- 遇到 `IntegrityError` 时自动回滚并重试。

### 2. 用会话行锁串行化同一会话写入

原行为：
- 先查会话。
- 再查 `max(message_index)`。
- 再写消息。

这会导致两个并发请求都拿到同一个 `next_index`。

现行为：
- 先通过 `SELECT ... FOR UPDATE` 锁定 `user_sessions` 对应会话行。
- 在锁持有期间再计算 `next_message_index` 并写入消息。

这样同一 `session_id` 的并发写入会按顺序进入，避免序号重复和计数覆盖。

### 3. 首次建会话竞争写入得到兜底

原行为：
- 两个并发请求都可能发现 session 不存在，然后同时尝试创建。

现行为：
- 会话创建失败时进入 `IntegrityError` 回滚重试。
- 重试后会读取已创建的会话并继续后续写入。

## 验收结果

已满足以下验收点：
1. 同一 `session_id` 的写入在事务内完成。
2. 同一 `session_id` 的 `message_index` 不再通过无锁 `max + 1` 并发计算。
3. `message_count` / `turn_count` 更新和消息插入保持同事务提交。
4. 会话首次创建时的并发竞争具备回滚重试能力。

## 验证方式

执行：

```bash
python -m py_compile admin_backend\app\services\chat_log_service.py
```

结果：
- 通过

## 当前边界

这次修复已经显著降低竞态风险，但仍有两个边界需要后续继续完善：

1. 数据库层唯一约束尚未通过迁移正式落库
   - 例如 `session_messages(session_id, message_index)` 这种约束更适合由 `P0-05` 的迁移机制正式补齐。

2. 目前串行化粒度是“同一会话”
   - 这符合当前业务目标，但更复杂的跨会话聚合一致性不在本次范围内。

## 后续建议

下一项建议继续 `P0-03`：
- 把 RAG 与管理后台之间的同步强依赖降级为可观测、可失败恢复的方式。
- 这样能进一步降低聊天主链路被后台波动拖慢的风险。
