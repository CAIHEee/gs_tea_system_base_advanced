"""
Server bootstrap helpers for the RAG service.
"""

import argparse
import os
import sys
from datetime import datetime

current_dir = os.path.dirname(os.path.abspath(__file__))
parent_dir = os.path.dirname(current_dir)
sys.path.insert(0, parent_dir)

import uvicorn

from main.config import ServerConfig


def _common_uvicorn_kwargs() -> dict:
    log_level = (ServerConfig.LOG_LEVEL or "info").strip().lower()
    return {
        "host": ServerConfig.HOST,
        "port": ServerConfig.PORT,
        "workers": ServerConfig.WORKERS,
        "access_log": ServerConfig.ACCESS_LOG,
        "limit_concurrency": ServerConfig.LIMIT_CONCURRENCY,
        "timeout_keep_alive": ServerConfig.TIMEOUT_KEEP_ALIVE,
        "log_level": log_level,
    }


def start_development():
    uvicorn.run(
        "main.main:app",
        reload=True,
        **_common_uvicorn_kwargs(),
    )


def start_production():
    uvicorn.run(
        "main.main:app",
        reload=False,
        **_common_uvicorn_kwargs(),
    )


def start_single():
    uvicorn.run(
        "main.main:app",
        reload=False,
        **_common_uvicorn_kwargs(),
    )


def main():
    parser = argparse.ArgumentParser(description="Tea RAG service starter")
    parser.add_argument("--dev", "-d", action="store_true", help="Enable development mode")
    parser.add_argument("--prod", "-p", action="store_true", help="Enable production mode")
    parser.add_argument("--host", type=str, default=None, help=f"Host (default: {ServerConfig.HOST})")
    parser.add_argument("--port", type=int, default=None, help=f"Port (default: {ServerConfig.PORT})")
    parser.add_argument("--workers", type=int, default=None, help=f"Workers (default: {ServerConfig.WORKERS})")

    args = parser.parse_args()

    if args.host:
        os.environ["HOST"] = args.host
        ServerConfig.HOST = args.host
    if args.port:
        os.environ["PORT"] = str(args.port)
        ServerConfig.PORT = args.port
    if args.workers is not None:
        os.environ["WORKERS"] = str(args.workers)
        ServerConfig.WORKERS = args.workers

    ServerConfig.print_config()
    print(
        f"[advanced_rag] 启动命令时间: {datetime.now().isoformat()} "
        f"host={ServerConfig.HOST} port={ServerConfig.PORT} workers={ServerConfig.WORKERS}"
    )

    if args.dev:
        start_development()
    elif args.prod:
        start_production()
    else:
        start_single()


if __name__ == "__main__":
    main()
