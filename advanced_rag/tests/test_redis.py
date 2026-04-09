import os
import sys
from pathlib import Path

import redis


ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))


REDIS_HOST = os.getenv("REDIS_HOST", "192.168.10.150")
REDIS_PORT = int(os.getenv("REDIS_PORT", "6379"))
REDIS_PASSWORD = os.getenv("REDIS_PASSWORD", "123456")
REDIS_DB = int(os.getenv("REDIS_DB", "0"))


def build_client() -> redis.Redis:
    return redis.Redis(
        host=REDIS_HOST,
        port=REDIS_PORT,
        password=REDIS_PASSWORD,
        db=REDIS_DB,
        decode_responses=True,
        socket_connect_timeout=3,
        socket_timeout=3,
    )


def print_section(title: str) -> None:
    print(f"\n=== {title} ===")


def test_basic_connectivity() -> redis.Redis:
    print_section("Basic Connectivity")
    client = build_client()
    print(f"redis_host={REDIS_HOST} redis_port={REDIS_PORT} redis_db={REDIS_DB}")
    print(f"ping={client.ping()}")
    client.set("test_key", "hello_redis")
    print(f"test_key={client.get('test_key')}")
    return client


def test_conversation_cache() -> None:
    print_section("Conversation Cache")
    os.environ["REDIS_ENABLED"] = "true"

    from main.conversation_cache import ConversationCache

    session_id = "redis-test-session"
    cache = ConversationCache()
    cache.clear_session(session_id)
    cache.update_history(session_id, "你好", "你好，我是茶叶助手")

    history = cache.get_history(session_id)
    active_sessions = cache.get_active_sessions_count()

    print(f"history_len={len(history)}")
    print(f"history={history}")
    print(f"active_sessions={active_sessions}")

    cache.clear_session(session_id)
    cache.stop()


def test_rate_limiter() -> None:
    print_section("Rate Limiter")
    os.environ["REDIS_ENABLED"] = "true"

    from main.rate_limiter import RequestController

    controller = RequestController()
    ip = "10.0.0.1"
    user_id = "42"

    allowed1, info1 = controller.check_rate_limit(ip=ip, user_id=user_id)
    allowed2, info2 = controller.check_rate_limit(ip=ip, user_id=user_id)

    print(f"allowed1={allowed1} info1={info1}")
    print(f"allowed2={allowed2} info2={info2}")

    controller.reset_rate_limit(ip=ip, user_id=user_id)


def main() -> int:
    try:
        client = test_basic_connectivity()
        test_conversation_cache()
        test_rate_limiter()
        client.delete("test_key")
        print("\nRESULT=PASS")
        return 0
    except Exception as exc:
        print("\nRESULT=FAIL")
        print(f"error={exc}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
