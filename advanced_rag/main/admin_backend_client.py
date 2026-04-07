import os
from typing import Any, Dict, List, Optional

import requests


class AdminBackendClient:
    @staticmethod
    def _base_url() -> str:
        return os.getenv("ADMIN_BACKEND_URL", "http://localhost:8001").rstrip("/")

    @staticmethod
    def _headers() -> Dict[str, str]:
        return {
            "X-Internal-Token": os.getenv("INTERNAL_API_TOKEN", ""),
            "Content-Type": "application/json",
        }

    @classmethod
    def sync_chat_log(
        cls,
        *,
        session_id: str,
        request_id: Optional[str],
        sender: Optional[str],
        user_query: str,
        ai_response: str,
        strategy: Optional[str],
        sources: Optional[List[str]],
        response_time_ms: Optional[int],
        token_count: Optional[int] = None,
        user_id: Optional[int] = None,
        session_title: Optional[str] = None,
        session_source: str = "web",
        metadata: Optional[Dict[str, Any]] = None,
    ) -> bool:
        payload: Dict[str, Any] = {
            "session_id": session_id,
            "request_id": request_id,
            "sender": sender,
            "user_query": user_query,
            "ai_response": ai_response,
            "strategy": strategy,
            "sources": sources or [],
            "response_time_ms": response_time_ms,
            "token_count": token_count,
            "user_id": user_id,
            "session_title": session_title,
            "session_source": session_source,
            "metadata": metadata or {},
        }

        try:
            response = requests.post(
                f"{cls._base_url()}/api/internal/rag/logs",
                headers=cls._headers(),
                json=payload,
                timeout=10,
            )
            return response.status_code == 200
        except Exception:
            return False

    @classmethod
    def get_session_history(cls, session_id: str, limit: int = 6) -> List[Dict[str, str]]:
        try:
            response = requests.get(
                f"{cls._base_url()}/api/internal/rag/logs/sessions/{session_id}/history",
                headers={"X-Internal-Token": os.getenv("INTERNAL_API_TOKEN", "")},
                params={"limit": limit},
                timeout=10,
            )
            if response.status_code != 200:
                return []

            payload = response.json()
            data = payload.get("data") or {}
            return data.get("history") or []
        except Exception:
            return []
