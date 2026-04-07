"""
数据库构建模块 - 知识库和 FAQ 向量库的构建与更新

目录结构:
    database_main/
    ├── __init__.py              # 导出核心类
    ├── core/                    # 核心实现类
    │   ├── __init__.py
    │   ├── faq_builder.py       # FAQ 构建器
    │   └── knowledge_base_updater.py  # 知识库更新器
    ├── scripts/                 # 入口脚本
    │   ├── build_faq_full.py    # FAQ 全量构建
    │   ├── update_faq.py        # FAQ 增量更新
    │   ├── build_kb_full.py     # 知识库全量构建
    │   └── update_kb.py         # 知识库增量更新
    └── README.md                # 使用说明

提供两种更新策略：
1. Chunk 级增量更新：细粒度更新，只处理变更的文本块
2. 文档级覆盖更新：文档级全量更新，替换整个文档
"""

from .core.faq_builder import FAQBuilder
from .core.knowledge_base_updater import KnowledgeBaseUpdater, UpdateStrategy, UpdateManager

__all__ = [
    'FAQBuilder',
    'KnowledgeBaseUpdater',
    'UpdateStrategy',
    'UpdateManager',
]
