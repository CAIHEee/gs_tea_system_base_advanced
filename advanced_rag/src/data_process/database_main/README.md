# 数据库构建模块使用说明

## 目录结构

```
database_main/
├── __init__.py              # 导出核心类
├── core/                    # 核心实现类（不要直接修改）
│   ├── __init__.py
│   ├── faq_builder.py       # FAQ 构建器实现
│   └── knowledge_base_updater.py  # 知识库更新器实现
├── scripts/                 # 入口脚本（日常使用）
│   ├── build_faq_full.py    # FAQ 全量构建
│   ├── update_faq.py        # FAQ 增量更新
│   ├── build_kb_full.py     # 知识库全量构建
│   └── update_kb.py         # 知识库增量更新
└── README.md                # 使用说明（本文件）
```

## 快速开始

### 1. FAQ 向量库构建

```bash
# 全量构建（首次构建或重建）
python -m src.data_process.database_main.scripts.build_faq_full

# 增量更新（检测变更才更新）
python -m src.data_process.database_main.scripts.update_faq
```

### 2. RAG 知识库构建

```bash
# 全量构建（首次构建或重建）
python -m src.data_process.database_main.scripts.build_kb_full doc1.txt doc2.txt

# 增量更新（推荐，只处理变更的文本块）
python -m src.data_process.database_main.scripts.update_kb doc1.txt doc2.txt

# 使用文档级覆盖更新
python -m src.data_process.database_main.scripts.update_kb doc1.txt --strategy overwrite
```

## 四个入口脚本说明

### build_faq_full.py - FAQ 全量构建

**用途**: 从 FAQ JSON 文件构建完整的 FAQ 向量库

**特点**:
- 会先清空现有向量库
- 适合首次构建或 FAQ 数据大幅修改
- 从配置文件读取 FAQ 路径

**用法**:
```bash
python -m src.data_process.database_main.scripts.build_faq_full
```

### update_faq.py - FAQ 增量更新

**用途**: 检测 FAQ 数据变更，有变更则重新构建

**特点**:
- 使用 MD5 哈希检测文件变更
- 无变更则跳过更新
- 适合 FAQ 数据小幅修改

**用法**:
```bash
python -m src.data_process.database_main.scripts.update_faq
```

### build_kb_full.py - RAG 知识库全量构建

**用途**: 从原始文档构建完整的 RAG 知识库

**特点**:
- 使用文档级覆盖更新策略
- 会清空现有知识库
- 适合首次构建或知识库重构

**用法**:
```bash
# 使用默认文件
python -m src.data_process.database_main.scripts.build_kb_full

# 指定文件
python -m src.data_process.database_main.scripts.build_kb_full doc1.txt doc2.txt

# 自定义向量存储路径
python -m src.data_process.database_main.scripts.build_kb_full --vectorstore ./custom_vectorstore doc1.txt
```

### update_kb.py - RAG 知识库增量更新

**用途**: 增量更新 RAG 知识库（最常用）

**特点**:
- 默认使用 Chunk 级增量更新
- 只处理变更的文本块
- 保留未变更的文本块
- 元数据追踪文档和文本块版本

**用法**:
```bash
# Chunk 级增量更新（推荐）
python -m src.data_process.database_main.scripts.update_kb doc1.txt

# 文档级覆盖更新
python -m src.data_process.database_main.scripts.update_kb doc1.txt --strategy overwrite

# 自定义向量存储路径
python -m src.data_process.database_main.scripts.update_kb --vectorstore ./custom_vectorstore doc1.txt
```

## 更新策略对比

| 特性 | Chunk 级增量更新 | 文档级覆盖更新 |
|------|-----------------|---------------|
| **更新粒度** | 文本块级 | 文档级 |
| **处理速度** | 快（只处理变更） | 慢（全量处理） |
| **存储空间** | 高效 | 低效 |
| **适用场景** | 频繁小幅修改 | 整体重构 |
| **使用命令** | `update_kb --strategy chunk` | `update_kb --strategy overwrite` |

## 使用场景

### 场景 1: 首次部署

```bash
# 1. 构建 FAQ 向量库
python -m src.data_process.database_main.scripts.build_faq_full

# 2. 构建 RAG 知识库
python -m src.data_process.database_main.scripts.build_kb_full
```

