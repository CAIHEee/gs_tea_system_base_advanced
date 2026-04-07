"""
对话缓存管理模块

基于 sender 的对话历史缓存管理，支持会话超时和自动清理
"""

import threading
import time
from datetime import datetime, timedelta
from typing import Dict, Any, List


class ConversationCache:
    """基于sender的对话缓存管理器
    
    特性：
    - 支持多会话并发管理
    - 自动清理过期会话（后台线程）
    - 限制历史对话轮数
    - 线程安全
    """
    
    MAX_HISTORY_ROUNDS = 3  # 最大保留对话轮数
    SESSION_TIMEOUT_MINUTES = 10  # 会话超时时间（分钟）
    
    def __init__(self):
        self._cache: Dict[str, Dict[str, Any]] = {}
        self._lock = threading.RLock()
        self._cleanup_thread = None
        self._running = True
        self._start_cleanup_thread()
    
    def _start_cleanup_thread(self):
        """启动后台清理线程"""
        def cleanup_loop():
            while self._running:
                time.sleep(60)  # 每分钟检查一次
                self._cleanup_expired_sessions()
        
        self._cleanup_thread = threading.Thread(target=cleanup_loop, daemon=True)
        self._cleanup_thread.start()
        print("[ConversationCache] 后台清理线程已启动")
    
    def _cleanup_expired_sessions(self):
        """清理过期的会话"""
        with self._lock:
            current_time = datetime.now()
            expired_senders = []
            
            for sender, session_data in self._cache.items():
                last_activity = session_data.get("last_activity", current_time)
                if (current_time - last_activity) > timedelta(minutes=self.SESSION_TIMEOUT_MINUTES):
                    expired_senders.append(sender)
            
            for sender in expired_senders:
                del self._cache[sender]
                print(f"[缓存清理] 已清理过期会话: {sender}")
    
    def get_history(self, sender: str) -> List[Dict[str, str]]:
        """获取指定sender的对话历史
        
        Args:
            sender: 发送者标识
            
        Returns:
            List[Dict[str, str]]: 对话历史列表
        """
        with self._lock:
            current_time = datetime.now()
            
            if sender not in self._cache:
                return []
            
            session_data = self._cache[sender]
            last_activity = session_data.get("last_activity", current_time)
            
            # 检查会话是否过期
            if (current_time - last_activity) > timedelta(minutes=self.SESSION_TIMEOUT_MINUTES):
                del self._cache[sender]
                print(f"[缓存过期] 会话已过期: {sender}")
                return []
            
            return session_data.get("history", [])
    
    def update_history(self, sender: str, user_message: str, ai_response: str):
        """更新指定sender的对话历史
        
        Args:
            sender: 发送者标识
            user_message: 用户消息
            ai_response: AI回复
        """
        with self._lock:
            current_time = datetime.now()
            
            if sender not in self._cache:
                self._cache[sender] = {
                    "history": [],
                    "last_activity": current_time
                }
            
            history = self._cache[sender]["history"]
            history.append({"role": "user", "content": user_message})
            history.append({"role": "assistant", "content": ai_response})
            
            # 只保留最近的几轮对话
            while len(history) > self.MAX_HISTORY_ROUNDS * 2:
                history.pop(0)
            
            self._cache[sender]["last_activity"] = current_time
    
    def clear_session(self, sender: str):
        """清除指定sender的会话
        
        Args:
            sender: 发送者标识
        """
        with self._lock:
            if sender in self._cache:
                del self._cache[sender]
                print(f"[手动清理] 已清除会话: {sender}")
    
    def get_active_sessions_count(self) -> int:
        """获取活跃会话数量
        
        Returns:
            int: 活跃会话数
        """
        with self._lock:
            return len(self._cache)
    
    def get_all_sessions(self) -> Dict[str, Dict[str, Any]]:
        """获取所有会话信息（用于调试）
        
        Returns:
            Dict[str, Dict[str, Any]]: 所有会话数据
        """
        with self._lock:
            return self._cache.copy()
    
    def stop(self):
        """停止清理线程"""
        self._running = False
        print("[ConversationCache] 后台清理线程已停止")


# 全局缓存实例
conversation_cache = ConversationCache()
