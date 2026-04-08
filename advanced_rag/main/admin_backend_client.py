import logging
import os
import threading
import time
from collections import deque
from typing import Any, Deque, Dict, List, Optional, Tuple

import requests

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

        with cls._history_lock:
            history = list(cls._history_cache.get(session_id, []))
            history.append({"role": "user", "content": user_query})
            if ai_response:
                history.append({"role": "assistant", "content": ai_response})
            cls._history_cache[session_id] = history[-cls.MAX_CACHED_HISTORY_MESSAGES :]

    @classmethod
    def _cache_remote_history(cls, session_id: str, history: List[Dict[str, str]]) -> None:
        with cls._history_lock:
            cls._history_cache[session_id] = list(history or [])[-cls.MAX_CACHED_HISTORY_MESSAGES :]

    @classmethod
    def get_cached_history(cls, session_id: str, limit: int = 6) -> List[Dict[str, str]]:
        with cls._history_lock:
            history = list(cls._history_cache.get(session_id, []))
        if limit <= 0:
            return history
        return history[-limit:]

    @classmethod
    def _enqueue_pending_sync(cls, payload: Dict[str, Any]) -> None:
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
    def _ensure_retry_worker(cls) -> None:
        if cls._retry_thread and cls._retry_thread.is_alive():
            return

        cls._retry_running = True
        cls._retry_thread = threading.Thread(
            target=cls._retry_loop,
            daemon=True,
            name="admin-backend-sync-retry",
        )
        cls._retry_thread.start()

    @classmethod
    def _retry_loop(cls) -> None:
        while cls._retry_running:
            payload = None
            with cls._pending_lock:
                if cls._pending_syncs:
                    payload = cls._pending_syncs[0]

            if payload is None:
                time.sleep(cls.RETRY_INTERVAL_SECONDS)
                continue

            if cls._post_chat_log(payload):
                with cls._pending_lock:
                    if cls._pending_syncs and cls._pending_syncs[0] is payload:
                        cls._pending_syncs.popleft()
                logger.info(
                    "Recovered deferred admin-backend sync session_id=%s request_id=%s",
                    payload.get("session_id"),
                    payload.get("request_id"),
                )
            else:
                time.sleep(cls.RETRY_INTERVAL_SECONDS)

    @classmethod
    def stop_retry_worker(cls) -> None:
        cls._retry_running = False
        if cls._retry_thread and cls._retry_thread.is_alive():
            cls._retry_thread.join(timeout=1)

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
