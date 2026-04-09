"""
Admin backend startup entrypoint.

Use this script from repository root:
    python admin_backend/start_server.py
"""

import os
import sys
from datetime import datetime

import uvicorn


def _normalize_bool_env(var_name: str, default: str = "false") -> None:
    raw = os.getenv(var_name)
    if raw is None:
        os.environ[var_name] = default
        return

    normalized = raw.strip().lower()
    if normalized in {"1", "true", "yes", "on"}:
        os.environ[var_name] = "true"
        return
    if normalized in {"0", "false", "no", "off"}:
        os.environ[var_name] = "false"
        return

    # Fallback for values like "release"
    os.environ[var_name] = default


def main() -> None:
    current_dir = os.path.dirname(os.path.abspath(__file__))
    if current_dir not in sys.path:
        sys.path.insert(0, current_dir)

    # Guard against invalid global env values that break pydantic bool parsing.
    _normalize_bool_env("DEBUG", "false")
    _normalize_bool_env("DEV_AUTH_BYPASS_ENABLED", "false")
    _normalize_bool_env("CORS_ALLOW_CREDENTIALS", "true")
    _normalize_bool_env("REDIS_ENABLED", "false")
    _normalize_bool_env("DB_POOL_PRE_PING", "true")

    host = os.getenv("ADMIN_HOST", "127.0.0.1")
    port = int(os.getenv("ADMIN_PORT", "8001"))
    log_level = os.getenv("LOG_LEVEL", "info").strip().lower()
    print(f"[admin_backend] 启动命令时间: {datetime.now().isoformat()} host={host} port={port}")

    uvicorn.run(
        "app.main:app",
        host=host,
        port=port,
        reload=False,
        log_level=log_level,
    )


if __name__ == "__main__":
    main()
