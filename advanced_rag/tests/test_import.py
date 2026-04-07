#!/usr/bin/env python3
"""
测试导入模块
"""
import os
import sys

# 添加项目根目录到路径
project_root = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, project_root)

try:
    from advanced_rag.src.data_process.loader_impl import DocumentLoader
    from advanced_rag.src.storage.vector_db_impl import FAQVectorDatabase
    from advanced_rag.src.config import FAQ_DATA_PATH
    print("成功导入模块")
    print("FAQ_DATA_PATH:", FAQ_DATA_PATH)
    print("文件存在:", os.path.exists(FAQ_DATA_PATH))
except ImportError as e:
    print("导入失败:", e)
    import traceback
    traceback.print_exc()
