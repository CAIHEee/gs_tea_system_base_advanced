"""
Request timeout and rate limit utilities.
"""

import asyncio
import os
import threading
import time
from collections import defaultdict, deque
from dataclasses import dataclass
from enum import Enum
from functools import wraps
from typing import Any, Callable, Dict, Optional


class RateLimitStrategy(Enum):
    TOKEN_BUCKET = "token_bucket"
    SLIDING_WINDOW = "sliding_window"
    FIXED_WINDOW = "fixed_window"
    LEAKY_BUCKET = "leaky_bucket"


def _env_float(name: str, default: float) -> float:
    raw = os.getenv(name)
    if raw is None:
        return default
    try:
        return float(raw)
    except ValueError:
        return default


def _env_int(name: str, default: int) -> int:
    raw = os.getenv(name)
    if raw is None:
        return default
    try:
        return int(raw)
    except ValueError:
        return default


def _env_strategy(name: str, default: RateLimitStrategy) -> RateLimitStrategy:
    raw = os.getenv(name)
    if not raw:
        return default
    try:
        return RateLimitStrategy(raw.strip().lower())
    except ValueError:
        return default


@dataclass
class RateLimitConfig:
    requests_per_second: float = 10.0
    requests_per_minute: int = 100
    requests_per_hour: int = 1000
    burst_size: int = 20
    strategy: RateLimitStrategy = RateLimitStrategy.TOKEN_BUCKET


@dataclass
class TimeoutConfig:
    connect_timeout: float = 5.0
    read_timeout: float = 30.0
    write_timeout: float = 30.0
    total_timeout: float = 60.0
    llm_timeout: float = 120.0
    retrieval_timeout: float = 10.0


DEFAULT_RATE_LIMIT_CONFIG = RateLimitConfig(
    requests_per_second=_env_float("RATE_LIMIT_RPS", 10.0),
    requests_per_minute=_env_int("RATE_LIMIT_RPM", 100),
    requests_per_hour=_env_int("RATE_LIMIT_RPH", 1000),
    burst_size=_env_int("RATE_LIMIT_BURST", 20),
    strategy=_env_strategy("RATE_LIMIT_STRATEGY", RateLimitStrategy.TOKEN_BUCKET),
)

DEFAULT_TIMEOUT_CONFIG = TimeoutConfig(
    connect_timeout=_env_float("CONNECT_TIMEOUT", 5.0),
    read_timeout=_env_float("READ_TIMEOUT", 30.0),
    write_timeout=_env_float("WRITE_TIMEOUT", 30.0),
    total_timeout=_env_float("TOTAL_TIMEOUT", 60.0),
    llm_timeout=_env_float("LLM_TIMEOUT", 120.0),
    retrieval_timeout=_env_float("RETRIEVAL_TIMEOUT", 10.0),
)

DEFAULT_IP_RATE_LIMIT_CONFIG = RateLimitConfig(
    requests_per_second=_env_float("IP_RATE_LIMIT_RPS", 5.0),
    requests_per_minute=_env_int("IP_RATE_LIMIT_RPM", 60),
    requests_per_hour=_env_int("IP_RATE_LIMIT_RPH", 600),
    burst_size=_env_int("IP_RATE_LIMIT_BURST", 10),
    strategy=_env_strategy(
        "IP_RATE_LIMIT_STRATEGY",
        _env_strategy("RATE_LIMIT_STRATEGY", RateLimitStrategy.TOKEN_BUCKET),
    ),
)

DEFAULT_USER_RATE_LIMIT_CONFIG = RateLimitConfig(
    requests_per_second=_env_float("USER_RATE_LIMIT_RPS", 10.0),
    requests_per_minute=_env_int("USER_RATE_LIMIT_RPM", 100),
    requests_per_hour=_env_int("USER_RATE_LIMIT_RPH", 1000),
    burst_size=_env_int("USER_RATE_LIMIT_BURST", 20),
    strategy=_env_strategy(
        "USER_RATE_LIMIT_STRATEGY",
        _env_strategy("RATE_LIMIT_STRATEGY", RateLimitStrategy.TOKEN_BUCKET),
    ),
)


class TokenBucket:
    def __init__(self, rate: float, capacity: int):
        self.rate = rate
        self.capacity = capacity
        self.tokens = float(capacity)
        self.last_update = time.time()
        self._lock = threading.Lock()

    def consume(self, tokens: int = 1) -> bool:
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
        with self._lock:
            if self.tokens >= tokens:
                return 0.0
            needed = tokens - self.tokens
            return needed / self.rate if self.rate > 0 else 1.0


class SlidingWindowCounter:
    def __init__(self, window_size: int, max_requests: int):
        self.window_size = window_size
        self.max_requests = max_requests
        self.requests: deque[float] = deque()
        self._lock = threading.Lock()

    def is_allowed(self) -> bool:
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
        with self._lock:
            now = time.time()
            cutoff = now - self.window_size
            return sum(1 for request_time in self.requests if request_time >= cutoff)


class LeakyBucket:
    def __init__(self, rate: float, capacity: int):
        self.rate = rate
        self.capacity = capacity
        self.water = 0.0
        self.last_update = time.time()
        self._lock = threading.Lock()

    def add_drop(self, drops: int = 1) -> bool:
        with self._lock:
            now = time.time()
            elapsed = now - self.last_update
            self.water = max(0.0, self.water - elapsed * self.rate)
            self.last_update = now

            if self.water + drops <= self.capacity:
                self.water += drops
                return True
            return False


