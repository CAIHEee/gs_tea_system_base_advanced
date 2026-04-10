"""
Async load testing utility for the Advanced RAG service.

Examples:
    python advanced_rag/src/evaluation/load_test_runner.py --mode sync --levels 1,2,4,8
    python advanced_rag/src/evaluation/load_test_runner.py --mode stream --profile mixed --rotate-forwarded-for
    python advanced_rag/src/evaluation/load_test_runner.py --single-concurrency 16 --requests 64 --report-json report.json
"""

from __future__ import annotations

import argparse
import asyncio
import json
import math
import random
import statistics
import time
from collections import Counter
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

import httpx


DEFAULT_BASE_URL = "http://127.0.0.1:8000"
DEFAULT_TIMEOUT = 180.0
DEFAULT_COOLDOWN_SECONDS = 2.0

DEFAULT_QUERY_PROFILES: dict[str, list[str]] = {
    "faq": [
        "仓味",
        "涩口",
        "什么是绿茶",
        "什么是红茶",
        "普洱茶怎么保存",
        "白茶适合存放多久",
    ],
    "retrieval": [
        "绿茶适合用多少度的水冲泡",
        "乌龙茶和红茶在工艺上的主要区别是什么",
        "长期存放普洱茶时环境湿度应该如何控制",
        "不同茶类醒茶时有哪些注意事项",
        "后发酵茶常见异味应该如何判断和处理",
        "茶叶出现霉味和仓味时应该如何区分",
    ],
    "mixed": [
        "仓味",
        "涩口",
        "什么是绿茶",
        "普洱茶怎么保存",
        "绿茶适合用多少度的水冲泡",
        "乌龙茶和红茶在工艺上的主要区别是什么",
        "后发酵茶常见异味应该如何判断和处理",
        "白茶适合存放多久",
    ],
}


@dataclass
class RequestResult:
    index: int
    ok: bool
    status_code: int
    latency_ms: float
    ttfb_ms: Optional[float]
    response_bytes: int
    answer_chars: int
    strategy: Optional[str]
    query: str
    error_type: Optional[str]
    error_message: Optional[str]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Load test the Advanced RAG service.")
    parser.add_argument("--base-url", default=DEFAULT_BASE_URL, help="Base URL of the RAG service")
    parser.add_argument("--mode", choices=["sync", "stream"], default="sync", help="Endpoint mode to test")
    parser.add_argument(
        "--profile",
        choices=sorted(DEFAULT_QUERY_PROFILES.keys()),
        default="mixed",
        help="Built-in query workload profile",
    )
    parser.add_argument("--queries-file", type=str, default=None, help="Path to txt/json query file")
    parser.add_argument(
        "--levels",
        type=str,
        default="1,2,4,8,12,16,20,24,32,40",
        help="Comma separated concurrency ladder",
    )
    parser.add_argument("--single-concurrency", type=int, default=None, help="Run one concurrency only")
    parser.add_argument("--requests", type=int, default=32, help="Requests per level")
    parser.add_argument("--warmup", type=int, default=4, help="Warmup requests before each round")
    parser.add_argument("--cooldown-seconds", type=float, default=DEFAULT_COOLDOWN_SECONDS, help="Pause between levels")
    parser.add_argument("--timeout", type=float, default=DEFAULT_TIMEOUT, help="Per-request timeout in seconds")
    parser.add_argument(
        "--max-p95-ms",
        type=float,
        default=8000.0,
        help="Stable threshold for p95 latency in milliseconds",
    )
    parser.add_argument(
        "--min-success-rate",
        type=float,
        default=0.98,
        help="Stable threshold for request success rate",
    )
    parser.add_argument(
        "--rotate-forwarded-for",
        action="store_true",
        help="Rotate X-Forwarded-For to avoid IP rate limiting during capacity tests",
    )
    parser.add_argument(
        "--rotate-user-id",
        action="store_true",
        help="Rotate X-User-ID header to avoid user rate limiting during capacity tests",
    )
    parser.add_argument(
        "--reuse-session",
        action="store_true",
        help="Reuse a shared session_id instead of unique session per request",
    )
    parser.add_argument("--seed", type=int, default=42, help="Random seed")
    parser.add_argument("--report-json", type=str, default=None, help="Path to save full JSON report")
    parser.add_argument(
        "--stop-on-fail",
        action="store_true",
        help="Stop the ladder after the first unstable level",
    )
    return parser.parse_args()


def load_queries(args: argparse.Namespace) -> list[str]:
    if not args.queries_file:
        return list(DEFAULT_QUERY_PROFILES[args.profile])

    path = Path(args.queries_file)
    if not path.exists():
        raise FileNotFoundError(f"Query file not found: {path}")

    if path.suffix.lower() == ".json":
        data = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(data, list):
            queries = [str(item).strip() for item in data if str(item).strip()]
        else:
            raise ValueError("JSON query file must contain a list")
    else:
        queries = [line.strip() for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]

    if not queries:
        raise ValueError("No valid queries found")
    return queries


