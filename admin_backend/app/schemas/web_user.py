from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, Field


class WebUserCreate(BaseModel):
    username: Optional[str] = Field(None, max_length=50, description="用户名")
    phone: Optional[str] = Field(None, max_length=20, description="手机号")
    nickname: Optional[str] = Field(None, max_length=100, description="昵称")
    password: Optional[str] = Field(None, min_length=6, max_length=50, description="密码")


class WebUserUpdate(BaseModel):
    username: Optional[str] = Field(None, max_length=50, description="用户名")
    nickname: Optional[str] = Field(None, max_length=100, description="昵称")
    avatar_url: Optional[str] = Field(None, max_length=500, description="头像 URL")
    is_active: Optional[bool] = Field(None, description="是否启用")


class WebUserResponse(BaseModel):
    id: int
    username: Optional[str] = None
    phone: Optional[str] = None
    nickname: Optional[str] = None
    avatar_url: Optional[str] = None
    is_active: bool = True
    last_login: Optional[datetime] = None
    created_at: datetime
    session_count: int = 0

    class Config:
        from_attributes = True


class WebUserDetailResponse(WebUserResponse):
    openid: Optional[str] = None
    updated_at: Optional[datetime] = None
    message_count: int = 0


class WebUserStatisticsResponse(BaseModel):
    total_users: int
    active_users: int
    total_sessions: int
    total_messages: int
    today_new_users: int
    today_new_sessions: int


class UserSessionResponse(BaseModel):
    id: int
    session_id: str
    user_id: Optional[int] = None
    title: Optional[str] = None
    summary: Optional[str] = None
    source: Optional[str] = "web"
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


class SessionMessageResponse(BaseModel):
    id: int
    session_id: str
    request_id: Optional[str] = None
    sender: Optional[str] = None
    role: str
    message_index: int
    content: str
    content_type: Optional[str] = "text"
    strategy: Optional[str] = None
    sources: Optional[List[str]] = None
    response_time_ms: Optional[int] = None
    token_count: Optional[int] = None
    metadata: Optional[dict] = None
    created_at: datetime


class SessionDetailResponse(BaseModel):
    session: UserSessionResponse
    messages: List[SessionMessageResponse]
    total: int
    page: int
    page_size: int
