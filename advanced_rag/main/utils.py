"""
工具函数模块

提供各种辅助功能
"""

import re
from typing import List


def clean_source_name(source: str) -> str:
    """清理来源名称，去掉文件后缀名
    
    Args:
        source: 原始来源名称（可能包含文件后缀）
        
    Returns:
        str: 清理后的来源名称
    """
    suffixes = ['.txt', '.md', '.pdf', '.doc', '.docx', '.json', '.html', '.htm']
    
    source = source.strip()
    
    for suffix in suffixes:
        if source.lower().endswith(suffix):
            source = source[:-len(suffix)]
            break
    
    return source


def truncate_text(text: str, max_length: int = 100, suffix: str = "...") -> str:
    """截断文本
    
    Args:
        text: 原始文本
        max_length: 最大长度
        suffix: 截断后缀
        
    Returns:
        str: 截断后的文本
    """
    if len(text) <= max_length:
        return text
    return text[:max_length - len(suffix)] + suffix


def format_strategy_name(strategy: str) -> str:
    """格式化策略名称为中文
    
    Args:
        strategy: 策略标识
        
    Returns:
        str: 中文策略名称
    """
    strategy_map = {
        "chitchat": "闲聊",
        "faq_exact": "FAQ精确匹配",
        "faq_fuzzy": "FAQ模糊匹配",
        "doc_retrieval": "文档检索",
        "none": "无匹配",
        "unknown": "未知"
    }
    return strategy_map.get(strategy, strategy)


def validate_message(message: str) -> tuple[bool, str]:
    """验证用户消息
    
    Args:
        message: 用户消息
        
    Returns:
        tuple[bool, str]: (是否有效, 错误信息)
    """
    if not message:
        return False, "消息不能为空"
    
    if not isinstance(message, str):
        return False, "消息必须是字符串"
    
    message = message.strip()
    
    if len(message) == 0:
        return False, "消息不能为空"
    
    if len(message) > 2000:
        return False, "消息长度不能超过2000字符"
    
    return True, ""


def sanitize_sender(sender: str) -> str:
    """清理发送者标识
    
    Args:
        sender: 原始发送者标识
        
    Returns:
        str: 清理后的发送者标识
    """
    if not sender:
        return "anonymous"
    
    # 移险非法字符
    sender = re.sub(r'[^\w\-\.]', '_', str(sender))
    
    # 限制长度
    if len(sender) > 64:
        sender = sender[:64]
    
    return sender or "anonymous"


def format_sse_event(data: str, event: str = None, id: str = None) -> str:
    """格式化SSE事件
    
    Args:
        data: 事件数据
        event: 事件类型
        id: 事件ID
        
    Returns:
        str: 格式化后的SSE事件
    """
    lines = []
    
    if id:
        lines.append(f"id: {id}")
    
    if event:
        lines.append(f"event: {event}")
    
    # 处理多行数据
    for line in data.split('\n'):
        lines.append(f"data: {line}")
    
    lines.append("")  # 空行表示事件结束
    
    return '\n'.join(lines)


def split_text_into_chunks(text: str, chunk_size: int = 20) -> List[str]:
    """将文本分割成小块（用于流式输出）
    
    Args:
        text: 原始文本
        chunk_size: 每块大小（字符数）
        
    Returns:
        List[str]: 文本块列表
    """
    if not text:
        return []
    
    chunks = []
    for i in range(0, len(text), chunk_size):
        chunks.append(text[i:i + chunk_size])
    
    return chunks
