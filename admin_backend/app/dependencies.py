from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session
from typing import Optional
from app.database import get_db
from app.models.user import User, UserRole
from app.utils.security import decode_token
from app.utils.exceptions import UnauthorizedException, ForbiddenException
from app.config import settings

security = HTTPBearer(auto_error=False)


def _should_bypass_auth() -> bool:
    return settings.DEBUG and not settings.is_production and settings.DEV_AUTH_BYPASS_ENABLED


def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
    db: Session = Depends(get_db)
) -> User:
    if _should_bypass_auth():
        user = db.query(User).filter(User.username == "admin").first()
        if user:
            return user
    
    if not credentials:
        raise UnauthorizedException("未提供认证令牌")
    
    token = credentials.credentials
    payload = decode_token(token)
    
    if not payload:
        raise UnauthorizedException("无效的认证令牌")
    
    user_id = payload.get("sub")
    if not user_id:
        raise UnauthorizedException("令牌格式错误")
    
    user = db.query(User).filter(User.id == int(user_id)).first()
    if not user:
        raise UnauthorizedException("用户不存在")
    
    if not user.is_active:
        raise UnauthorizedException("用户已被禁用")
    
    return user


def get_current_active_user(
    current_user: User = Depends(get_current_user)
) -> User:
    if not current_user.is_active:
        raise UnauthorizedException("用户已被禁用")
    return current_user


def require_admin(
    current_user: User = Depends(get_current_user)
) -> User:
    if _should_bypass_auth():
        return current_user
    if current_user.role != UserRole.ADMIN.value:
        raise ForbiddenException("需要管理员权限")
    return current_user


def require_operator_or_admin(
    current_user: User = Depends(get_current_user)
) -> User:
    if _should_bypass_auth():
        return current_user
    if current_user.role not in [UserRole.OPERATOR.value, UserRole.ADMIN.value]:
        raise ForbiddenException("权限不足")
    return current_user
