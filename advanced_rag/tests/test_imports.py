#!/usr/bin/env python3
"""
测试模块导入
"""
import sys
import os

# 添加项目根目录到路径
project_root = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, project_root)

print("Python路径:")
for p in sys.path[:5]:
    print(f"  {p}")

print("\n测试导入:")

try:
    from advanced_rag.src.config import FAQ_DATA_PATH
    print("✓ advanced_rag.src.config")
    print(f"  FAQ_DATA_PATH = {FAQ_DATA_PATH}")
except ImportError as e:
    print(f"✗ advanced_rag.src.config: {e}")

try:
    from advanced_rag.src.data_process.loader_impl import DocumentLoader
    print("✓ advanced_rag.src.data_process.loader_impl")
except ImportError as e:
    print(f"✗ advanced_rag.src.data_process.loader_impl: {e}")

try:
    from advanced_rag.src.storage.vector_db_impl import FAQVectorDatabase
    print("✓ advanced_rag.src.storage.vector_db_impl")
except ImportError as e:
    print(f"✗ advanced_rag.src.storage.vector_db_impl: {e}")

try:
    from advanced_rag.src.retrieval.hybrid_retriever_impl import HybridRetriever
    print("✓ advanced_rag.src.retrieval.hybrid_retriever_impl")
except ImportError as e:
    print(f"✗ advanced_rag.src.retrieval.hybrid_retriever_impl: {e}")

try:
    from advanced_rag.src.generation.llm_client_impl import TongyiLLM
    print("✓ advanced_rag.src.generation.llm_client_impl")
except ImportError as e:
    print(f"✗ advanced_rag.src.generation.llm_client_impl: {e}")

print("\n所有导入测试完成！")
