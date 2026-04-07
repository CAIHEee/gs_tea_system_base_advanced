import httpx
from fastapi import APIRouter, Depends

from app.config import settings
from app.dependencies import require_operator_or_admin
from app.models.user import User
from app.utils.code import Code
from app.utils.exceptions import AppException
from app.utils.response import success_response

router = APIRouter(prefix="/monitoring", tags=["monitoring"])


@router.get("/metrics")
def get_metrics(current_user: User = Depends(require_operator_or_admin)):
    try:
        with httpx.Client() as client:
            response = client.get(f"{settings.RAG_SERVICE_URL}/metrics", timeout=10)
            if response.status_code != 200:
                raise AppException("RAG service unavailable", Code.SERVICE_UNAVAILABLE)
            return success_response(response.json())
    except AppException:
        raise
    except Exception as exc:
        raise AppException("Failed to connect to RAG service", Code.SERVICE_UNAVAILABLE, {"error": str(exc)}) from exc


@router.get("/alerts")
def get_alerts(current_user: User = Depends(require_operator_or_admin)):
    try:
        with httpx.Client() as client:
            response = client.get(f"{settings.RAG_SERVICE_URL}/alerts", timeout=10)
            if response.status_code != 200:
                raise AppException("RAG service unavailable", Code.SERVICE_UNAVAILABLE)
            return success_response(response.json())
    except AppException:
        raise
    except Exception as exc:
        raise AppException("Failed to connect to RAG service", Code.SERVICE_UNAVAILABLE, {"error": str(exc)}) from exc


@router.get("/health")
def get_health(current_user: User = Depends(require_operator_or_admin)):
    result = {"admin_backend": "ok", "rag_service": "unknown"}
    try:
        with httpx.Client() as client:
            response = client.get(f"{settings.RAG_SERVICE_URL}/health", timeout=5)
            if response.status_code != 200:
                result["rag_service"] = "degraded"
                raise AppException("RAG health check failed", Code.SERVICE_UNAVAILABLE, result)
            result["rag_service"] = "ok"
            return success_response(result)
    except AppException:
        raise
    except Exception as exc:
        result["rag_service"] = "error"
        raise AppException("Failed to connect to RAG service", Code.SERVICE_UNAVAILABLE, result | {"error": str(exc)}) from exc
