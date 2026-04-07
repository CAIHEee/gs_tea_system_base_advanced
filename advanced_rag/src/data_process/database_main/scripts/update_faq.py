#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
FAQ 向量库增量更新脚本

用法:
    python -m src.data_process.database_main.scripts.update_faq
    或
    python src/data_process/database_main/scripts/update_faq.py
"""

import sys
import os
import json
import hashlib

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

from data_process.database_main.core import FAQBuilder
from config import FAQ_DATA_PATH, FAQ_VECTORSTORE_PATH


def compute_file_hash(file_path: str) -> str:
    """计算文件哈希"""
    hasher = hashlib.md5()
    with open(file_path, 'rb') as f:
        for chunk in iter(lambda: f.read(4096), b""):
            hasher.update(chunk)
    return hasher.hexdigest()


def check_faq_changed() -> bool:
    """检查 FAQ 数据是否变更"""
    hash_file = os.path.join(FAQ_VECTORSTORE_PATH, "faq_hash.txt")
    
    if not os.path.exists(hash_file):
        return True
    
    current_hash = compute_file_hash(FAQ_DATA_PATH)
    
    try:
        with open(hash_file, 'r', encoding='utf-8') as f:
            stored_hash = f.read().strip()
        
        return current_hash != stored_hash
    except Exception:
        return True


def save_hash():
    """保存当前哈希值"""
    os.makedirs(FAQ_VECTORSTORE_PATH, exist_ok=True)
    hash_file = os.path.join(FAQ_VECTORSTORE_PATH, "faq_hash.txt")
    
    current_hash = compute_file_hash(FAQ_DATA_PATH)
    with open(hash_file, 'w', encoding='utf-8') as f:
        f.write(current_hash)


def main():
    """主函数"""
    print("=" * 60)
    print("FAQ 向量库增量更新")
    print("=" * 60)
    print(f"FAQ 数据文件：{FAQ_DATA_PATH}")
    print(f"FAQ 向量库路径：{FAQ_VECTORSTORE_PATH}")
    print("=" * 60)
    
    # 检查是否需要更新
    if not check_faq_changed():
        print("\n✓ FAQ 数据未变更，跳过更新")
        return 0
    
    print("\n检测到 FAQ 数据已变更，开始更新...")
    
    # 创建 FAQ 构建器
    builder = FAQBuilder(
        faq_file_path=FAQ_DATA_PATH,
        vectorstore_path=FAQ_VECTORSTORE_PATH
    )
    
    # 重建（先清空再构建）
    vectorstore = builder.rebuild()
    
    if vectorstore:
        # 保存哈希值
        save_hash()
        print("\n✓ FAQ 向量库更新成功!")
        return 0
    else:
        print("\n✗ FAQ 向量库更新失败!")
        return 1


if __name__ == "__main__":
    sys.exit(main())
