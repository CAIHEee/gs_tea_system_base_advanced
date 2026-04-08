# P1-01 数据库索引与核心查询优化简报

## 任务信息

- 任务 ID：`P1-01`
- 优先级：`P1`
- 当前状态：`待审查`
- 完成时间：`2026-04-07`

## 本次优化目标

针对后台最常见的用户、会话、消息查询路径，先做一轮真实可落地的性能优化：

1. 消除明显的 N+1 查询
2. 为高频过滤和排序路径补齐复合索引
3. 让统计查询尽量走范围过滤，而不是对索引列做函数包裹

## 使用的优化技术

1. 聚合子查询替代 N+1
   - 用户列表中的 `session_count` 改为一次聚合后关联返回。
   - 用户详情中的 `session_count` / `message_count` 改为聚合子查询。

2. 复合索引
   - 为 `user_sessions`、`session_messages`、`chat_logs`、`web_users` 增加贴合查询模式的复合索引。

3. 时间范围查询
   - 将“今日统计”从 `func.date(column)` 改为 `[today_start, next_day)` 范围过滤。
   - 避免数据库因函数包裹而放弃时间索引。

4. Alembic 增量迁移
   - 使用独立 revision 管理索引变更，保证可回滚、可追踪。

## 变更文件

- `admin_backend/app/services/web_user_service.py`
- `admin_backend/app/models/user_session.py`
- `admin_backend/app/models/session_message.py`
- `admin_backend/app/models/web_user.py`
- `admin_backend/app/models/chat_log.py`
- `admin_backend/alembic/versions/20260407_0002_query_performance_indexes.py`
- `docs/production_optimization_progress.md`

## 关键改动说明

### 1. 用户列表去掉 N+1 查询

原行为：
- 查一页用户后，再对每个用户单独查一次 `session_count`。

现行为：
- 先按 `user_id` 聚合 `user_sessions`。
- 再通过子查询一次性回填 `session_count`。

### 2. 用户详情不再走“大量 session_id 再 IN 查询消息数”

原行为：
- 先查用户所有 `session_id`
- 再用 `IN (...)` 统计消息数

现行为：
- 直接通过 `user_sessions -> session_messages` 聚合子查询统计消息数。
- 减少 Python 侧中间数据和大 `IN` 列表开销。

### 3. 统计查询改为索引友好写法

原行为：
- `func.date(created_at) == today`

现行为：
- `created_at >= today_start AND created_at < next_day`

这更容易利用时间索引。

### 4. 新增复合索引

新增的索引包括：
- `chat_logs(session_id, created_at)`
- `chat_logs(user_id, created_at)`
- `session_messages(session_id, message_index)`
- `session_messages(session_id, role, message_index)`
- `user_sessions(user_id, is_archived, is_deleted, updated_at)`
- `user_sessions(user_id, is_deleted, last_message_at)`
- `web_users(is_active, created_at)`

## 验收结果

已满足以下验收点：
1. 用户列表路径不再有明显 N+1 查询。
2. 用户详情路径避免了基于大 `IN` 集合的消息统计。
3. 今日统计查询改为范围过滤。
4. 高频表已补齐一批与真实查询模式匹配的复合索引。

## 验证方式

执行：

```bash
python -m py_compile admin_backend\app\services\web_user_service.py admin_backend\app\models\user_session.py admin_backend\app\models\session_message.py admin_backend\app\models\web_user.py admin_backend\app\models\chat_log.py admin_backend\alembic\versions\20260407_0002_query_performance_indexes.py
```

结果：
- 通过

## 当前边界

这次是“第一批高价值优化”，还没有覆盖全部查询：

1. 日志检索页如果后续数据量进一步扩大，还需要针对筛选条件再做索引梳理。
2. 深分页仍然是 `offset/limit`，超大页码下仍会退化。
3. 模糊搜索使用 `contains()`，在 MySQL 上对普通索引利用有限；更进一步可考虑前缀检索或搜索引擎。

## 后续建议

下一项建议优先继续：
- `P1-02` 数据库连接池与资源参数治理

这样数据库层就能从“查询结构”和“连接资源”两个维度一起补齐基础盘。
