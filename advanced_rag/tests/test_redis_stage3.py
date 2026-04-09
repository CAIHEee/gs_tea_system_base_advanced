import os
import sys
from pathlib import Path


ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))


REDIS_HOST = os.getenv("REDIS_HOST", "192.168.10.150")
REDIS_PORT = os.getenv("REDIS_PORT", "6379")
REDIS_PASSWORD = os.getenv("REDIS_PASSWORD", "123456")
REDIS_DB = os.getenv("REDIS_DB", "0")


def configure_environment() -> None:
    os.environ["REDIS_ENABLED"] = "true"
    os.environ["REDIS_HOST"] = REDIS_HOST
    os.environ["REDIS_PORT"] = REDIS_PORT
    os.environ["REDIS_PASSWORD"] = REDIS_PASSWORD
    os.environ["REDIS_DB"] = REDIS_DB


def print_section(title: str) -> None:
    print(f"\n=== {title} ===")


def main() -> int:
    try:
        configure_environment()

        from main.admin_backend_client import AdminBackendClient
        from main.redis_client import redis_runtime

        client = redis_runtime.get_client()
        if client is None:
            raise RuntimeError("redis client unavailable")

        queue_key = AdminBackendClient._redis_pending_sync_queue_key()
        history_key = AdminBackendClient._redis_history_cache_key("stage3-history-session")
        client.delete(queue_key)
        client.delete(history_key)

        original_post_chat_log = AdminBackendClient._post_chat_log

        def always_fail(payload):
            del payload
            return False

        def always_success(payload):
            del payload
            return True

        print_section("Deferred Sync Queue")
        AdminBackendClient._post_chat_log = classmethod(lambda cls, payload: always_fail(payload))
        sync_ok = AdminBackendClient.sync_chat_log(
            session_id="stage3-sync-session",
            request_id="req-stage3",
            sender="stage3-user",
            user_query="queue this message",
            ai_response="queued response",
            strategy="mock",
            sources=["stage3"],
            response_time_ms=12,
        )
        print(f"sync_ok={sync_ok}")
        print(f"pending_sync_count={AdminBackendClient.get_pending_sync_count()}")

        print_section("Retry Pending Sync")
        AdminBackendClient._post_chat_log = classmethod(lambda cls, payload: always_success(payload))
        processed = AdminBackendClient._process_one_pending_sync()
        print(f"processed={processed}")
        print(f"pending_sync_count_after={AdminBackendClient.get_pending_sync_count()}")

        print_section("History Cache")
        AdminBackendClient._cache_remote_history(
            "stage3-history-session",
            [
                {"role": "user", "content": "u1"},
                {"role": "assistant", "content": "a1"},
                {"role": "user", "content": "u2"},
            ],
        )
        cached_history = AdminBackendClient.get_cached_history("stage3-history-session", limit=0)
        print(f"cached_history_len={len(cached_history)}")
        print(f"cached_history={cached_history}")

        AdminBackendClient._post_chat_log = original_post_chat_log
        client.delete(queue_key)
        client.delete(history_key)

        queue_ok = sync_ok is False and processed is True
        counts_ok = AdminBackendClient.get_pending_sync_count() == 0
        history_ok = len(cached_history) == 3 and cached_history[-1]["content"] == "u2"

        if queue_ok and counts_ok and history_ok:
            print("\nRESULT=PASS")
            return 0

        print("\nRESULT=FAIL")
        print(f"queue_ok={queue_ok} counts_ok={counts_ok} history_ok={history_ok}")
        return 1
    except Exception as exc:
        print("\nRESULT=FAIL")
        print(f"error={exc}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
