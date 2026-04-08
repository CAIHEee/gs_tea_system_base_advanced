# P1-02 数据库连接池与超时参数治理简报

## 任务信息

- 任务 ID：`P1-02`
- 优先级：`P1`
- 当前状态：`待审查`
- 完成时间：`2026-04-07`

## 本次优化目标

将 `admin_backend` 的数据库连接管理从“依赖 SQLAlchemy 默认行为”改为“显式可配置”的生产参数，避免高并发时连接池容量和等待行为不可控。

## 使用的优化技术

1. 显式连接池参数
   - 增加 `DB_POOL_SIZE`
   - 增加 `DB_MAX_OVERFLOW`
   - 增加 `DB_POOL_TIMEOUT`
   - 增加 `DB_POOL_RECYCLE`
   - 增加 `DB_POOL_PRE_PING`

2. 显式连接超时
   - MySQL 方言下增加 `DB_CONNECT_TIMEOUT`
   - 避免数据库网络抖动时长时间卡死在建连阶段

3. 环境变量化
   - 全部参数通过 `config.py` 注入
   - `.env.example` 中给出默认建议值

4. 启动期参数校验
   - 对 pool size、overflow、timeout、recycle、connect timeout 增加基础合法性校验

## 变更文件

- `admin_backend/app/config.py`
- `admin_backend/app/database.py`
- `admin_backend/.env.example`
- `docs/production_optimization_progress.md`

## 关键改动说明

### 1. 数据库连接池不再依赖默认值

原行为：
- 只设置了 `pool_pre_ping=True`
- 只设置了 `pool_recycle=3600`

现行为：
- 显式设置：
  - `pool_size`
  - `max_overflow`
  - `pool_timeout`
  - `pool_recycle`
  - `pool_pre_ping`

这样数据库在高并发或慢查询场景下的资源使用更可预期。

### 2. MySQL 建连超时可配置

新增：
- `DB_CONNECT_TIMEOUT`

作用：
- 在数据库网络抖动、实例不可达、DNS 异常时，更快失败并交由上层处理。

### 3. 参数对不同环境更友好

本次没有把值写死在代码里，而是全部做成环境变量：
- 开发环境可以维持较小连接池
- 生产环境可按实例规格和并发量调大

## 建议默认值

当前模板默认值：
- `DB_POOL_SIZE=10`
- `DB_MAX_OVERFLOW=20`
- `DB_POOL_TIMEOUT=30`
- `DB_POOL_RECYCLE=3600`
- `DB_POOL_PRE_PING=true`
- `DB_CONNECT_TIMEOUT=10`

这些值适合作为中小规模单实例起点，后续应结合压测再调整。

## 验收结果

已满足以下验收点：
1. 连接池核心参数已显式配置化。
2. MySQL 建连超时已显式配置化。
3. 启动期对非法连接池参数有基本校验。
4. 环境模板已同步更新，便于部署和运维调参。

## 验证方式

执行：

```bash
python -m py_compile admin_backend\app\config.py admin_backend\app\database.py
```

结果：
- 通过

## 当前边界

这次完成的是“参数治理”，还不是完整容量验证：

1. 还没有基于压测结果给出最终 pool sizing 建议
2. 没有引入读写分离或多数据源治理
3. 没有做连接池利用率指标上报

## 后续建议

下一项建议继续：
- `P1-03` 可观测性基线

这样连接池、慢请求、外部依赖失败这些问题后面才能被更快看见。
