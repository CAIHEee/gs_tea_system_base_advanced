#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
RAG 知识库全量构建脚本

用法:
    python -m src.data_process.database_main.scripts.build_kb_full [文件路径 1] [文件路径 2] ...
    或
    python src/data_process/database_main/scripts/build_kb_full.py doc1.txt
"""

import sys
import os
import argparse
from typing import List

# 获取当前脚本所在目录
current_dir = os.path.dirname(os.path.abspath(__file__))

# 向上查找 src 目录
search_dir = current_dir
for _ in range(5):  # 最多向上查找 5 层
    if os.path.basename(search_dir) == 'src':
        break
    search_dir = os.path.dirname(search_dir)

# 将 src 目录添加到路径
if search_dir not in sys.path:
    sys.path.insert(0, search_dir)

from data_process.database_main.core import KnowledgeBaseUpdater, UpdateStrategy
from config import RAW_DATA_DIR, DOC_VECTORSTORE_PATH


def main():
    """主函数"""
    parser = argparse.ArgumentParser(
        description='RAG 知识库全量构建',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
    python -m src.data_process.database_main.scripts.build_kb_full doc1.txt doc2.txt
    python -m src.data_process.database_main.scripts.build_kb_full --vectorstore ./custom_vectorstore doc1.txt
        """
    )
    
    parser.add_argument(
        'files',
        nargs='*',
        help='要添加的文件路径'
    )
    parser.add_argument(
        '--vectorstore',
        default=None,
        help='向量存储路径 (默认使用配置中的路径)'
    )
    
    args = parser.parse_args()
    
    # 确定文件路径
    if args.files:
        file_paths = args.files
    else:
        file_paths = [os.path.join(RAW_DATA_DIR, "changjian.txt")]
        print(f"使用默认文件路径：{file_paths}")
    
    vectorstore_path = args.vectorstore or DOC_VECTORSTORE_PATH
    
    print("=" * 60)
    print("RAG 知识库全量构建")
    print("=" * 60)
    print(f"向量存储路径：{vectorstore_path}")
    print(f"文件数量：{len(file_paths)}")
    print("=" * 60)
    
    # 创建知识库更新器（使用文档级覆盖策略）
    updater = KnowledgeBaseUpdater(
        vectorstore_path=vectorstore_path,
        strategy=UpdateStrategy.DOCUMENT_OVERWRITE
    )
    
    # 执行更新
    success, stats = updater.update(file_paths)
    
    if success:
        print("\n✓ RAG 知识库构建成功!")
        return 0
    else:
        print("\n✗ RAG 知识库构建失败!")
        return 1


if __name__ == "__main__":
    sys.exit(main())
