"""
茶叶知识问答助手 - 功能测试脚本

测试RAG系统的各个模块功能
"""

import sys
import os
import logging
from pathlib import Path

project_root = Path(__file__).parent.parent.parent.parent
sys.path.insert(0, str(project_root))

from advanced_rag.src.config import LOG_LEVEL, LOG_FORMAT
from advanced_rag.src.data_process.data_importer import DataImporter, setup_logging
from advanced_rag.src.pipeline.advanced_rag_impl import RAGService


def setup_test_logging():
    """配置测试日志"""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    )


def test_data_import():
    """测试数据导入功能"""
    print("\n" + "=" * 70)
    print("测试 1: 数据导入功能")
    print("=" * 70)
    
    importer = DataImporter()
    
    status = importer.get_import_status()
    print(f"\n导入状态:")
    print(f"  FAQ已导入: {status['faq_imported']} (数量: {status['faq_count']})")
    print(f"  文档已导入: {status['doc_imported']} (数量: {status['doc_count']})")
    print(f"  系统就绪: {status['ready']}")
    
    if not status['ready']:
        print("\n开始导入数据...")
        success = importer.import_all(force_rebuild=True)
        
        if success:
            print("✓ 数据导入成功")
        else:
            print("✗ 数据导入失败")
            return False
    else:
        print("\n数据已存在，跳过导入")
    
    final_status = importer.get_import_status()
    print(f"\n最终状态:")
    print(f"  FAQ数量: {final_status['faq_count']}")
    print(f"  文档数量: {final_status['doc_count']}")
    
    return True


def test_rag_query():
    """测试RAG查询功能"""
    print("\n" + "=" * 70)
    print("测试 2: RAG查询功能")
    print("=" * 70)
    
    service = RAGService()
    
    test_queries = [
        "什么是茶叶？",
        "如何鉴别绿茶的好坏？",
        "茶叶分为哪六大基本茶类？",
        "什么是明前茶？",
        "高山茶为什么通常品质更好？"
    ]
    
    results = []
    
    for i, query in enumerate(test_queries, 1):
        print(f"\n查询 {i}: {query}")
        print("-" * 70)
        
        try:
            result = service.query(
                query,
                use_faq=True,
                use_docs=True,
                rerank=True,
                return_sources=True
            )
            
            print(f"策略: {result.get('strategy', 'unknown')}")
            print(f"成功: {result.get('success', False)}")
            
            if result.get('success'):
                answer = result.get('answer', '')
                print(f"回答: {answer[:300]}...")
                
                sources = result.get('sources', [])
                if sources:
                    print(f"来源: {', '.join(sources[:3])}")
                
                results.append({
                    'query': query,
                    'success': True,
                    'strategy': result.get('strategy', 'unknown'),
                    'answer_length': len(answer)
                })
            else:
                error = result.get('error', 'Unknown error')
                print(f"错误: {error}")
                results.append({
                    'query': query,
                    'success': False,
                    'error': error
                })
                
        except Exception as e:
            print(f"异常: {e}")
            results.append({
                'query': query,
                'success': False,
                'error': str(e)
            })
    
    return results


def test_rag_with_citations():
    """测试带引用的RAG查询"""
    print("\n" + "=" * 70)
    print("测试 3: 带引用的RAG查询")
    print("=" * 70)
    
    service = RAGService()
    
    query = "什么是红茶？有什么特点？"
    
    print(f"查询: {query}")
    print("-" * 70)
    
    try:
        result = service.query_with_citations(
            query,
            use_faq=True,
            use_docs=True,
            rerank=True
        )
        
        print(f"策略: {result.get('strategy', 'unknown')}")
        print(f"成功: {result.get('success', False)}")
        
        if result.get('success'):
            answer = result.get('answer', '')
            print(f"\n回答:\n{answer}")
            
            sources = result.get('sources', [])
            if sources:
                print(f"\n引用来源:")
                for i, source in enumerate(sources, 1):
                    print(f"  {i}. {source}")
            
            return True
        else:
            error = result.get('error', 'Unknown error')
            print(f"错误: {error}")
            return False
            
    except Exception as e:
        print(f"异常: {e}")
        return False


def test_conversation():
    """测试多轮对话"""
    print("\n" + "=" * 70)
    print("测试 4: 多轮对话")
    print("=" * 70)
    
    service = RAGService()
    conversation_id = "test_conversation_001"
    
    conversation = [
        "什么是绿茶？",
        "它有什么特点？",
        "代表茶有哪些？"
    ]
    
    print(f"对话ID: {conversation_id}")
    print("-" * 70)
    
    for i, query in enumerate(conversation, 1):
        print(f"\n第 {i} 轮: {query}")
        
        try:
            result = service.query(
                query,
                conversation_id=conversation_id,
                use_faq=True,
                use_docs=True
            )
            
            if result.get('success'):
                answer = result.get('answer', '')
                print(f"回答: {answer[:200]}...")
            else:
                print(f"错误: {result.get('error', 'Unknown error')}")
                
        except Exception as e:
            print(f"异常: {e}")
    
    print("\n清除对话历史...")
    service.get_pipeline().clear_history(conversation_id)
    
    return True


def test_system_stats():
    """测试系统状态查询"""
    print("\n" + "=" * 70)
    print("测试 5: 系统状态")
    print("=" * 70)
    
    service = RAGService()
    
    try:
        stats = service.get_stats()
        
        print(f"FAQ数量: {stats['faq_count']}")
        print(f"文档数量: {stats['doc_count']}")
        print(f"活跃对话: {stats['active_conversations']}")
        print(f"时间戳: {stats['timestamp']}")
        
        return True
    except Exception as e:
        print(f"异常: {e}")
        return False


def print_summary(results):
    """打印测试总结"""
    print("\n" + "=" * 70)
    print("测试总结")
    print("=" * 70)
    
    if isinstance(results, list):
        total = len(results)
        success = sum(1 for r in results if r.get('success', False))
        failed = total - success
        
        print(f"总查询数: {total}")
        print(f"成功: {success}")
        print(f"失败: {failed}")
        
        if failed > 0:
            print("\n失败的查询:")
            for r in results:
                if not r.get('success', False):
                    print(f"  - {r.get('query', 'Unknown')}: {r.get('error', 'Unknown')}")


def main():
    """主测试函数"""
    print("\n" + "=" * 70)
    print("茶叶知识问答助手 - 功能测试")
    print("=" * 70)
    
    setup_test_logging()
    
    test_results = []
    
    try:
        if test_data_import():
            print("\n✓ 数据导入测试通过")
        else:
            print("\n✗ 数据导入测试失败")
            return
        
        results = test_rag_query()
        test_results.extend(results)
        
        if test_rag_with_citations():
            print("\n✓ 带引用查询测试通过")
        else:
            print("\n✗ 带引用查询测试失败")
        
        if test_conversation():
            print("\n✓ 多轮对话测试通过")
        else:
            print("\n✗ 多轮对话测试失败")
        
        if test_system_stats():
            print("\n✓ 系统状态测试通过")
        else:
            print("\n✗ 系统状态测试失败")
        
        print_summary(test_results)
        
        print("\n" + "=" * 70)
        print("所有测试完成")
        print("=" * 70)
        
    except KeyboardInterrupt:
        print("\n\n测试被用户中断")
    except Exception as e:
        print(f"\n\n测试过程中出现异常: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()
