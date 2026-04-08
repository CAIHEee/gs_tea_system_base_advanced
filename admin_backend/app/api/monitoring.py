import time

import httpx
from fastapi import APIRouter, Depends

from app.config import settings
from app.dependencies import require_operator_or_admin
from app.models.user import User
from app.monitoring_runtime import monitoring_runtime
from app.utils.code import Code
from app.utils.exceptions import AppException
from app.utils.response import success_response

router = APIRouter(prefix="/monitoring", tags=["monitoring"])


def _probe_rag(path: str, *, timeout: float):
    started_at = time.perf_counter()
    try:
        with httpx.Client(timeout=timeout) as client:
            response = client.get(f"{settings.RAG_SERVICE_URL}{path}")
        latency_ms = (time.perf_counter() - started_at) * 1000
        if response.status_code != 200:
            monitoring_runtime.update_dependency(
                "rag_service",
                status="degraded",
                latency_ms=latency_ms,
                error=f"status={response.status_code}",
            )
            raise AppException("RAG service unavailable", Code.SERVICE_UNAVAILABLE)

        monitoring_runtime.update_dependency("rag_service", status="ok", latency_ms=latency_ms)
        return response.json(), latency_ms
    except AppException:
        raise
    except Exception as exc:
        latency_ms = (time.perf_counter() - started_at) * 1000
        monitoring_runtime.update_dependency(
            "rag_service",
            status="error",
            latency_ms=latency_ms,
            error=str(exc),
        )
        raise AppException("Failed to connect to RAG service", Code.SERVICE_UNAVAILABLE, {"error": str(exc)}) from exc


@router.get("/metrics")
def get_metrics(current_user: User = Depends(require_operator_or_admin)):
    rag_metrics, rag_latency_ms = _probe_rag("/metrics", timeout=10)
    admin_metrics = monitoring_runtime.snapshot()
    return success_response(
        {
            "admin_backend": admin_metrics,
            "rag_service": rag_metrics,
            "rag_latency_ms": round(rag_latency_ms, 2),
        }
    )


@router.get("/alerts")
def get_alerts(current_user: User = Depends(require_operator_or_admin)):
    rag_alerts, rag_latency_ms = _probe_rag("/alerts", timeout=10)
    admin_metrics = monitoring_runtime.snapshot()
    alerts = []
    if admin_metrics["slow_request_total"]:
        alerts.append(
            {
                "source": "admin_backend",
                "level": "warning",
                "message": "Slow requests have been observed on admin backend",
                "value": admin_metrics["slow_request_total"],
            }
        )
    if admin_metrics["error_total"]:
        alerts.append(
            {
                "source": "admin_backend",
                "level": "warning",
                "message": "Admin backend has recorded request errors",
                "value": admin_metrics["error_total"],
            }
        )
    return success_response(
        {
            "admin_backend": alerts,
            "rag_service": rag_alerts,
            "rag_latency_ms": round(rag_latency_ms, 2),
        }
    )


@router.get("/health")
def get_health(current_user: User = Depends(require_operator_or_admin)):
    admin_metrics = monitoring_runtime.snapshot()
    rag_payload, rag_latency_ms = _probe_rag("/health", timeout=5)
    return success_response(
        {
            "admin_backend": {
                "status": "ok",
                "uptime_seconds": admin_metrics["uptime_seconds"],
                "request_total": admin_metrics["request_total"],
                "error_total": admin_metrics["error_total"],
                "slow_request_total": admin_metrics["slow_request_total"],
            },
            "rag_service": rag_payload,
            "rag_latency_ms": round(rag_latency_ms, 2),
            "dependencies": admin_metrics["dependencies"],
        }
    )
