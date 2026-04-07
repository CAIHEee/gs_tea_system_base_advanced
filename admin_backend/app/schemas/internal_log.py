from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class InternalChatLogCreate(BaseModel):
    session_id: str = Field(..., min_length=1, max_length=64)
    request_id: Optional[str] = Field(default=None, max_length=64)
    sender: Optional[str] = Field(default=None, max_length=100)
    user_query: str = Field(..., min_length=1)
    ai_response: Optional[str] = None
    strategy: Optional[str] = Field(default=None, max_length=50)
    sources: Optional[List[str]] = None
    response_time_ms: Optional[int] = Field(default=None, ge=0)
    token_count: Optional[int] = Field(default=None, ge=0)
    user_id: Optional[int] = Field(default=None, ge=1)
    session_title: Optional[str] = Field(default=None, max_length=200)
    session_source: Optional[str] = Field(default="web", max_length=20)
    metadata: Optional[Dict[str, Any]] = None
