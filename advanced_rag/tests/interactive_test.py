"""
茶叶知识问答助手 - 交互式测试脚本

提供命令行交互界面，方便测试RAG系统
"""

import sys
import os
from pathlib import Path

# 添加项目根目录到路径
project_root = Path(__file__).parent
src_dir = project_root / "src"
sys.path.insert(0, str(project_root))
sys.path.insert(0, str(src_dir))

from config.config import LOG_LEVEL, LOG_FORMAT
from data_process.data_importer import DataImporter, setup_logging
from pipeline.dialogue_pipeline import DialogueService, get_dialogue_service


def print_banner():
    """打印欢迎横幅"""
    print("\n" + "=" * 70)
    print(" " * 15 + "茶叶知识问答助手")
    print(" " * 20 + "Advanced RAG System")
    print("=" * 70)
    print("\n茶叶知识问答系统")
    print("基于意图识别、FAQ检索、文档检索的完整RAG流程\n")


def print_menu():
    """打印菜单"""
    print("\n" + "-" * 70)
    print("主菜单:")
    print("-" * 70)
    print("  1. 导入数据")
    print("  2. 查询问答")
    print("  3. 带引用查询")
    print("  4. 多轮对话")
    print("  5. 查看系统状态")
    print("  6. 退出")
    print("-" * 70)


def import_data():
    """导入数据"""
    print("\n" + "=" * 70)
    print("数据导入")
    print("=" * 70)
    
    importer = DataImporter()
    
    status = importer.get_import_status()
    print(f"\n当前状态:")
    print(f"  FAQ已导入: {status['faq_imported']} (数量: {status['faq_count']})")
    print(f"  文档已导入: {status['doc_imported']} (数量: {status['doc_count']})")
    
    choice = input("\n是否强制重建数据库？(y/n): ").strip().lower()
    force_rebuild = choice == 'y'
    
    print("\n开始导入数据...")
    success = importer.import_all(force_rebuild=force_rebuild)
    
    if success:
        print("\n✓ 数据导入成功！")
    else:
        print("\n✗ 数据导入失败，请检查日志")
    
    final_status = importer.get_import_status()
    print(f"\n最终状态:")
    print(f"  FAQ数量: {final_status['faq_count']}")
    print(f"  文档数量: {final_status['doc_count']}")


def query_answer():
    """查询问答"""
    print("\n" + "=" * 70)
    print("查询问答")
    print("=" * 70)
    
    service = get_dialogue_service()
    
    while True:
        query = input("\n请输入您的问题（输入 'back' 返回主菜单）: ").strip()
        
        if query.lower() == 'back':
            break
        
        if not query:
            print("请输入有效的问题")
            continue
        
        print("\n正在查询...")
        
        try:
            result = service.process(query)
            
            print(f"\n策略: {result.get('strategy', 'unknown')}")
            
            if result.get('success'):
                answer = result.get('answer', '')
                print(f"\n回答:\n{answer}")
                
                sources = result.get('sources', [])
                if sources:
                    print(f"\n来源: {', '.join(sources)}")
            else:
                error = result.get('error', 'Unknown error')
                print(f"\n错误: {error}")
                
        except Exception as e:
            print(f"\n异常: {e}")


def query_with_citations():
    """带引用查询"""
    print("\n" + "=" * 70)
    print("带引用查询")
    print("=" * 70)
    
    service = get_dialogue_service()
    
    while True:
        query = input("\n请输入您的问题（输入 'back' 返回主菜单）: ").strip()
        
        if query.lower() == 'back':
            break
        
        if not query:
            print("请输入有效的问题")
            continue
        
        print("\n正在查询...")
        
        try:
            result = service.process(query)
            
            print(f"\n策略: {result.get('strategy', 'unknown')}")
            
            if result.get('success'):
                answer = result.get('answer', '')
                print(f"\n回答:\n{answer}")
                
                sources = result.get('sources', [])
                if sources:
                    print(f"\n引用来源:")
                    for i, source in enumerate(sources, 1):
                        print(f"  {i}. {source}")
            else:
                error = result.get('error', 'Unknown error')
                print(f"\n错误: {error}")
                
        except Exception as e:
            print(f"\n异常: {e}")


def multi_turn_conversation():
    """多轮对话"""
    print("\n" + "=" * 70)
    print("多轮对话")
    print("=" * 70)
    
    service = get_dialogue_service()
    conversation_id = input("请输入对话ID（留空使用默认）: ").strip() or "default_conversation"
    
    print(f"\n对话ID: {conversation_id}")
    print("输入 'exit' 结束对话，输入 'clear' 清除历史")
    
    while True:
        query = input(f"\n用户: ").strip()
        
        if query.lower() == 'exit':
            break
        
        if query.lower() == 'clear':
            service.clear_history(conversation_id)
            print("对话历史已清除")
            continue
        
        if not query:
            continue
        
        try:
            result = service.process(query, conversation_id=conversation_id)
            
            if result.get('success'):
                answer = result.get('answer', '')
                print(f"\n助手: {answer}")
            else:
                error = result.get('error', 'Unknown error')
                print(f"\n助手: 抱歉，处理您的请求时出错：{error}")
                
        except Exception as e:
            print(f"\n助手: 抱歉，出现异常：{e}")


def show_system_status():
    """显示系统状态"""
    print("\n" + "=" * 70)
    print("系统状态")
    print("=" * 70)
    
    service = get_dialogue_service()
    
    try:
        stats = service.get_stats()
        
        print(f"\n向量数据库:")
        print(f"  FAQ数量: {stats['faq_count']}")
        print(f"  文档数量: {stats['doc_count']}")
        
        print(f"\n对话系统:")
        print(f"  活跃对话: {stats['active_conversations']}")
        
        print(f"\n系统信息:")
        print(f"  时间戳: {stats['timestamp']}")
        
    except Exception as e:
        print(f"\n获取系统状态失败: {e}")


def main():
    """主函数"""
    setup_logging()
    
    print_banner()
    
    while True:
        print_menu()
        
        choice = input("\n请选择操作 (1-6): ").strip()
        
        if choice == '1':
            import_data()
        elif choice == '2':
            query_answer()
        elif choice == '3':
            query_with_citations()
        elif choice == '4':
            multi_turn_conversation()
        elif choice == '5':
            show_system_status()
        elif choice == '6':
            print("\n感谢使用茶叶知识问答助手，再见！")
            break
        else:
            print("\n无效的选择，请重新输入")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\n程序被用户中断")
    except Exception as e:
        print(f"\n\n程序运行出错: {e}")
        import traceback
        traceback.print_exc()
