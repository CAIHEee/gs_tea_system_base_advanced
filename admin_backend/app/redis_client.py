import logging
import os
import threading
import time
from typing import Any, Optional

try:
    import redis
except ImportError:  # pragma: no cover - handled at runtime
    redis = None


logger = logging.getLogger(__name__)


def _env_bool(name: str, default: bool = False) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


class RedisRuntime:
    def __init__(self) -> None:
        self.enabled = _env_bool("REDIS_ENABLED", False)
        self.url = (os.getenv("REDIS_URL") or "").strip()
        self.host = os.getenv("REDIS_HOST", "127.0.0.1").strip()
        self.port = int(os.getenv("REDIS_PORT", "6379"))
        self.password = os.getenv("REDIS_PASSWORD", "")
        self.db = int(os.getenv("REDIS_DB", "0"))
        self.max_connections = int(os.getenv("REDIS_MAX_CONNECTIONS", "50"))
        self.socket_connect_timeout = float(os.getenv("REDIS_SOCKET_CONNECT_TIMEOUT", "3"))
        self.socket_timeout = float(os.getenv("REDIS_SOCKET_TIMEOUT", "3"))
        self.key_prefix = os.getenv("REDIS_KEY_PREFIX", "tea_bot").strip() or "tea_bot"
        self.session_ttl = int(os.getenv("REDIS_TTL_SESSION", "86400"))
        self.rate_limit_ttl = int(os.getenv("REDIS_TTL_RATE_LIMIT", "60"))

        self._lock = threading.Lock()
        self._client: Optional["redis.Redis"] = None

    def is_available(self) -> bool:
        return self.enabled and redis is not None

    def get_client(self) -> Optional["redis.Redis"]:
        if not self.is_available():
            return None

        if self._client is not None:
            return self._client

        with self._lock:
            if self._client is not None:
                return self._client

            connection_kwargs: dict[str, Any] = {
                "decode_responses": True,
                "socket_connect_timeout": self.socket_connect_timeout,
                "socket_timeout": self.socket_timeout,
                "max_connections": self.max_connections,
            }

            if self.url:
                self._client = redis.Redis.from_url(self.url, **connection_kwargs)
            else:
                self._client = redis.Redis(
                    host=self.host,
                    port=self.port,
                    password=self.password or None,
                    db=self.db,
                    **connection_kwargs,
                )

            return self._client

    def ping(self) -> dict[str, Any]:
        if not self.enabled:
            return {"enabled": False, "status": "disabled", "latency_ms": None, "error": None}

        if redis is None:
            return {"enabled": True, "status": "unavailable", "latency_ms": None, "error": "redis package is not installed"}

        started_at = time.perf_counter()
        try:
            client = self.get_client()
            if client is None:
                return {"enabled": True, "status": "unavailable", "latency_ms": None, "error": "redis client is not initialized"}

            client.ping()
            latency_ms = round((time.perf_counter() - started_at) * 1000, 2)
            return {"enabled": True, "status": "ok", "latency_ms": latency_ms, "error": None}
        except Exception as exc:  # pragma: no cover - runtime dependent
            logger.warning("Redis ping failed: %s", exc)
            return {"enabled": True, "status": "error", "latency_ms": None, "error": str(exc)}

    def close(self) -> None:
        if self._client is None:
            return

        with self._lock:
            if self._client is None:
                return
            try:
                self._client.close()
            except Exception as exc:  # pragma: no cover - best effort close
                logger.debug("Redis client close failed: %s", exc)
            finally:
                self._client = None


redis_runtime = RedisRuntime()
