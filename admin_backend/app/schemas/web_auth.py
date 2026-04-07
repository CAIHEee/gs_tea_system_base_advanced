from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


class WebRegisterRequest(BaseModel):
    username: Optional[str] = Field(default=None, max_length=50)
    phone: Optional[str] = Field(default=None, max_length=20)
    nickname: Optional[str] = Field(default=None, max_length=100)
    password: str = Field(..., min_length=6, max_length=100)


class WebLoginRequest(BaseModel):
    account: str = Field(..., min_length=1, max_length=100)
    password: str = Field(..., min_length=1, max_length=100)


class WebTokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int
    user_id: int
    username: Optional[str] = None
    nickname: Optional[str] = None
    avatar_url: Optional[str] = None


class WebCurrentUserResponse(BaseModel):
    id: int
    username: Optional[str] = None
    phone: Optional[str] = None
    nickname: Optional[str] = None
    avatar_url: Optional[str] = None
    is_active: bool
    last_login: Optional[datetime] = None

    class Config:
        from_attributes = True


class ClaimSessionsRequest(BaseModel):
    session_ids: list[str] = Field(default_factory=list, max_length=100)
