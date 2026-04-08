import threading
import time
from collections import defaultdict
from datetime import datetime
from typing import Dict


class MonitoringRuntime:
    def __init__(self) -> None:
        self.started_at = time.time()
        self._lock = threading.RLock()
        self._request_total = 0
        self._error_total = 0
        self._slow_request_total = 0
        self._endpoint_stats: Dict[str, Dict[str, float]] = defaultdict(
            lambda: {
                "count": 0,
                "errors": 0,
                "slow": 0,
                "total_duration_ms": 0.0,
                "max_duration_ms": 0.0,
            }
        )
        self._dependency_status: Dict[str, Dict[str, object]] = {}

    def record_request(self, *, path: str, method: str, status_code: int, duration_ms: float, slow_threshold_ms: int) -> None:
        key = f"{method.upper()} {path}"
        with self._lock:
            self._request_total += 1
            endpoint = self._endpoint_stats[key]
            endpoint["count"] += 1
            endpoint["total_duration_ms"] += duration_ms
            endpoint["max_duration_ms"] = max(endpoint["max_duration_ms"], duration_ms)

            if status_code >= 400:
                self._error_total += 1
                endpoint["errors"] += 1

            if duration_ms >= slow_threshold_ms:
                self._slow_request_total += 1
                endpoint["slow"] += 1

    def update_dependency(self, name: str, *, status: str, latency_ms: float | None = None, error: str | None = None) -> None:
        with self._lock:
            self._dependency_status[name] = {
                "status": status,
                "latency_ms": latency_ms,
                "error": error,
                "checked_at": datetime.now().isoformat(),
            }

    def snapshot(self) -> Dict[str, object]:
        with self._lock:
            endpoints = []
            for name, stats in self._endpoint_stats.items():
                count = int(stats["count"])
                avg_duration = round((stats["total_duration_ms"] / count), 2) if count else 0.0
                endpoints.append(
                    {
                        "endpoint": name,
                        "count": count,
                        "errors": int(stats["errors"]),
                        "slow": int(stats["slow"]),
                        "avg_duration_ms": avg_duration,
                        "max_duration_ms": round(stats["max_duration_ms"], 2),
                    }
                )

            endpoints.sort(key=lambda item: (-item["count"], item["endpoint"]))
            return {
                "started_at": datetime.fromtimestamp(self.started_at).isoformat(),
                "uptime_seconds": round(time.time() - self.started_at, 2),
                "request_total": self._request_total,
                "error_total": self._error_total,
                "slow_request_total": self._slow_request_total,
                "top_endpoints": endpoints[:10],
                "dependencies": dict(self._dependency_status),
            }


monitoring_runtime = MonitoringRuntime()
