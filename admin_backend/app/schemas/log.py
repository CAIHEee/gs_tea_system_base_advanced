from pydantic import BaseModel, Field
from typing import Optional, List, Any
from datetime import datetime


class LogQueryParams(BaseModel):
    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=20, ge=1, le=100)
    sender: Optional[str] = None
    strategy: Optional[str] = None
    start_date: Optional[datetime] = None
    end_date: Optional[datetime] = None
    keyword: Optional[str] = None


class ChatLogResponse(BaseModel):
    id: int
    session_id: str
    user_id: Optional[int] = None
    request_id: Optional[str] = None
    user_query: str
    ai_response: Optional[str] = None
    strategy: Optional[str] = None
    sources: Optional[List[str]] = None
    sender: Optional[str] = None
    response_time_ms: Optional[int] = None
    token_count: Optional[int] = None
    error_message: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True


class LogStatsResponse(BaseModel):
    total_count: int
    today_count: int
    strategy_distribution: dict
    avg_response_time_ms: Optional[float] = None
