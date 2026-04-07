from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas.web_auth import WebCurrentUserResponse, WebLoginRequest, WebRegisterRequest, WebTokenResponse
from app.services.web_auth_service import WebAuthService
from app.utils.response import ResponseModel, success_response
from app.web_dependencies import get_current_web_user

router = APIRouter(prefix="/web-auth", tags=["web-auth"])


@router.post("/register", response_model=ResponseModel[WebCurrentUserResponse], summary="Register web user")
def register_web_user(data: WebRegisterRequest, db: Session = Depends(get_db)):
    user = WebAuthService.register(db, data)
    return success_response(WebCurrentUserResponse.model_validate(user), "注册成功")


@router.post("/login", response_model=ResponseModel[WebTokenResponse], summary="Login web user")
def login_web_user(data: WebLoginRequest, db: Session = Depends(get_db)):
    result = WebAuthService.login(db, data)
    return success_response(result, "登录成功")


@router.get("/me", response_model=ResponseModel[WebCurrentUserResponse], summary="Get current web user")
def get_web_me(current_user=Depends(get_current_web_user)):
    return success_response(WebCurrentUserResponse.model_validate(current_user))