def parse_levels(args: argparse.Namespace) -> list[int]:
    if args.single_concurrency is not None:
        return [max(1, args.single_concurrency)]

    levels = []
    for raw in args.levels.split(","):
        raw = raw.strip()
        if not raw:
            continue
        level = int(raw)
        if level <= 0:
            raise ValueError("Concurrency levels must be positive")
        levels.append(level)

    if not levels:
        raise ValueError("At least one concurrency level is required")
    return levels


def percentile(values: list[float], p: float) -> Optional[float]:
    if not values:
        return None
    if len(values) == 1:
        return values[0]
    ordered = sorted(values)
    rank = (len(ordered) - 1) * (p / 100.0)
    lower = math.floor(rank)
    upper = math.ceil(rank)
    if lower == upper:
        return ordered[lower]
    weight = rank - lower
    return ordered[lower] + (ordered[upper] - ordered[lower]) * weight


def build_endpoint(base_url: str, mode: str) -> str:
    suffix = "/api/chat/ai" if mode == "sync" else "/api/chat/ai/stream"
    return base_url.rstrip("/") + suffix


def build_request_payload(query: str, mode: str, session_id: str) -> dict[str, Any]:
    return {
        "message": query,
        "session_id": session_id,
        "sender": "load_tester",
        "stream": mode == "stream",
    }


def build_headers(args: argparse.Namespace, index: int) -> dict[str, str]:
    headers = {"Content-Type": "application/json"}
    if args.rotate_forwarded_for:
        headers["X-Forwarded-For"] = f"10.0.{(index // 250) % 250}.{(index % 250) + 1}"
    if args.rotate_user_id:
        headers["X-User-ID"] = str(100000 + index)
    return headers


def make_session_id(level: int, index: int, reuse_session: bool) -> str:
    if reuse_session:
        return f"bench_level_{level}"
    return f"bench_level_{level}_req_{index}"


async def fetch_health(base_url: str, timeout: float) -> dict[str, Any]:
    async with httpx.AsyncClient(timeout=timeout) as client:
        response = await client.get(base_url.rstrip("/") + "/health")
        response.raise_for_status()
        return response.json()


async def issue_sync_request(
    client: httpx.AsyncClient,
    endpoint: str,
    payload: dict[str, Any],
    headers: dict[str, str],
    query: str,
    index: int,
) -> RequestResult:
    started = time.perf_counter()
    try:
        response = await client.post(endpoint, json=payload, headers=headers)
        elapsed_ms = (time.perf_counter() - started) * 1000.0
    except Exception as exc:
        return RequestResult(
            index=index,
            ok=False,
            status_code=0,
            latency_ms=(time.perf_counter() - started) * 1000.0,
            ttfb_ms=None,
            response_bytes=0,
            answer_chars=0,
            strategy=None,
            query=query,
            error_type="request_exception",
            error_message=str(exc),
        )

    response_bytes = len(response.content or b"")
    strategy = None
    answer_chars = 0
    ok = response.status_code == 200
    error_type = None
    error_message = None

    if response.status_code == 429:
        error_type = "http_429"
    elif response.status_code >= 500:
        error_type = f"http_{response.status_code}"

    if response.headers.get("content-type", "").startswith("application/json"):
        try:
            data = response.json()
        except Exception as exc:
            ok = False
            error_type = "invalid_json"
            error_message = str(exc)
            data = {}

        strategy = data.get("strategy")
        answer = data.get("answer", "")
        answer_chars = len(answer)
        if not data.get("success", False):
            ok = False
            error_type = error_type or "api_error"
            error_message = data.get("error") or data.get("detail")
    else:
        ok = False
        error_type = error_type or "unexpected_content_type"
        error_message = response.headers.get("content-type", "")

    return RequestResult(
        index=index,
        ok=ok,
        status_code=response.status_code,
        latency_ms=elapsed_ms,
        ttfb_ms=None,
        response_bytes=response_bytes,
        answer_chars=answer_chars,
        strategy=strategy,
        query=query,
        error_type=error_type,
        error_message=error_message,
    )


