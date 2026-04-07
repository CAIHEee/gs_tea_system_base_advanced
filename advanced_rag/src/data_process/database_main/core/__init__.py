"""
核心模块 - 数据库构建和更新的实现类
"""

from .faq_builder import FAQBuilder
from .knowledge_base_updater import KnowledgeBaseUpdater, UpdateStrategy, UpdateManager

__all__ = [
    'FAQBuilder',
    'KnowledgeBaseUpdater',
    'UpdateStrategy',
    'UpdateManager',
]