### 场景 2: 日常更新 FAQ

```bash
# 增量更新 FAQ
python -m src.data_process.database_main.scripts.update_faq
```

### 场景 3: 日常更新知识库文档

```bash
# 增量更新知识库（推荐）
python -m src.data_process.database_main.scripts.update_kb changjian_updated.txt
```

### 场景 4: 知识库大幅修改

```bash
# 文档级覆盖更新
python -m src.data_process.database_main.scripts.update_kb changjian_new.txt --strategy overwrite
```

## 核心类（供 Python 调用）

如果需要在 Python 代码中调用，可以使用核心类：

```python
from src.data_process.database_main import FAQBuilder, KnowledgeBaseUpdater, UpdateStrategy

# FAQ 构建
builder = FAQBuilder(faq_file_path="data/FAQ_data/changjian.json")
builder.build()  # 或 builder.rebuild() 重建

# 知识库更新
updater = KnowledgeBaseUpdater(
    vectorstore_path="database/RAG_vectorstore",
    strategy=UpdateStrategy.CHUNK_UPDATE
)
success, stats = updater.update(["doc1.txt", "doc2.txt"])
```

## 输出说明

### FAQ 构建输出

```
==================================================
开始构建 FAQ 向量库
==================================================
加载 FAQ 数据：data/FAQ_data/changjian.json
成功加载 100 个 FAQ 条目
创建 FAQ 文档：100%|████████████| 100/100 [00:00<00:00]
成功创建 150 个 FAQ 文档
开始构建 FAQ 向量库，共 150 个文档...
FAQ 向量库构建完成！存储路径：database/FAQ_vectorstore

==================================================
FAQ 向量库构建完成!
FAQ 总数：150
存储路径：database/FAQ_vectorstore
==================================================
```

### 知识库增量更新输出

```
==================================================
使用【Chunk 级增量更新策略】更新知识库
==================================================
处理文件：100%|████████████| 1/1 [00:05<00:00]
  更新文档：changjian.txt (+10 chunks, -5 chunks)

==================================================
更新完成!
处理文件：1
  - 新增：0
  - 修改：1
  - 未变更：0
文本块变化:
  - 新增：10
  - 删除：5
  - 未变更：200
==================================================
```

## 元数据管理

系统会自动维护元数据文件 `update_metadata.json`，记录：

- **文档信息**: 文件哈希、大小、修改时间、文本块 ID 列表、版本号
- **文本块信息**: 唯一 ID、内容哈希、所属文档、版本号

元数据文件位置：`database/RAG_vectorstore/update_metadata.json`

## 常见问题

### Q: 我应该使用哪个脚本？

A: 
- **FAQ 更新**: 使用 `update_faq`（自动检测变更）
- **知识库小幅更新**: 使用 `update_kb`（默认 Chunk 级增量）
- **知识库大幅重构**: 使用 `update_kb --strategy overwrite`
- **首次构建**: 使用 `build_faq_full` 和 `build_kb_full`

### Q: Chunk 级增量更新有什么好处？

A:
- **速度快**: 只处理变更的文本块
- **节省存储**: 保留未变更的块
- **版本追踪**: 可以查看每个文档的更新历史

### Q: 如何完全清空知识库？

A:
```bash
# 方式 1: 手动删除目录
rm -rf database/RAG_vectorstore

# 方式 2: 使用全量构建脚本
python -m src.data_process.database_main.scripts.build_kb_full doc1.txt
```

## 技术实现

### Chunk ID 生成

```python
chunk_id = f"{doc_source}#{content_hash}#{index}"
```

- 基于内容哈希，相同内容生成相同 ID
- 包含文档源，便于追踪
- 包含索引，区分不同块

### 文件变更检测

```python
# 1. 检查文件哈希
if current_hash != stored_hash:
    return True

# 2. 检查修改时间
if current_mtime != stored_mtime:
    return True
```

## 更新日志

- **v1.0** (2026-03-31): 初始版本
  - 4 个清晰的入口脚本
  - 核心实现与入口脚本分离
  - Chunk 级增量更新
  - 元数据管理
