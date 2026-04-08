# P0-06 DEBUG / CORS / 内部鉴权收敛简报

## 任务信息

- 任务 ID：`P0-06`
- 优先级：`P0`
- 当前状态：`待审查`
- 完成时间：`2026-04-07`

## 本次优化目标

本次优化聚焦三个高风险入口：
1. 管理后台在 `DEBUG=true` 时默认跳过认证。
2. `admin_backend` 与 `advanced_rag` 两端 `CORS` 默认全开放。
3. 内部接口 token 配置名称不统一，容易出现联调可用、上线错配的问题。

目标是把这些行为收敛为“生产默认安全失败，开发需要显式放开”。

## 使用的优化技术

1. 环境分级控制
   - 延续 `development / testing / production` 环境分层。
   - 将危险行为限制在非生产环境内。

2. 显式认证旁路开关
   - 新增 `DEV_AUTH_BYPASS_ENABLED`。
   - 即使 `DEBUG=true`，也不会默认绕过认证，必须显式打开旁路开关。

3. CORS 白名单配置
   - 新增 `CORS_ALLOW_ORIGINS`、`CORS_ALLOW_CREDENTIALS`。
   - 双端从环境变量读取受控来源列表，不再写死 `*`。
   - 生产环境启动时校验不允许出现空白名单或 `*` 通配。

4. 内部 token 配置入口统一
   - 管理后台内部 token 改为优先读取 `RAG_INTERNAL_API_TOKEN`，并兼容 `INTERNAL_API_TOKEN`。
   - 降低双端联动时因变量命名不一致导致的配置风险。

## 变更文件

- `admin_backend/app/config.py`
- `admin_backend/app/dependencies.py`
- `admin_backend/app/main.py`
- `admin_backend/.env.example`
- `advanced_rag/main/runtime_env.py`
- `advanced_rag/main/main.py`
- `advanced_rag/.env.example`
- `docs/production_optimization_progress.md`

## 关键改动说明

### 1. 管理后台认证旁路改为显式开启

原行为：
- 只要 `DEBUG=true`，`get_current_user` / `require_admin` / `require_operator_or_admin` 就会绕过正常认证。

现行为：
- 仅当同时满足以下条件时，才允许开发态认证旁路：
  - `DEBUG=true`
  - 非生产环境
  - `DEV_AUTH_BYPASS_ENABLED=true`

这样可以避免把 `DEBUG=true` 误带到测试或生产环境后直接绕过认证。

### 2. 双端 CORS 改为配置化白名单

原行为：
- `admin_backend` 和 `advanced_rag` 都是 `allow_origins=["*"]`。

现行为：
- 从环境变量读取白名单来源。
- 本地开发默认允许常见本地地址。
- 生产环境下若未配置白名单，或仍配置为 `*`，服务启动直接失败。

### 3. 内部接口 token 入口更明确

原行为：
- `advanced_rag` 使用 `INTERNAL_API_TOKEN`
- `admin_backend` 使用 `RAG_INTERNAL_API_TOKEN`

现行为：
- `admin_backend` 优先读取 `RAG_INTERNAL_API_TOKEN`，并兼容 `INTERNAL_API_TOKEN`。
- 后续部署时可统一采用一套内部 token 值，降低错配概率。

## 验收结果

已满足以下验收点：
1. 生产环境不再允许默认 `DEBUG` 认证绕过。
2. 双端 CORS 不再默认全开放。
3. 生产环境会校验 CORS 白名单配置是否合法。
4. 内部 token 配置入口更清晰，双端联动更容易统一。

## 验证方式

执行：

```bash
python -m py_compile admin_backend\app\config.py admin_backend\app\dependencies.py admin_backend\app\main.py advanced_rag\main\runtime_env.py advanced_rag\main\main.py
```

结果：
- 通过

## 后续建议

下一项建议继续 `P0-01`：
- 将 `advanced_rag` 主聊天链路中的同步阻塞调用改造成线程池隔离或异步客户端。
- 这是进入真实生产环境前，对稳定性和吞吐影响最大的改造项之一。
