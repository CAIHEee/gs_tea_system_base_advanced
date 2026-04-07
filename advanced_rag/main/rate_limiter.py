"""
请求超时和限流模块

实现企业级请求控制：
- 请求超时控制
- 令牌桶限流
- 滑动窗口限流
- IP级别限流
- 用户级别限流
"""

import time
import threading
from typing import Dict, Optional, Callable, Any
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from collections import defaultdict, deque
from enum import Enum
import asyncio
from functools import wraps


class RateLimitStrategy(Enum):
    """限流策略"""
    TOKEN_BUCKET = "token_bucket"      # 令牌桶
    SLIDING_WINDOW = "sliding_window"  # 滑动窗口
    FIXED_WINDOW = "fixed_window"      # 固定窗口
    LEAKY_BUCKET = "leaky_bucket"      # 漏桶


@dataclass
class RateLimitConfig:
    """限流配置"""
    requests_per_second: float = 10.0
    requests_per_minute: int = 100
    requests_per_hour: int = 1000
    burst_size: int = 20  # 突发流量大小
    strategy: RateLimitStrategy = RateLimitStrategy.TOKEN_BUCKET


@dataclass
class TimeoutConfig:
    """超时配置"""
    connect_timeout: float = 5.0      # 连接超时（秒）
    read_timeout: float = 30.0        # 读取超时（秒）
    write_timeout: float = 30.0       # 写入超时（秒）
    total_timeout: float = 60.0       # 总超时（秒）
    llm_timeout: float = 120.0        # LLM调用超时（秒）
    retrieval_timeout: float = 10.0   # 检索超时（秒）


class TokenBucket:
    """令牌桶算法实现"""
    
    def __init__(self, rate: float, capacity: int):
        """
        Args:
            rate: 令牌生成速率（令牌/秒）
            capacity: 桶容量
        """
        self.rate = rate
        self.capacity = capacity
        self.tokens = capacity
        self.last_update = time.time()
        self._lock = threading.Lock()
    
    def consume(self, tokens: int = 1) -> bool:
        """消费令牌
        
        Args:
            tokens: 需要消费的令牌数
            
        Returns:
            bool: 是否成功消费
        """
        with self._lock:
            now = time.time()
            elapsed = now - self.last_update
            self.tokens = min(self.capacity, self.tokens + elapsed * self.rate)
            self.last_update = now
            
            if self.tokens >= tokens:
                self.tokens -= tokens
                return True
            return False
    
    def get_wait_time(self, tokens: int = 1) -> float:
        """获取需要等待的时间"""
        with self._lock:
            if self.tokens >= tokens:
                return 0
            needed = tokens - self.tokens
            return needed / self.rate


class SlidingWindowCounter:
    """滑动窗口计数器"""
    
    def __init__(self, window_size: int, max_requests: int):
        """
        Args:
            window_size: 窗口大小（秒）
            max_requests: 窗口内最大请求数
        """
        self.window_size = window_size
        self.max_requests = max_requests
        self.requests: deque = deque()
        self._lock = threading.Lock()
    
    def is_allowed(self) -> bool:
        """检查是否允许请求"""
        with self._lock:
            now = time.time()
            cutoff = now - self.window_size
            
            while self.requests and self.requests[0] < cutoff:
                self.requests.popleft()
            
            if len(self.requests) < self.max_requests:
                self.requests.append(now)
                return True
            return False
    
    def get_current_count(self) -> int:
        """获取当前窗口内的请求数"""
        with self._lock:
            now = time.time()
            cutoff = now - self.window_size
            return sum(1 for t in self.requests if t >= cutoff)


