# 生产发布检查清单

## 发布前

- 已确认本次发布对应任务和审查记录
- 已确认 `docs/production_optimization_progress.md` 状态同步
- 已备份数据库
- 已备份前端静态资源
- 已备份当前服务配置文件
- 已确认 `.env` 中无默认密码、默认 token、弱密钥
- 已确认 `APP_ENV=production`
- 已确认 `DEBUG=false`
- 已确认 `DEV_AUTH_BYPASS_ENABLED=false`
- 已确认 `CORS_ALLOW_ORIGINS` 为明确白名单
- 已确认 `admin_backend` 和 `advanced_rag` 内部 token 一致

## 数据库

- 已执行 `python scripts/migrate.py`
- 已确认 `alembic_version` 为最新
- 已确认迁移执行无报错
- 已确认管理员账号可登录

## 应用

- `admin_backend` 已按生产命令启动，无 `--reload`
- `advanced_rag` 已按生产命令启动
- 前端已重新构建并替换 `dist`
- nginx 配置已校验并 reload

## 健康检查

- `GET /health` for `admin_backend` 正常
- `GET /health` for `advanced_rag` 正常
- `GET /health/detailed` for `advanced_rag` 正常
- 管理后台监控接口可访问

## 业务回归

- 管理员登录成功
- FAQ 页面能正常加载、编辑、删除
- 用户详情与会话记录能正常加载
- 聊天接口单轮对话成功
- 聊天后日志能成功写入后台

## 发布后观察

- 观察 15 分钟无连续错误峰值
- 观察慢请求指标无异常升高
- 观察数据库连接池无明显打满
- 观察 RAG 与后台互调无明显超时

## 回滚触发条件

- 管理后台无法登录
- FAQ / 用户会话等核心页面大面积异常
- 聊天主链路失败率持续升高
- 健康检查持续异常
- 数据库迁移出现不可接受影响

## 回滚动作

- 回滚前端静态资源
- 回滚应用版本
- 重启服务
- 执行健康检查
- 必要时恢复数据库备份
