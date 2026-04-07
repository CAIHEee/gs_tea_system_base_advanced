from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from app.database import get_db
from app.models.user import User
from app.schemas.user import UserCreate, UserUpdate, UserResponse, UserListResponse
from app.services.user_service import UserService
from app.utils.response import success_response, paginated_response, PaginatedResponse, ResponseModel
from app.dependencies import get_current_user, require_admin

router = APIRouter(prefix="/users", tags=["用户管理"])


@router.get(
    "",
    response_model=PaginatedResponse[UserListResponse],
    summary="获取用户列表",
    description="分页获取系统用户列表，需要管理员权限"
)
def get_users(
    page: int = Query(default=1, ge=1, description="页码"),
    page_size: int = Query(default=20, ge=1, le=100, description="每页数量"),
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db)
):
    skip = (page - 1) * page_size
    users, total = UserService.get_list(db, skip=skip, limit=page_size)
    user_list = [UserListResponse.model_validate(u) for u in users]
    return paginated_response(user_list, total, page, page_size)


@router.post(
    "",
    response_model=ResponseModel[UserResponse],
    summary="创建用户",
    description="创建新的系统用户，需要管理员权限"
)
def create_user(
    user_data: UserCreate,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db)
):
    user = UserService.create(db, user_data)
    return success_response(UserResponse.model_validate(user), "用户创建成功")


@router.get(
    "/{user_id}",
    response_model=ResponseModel[UserResponse],
    summary="获取用户详情",
    description="根据ID获取用户详细信息，需要管理员权限"
)
def get_user(
    user_id: int,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db)
):
    user = UserService.get_by_id(db, user_id)
    if not user:
        from app.utils.exceptions import NotFoundException
        raise NotFoundException("用户不存在")
    return success_response(UserResponse.model_validate(user))


@router.put(
    "/{user_id}",
    response_model=ResponseModel[UserResponse],
    summary="更新用户信息",
    description="更新指定用户的信息，需要管理员权限"
)
def update_user(
    user_id: int,
    user_data: UserUpdate,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db)
):
    user = UserService.update(db, user_id, user_data)
    return success_response(UserResponse.model_validate(user), "用户更新成功")


@router.delete(
    "/{user_id}",
    response_model=ResponseModel,
    summary="删除用户",
    description="删除指定用户，需要管理员权限，不能删除自己"
)
def delete_user(
    user_id: int,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db)
):
    if user_id == current_user.id:
        from app.utils.exceptions import ValidationException
        raise ValidationException("不能删除自己")
    UserService.delete(db, user_id)
    return success_response(message="用户删除成功")
