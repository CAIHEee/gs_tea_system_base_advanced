from pydantic import BaseModel, Field, field_validator
from typing import Optional
from datetime import datetime


class APIKeyCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=100, description="配置名称")
    provider: str = Field(..., description="提供商: tongyi/siliconflow")
    api_key: str = Field(..., min_length=1, max_length=500, description="API密钥")

    @field_validator('provider')
    @classmethod
    def validate_provider(cls, v):
        if v not in ['tongyi', 'siliconflow']:
            raise ValueError('提供商必须是 tongyi 或 siliconflow')
        return v


class APIKeyUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=100)
    api_key: Optional[str] = Field(None, min_length=1, max_length=500)
    is_active: Optional[bool] = None


class APIKeyResponse(BaseModel):
    id: int
    name: str
    provider: str
    is_active: bool
    created_at: datetime
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class APIKeyTestRequest(BaseModel):
    test_query: Optional[str] = Field(default="你好", max_length=200, description="测试查询内容")


class APIKeyTestResponse(BaseModel):
    success: bool
    message: str
    response_time_ms: Optional[int] = None