class LeakyBucket:
    """漏桶算法实现"""
    
    def __init__(self, rate: float, capacity: int):
        """
        Args:
            rate: 漏出速率（请求/秒）
            capacity: 桶容量
        """
        self.rate = rate
        self.capacity = capacity
        self.water = 0
        self.last_update = time.time()
        self._lock = threading.Lock()
    
    def add_drop(self, drops: int = 1) -> bool:
        """添加水滴
        
        Returns:
            bool: 是否成功添加（桶未溢出）
        """
        with self._lock:
            now = time.time()
            elapsed = now - self.last_update
            self.water = max(0, self.water - elapsed * self.rate)
            self.last_update = now
            
            if self.water + drops <= self.capacity:
                self.water += drops
                return True
            return False


class RateLimiter:
    """限流器"""
    
    def __init__(self, config: RateLimitConfig = None):
        self.config = config or RateLimitConfig()
        self._buckets: Dict[str, TokenBucket] = {}
        self._windows: Dict[str, SlidingWindowCounter] = {}
        self._leaky_buckets: Dict[str, LeakyBucket] = {}
        self._lock = threading.Lock()
    
    def _get_key(self, identifier: str, scope: str) -> str:
        """生成限流键"""
        return f"{scope}:{identifier}"
    
    def is_allowed(self, identifier: str, scope: str = "default") -> bool:
        """检查是否允许请求
        
        Args:
            identifier: 标识符（IP、用户ID等）
            scope: 限流范围
            
        Returns:
            bool: 是否允许
        """
        key = self._get_key(identifier, scope)
        
        if self.config.strategy == RateLimitStrategy.TOKEN_BUCKET:
            return self._check_token_bucket(key)
        elif self.config.strategy == RateLimitStrategy.SLIDING_WINDOW:
            return self._check_sliding_window(key)
        elif self.config.strategy == RateLimitStrategy.LEAKY_BUCKET:
            return self._check_leaky_bucket(key)
        else:
            return self._check_fixed_window(key)
    
    def _check_token_bucket(self, key: str) -> bool:
        """令牌桶检查"""
        with self._lock:
            if key not in self._buckets:
                self._buckets[key] = TokenBucket(
                    rate=self.config.requests_per_second,
                    capacity=self.config.burst_size
                )
            return self._buckets[key].consume()
    
    def _check_sliding_window(self, key: str) -> bool:
        """滑动窗口检查"""
        with self._lock:
            if key not in self._windows:
                self._windows[key] = SlidingWindowCounter(
                    window_size=60,
                    max_requests=self.config.requests_per_minute
                )
            return self._windows[key].is_allowed()
    
    def _check_leaky_bucket(self, key: str) -> bool:
        """漏桶检查"""
        with self._lock:
            if key not in self._leaky_buckets:
                self._leaky_buckets[key] = LeakyBucket(
                    rate=self.config.requests_per_second,
                    capacity=self.config.burst_size
                )
            return self._leaky_buckets[key].add_drop()
    
    def _check_fixed_window(self, key: str) -> bool:
        """固定窗口检查（简化实现）"""
        return self._check_sliding_window(key)
    
    def get_remaining(self, identifier: str, scope: str = "default") -> int:
        """获取剩余配额"""
        key = self._get_key(identifier, scope)
        
        if self.config.strategy == RateLimitStrategy.TOKEN_BUCKET:
            with self._lock:
                if key in self._buckets:
                    return int(self._buckets[key].tokens)
        elif self.config.strategy == RateLimitStrategy.SLIDING_WINDOW:
            with self._lock:
                if key in self._windows:
                    return self.config.requests_per_minute - self._windows[key].get_current_count()
        
        return self.config.burst_size
    
    def reset(self, identifier: str = None, scope: str = None):
        """重置限流状态"""
        with self._lock:
            if identifier is None:
                self._buckets.clear()
                self._windows.clear()
                self._leaky_buckets.clear()
            else:
                key = self._get_key(identifier, scope or "default")
                self._buckets.pop(key, None)
                self._windows.pop(key, None)
                self._leaky_buckets.pop(key, None)


