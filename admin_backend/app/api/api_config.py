from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import require_admin, require_operator_or_admin
from app.models.user import User
from app.schemas.api_key import APIKeyCreate, APIKeyResponse, APIKeyTestRequest, APIKeyTestResponse, APIKeyUpdate
from app.services.api_key_service import APIKeyService
from app.utils.response import PaginatedResponse, ResponseModel, paginated_response, success_response

router = APIRouter(prefix="/api-config", tags=["API配置管理"])


@router.get("", response_model=PaginatedResponse[APIKeyResponse], summary="获取 API 配置列表")
def get_api_key_list(
    page: int = Query(default=1, ge=1, description="页码"),
    page_size: int = Query(default=20, ge=1, le=100, description="每页数量"),
    provider: Optional[str] = Query(default=None, description="提供商筛选"),
    is_active: Optional[bool] = Query(default=None, description="状态筛选"),
    current_user: User = Depends(require_operator_or_admin),
    db: Session = Depends(get_db),
):
    keys, total = APIKeyService.get_key_list(
        db=db,
        page=page,
        page_size=page_size,
        provider=provider,
        is_active=is_active,
    )
    return paginated_response([APIKeyResponse(**key) for key in keys], total, page, page_size)


@router.get("/{key_id}", response_model=ResponseModel[APIKeyResponse], summary="获取 API 配置详情")
def get_api_key_detail(
    key_id: int,
    current_user: User = Depends(require_operator_or_admin),
    db: Session = Depends(get_db),
):
    return success_response(APIKeyResponse(**APIKeyService.get_key_detail(db, key_id)))


@router.post("", response_model=ResponseModel[APIKeyResponse], summary="创建 API 配置")
def create_api_key(
    data: APIKeyCreate,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    key = APIKeyService.create_key(db=db, name=data.name, provider=data.provider, api_key=data.api_key)
    return success_response(APIKeyResponse.model_validate(key), "API 配置创建成功")


@router.put("/{key_id}", response_model=ResponseModel[APIKeyResponse], summary="更新 API 配置")
def update_api_key(
    key_id: int,
    data: APIKeyUpdate,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    key = APIKeyService.update_key(
        db=db,
        key_id=key_id,
        name=data.name,
        api_key=data.api_key,
        is_active=data.is_active,
    )
    return success_response(APIKeyResponse.model_validate(key), "API 配置更新成功")


@router.delete("/{key_id}", response_model=ResponseModel, summary="删除 API 配置")
def delete_api_key(
    key_id: int,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    APIKeyService.delete_key(db, key_id)
    return success_response(message="API 配置删除成功")


@router.post("/{key_id}/test", response_model=ResponseModel[APIKeyTestResponse], summary="测试 API 配置")
def test_api_key(
    key_id: int,
    data: APIKeyTestRequest,
    current_user: User = Depends(require_operator_or_admin),
    db: Session = Depends(get_db),
):
    result = APIKeyService.test_key(db=db, key_id=key_id, test_query=data.test_query)
    return success_response(APIKeyTestResponse(**result), "API 测试完成")
