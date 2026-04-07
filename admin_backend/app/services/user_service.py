from typing import List, Optional
from sqlalchemy.orm import Session
from app.models.user import User, UserRole
from app.schemas.user import UserCreate, UserUpdate
from app.utils.security import get_password_hash, validate_password_strength
from app.utils.exceptions import ConflictException, NotFoundException, ValidationException


class UserService:
    @staticmethod
    def get_list(db: Session, skip: int = 0, limit: int = 20) -> tuple[List[User], int]:
        total = db.query(User).count()
        users = db.query(User).offset(skip).limit(limit).all()
        return users, total
    
    @staticmethod
    def get_by_id(db: Session, user_id: int) -> Optional[User]:
        return db.query(User).filter(User.id == user_id).first()
    
    @staticmethod
    def get_by_username(db: Session, username: str) -> Optional[User]:
        return db.query(User).filter(User.username == username).first()
    
    @staticmethod
    def create(db: Session, user_data: UserCreate) -> User:
        existing = UserService.get_by_username(db, user_data.username)
        if existing:
            raise ConflictException(f"用户名 '{user_data.username}' 已存在")
        
        is_valid, msg = validate_password_strength(user_data.password)
        if not is_valid:
            raise ValidationException(msg)
        
        role_value = user_data.role if isinstance(user_data.role, str) else user_data.role.value
        
        user = User(
            username=user_data.username,
            password_hash=get_password_hash(user_data.password),
            role=role_value
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        return user
    
    @staticmethod
    def update(db: Session, user_id: int, user_data: UserUpdate) -> User:
        user = UserService.get_by_id(db, user_id)
        if not user:
            raise NotFoundException("用户不存在")
        
        if user_data.username and user_data.username != user.username:
            existing = UserService.get_by_username(db, user_data.username)
            if existing:
                raise ConflictException(f"用户名 '{user_data.username}' 已存在")
            user.username = user_data.username
        
        if user_data.password:
            is_valid, msg = validate_password_strength(user_data.password)
            if not is_valid:
                raise ValidationException(msg)
            user.password_hash = get_password_hash(user_data.password)
        
        if user_data.role is not None:
            role_value = user_data.role if isinstance(user_data.role, str) else user_data.role.value
            user.role = role_value
        
        if user_data.is_active is not None:
            user.is_active = user_data.is_active
        
        db.commit()
        db.refresh(user)
        return user
    
    @staticmethod
    def delete(db: Session, user_id: int) -> bool:
        user = UserService.get_by_id(db, user_id)
        if not user:
            raise NotFoundException("用户不存在")
        
        db.delete(user)
        db.commit()
        return True
    
    @staticmethod
    def init_admin(db: Session) -> User:
        admin = UserService.get_by_username(db, "admin")
        if admin:
            return admin
        
        admin = User(
            username="admin",
            password_hash=get_password_hash("admin123"),
            role=UserRole.ADMIN.value,
            is_active=True
        )
        db.add(admin)
        db.commit()
        db.refresh(admin)
        return admin