async def issue_stream_request(
    client: httpx.AsyncClient,
    endpoint: str,
    payload: dict[str, Any],
    headers: dict[str, str],
    query: str,
    index: int,
) -> RequestResult:
    started = time.perf_counter()
    first_byte_ms: Optional[float] = None
    chunks: list[str] = []

    try:
        async with client.stream("POST", endpoint, json=payload, headers=headers) as response:
            async for chunk in response.aiter_text():
                if chunk and first_byte_ms is None:
                    first_byte_ms = (time.perf_counter() - started) * 1000.0
                if chunk:
                    chunks.append(chunk)
            elapsed_ms = (time.perf_counter() - started) * 1000.0
            body = "".join(chunks)
            response_bytes = len(body.encode("utf-8", errors="ignore"))
            answer_chars = len(body)
            ok = response.status_code == 200 and "[错误]" not in body
            error_type = None
            error_message = None
            if response.status_code == 429:
                error_type = "http_429"
            elif response.status_code >= 500:
                error_type = f"http_{response.status_code}"
            elif "[错误]" in body:
                error_type = "stream_marker_error"
                error_message = body[-300:]
            return RequestResult(
                index=index,
                ok=ok,
                status_code=response.status_code,
                latency_ms=elapsed_ms,
                ttfb_ms=first_byte_ms,
                response_bytes=response_bytes,
                answer_chars=answer_chars,
                strategy=None,
                query=query,
                error_type=error_type,
                error_message=error_message,
            )
    except Exception as exc:
        return RequestResult(
            index=index,
            ok=False,
            status_code=0,
            latency_ms=(time.perf_counter() - started) * 1000.0,
            ttfb_ms=first_byte_ms,
            response_bytes=0,
            answer_chars=0,
            strategy=None,
            query=query,
            error_type="request_exception",
            error_message=str(exc),
        )