class TimeoutHandler:
    """超时处理器"""
    
    def __init__(self, config: TimeoutConfig = None):
        self.config = config or TimeoutConfig()
    
    async def with_timeout(self, coro, timeout: float = None, 
                           timeout_message: str = "操作超时"):
        """为协程添加超时控制
        
        Args:
            coro: 协程对象
            timeout: 超时时间（秒）
            timeout_message: 超时消息
            
        Returns:
            协程结果
            
        Raises:
            asyncio.TimeoutError: 超时异常
        """
        timeout = timeout or self.config.total_timeout
        try:
            return await asyncio.wait_for(coro, timeout=timeout)
        except asyncio.TimeoutError:
            raise asyncio.TimeoutError(timeout_message)
    
    def with_sync_timeout(self, func: Callable, timeout: float = None,
                          timeout_message: str = "操作超时") -> Callable:
        """为同步函数添加超时控制（装饰器）
        
        Args:
            func: 函数对象
            timeout: 超时时间（秒）
            timeout_message: 超时消息
            
        Returns:
            包装后的函数
        """
        timeout = timeout or self.config.total_timeout
        
        @wraps(func)
        def wrapper(*args, **kwargs):
            import signal
            
            def timeout_handler(signum, frame):
                raise TimeoutError(timeout_message)
            
            old_handler = signal.signal(signal.SIGALRM, timeout_handler)
            signal.setitimer(signal.ITIMER_REAL, timeout)
            
            try:
                result = func(*args, **kwargs)
            finally:
                signal.alarm(0)
                signal.signal(signal.SIGALRM, old_handler)
            
            return result
        
        return wrapper


class RequestController:
    """请求控制器"""
    
    _instance = None
    _lock = threading.Lock()
    
    def __new__(cls, *args, **kwargs):
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
        return cls._instance
    
    def __init__(
        self,
        rate_config: RateLimitConfig = None,
        timeout_config: TimeoutConfig = None
    ):
        if hasattr(self, '_initialized') and self._initialized:
            return
        
        self.rate_limiter = RateLimiter(rate_config)
        self.timeout_handler = TimeoutHandler(timeout_config)
        
        self._ip_limiters: Dict[str, RateLimiter] = defaultdict(
            lambda: RateLimiter(RateLimitConfig(
                requests_per_second=5.0,
                requests_per_minute=60,
                burst_size=10
            ))
        )
        
        self._user_limiters: Dict[str, RateLimiter] = defaultdict(
            lambda: RateLimiter(RateLimitConfig(
                requests_per_second=10.0,
                requests_per_minute=100,
                burst_size=20
            ))
        )
        
        self._initialized = True
    
    def check_rate_limit(self, ip: str = None, user_id: str = None) -> tuple[bool, Dict[str, Any]]:
        """检查限流
        
        Args:
            ip: 客户端IP
            user_id: 用户ID
            
        Returns:
            tuple: (是否允许, 限流信息)
        """
        info = {
            "allowed": True,
            "ip_remaining": None,
            "user_remaining": None,
            "retry_after": None,
        }
        
        if ip:
            ip_limiter = self._ip_limiters[ip]
            if not ip_limiter.is_allowed(ip, "ip"):
                info["allowed"] = False
                info["ip_remaining"] = 0
                info["retry_after"] = 1
                return False, info
            info["ip_remaining"] = ip_limiter.get_remaining(ip, "ip")
        
        if user_id:
            user_limiter = self._user_limiters[user_id]
            if not user_limiter.is_allowed(user_id, "user"):
                info["allowed"] = False
                info["user_remaining"] = 0
                info["retry_after"] = 1
                return False, info
            info["user_remaining"] = user_limiter.get_remaining(user_id, "user")
        
        return True, info
    
    def get_timeout_config(self) -> TimeoutConfig:
        """获取超时配置"""
        return self.timeout_handler.config
    
    def reset_rate_limit(self, ip: str = None, user_id: str = None):
        """重置限流状态"""
        if ip:
            self._ip_limiters[ip].reset(ip, "ip")
        if user_id:
            self._user_limiters[user_id].reset(user_id, "user")


request_controller = RequestController()
