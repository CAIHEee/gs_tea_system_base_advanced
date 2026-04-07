from datetime import datetime

from sqlalchemy.orm import Session

from app.config import settings
from app.models.user import User
from app.schemas.auth import ChangePasswordRequest, LoginRequest, LoginResponse, RefreshTokenResponse
from app.utils.code import Message
from app.utils.exceptions import UnauthorizedException, ValidationException
from app.utils.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    get_password_hash,
    validate_password_strength,
    verify_password,
)


class AuthService:
    @staticmethod
    def login(db: Session, login_data: LoginRequest) -> LoginResponse:
        user = db.query(User).filter(User.username == login_data.username).first()

        if not user or not verify_password(login_data.password, user.password_hash):
            raise UnauthorizedException(Message.LOGIN_FAILED)

        if not user.is_active:
            raise UnauthorizedException(Message.USER_DISABLED)

        user.last_login = datetime.now()
        db.commit()

        access_token = create_access_token(
            data={"sub": str(user.id), "username": user.username, "role": user.role}
        )
        refresh_token = create_refresh_token(data={"sub": str(user.id)})

        return LoginResponse(
            access_token=access_token,
            refresh_token=refresh_token,
            expires_in=settings.JWT_EXPIRE_HOURS * 3600,
            user_id=user.id,
            username=user.username,
            role=user.role,
        )

    @staticmethod
    def refresh_token(db: Session, refresh_token: str) -> RefreshTokenResponse:
        payload = decode_token(refresh_token)
        if not payload:
            raise UnauthorizedException("无效的刷新令牌")

        if payload.get("type") != "refresh":
            raise UnauthorizedException("令牌类型错误")

        user_id = payload.get("sub")
        if not user_id:
            raise UnauthorizedException("令牌格式错误")

        user = db.query(User).filter(User.id == int(user_id)).first()
        if not user:
            raise UnauthorizedException("用户不存在")

        if not user.is_active:
            raise UnauthorizedException(Message.USER_DISABLED)

        new_access_token = create_access_token(
            data={"sub": str(user.id), "username": user.username, "role": user.role}
        )
        new_refresh_token = create_refresh_token(data={"sub": str(user.id)})

        return RefreshTokenResponse(
            access_token=new_access_token,
            refresh_token=new_refresh_token,
            expires_in=settings.JWT_EXPIRE_HOURS * 3600,
        )

    @staticmethod
    def change_password(db: Session, user: User, data: ChangePasswordRequest) -> bool:
        if not verify_password(data.old_password, user.password_hash):
            raise ValidationException("旧密码错误")

        is_valid, msg = validate_password_strength(data.new_password)
        if not is_valid:
            raise ValidationException(msg)

        user.password_hash = get_password_hash(data.new_password)
        db.commit()
        return True

    @staticmethod
    def logout(db: Session, user: User) -> bool:
        return True