async def run_round(
    *,
    args: argparse.Namespace,
    queries: list[str],
    concurrency: int,
    request_count: int,
) -> tuple[list[RequestResult], float]:
    endpoint = build_endpoint(args.base_url, args.mode)
    limits = httpx.Limits(max_connections=max(concurrency * 2, 100), max_keepalive_connections=max(concurrency, 20))
    timeout = httpx.Timeout(args.timeout)
    results: list[RequestResult] = []
    queue: asyncio.Queue[tuple[int, str]] = asyncio.Queue()

    query_cycle = (queries * ((request_count // len(queries)) + 1))[:request_count]
    random.shuffle(query_cycle)
    for index, query in enumerate(query_cycle):
        queue.put_nowait((index, query))

    async with httpx.AsyncClient(timeout=timeout, limits=limits) as client:
        async def worker() -> None:
            while True:
                try:
                    index, query = queue.get_nowait()
                except asyncio.QueueEmpty:
                    return

                session_id = make_session_id(concurrency, index, args.reuse_session)
                payload = build_request_payload(query=query, mode=args.mode, session_id=session_id)
                headers = build_headers(args, index)

                if args.mode == "sync":
                    result = await issue_sync_request(client, endpoint, payload, headers, query, index)
                else:
                    result = await issue_stream_request(client, endpoint, payload, headers, query, index)

                results.append(result)
                queue.task_done()

        started = time.perf_counter()
        await asyncio.gather(*(worker() for _ in range(concurrency)))
        total_wall_time = time.perf_counter() - started

    results.sort(key=lambda item: item.index)
    return results, total_wall_time


def summarise_round(
    *,
    results: list[RequestResult],
    wall_time_s: float,
    concurrency: int,
    args: argparse.Namespace,
) -> dict[str, Any]:
    latencies = [item.latency_ms for item in results]
    ttfb_values = [item.ttfb_ms for item in results if item.ttfb_ms is not None]
    success_count = sum(1 for item in results if item.ok)
    status_counter = Counter(str(item.status_code) for item in results)
    error_counter = Counter(item.error_type for item in results if item.error_type)
    strategy_counter = Counter(item.strategy for item in results if item.strategy)
    answer_chars_total = sum(item.answer_chars for item in results)
    response_bytes_total = sum(item.response_bytes for item in results)

    success_rate = success_count / len(results) if results else 0.0
    throughput_rps = (len(results) / wall_time_s) if wall_time_s > 0 else 0.0
    p95 = percentile(latencies, 95)
    rate_limited = sum(1 for item in results if item.status_code == 429)

    stable = (
        success_rate >= args.min_success_rate
        and (p95 is not None and p95 <= args.max_p95_ms)
        and rate_limited == 0
    )

    sample_errors = []
    for item in results:
        if item.ok:
            continue
        sample_errors.append(
            {
                "index": item.index,
                "status_code": item.status_code,
                "error_type": item.error_type,
                "error_message": item.error_message,
                "query": item.query,
            }
        )
        if len(sample_errors) >= 5:
            break

    return {
        "concurrency": concurrency,
        "requests": len(results),
        "wall_time_s": round(wall_time_s, 3),
        "throughput_rps": round(throughput_rps, 3),
        "success_count": success_count,
        "success_rate": round(success_rate, 4),
        "rate_limited_count": rate_limited,
        "stable": stable,
        "latency_ms": {
            "min": round(min(latencies), 3) if latencies else None,
            "mean": round(statistics.fmean(latencies), 3) if latencies else None,
            "p50": round(percentile(latencies, 50), 3) if latencies else None,
            "p90": round(percentile(latencies, 90), 3) if latencies else None,
            "p95": round(p95, 3) if p95 is not None else None,
            "p99": round(percentile(latencies, 99), 3) if latencies else None,
            "max": round(max(latencies), 3) if latencies else None,
        },
        "ttfb_ms": {
            "p50": round(percentile(ttfb_values, 50), 3) if ttfb_values else None,
            "p95": round(percentile(ttfb_values, 95), 3) if ttfb_values else None,
        },
        "http_statuses": dict(status_counter),
        "error_types": dict(error_counter),
        "strategies": dict(strategy_counter),
        "response_bytes_total": response_bytes_total,
        "answer_chars_total": answer_chars_total,
        "sample_errors": sample_errors,
    }


def print_round_summary(summary: dict[str, Any]) -> None:
    latency = summary["latency_ms"]
    ttfb = summary["ttfb_ms"]
    print(
        "[level] "
        f"c={summary['concurrency']:>3} "
        f"req={summary['requests']:>4} "
        f"ok={summary['success_count']:>4} "
        f"success={summary['success_rate'] * 100:>6.2f}% "
        f"p95={latency['p95']}ms "
        f"p99={latency['p99']}ms "
        f"rps={summary['throughput_rps']} "
        f"429={summary['rate_limited_count']} "
        f"ttfb_p95={ttfb['p95']} "
        f"stable={summary['stable']}"
    )


async def warmup(args: argparse.Namespace, queries: list[str]) -> None:
    if args.warmup <= 0:
        return
    print(f"[warmup] sending {args.warmup} warmup requests")
    await run_round(args=args, queries=queries, concurrency=min(2, max(1, args.warmup)), request_count=args.warmup)


async def main_async() -> dict[str, Any]:
    args = parse_args()
    random.seed(args.seed)

    queries = load_queries(args)
    levels = parse_levels(args)

    print(f"[config] base_url={args.base_url} mode={args.mode} profile={args.profile} levels={levels}")
    print(
        "[config] "
        f"requests_per_level={args.requests} "
        f"warmup={args.warmup} "
        f"rotate_forwarded_for={args.rotate_forwarded_for} "
        f"rotate_user_id={args.rotate_user_id}"
    )

    pre_health = await fetch_health(args.base_url, min(args.timeout, 15.0))
    print(f"[health] before={pre_health}")
    await warmup(args, queries)

    summaries: list[dict[str, Any]] = []
    best_stable: Optional[dict[str, Any]] = None

    for position, concurrency in enumerate(levels):
        if position > 0 and args.cooldown_seconds > 0:
            await asyncio.sleep(args.cooldown_seconds)

        results, wall_time_s = await run_round(
            args=args,
            queries=queries,
            concurrency=concurrency,
            request_count=args.requests,
        )
        summary = summarise_round(results=results, wall_time_s=wall_time_s, concurrency=concurrency, args=args)
        summaries.append(summary)
        if summary["stable"]:
            best_stable = summary
        print_round_summary(summary)

        if args.stop_on_fail and not summary["stable"]:
            break

    post_health = await fetch_health(args.base_url, min(args.timeout, 15.0))
    print(f"[health] after={post_health}")

    report = {
        "timestamp": datetime.now().isoformat(),
        "base_url": args.base_url,
        "mode": args.mode,
        "profile": args.profile,
        "queries_count": len(queries),
        "queries_preview": queries[: min(5, len(queries))],
        "settings": {
            "levels": levels,
            "requests": args.requests,
            "warmup": args.warmup,
            "timeout": args.timeout,
            "max_p95_ms": args.max_p95_ms,
            "min_success_rate": args.min_success_rate,
            "rotate_forwarded_for": args.rotate_forwarded_for,
            "rotate_user_id": args.rotate_user_id,
            "reuse_session": args.reuse_session,
            "cooldown_seconds": args.cooldown_seconds,
        },
        "health_before": pre_health,
        "health_after": post_health,
        "best_stable": best_stable,
        "rounds": summaries,
    }

    if args.report_json:
        output_path = Path(args.report_json)
    else:
        output_dir = Path(__file__).resolve().parent / "reports"
        output_dir.mkdir(parents=True, exist_ok=True)
        output_path = output_dir / f"load_test_{args.mode}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    output_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[report] saved={output_path}")

    if best_stable is not None:
        print(
            "[result] "
            f"best_stable_concurrency={best_stable['concurrency']} "
            f"p95={best_stable['latency_ms']['p95']}ms "
            f"success={best_stable['success_rate'] * 100:.2f}% "
            f"rps={best_stable['throughput_rps']}"
        )
    else:
        print("[result] no stable concurrency level met the configured thresholds")

    return report


def main() -> None:
    asyncio.run(main_async())


if __name__ == "__main__":
    main()
