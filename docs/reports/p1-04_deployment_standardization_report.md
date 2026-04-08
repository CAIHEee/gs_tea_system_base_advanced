# P1-04 标准化部署方案简报

## 任务信息

- 任务 ID：`P1-04`
- 优先级：`P1`
- 当前状态：`待审查`
- 完成时间：`2026-04-07`

## 本次优化目标

把当前分散在多个 README 中、偏开发态的启动说明，整理成一套可直接用于生产环境执行的部署 Runbook 和发布检查清单，覆盖环境准备、迁移、启动、验证、回滚和运维基线。

## 使用的优化技术

1. 运维 Runbook 标准化
   - 将数据库、后端、RAG、前端、反向代理拆成标准部署顺序
   - 明确服务依赖和启动次序

2. 发布检查清单
   - 将上线前、中、后的验证动作整理为 checklist
   - 补充回滚触发条件与动作

3. 生产配置收敛
   - 结合已有 `.env.example`、健康检查、迁移脚本、线程池与连接池配置
   - 输出统一环境变量基线与生产注意事项

## 变更文件

- `docs/production_deployment_runbook.md`
- `docs/production_release_checklist.md`
- `docs/production_optimization_progress.md`

## 本次产出

### 1. 统一部署 Runbook

新增 [production_deployment_runbook.md](e:/A_GS_project/tea_bot_AdvancedRAG/docs/production_deployment_runbook.md) ，包含：

- 推荐生产拓扑
- 主机、目录、权限建议
- `admin_backend` / `advanced_rag` 环境变量基线
- 数据库初始化与 Alembic 迁移流程
- 前端构建与发布流程
- `systemd` 服务示例
- `nginx` 反向代理示例
- 上线后健康检查与回滚策略

### 2. 发布检查清单

新增 [production_release_checklist.md](e:/A_GS_project/tea_bot_AdvancedRAG/docs/production_release_checklist.md) ，包含：

- 发布前检查
- 数据库检查
- 应用启动检查
- 健康检查
- 核心业务回归
- 发布后观察项
- 回滚触发条件和动作

## 验收结果

已满足以下验收点：

1. 已形成可直接执行的生产部署说明，而不再依赖零散 README。
2. 已明确数据库迁移、服务启动、健康检查、回滚的标准顺序。
3. 已补充发布检查清单，后续每次上线可复用。

## 当前边界

这次主要完成的是“单机或小规模生产环境”的标准化部署方案，尚未覆盖：

1. Docker Compose / Kubernetes 清单
2. CI/CD 自动发布流水线
3. HTTPS 证书轮换与自动化续期脚本

## 后续建议

下一项建议继续：

- `P1-07` 向量库在线更新机制

这样阶段 2 剩余的关键生产能力就会继续往“运行时稳定性”收敛。
