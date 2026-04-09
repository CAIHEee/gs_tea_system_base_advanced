"""
Conversation cache with Redis-first storage and in-memory fallback.
"""

import json
import logging
import threading
import time
from datetime import datetime, timedelta
from typing import Any, Dict, List

from main.redis_client import redis_runtime


logger = logging.getLogger(__name__)


class ConversationCache:
    MAX_HISTORY_ROUNDS = 3
    SESSION_TIMEOUT_MINUTES = 10

    def __init__(self):
        self._cache: Dict[str, Dict[str, Any]] = {}
        self._lock = threading.RLock()
        self._cleanup_thread = None
        self._running = True
        self._stop_event = threading.Event()
        self._start_cleanup_thread()

    def _start_cleanup_thread(self):
        def cleanup_loop():
            while self._running:
                if self._stop_event.wait(60):
                    break
                self._cleanup_expired_sessions()

        self._cleanup_thread = threading.Thread(target=cleanup_loop, daemon=True, name="conversation-cache-cleanup")
        self._cleanup_thread.start()
        logger.info("Conversation cache cleanup thread started")

    @property
    def _session_timeout_seconds(self) -> int:
        return self.SESSION_TIMEOUT_MINUTES * 60

    def _redis_history_key(self, sender: str) -> str:
        return f"{redis_runtime.key_prefix}:session:{sender}:history"

    def _redis_active_sessions_key(self) -> str:
        return f"{redis_runtime.key_prefix}:session:active"

    def _trim_history(self, history: List[Dict[str, str]]) -> List[Dict[str, str]]:
        return history[-(self.MAX_HISTORY_ROUNDS * 2) :]

    def _cleanup_expired_sessions(self):
        self._cleanup_local_expired_sessions()
        self._cleanup_redis_expired_sessions()

    def _cleanup_local_expired_sessions(self):
        with self._lock:
            current_time = datetime.now()
            expired_senders = []

            for sender, session_data in self._cache.items():
                last_activity = session_data.get("last_activity", current_time)
                if (current_time - last_activity) > timedelta(minutes=self.SESSION_TIMEOUT_MINUTES):
                    expired_senders.append(sender)

            for sender in expired_senders:
                del self._cache[sender]
                logger.info("Expired local conversation cache session=%s", sender)

    def _cleanup_redis_expired_sessions(self):
        client = redis_runtime.get_client()
        if client is None:
            return

        try:
            cutoff = time.time() - self._session_timeout_seconds
            client.zremrangebyscore(self._redis_active_sessions_key(), 0, cutoff)
        except Exception as exc:
            logger.warning("Failed to cleanup expired Redis sessions: %s", exc)

    def _get_history_from_redis(self, sender: str) -> List[Dict[str, str]] | None:
        client = redis_runtime.get_client()
        if client is None:
            return None

        history_key = self._redis_history_key(sender)
        active_key = self._redis_active_sessions_key()
        try:
            score = client.zscore(active_key, sender)
            if score is None:
                return []

            if score < time.time() - self._session_timeout_seconds:
                client.delete(history_key)
                client.zrem(active_key, sender)
                return []

            items = client.lrange(history_key, 0, -1)
            history = [json.loads(item) for item in items]
            client.expire(history_key, redis_runtime.session_ttl)
            client.zadd(active_key, {sender: time.time()})
            return self._trim_history(history)
        except Exception as exc:
            logger.warning("Failed to read Redis conversation cache for session=%s: %s", sender, exc)
            return None

    def _update_history_in_redis(self, sender: str, user_message: str, ai_response: str) -> bool:
        client = redis_runtime.get_client()
        if client is None:
            return False

        history_key = self._redis_history_key(sender)
        active_key = self._redis_active_sessions_key()
        payload = [
            json.dumps({"role": "user", "content": user_message}, ensure_ascii=False),
            json.dumps({"role": "assistant", "content": ai_response}, ensure_ascii=False),
        ]
        try:
            pipe = client.pipeline()
            pipe.rpush(history_key, *payload)
            pipe.ltrim(history_key, -(self.MAX_HISTORY_ROUNDS * 2), -1)
            pipe.expire(history_key, redis_runtime.session_ttl)
            pipe.zadd(active_key, {sender: time.time()})
            pipe.execute()
            return True
        except Exception as exc:
            logger.warning("Failed to update Redis conversation cache for session=%s: %s", sender, exc)
            return False

    def _clear_session_in_redis(self, sender: str) -> bool:
        client = redis_runtime.get_client()
        if client is None:
            return False

        try:
            pipe = client.pipeline()
            pipe.delete(self._redis_history_key(sender))
            pipe.zrem(self._redis_active_sessions_key(), sender)
            pipe.execute()
            return True
        except Exception as exc:
            logger.warning("Failed to clear Redis conversation cache for session=%s: %s", sender, exc)
            return False

    def _get_active_sessions_count_from_redis(self) -> int | None:
        client = redis_runtime.get_client()
        if client is None:
            return None

        try:
            self._cleanup_redis_expired_sessions()
            return int(client.zcard(self._redis_active_sessions_key()))
        except Exception as exc:
            logger.warning("Failed to count Redis active sessions: %s", exc)
            return None

    def get_history(self, sender: str) -> List[Dict[str, str]]:
        redis_history = self._get_history_from_redis(sender)
        if redis_history is not None:
            return redis_history

        with self._lock:
            current_time = datetime.now()

            if sender not in self._cache:
                return []

            session_data = self._cache[sender]
            last_activity = session_data.get("last_activity", current_time)

            if (current_time - last_activity) > timedelta(minutes=self.SESSION_TIMEOUT_MINUTES):
                del self._cache[sender]
                logger.info("Expired local conversation cache on read session=%s", sender)
                return []

            history = session_data.get("history", [])
            return self._trim_history(history)

    def update_history(self, sender: str, user_message: str, ai_response: str):
        redis_updated = self._update_history_in_redis(sender, user_message, ai_response)
        if redis_updated:
            return

        with self._lock:
            current_time = datetime.now()

            if sender not in self._cache:
                self._cache[sender] = {
                    "history": [],
                    "last_activity": current_time,
                }

            history = self._cache[sender]["history"]
            history.append({"role": "user", "content": user_message})
            history.append({"role": "assistant", "content": ai_response})
            self._cache[sender]["history"] = self._trim_history(history)
            self._cache[sender]["last_activity"] = current_time

    def clear_session(self, sender: str):
        redis_cleared = self._clear_session_in_redis(sender)

        with self._lock:
            if sender in self._cache:
                del self._cache[sender]
                logger.info("Cleared local conversation cache session=%s", sender)

        if redis_cleared:
            logger.info("Cleared Redis conversation cache session=%s", sender)

    def get_active_sessions_count(self) -> int:
        redis_count = self._get_active_sessions_count_from_redis()
        if redis_count is not None:
            return redis_count

        with self._lock:
            return len(self._cache)

    def get_all_sessions(self) -> Dict[str, Dict[str, Any]]:
        client = redis_runtime.get_client()
        if client is not None:
            try:
                self._cleanup_redis_expired_sessions()
                senders = client.zrange(self._redis_active_sessions_key(), 0, -1)
                result: Dict[str, Dict[str, Any]] = {}
                for sender in senders:
                    history = self.get_history(sender)
                    result[sender] = {"history": history, "last_activity": datetime.now()}
                return result
            except Exception as exc:
                logger.warning("Failed to dump Redis sessions: %s", exc)

        with self._lock:
            return self._cache.copy()

    def stop(self):
        self._running = False
        self._stop_event.set()
        if self._cleanup_thread and self._cleanup_thread.is_alive():
            self._cleanup_thread.join(timeout=1)
        logger.info("Conversation cache cleanup thread stopping")


conversation_cache = ConversationCache()
