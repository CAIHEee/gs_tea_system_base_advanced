"""
Request timeout and rate limit utilities.
"""

import asyncio
import math
import os
import threading
import time
from collections import deque
from dataclasses import dataclass
from enum import Enum
from functools import wraps
from typing import Any, Callable, Dict, Optional

from main.redis_client import redis_runtime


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


def _env_bool(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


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
    requests_per_second=_env_float("RATE_LIMIT_RPS", 20.0),
    requests_per_minute=_env_int("RATE_LIMIT_RPM", 600),
    requests_per_hour=_env_int("RATE_LIMIT_RPH", 10000),
    burst_size=_env_int("RATE_LIMIT_BURST", 40),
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
    requests_per_second=_env_float("IP_RATE_LIMIT_RPS", 10.0),
    requests_per_minute=_env_int("IP_RATE_LIMIT_RPM", 240),
    requests_per_hour=_env_int("IP_RATE_LIMIT_RPH", 4000),
    burst_size=_env_int("IP_RATE_LIMIT_BURST", 20),
    strategy=_env_strategy(
        "IP_RATE_LIMIT_STRATEGY",
        _env_strategy("RATE_LIMIT_STRATEGY", RateLimitStrategy.TOKEN_BUCKET),
    ),
)

DEFAULT_USER_RATE_LIMIT_CONFIG = RateLimitConfig(
    requests_per_second=_env_float("USER_RATE_LIMIT_RPS", 20.0),
    requests_per_minute=_env_int("USER_RATE_LIMIT_RPM", 600),
    requests_per_hour=_env_int("USER_RATE_LIMIT_RPH", 10000),
    burst_size=_env_int("USER_RATE_LIMIT_BURST", 40),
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


class RedisRateLimiter:
    def __init__(self, config: RateLimitConfig):
        self.config = config

    def _base_key(self, identifier: str, scope: str, window_seconds: int, bucket: int) -> str:
        return f"{redis_runtime.key_prefix}:ratelimit:{scope}:{identifier}:{window_seconds}:{bucket}"

    def _iter_windows(self) -> list[tuple[int, int]]:
        return [
            (1, max(1, int(math.ceil(self.config.requests_per_second)))),
            (60, max(1, self.config.requests_per_minute)),
            (3600, max(1, self.config.requests_per_hour)),
        ]

    def check(self, identifier: str, scope: str = "default") -> tuple[bool, Dict[str, Any]] | None:
        client = redis_runtime.get_client()
        if client is None:
            return None

        now = int(time.time())
        remaining_values: list[int] = []
        retry_after = 0

        try:
            for window_seconds, limit in self._iter_windows():
                bucket = now // window_seconds
                key = self._base_key(identifier, scope, window_seconds, bucket)
                count = int(client.incr(key))
                ttl = max(window_seconds + 1, redis_runtime.rate_limit_ttl, 2)
                client.expire(key, ttl)

                if count > limit:
                    retry_after = max(retry_after, ((bucket + 1) * window_seconds) - now)
                    return False, {
                        "remaining": 0,
                        "retry_after": max(1, retry_after),
                        "backend": "redis",
                    }

                remaining_values.append(max(0, limit - count))

            return True, {
                "remaining": min(remaining_values) if remaining_values else 0,
                "retry_after": None,
                "backend": "redis",
            }
        except Exception:
            return None

    def reset(self, identifier: Optional[str] = None, scope: Optional[str] = None) -> bool:
        client = redis_runtime.get_client()
        if client is None:
            return False

        try:
            if identifier is None:
                pattern = f"{redis_runtime.key_prefix}:ratelimit:*"
            else:
                pattern = f"{redis_runtime.key_prefix}:ratelimit:{scope or '*'}:{identifier}:*"

            keys = list(client.scan_iter(match=pattern))
            if keys:
                client.delete(*keys)
            return True
        except Exception:
            return False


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
        self._ip_rate_limiter = RateLimiter(DEFAULT_IP_RATE_LIMIT_CONFIG)
        self._user_rate_limiter = RateLimiter(DEFAULT_USER_RATE_LIMIT_CONFIG)
        self._redis_ip_rate_limiter = RedisRateLimiter(DEFAULT_IP_RATE_LIMIT_CONFIG)
        self._redis_user_rate_limiter = RedisRateLimiter(DEFAULT_USER_RATE_LIMIT_CONFIG)
        self.enabled = _env_bool("RATE_LIMIT_ENABLED", True)
        self._initialized = True

    def _check_one(
        self,
        *,
        identifier: str,
        scope: str,
        redis_limiter: RedisRateLimiter,
        local_limiter: RateLimiter,
    ) -> tuple[bool, Dict[str, Any]]:
        redis_result = redis_limiter.check(identifier, scope)
        if redis_result is not None:
            allowed, info = redis_result
            return allowed, info

        allowed = local_limiter.is_allowed(identifier, scope)
        info = {
            "remaining": local_limiter.get_remaining(identifier, scope) if allowed else 0,
            "retry_after": None if allowed else 1,
            "backend": "memory",
        }
        return allowed, info

    def check_rate_limit(self, ip: Optional[str] = None, user_id: Optional[str] = None) -> tuple[bool, Dict[str, Any]]:
        info = {
            "allowed": True,
            "ip_remaining": None,
            "user_remaining": None,
            "retry_after": None,
            "backend": "memory",
        }

        if not self.enabled:
            info["backend"] = "disabled"
            return True, info

        if ip:
            allowed, ip_info = self._check_one(
                identifier=ip,
                scope="ip",
                redis_limiter=self._redis_ip_rate_limiter,
                local_limiter=self._ip_rate_limiter,
            )
            info["backend"] = ip_info["backend"]
            if not allowed:
                info["allowed"] = False
                info["ip_remaining"] = 0
                info["retry_after"] = ip_info["retry_after"] or 1
                return False, info
            info["ip_remaining"] = ip_info["remaining"]

        if user_id:
            allowed, user_info = self._check_one(
                identifier=str(user_id),
                scope="user",
                redis_limiter=self._redis_user_rate_limiter,
                local_limiter=self._user_rate_limiter,
            )
            if info["backend"] == "memory":
                info["backend"] = user_info["backend"]
            if not allowed:
                info["allowed"] = False
                info["user_remaining"] = 0
                info["retry_after"] = user_info["retry_after"] or 1
                return False, info
            info["user_remaining"] = user_info["remaining"]

        return True, info

    def get_timeout_config(self) -> TimeoutConfig:
        return self.timeout_handler.config

    def reset_rate_limit(self, ip: Optional[str] = None, user_id: Optional[str] = None) -> None:
        if ip:
            if not self._redis_ip_rate_limiter.reset(ip, "ip"):
                self._ip_rate_limiter.reset(ip, "ip")
        if user_id:
            if not self._redis_user_rate_limiter.reset(str(user_id), "user"):
                self._user_rate_limiter.reset(str(user_id), "user")


request_controller = RequestController()
