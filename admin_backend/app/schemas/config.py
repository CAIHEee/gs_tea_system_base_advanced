from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime
from app.models.api_key import APIProvider


class APIKeyCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=100, description="密钥名称")
    provider: APIProvider = Field(..., description="提供商")
    api_key: str = Field(..., min_length=1, description="API密钥")


class APIKeyUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=100)
    api_key: Optional[str] = None
    is_active: Optional[bool] = None


class APIKeyResponse(BaseModel):
    id: int
    name: str
    provider: APIProvider
    masked_key: str
    is_active: bool
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class APIKeyTestRequest(BaseModel):
    test_query: str = Field(default="测试连接", description="测试查询内容")


class APIKeyTestResponse(BaseModel):
    success: bool
    message: str
    response_time_ms: Optional[int] = None


class ParameterConfig(BaseModel):
    vector_k: int = Field(default=8, ge=1, le=20)
    final_k: int = Field(default=5, ge=1, le=10)
    faq_exact_match_threshold: float = Field(default=0.80, ge=0, le=1)
    faq_fuzzy_match_threshold: float = Field(default=0.70, ge=0, le=1)
    rerank_top_k: int = Field(default=5, ge=1, le=10)
    rerank_score_threshold: float = Field(default=0.30, ge=0, le=1)
