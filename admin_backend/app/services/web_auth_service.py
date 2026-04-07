from datetime import datetime

from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.config import settings
from app.models.web_user import WebUser
from app.schemas.web_auth import WebLoginRequest, WebRegisterRequest, WebTokenResponse
from app.utils.exceptions import ConflictException, UnauthorizedException, ValidationException
from app.utils.security import (
    create_access_token,
    create_refresh_token,
    get_password_hash,
    validate_password_strength,
    verify_password,
)


class WebAuthService:
    @staticmethod
    def register(db: Session, data: WebRegisterRequest) -> WebUser:
        if not data.username and not data.phone:
            raise ValidationException("username 或 phone 至少填写一个")

        if data.username:
            exists = db.query(WebUser).filter(WebUser.username == data.username).first()
            if exists:
                raise ConflictException(f"用户名已存在: {data.username}")

        if data.phone:
            exists = db.query(WebUser).filter(WebUser.phone == data.phone).first()
            if exists:
                raise ConflictException(f"手机号已注册: {data.phone}")

        is_valid, message = validate_password_strength(data.password)
        if not is_valid:
            raise ValidationException(message)

        user = WebUser(
            username=data.username,
            phone=data.phone,
            nickname=data.nickname or data.username or data.phone or f"用户{datetime.now().strftime('%Y%m%d%H%M%S')}",
            password_hash=get_password_hash(data.password),
            is_active=1,
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        return user

    @staticmethod
    def login(db: Session, data: WebLoginRequest) -> WebTokenResponse:
        user = (
            db.query(WebUser)
            .filter(or_(WebUser.username == data.account, WebUser.phone == data.account))
            .first()
        )

        if not user or not user.password_hash or not verify_password(data.password, user.password_hash):
            raise UnauthorizedException("用户名/手机号或密码错误")

        if not user.is_active:
            raise UnauthorizedException("账号已被禁用")

        user.last_login = datetime.now()
        db.commit()

        access_token = create_access_token(
            {
                "sub": str(user.id),
                "user_type": "web_user",
                "username": user.username,
                "nickname": user.nickname,
            }
        )
        refresh_token = create_refresh_token(
            {
                "sub": str(user.id),
                "user_type": "web_user",
            }
        )

        return WebTokenResponse(
            access_token=access_token,
            refresh_token=refresh_token,
            expires_in=settings.JWT_EXPIRE_HOURS * 3600,
            user_id=user.id,
            username=user.username,
            nickname=user.nickname,
            avatar_url=user.avatar_url,
        )
