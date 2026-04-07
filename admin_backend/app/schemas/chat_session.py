from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class ChatSessionCreate(BaseModel):
    user_id: Optional[int] = Field(default=None, ge=1)
    session_id: Optional[str] = Field(default=None, max_length=64)
    title: Optional[str] = Field(default=None, max_length=200)
    source: str = Field(default="web", max_length=20)


class ChatSessionUpdate(BaseModel):
    title: Optional[str] = Field(default=None, max_length=200)
    summary: Optional[str] = Field(default=None, max_length=1000)
    is_archived: Optional[bool] = None
    pinned: Optional[bool] = None


class SessionMessageItem(BaseModel):
    id: int
    session_id: str
    request_id: Optional[str] = None
    sender: Optional[str] = None
    role: str
    message_index: int
    content: str
    content_type: str = "text"
    strategy: Optional[str] = None
    sources: Optional[List[str]] = None
    response_time_ms: Optional[int] = None
    token_count: Optional[int] = None
    metadata: Optional[Dict[str, Any]] = None
    created_at: datetime

    class Config:
        from_attributes = True


class ChatSessionResponse(BaseModel):
    id: int
    session_id: str
    user_id: Optional[int] = None
    title: Optional[str] = None
    summary: Optional[str] = None
    source: str = "web"
    message_count: int = 0
    turn_count: int = 0
    last_message_at: Optional[datetime] = None
    last_user_message: Optional[str] = None
    last_ai_message: Optional[str] = None
    pinned_at: Optional[datetime] = None
    is_archived: bool = False
    is_deleted: bool = False
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class ChatSessionDetailResponse(BaseModel):
    session: ChatSessionResponse
    messages: List[SessionMessageItem]
    total: int
    page: int
    page_size: int


class SessionHistoryResponse(BaseModel):
    session_id: str
    history: List[Dict[str, str]]
