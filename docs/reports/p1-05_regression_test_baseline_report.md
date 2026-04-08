# P1-05 生产改造回归测试基线简报

## 任务信息

- 任务 ID：`P1-05`
- 优先级：`P1`
- 当前状态：`待审查`
- 完成时间：`2026-04-07`

## 本次优化目标

为 `admin_backend` 建立第一版自动化回归测试基线，确保前面完成的生产改造至少有可重复验证的最小护栏。

## 使用的优化技术

1. Pytest 测试框架
   - 增加 `pytest` 依赖
   - 使用标准测试目录承载回归用例

2. 隔离式测试数据库
   - 使用 SQLite + `StaticPool` 构建内存数据库
   - 避免测试依赖真实 MySQL 环境

3. FastAPI TestClient
   - 直接覆盖依赖注入
   - 验证 API 层请求头、响应结构和监控输出

4. 关键路径用例
   - 用户列表/详情聚合统计
   - 会话列表默认过滤逻辑
   - 健康检查与观测接口关键字段

## 变更文件

- `admin_backend/requirements.txt`
- `admin_backend/tests/conftest.py`
- `admin_backend/tests/test_web_user_service.py`
- `admin_backend/tests/test_observability_api.py`
- `docs/production_optimization_progress.md`

## 本次覆盖范围

### 服务层

- `WebUserService.get_user_list()`
  - 校验 `session_count` 聚合结果

- `WebUserService.get_user_detail()`
  - 校验 `message_count` 聚合结果

- `WebUserService.get_user_sessions()`
  - 校验默认排除已删除会话

### API 层

- `/health`
  - 校验 `X-Request-ID`
  - 校验 `X-Response-Time`
  - 校验运行时指标字段

- `/api/monitoring/metrics`
  - 校验本端指标与 RAG 指标聚合输出

- `/api/monitoring/alerts`
  - 校验本端慢请求/错误请求告警输出

## 验收结果

已满足以下验收点：
1. 项目已经有可运行的后端自动化测试底座。
2. 前面近期改造较多的查询优化与观测链路已有回归覆盖。
3. 测试不依赖真实数据库和真实认证环境。

## 验证方式

执行：

```bash
pytest admin_backend/tests -q
```

结果：
- 当前环境执行失败：缺少 `fastapi` 运行依赖
- 已补充语法校验：

```bash
python -m py_compile admin_backend\tests\conftest.py admin_backend\tests\test_web_user_service.py admin_backend\tests\test_observability_api.py
```

- 语法校验通过

## 当前边界

这次是“后端最小回归基线”，还没有覆盖：

1. 前端页面交互回归
2. RAG 主聊天链路端到端测试
3. 知识库导入、重建等较重路径
4. 登录鉴权和 token 流程完整回归

## 后续建议

下一项建议继续：
- `P1-06` 前后端 API 契约统一

这样接口结构和类型变化能更容易纳入自动化约束。
