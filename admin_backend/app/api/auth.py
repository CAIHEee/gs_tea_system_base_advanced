from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import get_current_user
from app.models.user import User
from app.schemas.auth import (
    ChangePasswordRequest,
    CurrentUserResponse,
    LoginRequest,
    LoginResponse,
    RefreshTokenRequest,
    RefreshTokenResponse,
)
from app.services.auth_service import AuthService
from app.utils.code import Message
from app.utils.response import ResponseModel, success_response

router = APIRouter(prefix="/auth", tags=["认证"])


@router.post("/login", response_model=ResponseModel[LoginResponse])
def login(login_data: LoginRequest, db: Session = Depends(get_db)):
    result = AuthService.login(db, login_data)
    return success_response(result, Message.LOGIN_SUCCESS)


@router.post("/refresh", response_model=ResponseModel[RefreshTokenResponse])
def refresh_token(data: RefreshTokenRequest, db: Session = Depends(get_db)):
    result = AuthService.refresh_token(db, data.refresh_token)
    return success_response(result, "刷新令牌成功")


@router.post("/logout", response_model=ResponseModel)
def logout(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    AuthService.logout(db, current_user)
    return success_response(message=Message.LOGOUT_SUCCESS)


@router.get("/me", response_model=ResponseModel[CurrentUserResponse])
def get_current_user_info(current_user: User = Depends(get_current_user)):
    return success_response(
        CurrentUserResponse(
            id=current_user.id,
            username=current_user.username,
            role=current_user.role,
            is_active=current_user.is_active,
            last_login=current_user.last_login,
        )
    )


@router.put("/password", response_model=ResponseModel)
def change_password(
    data: ChangePasswordRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    AuthService.change_password(db, current_user, data)
    return success_response(message=Message.PASSWORD_CHANGED)
