from datetime import datetime
from typing import Dict, List, Optional, Tuple

import bcrypt
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models.chat_log import ChatLog
from app.models.session_message import SessionMessage
from app.models.user_session import UserSession
from app.models.web_user import WebUser
from app.utils.exceptions import ConflictException, NotFoundException


class WebUserService:
    @staticmethod
    def get_user_list(
        db: Session,
        page: int = 1,
        page_size: int = 20,
        keyword: Optional[str] = None,
        is_active: Optional[bool] = None,
    ) -> Tuple[List[Dict], int]:
        query = db.query(WebUser)

        if keyword:
            query = query.filter(
                (WebUser.username.contains(keyword))
                | (WebUser.nickname.contains(keyword))
                | (WebUser.phone.contains(keyword))
            )

        if is_active is not None:
            query = query.filter(WebUser.is_active == (1 if is_active else 0))

        total = query.count()
        users = (
            query.order_by(WebUser.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
            .all()
        )

        result = []
        for user in users:
            session_count = (
                db.query(func.count(UserSession.id))
                .filter(UserSession.user_id == user.id)
                .scalar()
                or 0
            )

            result.append(
                {
                    "id": user.id,
                    "username": user.username,
                    "phone": user.phone,
                    "nickname": user.nickname,
                    "avatar_url": user.avatar_url,
                    "is_active": bool(user.is_active),
                    "last_login": user.last_login,
                    "created_at": user.created_at,
                    "session_count": session_count,
                }
            )

        return result, total

    @staticmethod
    def get_user_detail(db: Session, user_id: int) -> Dict:
        user = db.query(WebUser).filter(WebUser.id == user_id).first()
        if not user:
            raise NotFoundException(f"用户不存在: {user_id}")

        session_count = (
            db.query(func.count(UserSession.id))
            .filter(UserSession.user_id == user.id)
            .scalar()
            or 0
        )

        session_ids = db.query(UserSession.session_id).filter(UserSession.user_id == user.id).all()
        session_id_list = [session_id for (session_id,) in session_ids]

        if session_id_list:
            message_count = (
                db.query(func.count(SessionMessage.id))
                .filter(SessionMessage.session_id.in_(session_id_list))
                .scalar()
                or 0
            )
        else:
            message_count = 0

        return {
            "id": user.id,
            "username": user.username,
            "phone": user.phone,
            "openid": user.openid,
            "nickname": user.nickname,
            "avatar_url": user.avatar_url,
            "is_active": bool(user.is_active),
            "last_login": user.last_login,
            "created_at": user.created_at,
            "updated_at": user.updated_at,
            "session_count": session_count,
            "message_count": message_count,
        }

    @staticmethod
    def create_user(
        db: Session,
        username: Optional[str] = None,
        phone: Optional[str] = None,
        nickname: Optional[str] = None,
        password: Optional[str] = None,
    ) -> WebUser:
        if phone:
            existing = db.query(WebUser).filter(WebUser.phone == phone).first()
            if existing:
                raise ConflictException(f"手机号已注册: {phone}")

        if username:
            existing = db.query(WebUser).filter(WebUser.username == username).first()
            if existing:
                raise ConflictException(f"用户名已存在: {username}")

        password_hash = None
        if password:
            password_hash = bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")

        user = WebUser(
            username=username,
            phone=phone,
            nickname=nickname or username or f"用户{datetime.now().strftime('%Y%m%d%H%M%S')}",
            password_hash=password_hash,
            is_active=1,
        )

        db.add(user)
        db.commit()
        db.refresh(user)
        return user

    @staticmethod
    def update_user(
        db: Session,
        user_id: int,
        username: Optional[str] = None,
        nickname: Optional[str] = None,
        avatar_url: Optional[str] = None,
        is_active: Optional[bool] = None,
    ) -> WebUser:
        user = db.query(WebUser).filter(WebUser.id == user_id).first()
        if not user:
            raise NotFoundException(f"用户不存在: {user_id}")

        if username is not None:
            existing = db.query(WebUser).filter(WebUser.username == username, WebUser.id != user_id).first()
            if existing:
                raise ConflictException(f"用户名已存在: {username}")
            user.username = username

        if nickname is not None:
            user.nickname = nickname

        if avatar_url is not None:
            user.avatar_url = avatar_url

        if is_active is not None:
            user.is_active = 1 if is_active else 0

        db.commit()
        db.refresh(user)
        return user

    @staticmethod
    def delete_user(db: Session, user_id: int) -> bool:
        user = db.query(WebUser).filter(WebUser.id == user_id).first()
        if not user:
            raise NotFoundException(f"用户不存在: {user_id}")

        db.query(UserSession).filter(UserSession.user_id == user_id).update({"user_id": None})
        db.query(ChatLog).filter(ChatLog.user_id == user_id).update({"user_id": None})

        db.delete(user)
        db.commit()
        return True

    @staticmethod
    def get_user_sessions(
        db: Session,
        user_id: int,
        page: int = 1,
        page_size: int = 20,
        include_archived: bool = False,
    ) -> Tuple[List[Dict], int]:
        user = db.query(WebUser).filter(WebUser.id == user_id).first()
        if not user:
            raise NotFoundException(f"用户不存在: {user_id}")

        query = db.query(UserSession).filter(UserSession.user_id == user_id)
        if not include_archived:
            query = query.filter(UserSession.is_archived == 0)

        total = query.count()
        sessions = (
            query.order_by(UserSession.updated_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
            .all()
        )

        return [
            {
                "id": session.id,
                "session_id": session.session_id,
                "user_id": session.user_id,
                "title": session.title,
                "summary": session.summary,
                "source": session.source,
                "message_count": session.message_count,
                "turn_count": session.turn_count,
                "last_message_at": session.last_message_at,
                "last_user_message": session.last_user_message,
                "last_ai_message": session.last_ai_message,
                "pinned_at": session.pinned_at,
                "is_archived": bool(session.is_archived),
                "is_deleted": bool(session.is_deleted),
                "created_at": session.created_at,
                "updated_at": session.updated_at,
            }
            for session in sessions
        ], total

    @staticmethod
    def get_session_messages(
        db: Session,
        session_id: str,
        page: int = 1,
        page_size: int = 50,
    ) -> Dict:
        session = db.query(UserSession).filter(UserSession.session_id == session_id).first()
        if not session:
            raise NotFoundException(f"会话不存在: {session_id}")

        query = db.query(SessionMessage).filter(SessionMessage.session_id == session_id)
        total = query.count()
        messages = (
            query.order_by(SessionMessage.message_index.asc(), SessionMessage.created_at.asc())
            .offset((page - 1) * page_size)
            .limit(page_size)
            .all()
        )

        return {
            "session": {
                "id": session.id,
                "session_id": session.session_id,
                "user_id": session.user_id,
                "title": session.title,
                "summary": session.summary,
                "source": session.source,
                "message_count": session.message_count,
                "turn_count": session.turn_count,
                "last_message_at": session.last_message_at,
                "last_user_message": session.last_user_message,
                "last_ai_message": session.last_ai_message,
                "pinned_at": session.pinned_at,
                "is_archived": bool(session.is_archived),
                "is_deleted": bool(session.is_deleted),
                "created_at": session.created_at,
                "updated_at": session.updated_at,
            },
            "messages": [
                {
                    "id": message.id,
                    "session_id": message.session_id,
                    "request_id": message.request_id,
                    "sender": message.sender,
                    "role": message.role,
                    "message_index": message.message_index,
                    "content": message.content,
                    "content_type": message.content_type,
                    "strategy": message.strategy,
                    "sources": message.sources,
                    "response_time_ms": message.response_time_ms,
                    "token_count": message.token_count,
                    "metadata": message.extra_metadata,
                    "created_at": message.created_at,
                }
                for message in messages
            ],
            "total": total,
            "page": page,
            "page_size": page_size,
        }

    @staticmethod
    def get_statistics(db: Session) -> Dict:
        total_users = db.query(func.count(WebUser.id)).scalar() or 0
        active_users = db.query(func.count(WebUser.id)).filter(WebUser.is_active == 1).scalar() or 0
        total_sessions = db.query(func.count(UserSession.id)).scalar() or 0
        total_messages = db.query(func.count(SessionMessage.id)).scalar() or 0

        today = datetime.now().date()
        today_users = (
            db.query(func.count(WebUser.id))
            .filter(func.date(WebUser.created_at) == today)
            .scalar()
            or 0
        )
        today_sessions = (
            db.query(func.count(UserSession.id))
            .filter(func.date(UserSession.created_at) == today)
            .scalar()
            or 0
        )

        return {
            "total_users": total_users,
            "active_users": active_users,
            "total_sessions": total_sessions,
            "total_messages": total_messages,
            "today_new_users": today_users,
            "today_new_sessions": today_sessions,
        }
