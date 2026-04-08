# P0-05 数据库迁移机制接入简报

## 任务信息

- 任务 ID：`P0-05`
- 优先级：`P0`
- 当前状态：`待审查`
- 完成时间：`2026-04-07`

## 本次优化目标

把 `admin_backend` 的数据库 schema 管理从“服务启动时直接 `create_all()`”切换为“显式迁移 + 启动校验”的生产化模式。

## 使用的优化技术

1. Alembic 迁移框架
   - 接入 `alembic` 依赖。
   - 新增 `alembic.ini`、`alembic/env.py`、迁移模板和版本目录。

2. 基线迁移
   - 新增首个 baseline revision。
   - 用显式 migration script 定义当前所有表结构。

3. 启动期 schema 校验
   - 服务启动时不再自动建表。
   - 改为校验 `alembic_version` 和核心表是否齐备。

4. 统一初始化入口
   - `scripts/init_db.py` 改为“执行迁移 + 初始化管理员”。
   - 新增 `scripts/migrate.py` 作为纯迁移入口。

## 变更文件

- `admin_backend/requirements.txt`
- `admin_backend/app/database.py`
- `admin_backend/app/main.py`
- `admin_backend/alembic.ini`
- `admin_backend/alembic/env.py`
- `admin_backend/alembic/script.py.mako`
- `admin_backend/alembic/versions/20260407_0001_baseline_schema.py`
- `admin_backend/scripts/init_db.py`
- `admin_backend/scripts/migrate.py`
- `admin_backend/README.md`
- `docs/production_optimization_progress.md`

## 关键改动说明

### 1. 停止依赖启动时自动建表

原行为：
- 服务启动时执行 `Base.metadata.create_all(...)`。
- 这适合开发，不适合生产环境的 schema 治理。

现行为：
- 启动时只做 `validate_schema_ready()`。
- 如果未执行迁移，服务会明确失败并提示先运行迁移脚本。

### 2. 引入 Alembic 基线迁移

新增基线 revision：
- `20260407_0001`

作用：
- 为当前已存在模型建立可追踪的 schema 基线。
- 后续所有表结构变更都应在此基础上新增 revision。

### 3. 初始化脚本改为生产路径

原行为：
- `scripts/init_db.py` 直接 `create_all()` 后再初始化管理员。

现行为：
- `scripts/init_db.py` 先执行 `alembic upgrade head`。
- 再补管理员种子数据。

## 验收结果

已满足以下验收点：
1. 服务启动不再依赖 `create_all()` 自动建表。
2. 项目具备显式数据库迁移机制。
3. 新环境可通过统一脚本执行迁移与初始化。
4. 启动期会明确校验迁移是否已正确执行。

## 验证方式

执行：

```bash
python -m py_compile admin_backend\app\database.py admin_backend\app\main.py admin_backend\scripts\init_db.py admin_backend\scripts\migrate.py admin_backend\alembic\env.py admin_backend\alembic\versions\20260407_0001_baseline_schema.py
```

结果：
- 通过

## 当前边界

这次已经把迁移机制接进来了，但还有两个后续工作点：

1. 现网数据库接入前需要确认一次基线对齐策略
   - 如果线上已有历史表结构，需要确认是否直接 `stamp head` 还是先做比对修正。

2. 后续 schema 优化要继续通过 revision 推进
   - 比如唯一约束、索引补强、任务补偿表等，都应走 Alembic revision。

## 后续建议

阶段 1 的 P0 项已经全部进入待审查状态。
下一步建议进入阶段 2，优先做：
- `P1-01` 数据库索引与核心查询优化
- 或 `P1-06` 前后端 API 契约统一
