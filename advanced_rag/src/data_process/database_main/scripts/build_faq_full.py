#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
FAQ 向量库全量构建脚本

用法:
    python -m src.data_process.database_main.scripts.build_faq_full
    或
    python src/data_process/database_main/scripts/build_faq_full.py
"""

import sys
import os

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

# 现在可以正确导入了
from data_process.database_main.core import FAQBuilder
from config import FAQ_DATA_PATH, FAQ_VECTORSTORE_PATH


def main():
    """主函数"""
    print("=" * 60)
    print("FAQ 向量库全量构建")
    print("=" * 60)
    print(f"FAQ 数据文件：{FAQ_DATA_PATH}")
    print(f"FAQ 向量库路径：{FAQ_VECTORSTORE_PATH}")
    print("=" * 60)
    
    # 创建 FAQ 构建器
    builder = FAQBuilder(
        faq_file_path=FAQ_DATA_PATH,
        vectorstore_path=FAQ_VECTORSTORE_PATH
    )
    
    # 重建（先清空再构建）
    vectorstore = builder.rebuild()
    
    if vectorstore:
        print("\n✓ FAQ 向量库构建成功!")
        return 0
    else:
        print("\n✗ FAQ 向量库构建失败!")
        return 1


if __name__ == "__main__":
    sys.exit(main())
