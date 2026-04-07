#!/usr/bin/env python3
"""
测试对话Pipeline
"""

import sys
import os
from pathlib import Path

# 添加项目根目录到路径
project_root = Path(__file__).parent
src_dir = project_root / "src"
sys.path.insert(0, str(project_root))
sys.path.insert(0, str(src_dir))

import logging
logging.basicConfig(level=logging.INFO)

from pipeline.dialogue_pipeline import DialoguePipeline


def main():
    print("=" * 60)
    print("测试对话Pipeline")
    print("=" * 60)
    
    pipeline = DialoguePipeline()
    
    # 测试闲聊
    print("\n测试1: 闲聊")
    print("-" * 60)
    result = pipeline.process("你好")
    print(f"策略: {result['strategy']}")
    print(f"回答: {result['answer'][:100]}...")
    
    # 测试知识查询
    print("\n测试2: 知识查询")
    print("-" * 60)
    result = pipeline.process("什么是绿茶？")
    print(f"策略: {result['strategy']}")
    print(f"回答: {result['answer'][:100]}...")
    
    # 测试多轮对话
    print("\n测试3: 多轮对话")
    print("-" * 60)
    conversation_id = "test_session"
    
    result = pipeline.process("什么是绿茶？", conversation_id)
    print(f"用户: 什么是绿茶？")
    print(f"策略: {result['strategy']}")
    
    result = pipeline.process("它有什么功效？", conversation_id)
    print(f"用户: 它有什么功效？")
    print(f"策略: {result['strategy']}")
    print(f"回答: {result['answer'][:100]}...")
    
    print("\n" + "=" * 60)
    print("测试完成！")
    print("=" * 60)


if __name__ == "__main__":
    main()
