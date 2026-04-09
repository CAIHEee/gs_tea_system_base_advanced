import os
import sys
import time
import builtins
from pathlib import Path

from fastapi.testclient import TestClient


ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))


REDIS_HOST = os.getenv("REDIS_HOST", "192.168.10.150")
REDIS_PORT = os.getenv("REDIS_PORT", "6379")
REDIS_PASSWORD = os.getenv("REDIS_PASSWORD", "123456")
REDIS_DB = os.getenv("REDIS_DB", "0")


class InspectableDialogueService:
    def __init__(self):
        self.last_history = None

    def process(self, query, session_id=None, history_override=None):
        del session_id
        self.last_history = history_override or []
        return {
            "answer": f"optimized-answer:{query}",
            "sources": ["runtime-optimization"],
            "references": [],
            "strategy": "mock",
        }

    def prepare_response(self, query, session_id=None, history_override=None):
        del session_id
        self.last_history = history_override or []
        return {
            "mode": "static",
            "answer": f"optimized-answer:{query}",
            "success": True,
            "strategy": "mock",
            "sources": ["runtime-optimization"],
            "references": [],
            "documents_count": 0,
            "original_query": query,
            "rewritten_query": query,
            "history": self.last_history,
        }

    def stream_answer(self, prepared):
        answer = prepared.get("answer", "")
        if answer:
            yield answer

    def finalize_response(self, session_id, user_query, answer):
        del session_id, user_query, answer

    def clear_history(self, session_id):
        del session_id

    def get_stats(self):
        return {"active_conversations": 0}


def configure_environment() -> None:
    os.environ["REDIS_ENABLED"] = "true"
    os.environ["REDIS_HOST"] = REDIS_HOST
    os.environ["REDIS_PORT"] = REDIS_PORT
    os.environ["REDIS_PASSWORD"] = REDIS_PASSWORD
    os.environ["REDIS_DB"] = REDIS_DB
    os.environ["RATE_LIMIT_ENABLED"] = "true"


def main() -> int:
    try:
        configure_environment()

        import main.main as app_main

        service = InspectableDialogueService()
        app_main.dialogue_service = service
        app_main.DIALOGUE_SERVICE_AVAILABLE = True
        app_main.get_dialogue_service = lambda: service

        original_get_cached_history = app_main.AdminBackendClient.get_cached_history
        original_get_session_history = app_main.AdminBackendClient.get_session_history
        original_sync_chat_log = app_main.AdminBackendClient.sync_chat_log
        original_save_log = app_main.chat_logger.save_log
        original_stop_retry_worker = app_main.AdminBackendClient.stop_retry_worker

        session_id = "runtime-optimization-session"
        cached_history_seed = [
            {"role": "user", "content": "cached question"},
            {"role": "assistant", "content": "cached answer"},
        ]

        app_main.conversation_cache.clear_session(session_id)
        app_main.AdminBackendClient.get_cached_history = classmethod(
            lambda cls, session_id=None, limit=6, **kwargs: (
                cached_history_seed[-limit:] if session_id == "runtime-optimization-session" else []
            )
        )

        def fail_if_remote_called(cls, session_id=None, limit=6, **kwargs):
            del cls, limit, kwargs
            if session_id == "runtime-optimization-session":
                raise RuntimeError("remote history should not be called when cached history exists")
            return []

        app_main.AdminBackendClient.get_session_history = classmethod(fail_if_remote_called)

        def slow_sync_chat_log(cls, **kwargs):
            del cls, kwargs
            time.sleep(0.4)
            return True

        def slow_save_log(**kwargs):
            del kwargs
            time.sleep(0.4)

        app_main.AdminBackendClient.sync_chat_log = classmethod(slow_sync_chat_log)
        app_main.chat_logger.save_log = slow_save_log
        app_main.AdminBackendClient.stop_retry_worker = classmethod(lambda cls: None)

        original_print = builtins.print

        def safe_print(*args, **kwargs):
            sep = kwargs.get("sep", " ")
            end = kwargs.get("end", "\n")
            text = sep.join(str(arg) for arg in args)
            sanitized = text.encode("ascii", errors="ignore").decode("ascii")
            sys.stdout.write(sanitized + end)

        builtins.print = safe_print

        try:
            with TestClient(app_main.app) as client:
                started_at = time.perf_counter()
                response = client.post(
                    "/api/chat/ai",
                    json={
                        "message": "runtime optimization check",
                        "session_id": session_id,
                        "sender": "runtime-optimization-user",
                        "stream": False,
                    },
                )
                elapsed = time.perf_counter() - started_at
                payload = response.json()

                time.sleep(0.6)
                cached_history = app_main.conversation_cache.get_history(session_id)
        finally:
            builtins.print = original_print
            app_main.AdminBackendClient.get_cached_history = original_get_cached_history
            app_main.AdminBackendClient.get_session_history = original_get_session_history
            app_main.AdminBackendClient.sync_chat_log = original_sync_chat_log
            app_main.chat_logger.save_log = original_save_log
            app_main.AdminBackendClient.stop_retry_worker = original_stop_retry_worker
            app_main.conversation_cache.clear_session(session_id)

        print(f"status_code={response.status_code}")
        print(f"elapsed_seconds={elapsed:.3f}")
        print(f"response={payload}")
        print(f"rate_limit_backend={response.headers.get('X-RateLimit-Backend')}")
        print(f"last_history={service.last_history}")
        print(f"cached_history_len={len(cached_history)}")

        history_ok = service.last_history == cached_history_seed
        response_ok = response.status_code == 200 and payload.get("answer") == "optimized-answer:runtime optimization check"
        rate_limit_ok = response.headers.get("X-RateLimit-Backend") in {"redis", "memory", "disabled"}
        latency_ok = elapsed < 0.35
        persistence_ok = len(cached_history) == 2

        if history_ok and response_ok and rate_limit_ok and latency_ok and persistence_ok:
            print("\nRESULT=PASS")
            return 0

        print("\nRESULT=FAIL")
        print(
            f"history_ok={history_ok} response_ok={response_ok} "
            f"rate_limit_ok={rate_limit_ok} latency_ok={latency_ok} persistence_ok={persistence_ok}"
        )
        return 1
    except Exception as exc:
        print("\nRESULT=FAIL")
        print(f"error={exc}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
