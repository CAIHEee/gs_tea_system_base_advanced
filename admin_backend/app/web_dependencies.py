from typing import Optional

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.web_user import WebUser
from app.utils.exceptions import ForbiddenException, UnauthorizedException
from app.utils.security import decode_token

web_security = HTTPBearer(auto_error=False)


def get_current_web_user_optional(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(web_security),
    db: Session = Depends(get_db),
) -> Optional[WebUser]:
    if not credentials:
        return None

    payload = decode_token(credentials.credentials)
    if not payload:
        raise UnauthorizedException("无效的登录令牌")

    if payload.get("user_type") != "web_user":
        raise ForbiddenException("错误的用户类型")

    user_id = payload.get("sub")
    if not user_id:
        raise UnauthorizedException("令牌格式错误")

    user = db.query(WebUser).filter(WebUser.id == int(user_id)).first()
    if not user or not user.is_active:
        raise UnauthorizedException("用户不存在或已禁用")
    return user


def get_current_web_user(current_user: Optional[WebUser] = Depends(get_current_web_user_optional)) -> WebUser:
    if not current_user:
        raise UnauthorizedException("请先登录")
    return current_user
