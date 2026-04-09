import os
import sys
import builtins
import time
from pathlib import Path

from fastapi.testclient import TestClient


ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))


REDIS_HOST = os.getenv("REDIS_HOST", "192.168.10.150")
REDIS_PORT = os.getenv("REDIS_PORT", "6379")
REDIS_PASSWORD = os.getenv("REDIS_PASSWORD", "123456")
REDIS_DB = os.getenv("REDIS_DB", "0")


def print_section(title: str) -> None:
    print(f"\n=== {title} ===")


class FakeDialogueService:
    def process(self, query, session_id=None, history_override=None):
        del history_override
        return {
            "answer": f"mock-answer:{query}",
            "sources": ["redis-api-test"],
            "references": [{"source": "redis-api-test", "snippet": "mock-snippet", "created_at": ""}],
            "strategy": "mock",
            "session_id": session_id,
        }

    def prepare_response(self, query, session_id=None, history_override=None):
        del history_override
        return {
            "mode": "static",
            "answer": f"mock-answer:{query}",
            "success": True,
            "strategy": "mock",
            "sources": ["redis-api-test"],
            "references": [{"source": "redis-api-test", "snippet": "mock-snippet", "created_at": ""}],
            "documents_count": 0,
            "original_query": query,
            "rewritten_query": query,
            "history": [],
            "session_id": session_id,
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


def main() -> int:
    try:
        configure_environment()

        import main.main as app_main

        app_main.DIALOGUE_SERVICE_AVAILABLE = False
        app_main.get_dialogue_service = lambda: FakeDialogueService()
        app_main.AdminBackendClient.get_session_history = classmethod(lambda cls, session_id, limit=6: [])
        app_main.AdminBackendClient.sync_chat_log = classmethod(lambda cls, **kwargs: True)
        app_main.AdminBackendClient.stop_retry_worker = classmethod(lambda cls: None)

        session_id = "redis-api-test-session"
        app_main.conversation_cache.clear_session(session_id)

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
                app_main.dialogue_service = FakeDialogueService()

                original_print("\n=== Health Detailed ===")
                health_response = client.get("/health/detailed")
                health_data = health_response.json()
                original_print(f"status_code={health_response.status_code}")
                original_print(f"redis={health_data['components']['redis']}")
                original_print(f"admin_backend_sync={health_data['components']['admin_backend_sync']}")

                original_print("\n=== AI Chat ===")
                chat_payload = {
                    "message": "redis api test",
                    "session_id": session_id,
                    "sender": "redis-api-user",
                    "stream": False,
                }
                chat_response = client.post("/api/chat/ai", json=chat_payload)
                chat_data = chat_response.json()
                original_print(f"status_code={chat_response.status_code}")
                original_print(f"response={chat_data}")
                original_print(f"rate_limit_backend={chat_response.headers.get('X-RateLimit-Backend')}")

                cached_history = []
                for _ in range(20):
                    cached_history = app_main.conversation_cache.get_history(session_id)
                    if len(cached_history) >= 2:
                        break
                    time.sleep(0.05)
                original_print(f"cached_history_len={len(cached_history)}")
                original_print(f"cached_history={cached_history}")

                original_print("\n=== Metrics ===")
                metrics_response = client.get("/metrics")
                metrics_data = metrics_response.json()
                original_print(f"metrics_status_code={metrics_response.status_code}")
                original_print(f"metrics_admin_backend_sync={metrics_data['admin_backend_sync']}")

                health_ok = (
                    health_response.status_code == 200
                    and health_data["components"]["redis"]["status"] == "ok"
                    and health_data["components"]["admin_backend_sync"]["backend"] == "redis"
                )
                chat_ok = (
                    chat_response.status_code == 200
                    and chat_data.get("success") is True
                    and chat_data.get("answer") == "mock-answer:redis api test"
                    and chat_response.headers.get("X-RateLimit-Backend") in {"redis", "memory", "disabled"}
                    and len(cached_history) == 2
                )
                metrics_ok = (
                    metrics_response.status_code == 200
                    and metrics_data["admin_backend_sync"]["backend"] == "redis"
                )
        finally:
            builtins.print = original_print

        app_main.conversation_cache.clear_session(session_id)

        if health_ok and chat_ok and metrics_ok:
            print("\nRESULT=PASS")
            return 0

        print("\nRESULT=FAIL")
        print(f"health_ok={health_ok} chat_ok={chat_ok} metrics_ok={metrics_ok}")
        return 1
    except Exception as exc:
        print("\nRESULT=FAIL")
        print(f"error={exc}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
