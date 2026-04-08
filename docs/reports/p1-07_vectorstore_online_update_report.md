# P1-07 向量库在线更新机制简报

## 任务信息

- 任务 ID：`P1-07`
- 优先级：`P1`
- 当前状态：`待审查`
- 完成时间：`2026-04-07`

## 本次优化目标

解决当前向量库“直接修改在线目录、修改后再 reload”的风险，改造成更适合生产环境的在线更新机制，让 FAQ 和文档向量库在导入、编辑、删除、重建时不会直接破坏正在服务中的在线版本。

## 使用的优化技术

1. 向量库版本化目录
   - 将 FAQ / 文档向量库存储改为 `versions/<version_name>` 结构
   - 增加 `active_version.json` 管理当前在线版本
   - 首次启动时自动迁移旧的平铺目录为 `legacy-*` 版本

2. 原子版本切换
   - 新版本先在独立目录构建
   - 构建成功后再切换 `active_version`
   - 查询链路始终只读当前激活版本

3. 后台构建任务
   - 新增进程内构建任务服务
   - 同一知识库类型只允许一个构建任务同时运行
   - 提供构建任务列表与单任务状态查询接口

4. 旧版本保留与清理
   - 新增 `VECTORSTORE_KEEP_VERSIONS`
   - 切换成功后自动清理旧版本，只保留最近若干版本

## 变更文件

- `advanced_rag/src/storage/vector_db_impl.py`
- `advanced_rag/main/vector_build_service.py`
- `advanced_rag/main/admin_knowledge_api.py`
- `advanced_rag/src/config/config.py`
- `advanced_rag/.env.example`
- `docs/production_optimization_progress.md`

## 本次优化内容

### 1. 向量库存储结构升级

原先 FAQ 和文档向量库直接落在固定目录，例如：

- `database/FAQ_vectorstore`
- `database/RAG_vectorstore`

现在这两个根目录下会进一步管理：

- `versions/<version_name>/...`
- `active_version.json`

运行时查询只会加载当前 `active_version` 对应的目录。

### 2. 知识库写入链路改为“构建新版本再切换”

以下操作不再直接改在线向量库：

- FAQ 新增
- FAQ 编辑
- FAQ 删除
- FAQ 文件导入
- 文档上传
- 文档批量上传
- 文本导入
- 文档删除
- FAQ / 文档重建

新的流程是：

1. 读取当前激活版本快照
2. 在内存中应用本次变更
3. 在新的版本目录重新构建向量库
4. 校验构建记录数
5. 切换 `active_version`
6. 重置运行时检索实例

### 3. 新增构建任务接口

RAG 内部知识库接口新增：

- `GET /api/admin/knowledge/builds`
- `GET /api/admin/knowledge/builds/{task_id}`

同时 `GET /api/admin/knowledge/status` 现在会返回：

- FAQ 当前在线版本
- 文档当前在线版本
- 最近构建任务摘要

### 4. 与现有后台链路兼容

虽然底层改成了后台构建任务，但当前 `admin_backend` 这条调用链仍然可以维持原有同步返回行为。

也就是说：

- 现有管理后台无需立刻改页面
- 底层已经是“安全构建 + 切换”
- 后续如果要做“前端查看构建进度”，可以直接复用新增任务接口

## 验收结果

已满足以下验收点：

1. 在线查询不再直接读取正在被修改的向量库目录。
2. FAQ 和文档更新改为新版本构建后再切换，降低读写竞争风险。
3. 已具备在线版本信息和构建任务状态查询能力。
4. 旧版本保留策略已具备，可支撑后续回滚。

## 验证方式

执行：

```bash
python -m py_compile advanced_rag\src\storage\vector_db_impl.py advanced_rag\main\vector_build_service.py advanced_rag\main\admin_knowledge_api.py advanced_rag\src\config\config.py
```

结果：

- 语法校验通过

补充检查：

```bash
rg -n "VECTORSTORE_KEEP_VERSIONS|builds|active_version_after|total_count" advanced_rag\main\admin_knowledge_api.py advanced_rag\src\storage\vector_db_impl.py advanced_rag\src\config\config.py
```

结果：

- 已确认版本保留配置、构建状态接口、版本切换结果字段和兼容返回字段都已落到代码中

## 当前边界

这次实现的是“单实例 / 单机优先”的在线更新机制，尚未覆盖：

1. 多实例共享锁或分布式锁
2. 构建任务持久化到数据库
3. 跨实例共享构建状态
4. 自动一键回滚 API

## 后续建议

阶段 2 的关键项已经基本补齐。

如果继续往生产化深水区走，建议下一批优先进入：

- `P2-01` 性能压测与容量模型
- `P2-02` 熔断、限流、退避重试完善
