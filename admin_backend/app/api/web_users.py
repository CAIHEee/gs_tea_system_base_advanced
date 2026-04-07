from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import require_admin, require_operator_or_admin
from app.models.user import User
from app.schemas.web_user import (
    SessionDetailResponse,
    UserSessionResponse,
    WebUserCreate,
    WebUserDetailResponse,
    WebUserResponse,
    WebUserStatisticsResponse,
    WebUserUpdate,
)
from app.services.web_user_service import WebUserService
from app.utils.response import PaginatedResponse, ResponseModel, paginated_response, success_response

router = APIRouter(prefix="/web-users", tags=["web-users"])


@router.get("", response_model=PaginatedResponse[WebUserResponse], summary="Get web user list")
def get_web_user_list(
    page: int = Query(default=1, ge=1, description="page"),
    page_size: int = Query(default=20, ge=1, le=100, description="page size"),
    keyword: Optional[str] = Query(default=None, description="search keyword"),
    is_active: Optional[bool] = Query(default=None, description="active status"),
    current_user: User = Depends(require_operator_or_admin),
    db: Session = Depends(get_db),
):
    users, total = WebUserService.get_user_list(
        db=db,
        page=page,
        page_size=page_size,
        keyword=keyword,
        is_active=is_active,
    )
    return paginated_response([WebUserResponse(**user) for user in users], total, page, page_size)


@router.get("/statistics", response_model=ResponseModel[WebUserStatisticsResponse], summary="Get statistics")
def get_web_user_statistics(
    current_user: User = Depends(require_operator_or_admin),
    db: Session = Depends(get_db),
):
    return success_response(WebUserStatisticsResponse(**WebUserService.get_statistics(db)))


@router.get("/{user_id}", response_model=ResponseModel[WebUserDetailResponse], summary="Get web user detail")
def get_web_user_detail(
    user_id: int,
    current_user: User = Depends(require_operator_or_admin),
    db: Session = Depends(get_db),
):
    return success_response(WebUserDetailResponse(**WebUserService.get_user_detail(db, user_id)))


@router.post("", response_model=ResponseModel[WebUserResponse], summary="Create web user")
def create_web_user(
    data: WebUserCreate,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    user = WebUserService.create_user(
        db=db,
        username=data.username,
        phone=data.phone,
        nickname=data.nickname,
        password=data.password,
    )
    return success_response(
        WebUserResponse(
            id=user.id,
            username=user.username,
            phone=user.phone,
            nickname=user.nickname,
            avatar_url=user.avatar_url,
            is_active=bool(user.is_active),
            last_login=user.last_login,
            created_at=user.created_at,
            session_count=0,
        ),
        "User created successfully",
    )


@router.put("/{user_id}", response_model=ResponseModel[WebUserResponse], summary="Update web user")
def update_web_user(
    user_id: int,
    data: WebUserUpdate,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    user = WebUserService.update_user(
        db=db,
        user_id=user_id,
        username=data.username,
        nickname=data.nickname,
        avatar_url=data.avatar_url,
        is_active=data.is_active,
    )
    return success_response(
        WebUserResponse(
            id=user.id,
            username=user.username,
            phone=user.phone,
            nickname=user.nickname,
            avatar_url=user.avatar_url,
            is_active=bool(user.is_active),
            last_login=user.last_login,
            created_at=user.created_at,
            session_count=0,
        ),
        "User updated successfully",
    )


@router.delete("/{user_id}", response_model=ResponseModel, summary="Delete web user")
def delete_web_user(
    user_id: int,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    WebUserService.delete_user(db, user_id)
    return success_response(message="User deleted successfully")


@router.get(
    "/{user_id}/sessions",
    response_model=PaginatedResponse[UserSessionResponse],
    summary="Get session list",
)
def get_user_sessions(
    user_id: int,
    page: int = Query(default=1, ge=1, description="page"),
    page_size: int = Query(default=20, ge=1, le=100, description="page size"),
    include_archived: bool = Query(default=False, description="include archived sessions"),
    current_user: User = Depends(require_operator_or_admin),
    db: Session = Depends(get_db),
):
    sessions, total = WebUserService.get_user_sessions(
        db=db,
        user_id=user_id,
        page=page,
        page_size=page_size,
        include_archived=include_archived,
    )
    return paginated_response([UserSessionResponse(**session) for session in sessions], total, page, page_size)


@router.get("/sessions/{session_id}", response_model=ResponseModel[SessionDetailResponse], summary="Get session detail")
def get_session_detail(
    session_id: str,
    page: int = Query(default=1, ge=1, description="page"),
    page_size: int = Query(default=50, ge=1, le=200, description="page size"),
    current_user: User = Depends(require_operator_or_admin),
    db: Session = Depends(get_db),
):
    return success_response(SessionDetailResponse(**WebUserService.get_session_messages(db, session_id, page, page_size)))
