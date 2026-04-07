#!/usr/bin/env python3
"""
RAG服务启动脚本

用法：
    python start_rag_service.py
"""

import os
import sys
import logging

# 添加项目根目录到路径
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, project_root)
sys.path.insert(0, os.path.join(project_root, 'advanced_rag'))

from advanced_rag.src.pipeline.advanced_rag_impl import RAGService, setup_logging


def check_dependencies():
    """检查依赖包"""
    print("检查依赖包...")
    
    required_packages = [
        'langchain',
        'langchain_core',
        'langchain_chroma',
        'requests',
        'chromadb',
        'jieba',
        'tqdm'
    ]
    
    missing_packages = []
    
    for package in required_packages:
        try:
            __import__(package)
            print(f"  ✓ {package}")
        except ImportError:
            print(f"  ✗ {package} (未安装)")
            missing_packages.append(package)
    
    if missing_packages:
        print(f"\n错误: 缺少以下依赖包: {', '.join(missing_packages)}")
        print("请运行: pip install -r requirements.txt")
        return False
    
    print("\n所有依赖包已安装 ✓")
    return True


def check_data():
    """检查数据文件"""
    print("\n检查数据文件...")
    
    from advanced_rag.src.config import FAQ_DATA_PATH, RAW_DATA_DIR
    
    data_checks = [
        ("FAQ数据文件", FAQ_DATA_PATH),
        ("原始数据目录", RAW_DATA_DIR)
    ]
    
    all_exist = True
    
    for name, path in data_checks:
        if os.path.exists(path):
            print(f"  ✓ {name}: {path}")
        else:
            print(f"  ✗ {name}: {path} (不存在)")
            all_exist = False
    
    if not all_exist:
        print("\n警告: 部分数据文件不存在，请先运行数据导入脚本")
        return False
    
    print("\n数据文件检查通过 ✓")
    return True


def check_vectorstores():
    """检查向量数据库"""
    print("\n检查向量数据库...")
    
    from advanced_rag.src.storage.vector_db_impl import VectorDatabaseManager
    
    try:
        manager = VectorDatabaseManager()
        
        faq_db = manager.get_faq_db()
        doc_db = manager.get_doc_db()
        
        faq_count = faq_db.get_count()
        doc_count = doc_db.get_count()
        
        print(f"  FAQ向量库: {faq_count} 条记录")
        print(f"  文档向量库: {doc_count} 条记录")
        
        if faq_count == 0 and doc_count == 0:
            print("\n警告: 向量数据库为空，请先运行数据导入脚本")
            print("  运行: python build_faq_vectorstore.py")
            print("  运行: python add_to_knowledge_base.py")
            return False
        
        print("\n向量数据库检查通过 ✓")
        return True
        
    except Exception as e:
        print(f"\n错误: 检查向量数据库失败: {e}")
        return False


def test_rag_service():
    """测试RAG服务"""
    print("\n测试RAG服务...")
    
    try:
        service = RAGService()
        
        # 测试系统状态
        stats = service.get_stats()
        print(f"  FAQ数量: {stats['faq_count']}")
        print(f"  文档数量: {stats['doc_count']}")
        
        # 测试查询
        test_query = "什么是茶叶？"
        print(f"\n  测试查询: {test_query}")
        
        result = service.query(test_query)
        
        if result.get('success'):
            print(f"  查询成功 ✓")
            print(f"  策略: {result.get('strategy', 'unknown')}")
            print(f"  回答长度: {len(result.get('answer', ''))}")
        else:
            print(f"  查询失败 ✗")
            print(f"  错误: {result.get('error', 'unknown')}")
            return False
        
        print("\nRAG服务测试通过 ✓")
        return True
        
    except Exception as e:
        print(f"\n错误: 测试RAG服务失败: {e}")
        import traceback
        traceback.print_exc()
        return False


def start_service():
    """启动RAG服务"""
    print("=" * 60)
    print("茶叶知识问答助手 - RAG服务启动")
    print("=" * 60)
    
    # 配置日志
    setup_logging()
    
    # 检查依赖
    if not check_dependencies():
        print("\n请先安装所有依赖包")
        return False
    
    # 检查数据
    if not check_data():
        print("\n请先准备数据文件")
        return False
    
    # 检查向量数据库
    if not check_vectorstores():
        print("\n请先构建向量数据库")
        return False
    
    # 测试服务
    if not test_rag_service():
        print("\nRAG服务测试失败，请检查配置")
        return False
    
    print("\n" + "=" * 60)
    print("RAG服务启动成功！")
    print("=" * 60)
    print("\n服务已就绪，可以开始使用")
    print("\n使用方式:")
    print("  1. 运行交互式测试: python interactive_test.py")
    print("  2. 运行自动化测试: python test_rag_system.py")
    print("  3. 在代码中导入使用:")
    print("     from advanced_rag.src.pipeline.advanced_rag_impl import RAGService")
    print("     service = RAGService()")
    print("     result = service.query('你的问题')")
    print("=" * 60)
    
    return True


if __name__ == "__main__":
    success = start_service()
    sys.exit(0 if success else 1)
