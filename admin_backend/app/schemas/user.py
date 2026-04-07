from pydantic import BaseModel, Field, field_validator
from typing import Optional
from datetime import datetime


class UserBase(BaseModel):
    username: str = Field(..., min_length=3, max_length=50, description="用户名")


class UserCreate(UserBase):
    password: str = Field(..., min_length=8, max_length=100, description="密码")
    role: str = Field(default="operator", description="角色: admin/operator")

    @field_validator('role')
    @classmethod
    def validate_role(cls, v):
        if v not in ['admin', 'operator']:
            raise ValueError('角色必须是 admin 或 operator')
        return v


class UserUpdate(BaseModel):
    username: Optional[str] = Field(None, min_length=3, max_length=50)
    password: Optional[str] = Field(None, min_length=8, max_length=100)
    role: Optional[str] = Field(None, description="角色: admin/operator")
    is_active: Optional[bool] = None

    @field_validator('role')
    @classmethod
    def validate_role(cls, v):
        if v is not None and v not in ['admin', 'operator']:
            raise ValueError('角色必须是 admin 或 operator')
        return v


class UserResponse(UserBase):
    id: int
    role: str
    is_active: bool
    created_at: datetime
    updated_at: Optional[datetime] = None
    last_login: Optional[datetime] = None

    class Config:
        from_attributes = True


class UserListResponse(UserBase):
    id: int
    role: str
    is_active: bool
    created_at: datetime
    last_login: Optional[datetime] = None

    class Config:
        from_attributes = True
