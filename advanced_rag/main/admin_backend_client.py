import logging
import os
import threading
import time
import json
from collections import deque
from typing import Any, Deque, Dict, List, Optional, Tuple

import requests
from main.redis_client import redis_runtime

logger = logging.getLogger(__name__)


class AdminBackendClient:
    REQUEST_TIMEOUT = float(os.getenv("ADMIN_BACKEND_TIMEOUT_SECONDS", "3"))
    HISTORY_TIMEOUT = float(os.getenv("ADMIN_BACKEND_HISTORY_TIMEOUT_SECONDS", "2.5"))
    RETRY_INTERVAL_SECONDS = float(os.getenv("ADMIN_BACKEND_RETRY_INTERVAL_SECONDS", "5"))
    MAX_PENDING_SYNCS = int(os.getenv("ADMIN_BACKEND_MAX_PENDING_SYNCS", "1000"))
    MAX_CACHED_HISTORY_MESSAGES = int(os.getenv("ADMIN_BACKEND_MAX_CACHED_HISTORY_MESSAGES", "6"))

    _pending_syncs: Deque[Dict[str, Any]] = deque()
    _pending_lock = threading.RLock()
    _history_cache: Dict[str, List[Dict[str, str]]] = {}
    _history_lock = threading.RLock()
    _retry_thread: Optional[threading.Thread] = None
    _retry_running = False
    _retry_stop_event = threading.Event()
    HISTORY_CACHE_TTL_SECONDS = int(os.getenv("ADMIN_BACKEND_HISTORY_CACHE_TTL_SECONDS", "3600"))

    @staticmethod
    def _base_url() -> str:
        return os.getenv("ADMIN_BACKEND_URL", "http://localhost:8001").rstrip("/")

    @staticmethod
    def _headers() -> Dict[str, str]:
        return {
            "X-Internal-Token": os.getenv("INTERNAL_API_TOKEN", ""),
            "Content-Type": "application/json",
        }

    @classmethod
    def _redis_pending_sync_queue_key(cls) -> str:
        return f"{redis_runtime.key_prefix}:admin_backend:pending_syncs"

    @classmethod
    def _redis_history_cache_key(cls, session_id: str) -> str:
        return f"{redis_runtime.key_prefix}:admin_backend:history:{session_id}"

    @classmethod
    def _serialize_payload(cls, payload: Dict[str, Any]) -> str:
        return json.dumps(payload, ensure_ascii=False, sort_keys=True)

    @classmethod
    def _deserialize_payload(cls, payload: str) -> Dict[str, Any]:
        return json.loads(payload)

    @classmethod
    def _build_chat_log_payload(
        cls,
        *,
        session_id: str,
        request_id: Optional[str],
        sender: Optional[str],
        user_query: str,
        ai_response: str,
        strategy: Optional[str],
        sources: Optional[List[str]],
        response_time_ms: Optional[int],
        token_count: Optional[int] = None,
        user_id: Optional[int] = None,
        session_title: Optional[str] = None,
        session_source: str = "web",
        metadata: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        return {
            "session_id": session_id,
            "request_id": request_id,
            "sender": sender,
            "user_query": user_query,
            "ai_response": ai_response,
            "strategy": strategy,
            "sources": sources or [],
            "response_time_ms": response_time_ms,
            "token_count": token_count,
            "user_id": user_id,
            "session_title": session_title,
            "session_source": session_source,
            "metadata": metadata or {},
        }

    @classmethod
    def _cache_history_pair(cls, session_id: str, user_query: str, ai_response: Optional[str]) -> None:
        if not session_id or not user_query:
            return

        redis_history = cls.get_cached_history(session_id, limit=0)
        if redis_history:
            history = list(redis_history)
        else:
            with cls._history_lock:
                history = list(cls._history_cache.get(session_id, []))

        history.append({"role": "user", "content": user_query})
        if ai_response:
            history.append({"role": "assistant", "content": ai_response})
        history = history[-cls.MAX_CACHED_HISTORY_MESSAGES :]

        if cls._set_cached_history_in_redis(session_id, history):
            return

        with cls._history_lock:
            cls._history_cache[session_id] = history

    @classmethod
    def _cache_remote_history(cls, session_id: str, history: List[Dict[str, str]]) -> None:
        trimmed_history = list(history or [])[-cls.MAX_CACHED_HISTORY_MESSAGES :]
        if cls._set_cached_history_in_redis(session_id, trimmed_history):
            return

        with cls._history_lock:
            cls._history_cache[session_id] = trimmed_history

    @classmethod
    def get_cached_history(cls, session_id: str, limit: int = 6) -> List[Dict[str, str]]:
        redis_history = cls._get_cached_history_from_redis(session_id)
        if redis_history is not None:
            if limit <= 0:
                return redis_history
            return redis_history[-limit:]

        with cls._history_lock:
            history = list(cls._history_cache.get(session_id, []))
        if limit <= 0:
            return history
        return history[-limit:]

    @classmethod
    def _set_cached_history_in_redis(cls, session_id: str, history: List[Dict[str, str]]) -> bool:
        client = redis_runtime.get_client()
        if client is None or not session_id:
            return False

        key = cls._redis_history_cache_key(session_id)
        try:
            pipe = client.pipeline()
            pipe.delete(key)
            if history:
                serialized = [cls._serialize_payload(item) for item in history]
                pipe.rpush(key, *serialized)
                pipe.expire(key, cls.HISTORY_CACHE_TTL_SECONDS)
            pipe.execute()
            return True
        except Exception as exc:
            logger.warning("Failed to cache history in Redis session_id=%s error=%s", session_id, exc)
            return False

    @classmethod
    def _get_cached_history_from_redis(cls, session_id: str) -> List[Dict[str, str]] | None:
        client = redis_runtime.get_client()
        if client is None or not session_id:
            return None

        key = cls._redis_history_cache_key(session_id)
        try:
            values = client.lrange(key, 0, -1)
            if not values:
                return []
            client.expire(key, cls.HISTORY_CACHE_TTL_SECONDS)
            return [cls._deserialize_payload(item) for item in values][-cls.MAX_CACHED_HISTORY_MESSAGES :]
        except Exception as exc:
            logger.warning("Failed to read cached history from Redis session_id=%s error=%s", session_id, exc)
            return None

    @classmethod
    def _enqueue_pending_sync(cls, payload: Dict[str, Any]) -> None:
        if cls._enqueue_pending_sync_in_redis(payload):
            cls._ensure_retry_worker()
            return

        with cls._pending_lock:
            if len(cls._pending_syncs) >= cls.MAX_PENDING_SYNCS:
                dropped = cls._pending_syncs.popleft()
                logger.warning(
                    "Pending chat-log queue is full; dropping oldest payload session_id=%s request_id=%s",
                    dropped.get("session_id"),
                    dropped.get("request_id"),
                )
            cls._pending_syncs.append(payload)

        cls._ensure_retry_worker()

    @classmethod
    def _enqueue_pending_sync_in_redis(cls, payload: Dict[str, Any]) -> bool:
        client = redis_runtime.get_client()
        if client is None:
            return False

        queue_key = cls._redis_pending_sync_queue_key()
        serialized = cls._serialize_payload(payload)
        try:
            pipe = client.pipeline()
            current_len = client.llen(queue_key)
            if current_len >= cls.MAX_PENDING_SYNCS:
                pipe.lpop(queue_key)
            pipe.rpush(queue_key, serialized)
            pipe.execute()
            return True
        except Exception as exc:
            logger.warning("Failed to enqueue pending sync in Redis session_id=%s request_id=%s error=%s", payload.get("session_id"), payload.get("request_id"), exc)
            return False

    @classmethod
    def _ensure_retry_worker(cls) -> None:
        if cls._retry_thread and cls._retry_thread.is_alive():
            return

        cls._retry_running = True
        cls._retry_stop_event.clear()
        cls._retry_thread = threading.Thread(
            target=cls._retry_loop,
            daemon=True,
            name="admin-backend-sync-retry",
        )
        cls._retry_thread.start()

    @classmethod
    def _retry_loop(cls) -> None:
        while cls._retry_running:
            processed = cls._process_one_pending_sync()
            if processed is None:
                if cls._retry_stop_event.wait(cls.RETRY_INTERVAL_SECONDS):
                    break
            else:
                if not processed:
                    if cls._retry_stop_event.wait(cls.RETRY_INTERVAL_SECONDS):
                        break

    @classmethod
    def _process_one_pending_sync(cls) -> Optional[bool]:
        payload, raw_payload, source = cls._peek_pending_sync()
        if payload is None:
            return None

        if cls._post_chat_log(payload):
            cls._ack_pending_sync(payload=payload, raw_payload=raw_payload, source=source)
            logger.info(
                "Recovered deferred admin-backend sync session_id=%s request_id=%s",
                payload.get("session_id"),
                payload.get("request_id"),
            )
            return True

        return False

    @classmethod
    def _peek_pending_sync(cls) -> Tuple[Optional[Dict[str, Any]], Optional[str], str]:
        client = redis_runtime.get_client()
        if client is not None:
            try:
                raw_payload = client.lindex(cls._redis_pending_sync_queue_key(), 0)
                if raw_payload:
                    return cls._deserialize_payload(raw_payload), raw_payload, "redis"
            except Exception as exc:
                logger.warning("Failed to peek pending sync from Redis error=%s", exc)

        with cls._pending_lock:
            if cls._pending_syncs:
                payload = cls._pending_syncs[0]
                return payload, None, "memory"

        return None, None, "none"

    @classmethod
    def _ack_pending_sync(cls, *, payload: Dict[str, Any], raw_payload: Optional[str], source: str) -> None:
        if source == "redis":
            client = redis_runtime.get_client()
            if client is not None:
                try:
                    current = client.lindex(cls._redis_pending_sync_queue_key(), 0)
                    if current is not None and current == raw_payload:
                        client.lpop(cls._redis_pending_sync_queue_key())
                        return
                except Exception as exc:
                    logger.warning("Failed to ack pending sync in Redis session_id=%s request_id=%s error=%s", payload.get("session_id"), payload.get("request_id"), exc)

        with cls._pending_lock:
            if cls._pending_syncs and cls._pending_syncs[0] is payload:
                cls._pending_syncs.popleft()

    @classmethod
    def stop_retry_worker(cls) -> None:
        cls._retry_running = False
        cls._retry_stop_event.set()
        if cls._retry_thread and cls._retry_thread.is_alive():
            cls._retry_thread.join(timeout=1)

    @classmethod
    def get_pending_sync_count(cls) -> int:
        client = redis_runtime.get_client()
        if client is not None:
            try:
                return int(client.llen(cls._redis_pending_sync_queue_key()))
            except Exception as exc:
                logger.warning("Failed to count pending syncs in Redis error=%s", exc)

        with cls._pending_lock:
            return len(cls._pending_syncs)

    @classmethod
    def get_cached_history_session_count(cls) -> int:
        client = redis_runtime.get_client()
        if client is not None:
            try:
                pattern = f"{redis_runtime.key_prefix}:admin_backend:history:*"
                return sum(1 for _ in client.scan_iter(match=pattern))
            except Exception as exc:
                logger.warning("Failed to count cached history sessions in Redis error=%s", exc)

        with cls._history_lock:
            return len(cls._history_cache)

    @classmethod
    def get_runtime_status(cls) -> Dict[str, Any]:
        backend = "redis" if redis_runtime.get_client() is not None else "memory"
        return {
            "pending_sync_count": cls.get_pending_sync_count(),
            "cached_history_sessions": cls.get_cached_history_session_count(),
            "backend": backend,
            "retry_worker_running": bool(cls._retry_thread and cls._retry_thread.is_alive()),
        }

    @classmethod
    def _post_chat_log(cls, payload: Dict[str, Any]) -> bool:
        try:
            response = requests.post(
                f"{cls._base_url()}/api/internal/rag/logs",
                headers=cls._headers(),
                json=payload,
                timeout=cls.REQUEST_TIMEOUT,
            )
            if response.status_code == 200:
                return True

            logger.warning(
                "Admin backend log sync failed status=%s session_id=%s request_id=%s",
                response.status_code,
                payload.get("session_id"),
                payload.get("request_id"),
            )
            return False
        except Exception as exc:
            logger.warning(
                "Admin backend log sync request failed session_id=%s request_id=%s error=%s",
                payload.get("session_id"),
                payload.get("request_id"),
                exc,
            )
            return False

    @classmethod
    def sync_chat_log(
        cls,
        *,
        session_id: str,
        request_id: Optional[str],
        sender: Optional[str],
        user_query: str,
        ai_response: str,
        strategy: Optional[str],
        sources: Optional[List[str]],
        response_time_ms: Optional[int],
        token_count: Optional[int] = None,
        user_id: Optional[int] = None,
        session_title: Optional[str] = None,
        session_source: str = "web",
        metadata: Optional[Dict[str, Any]] = None,
    ) -> bool:
        payload = cls._build_chat_log_payload(
            session_id=session_id,
            request_id=request_id,
            sender=sender,
            user_query=user_query,
            ai_response=ai_response,
            strategy=strategy,
            sources=sources,
            response_time_ms=response_time_ms,
            token_count=token_count,
            user_id=user_id,
            session_title=session_title,
            session_source=session_source,
            metadata=metadata,
        )

        cls._cache_history_pair(session_id, user_query, ai_response)

        if cls._post_chat_log(payload):
            return True

        cls._enqueue_pending_sync(payload)
        return False

    @classmethod
    def get_session_history(cls, session_id: str, limit: int = 6) -> List[Dict[str, str]]:
        try:
            response = requests.get(
                f"{cls._base_url()}/api/internal/rag/logs/sessions/{session_id}/history",
                headers={"X-Internal-Token": os.getenv("INTERNAL_API_TOKEN", "")},
                params={"limit": limit},
                timeout=cls.HISTORY_TIMEOUT,
            )
            if response.status_code != 200:
                logger.warning(
                    "Admin backend history request failed status=%s session_id=%s; using local fallback",
                    response.status_code,
                    session_id,
                )
                return cls.get_cached_history(session_id, limit=limit)

            payload = response.json()
            data = payload.get("data") or {}
            history = data.get("history") or []
            cls._cache_remote_history(session_id, history)
            return history
        except Exception as exc:
            logger.warning(
                "Admin backend history request errored session_id=%s; using local fallback error=%s",
                session_id,
                exc,
            )
            return cls.get_cached_history(session_id, limit=limit)