class RateLimiter:
    def __init__(self, config: Optional[RateLimitConfig] = None):
        self.config = config or DEFAULT_RATE_LIMIT_CONFIG
        self._buckets: Dict[str, TokenBucket] = {}
        self._windows: Dict[str, SlidingWindowCounter] = {}
        self._leaky_buckets: Dict[str, LeakyBucket] = {}
        self._lock = threading.Lock()

    def _get_key(self, identifier: str, scope: str) -> str:
        return f"{scope}:{identifier}"

    def is_allowed(self, identifier: str, scope: str = "default") -> bool:
        key = self._get_key(identifier, scope)
        if self.config.strategy == RateLimitStrategy.TOKEN_BUCKET:
            return self._check_token_bucket(key)
        if self.config.strategy == RateLimitStrategy.SLIDING_WINDOW:
            return self._check_sliding_window(key)
        if self.config.strategy == RateLimitStrategy.LEAKY_BUCKET:
            return self._check_leaky_bucket(key)
        return self._check_fixed_window(key)

    def _check_token_bucket(self, key: str) -> bool:
        with self._lock:
            if key not in self._buckets:
                self._buckets[key] = TokenBucket(
                    rate=self.config.requests_per_second,
                    capacity=self.config.burst_size,
                )
            return self._buckets[key].consume()

    def _check_sliding_window(self, key: str) -> bool:
        with self._lock:
            if key not in self._windows:
                self._windows[key] = SlidingWindowCounter(
                    window_size=60,
                    max_requests=self.config.requests_per_minute,
                )
            return self._windows[key].is_allowed()

    def _check_leaky_bucket(self, key: str) -> bool:
        with self._lock:
            if key not in self._leaky_buckets:
                self._leaky_buckets[key] = LeakyBucket(
                    rate=self.config.requests_per_second,
                    capacity=self.config.burst_size,
                )
            return self._leaky_buckets[key].add_drop()

    def _check_fixed_window(self, key: str) -> bool:
        return self._check_sliding_window(key)

    def get_remaining(self, identifier: str, scope: str = "default") -> int:
        key = self._get_key(identifier, scope)
        if self.config.strategy == RateLimitStrategy.TOKEN_BUCKET:
            with self._lock:
                if key in self._buckets:
                    return int(self._buckets[key].tokens)
        if self.config.strategy in {RateLimitStrategy.SLIDING_WINDOW, RateLimitStrategy.FIXED_WINDOW}:
            with self._lock:
                if key in self._windows:
                    return self.config.requests_per_minute - self._windows[key].get_current_count()
        return self.config.burst_size

    def reset(self, identifier: Optional[str] = None, scope: Optional[str] = None) -> None:
        with self._lock:
            if identifier is None:
                self._buckets.clear()
                self._windows.clear()
                self._leaky_buckets.clear()
                return

            key = self._get_key(identifier, scope or "default")
            self._buckets.pop(key, None)
            self._windows.pop(key, None)
            self._leaky_buckets.pop(key, None)


class TimeoutHandler:
    def __init__(self, config: Optional[TimeoutConfig] = None):
        self.config = config or DEFAULT_TIMEOUT_CONFIG

    async def with_timeout(self, coro, timeout: Optional[float] = None, timeout_message: str = "operation timeout"):
        timeout = timeout or self.config.total_timeout
        try:
            return await asyncio.wait_for(coro, timeout=timeout)
        except asyncio.TimeoutError as exc:
            raise asyncio.TimeoutError(timeout_message) from exc

    def with_sync_timeout(
        self,
        func: Callable,
        timeout: Optional[float] = None,
        timeout_message: str = "operation timeout",
    ) -> Callable:
        timeout = timeout or self.config.total_timeout

        @wraps(func)
        def wrapper(*args, **kwargs):
            import signal

            def timeout_handler(signum, frame):
                del signum, frame
                raise TimeoutError(timeout_message)

            old_handler = signal.signal(signal.SIGALRM, timeout_handler)
            signal.setitimer(signal.ITIMER_REAL, timeout)
            try:
                return func(*args, **kwargs)
            finally:
                signal.alarm(0)
                signal.signal(signal.SIGALRM, old_handler)

        return wrapper


class RequestController:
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
        rate_config: Optional[RateLimitConfig] = None,
        timeout_config: Optional[TimeoutConfig] = None,
    ):
        if hasattr(self, "_initialized") and self._initialized:
            return

        self.rate_limiter = RateLimiter(rate_config or DEFAULT_RATE_LIMIT_CONFIG)
        self.timeout_handler = TimeoutHandler(timeout_config or DEFAULT_TIMEOUT_CONFIG)
        self._ip_limiters: Dict[str, RateLimiter] = defaultdict(lambda: RateLimiter(DEFAULT_IP_RATE_LIMIT_CONFIG))
        self._user_limiters: Dict[str, RateLimiter] = defaultdict(lambda: RateLimiter(DEFAULT_USER_RATE_LIMIT_CONFIG))
        self._initialized = True

    def check_rate_limit(self, ip: Optional[str] = None, user_id: Optional[str] = None) -> tuple[bool, Dict[str, Any]]:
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
        return self.timeout_handler.config

    def reset_rate_limit(self, ip: Optional[str] = None, user_id: Optional[str] = None) -> None:
        if ip:
            self._ip_limiters[ip].reset(ip, "ip")
        if user_id:
            self._user_limiters[user_id].reset(user_id, "user")


request_controller = RequestController()
