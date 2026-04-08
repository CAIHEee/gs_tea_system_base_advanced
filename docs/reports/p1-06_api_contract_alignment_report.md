# P1-06 前后端 API 契约统一简报
## 任务信息

- 任务 ID：`P1-06`
- 优先级：`P1`
- 当前状态：`待审查`
- 完成时间：`2026-04-07`

## 本次优化目标

统一知识库相关接口与其他后台列表接口的分页契约，减少“有的接口返回 `data.list`，有的接口返回顶层 `data + total/page`”这种混用带来的前端适配和回归风险。

## 使用的优化技术

1. 通用分页响应类型抽象
   - 在前端新增 `PaginatedApiResponseData<T>`
   - 收敛用户、API Key、Web 用户、会话、知识库版本和知识库列表的分页类型定义

2. 后端分页响应标准化
   - 将知识库 FAQ 列表和文档列表改为复用 `paginated_response(...)`
   - 统一返回顶层 `data`、`total`、`page`、`page_size`、`total_pages`

3. 页面消费逻辑去特化
   - FAQ 页面改为和其他分页页一致地读取 `res.data` 与顶层分页字段
   - 文档页面同步改为统一读取方式

## 变更文件

- `Tea_Assistant_Backend_Management_Frontend/v3-admin-vite-main/src/types/api.ts`
- `Tea_Assistant_Backend_Management_Frontend/v3-admin-vite-main/src/common/apis/knowledge/types.ts`
- `Tea_Assistant_Backend_Management_Frontend/v3-admin-vite-main/src/common/apis/admin/types.ts`
- `Tea_Assistant_Backend_Management_Frontend/v3-admin-vite-main/src/common/apis/apiKey/types.ts`
- `Tea_Assistant_Backend_Management_Frontend/v3-admin-vite-main/src/common/apis/webUsers/types.ts`
- `Tea_Assistant_Backend_Management_Frontend/v3-admin-vite-main/src/pages/knowledge/faq/index.vue`
- `Tea_Assistant_Backend_Management_Frontend/v3-admin-vite-main/src/pages/knowledge/document/index.vue`
- `admin_backend/app/api/knowledge.py`
- `admin_backend/app/schemas/knowledge.py`
- `docs/production_optimization_progress.md`

## 本次优化内容

### 1. 前端通用契约

- `ApiResponseData<T>` 新增可选字段 `request_id`
- 新增 `PaginatedApiResponseData<T>` 作为统一分页类型

### 2. 后端知识库分页接口

- `GET /knowledge/faq`
  - 从 `ResponseModel[FAQListResponse]` 调整为 `PaginatedResponse[FAQResponse]`
- `GET /knowledge/documents`
  - 从 `ResponseModel[DocumentListResponse]` 调整为 `PaginatedResponse[DocumentResponse]`

这样知识库接口的分页格式与已有的：
- `GET /knowledge/versions`
- Web 用户分页接口
- 管理员用户分页接口
- API Key 分页接口

保持一致。

### 3. 页面消费逻辑

- FAQ 列表页不再读取 `res.data.list`
- 文档列表页不再读取 `res.data.list`
- 统一改为：
  - `res.data`
  - `res.total`
  - `res.page`
  - `res.page_size`

## 验收结果

已满足以下验收点：

1. 知识库 FAQ 与文档列表接口的分页格式已与项目其余分页接口统一。
2. 前端分页页面可复用统一分页响应类型，降低后续页面读错结构的概率。
3. 后端已移除知识库列表专用嵌套分页模型，减少重复契约。

## 验证方式

执行：

```bash
python -m py_compile admin_backend\app\api\knowledge.py admin_backend\app\schemas\knowledge.py
```

结果：

- 语法校验通过

补充检查：

```bash
rg -n "data\.list|data\.total|data\.page_size|data\.page" Tea_Assistant_Backend_Management_Frontend/v3-admin-vite-main/src/pages/knowledge
```

结果：

- 知识库列表页已无旧版 `data.list` 分页读取方式
- 剩余命中仅为导入成功提示里读取 `res.data.total_count`，属于导入接口返回，不属于分页契约问题

## 当前边界

这次优先统一的是“分页返回结构”。尚未覆盖：

1. 为所有接口补 OpenAPI/前端自动生成类型流
2. 前端全项目范围的 API 契约快照测试
3. 更细粒度的错误码与错误体标准化

## 后续建议

下一项建议继续：

- `P1-04` 标准化部署方案
  或
- `P1-07` 向量库在线更新机制

如果我们继续走生产化路线，我更建议先做 `P1-04`，这样部署、迁移、环境变量和健康检查流程会先完整起来。
