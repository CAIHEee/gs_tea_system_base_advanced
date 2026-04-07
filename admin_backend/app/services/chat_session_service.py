from datetime import datetime
import uuid
from typing import Dict, List, Optional, Tuple

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models.session_message import SessionMessage
from app.models.user_session import UserSession
from app.utils.exceptions import NotFoundException


class ChatSessionService:
    @staticmethod
    def create_session(
        db: Session,
        *,
        user_id: Optional[int] = None,
        session_id: Optional[str] = None,
        title: Optional[str] = None,
        source: str = "web",
    ) -> UserSession:
        session = UserSession(
            session_id=session_id or f"sess_{uuid.uuid4().hex[:24]}",
            user_id=user_id,
            title=title,
            source=source or "web",
            message_count=0,
            turn_count=0,
            is_archived=0,
            is_deleted=0,
        )
        db.add(session)
        db.commit()
        db.refresh(session)
        return session

    @staticmethod
    def get_session(db: Session, session_id: str, include_deleted: bool = False) -> UserSession:
        query = db.query(UserSession).filter(UserSession.session_id == session_id)
        if not include_deleted:
            query = query.filter(UserSession.is_deleted == 0)
        session = query.first()
        if not session:
            raise NotFoundException(f"会话不存在: {session_id}")
        return session

    @staticmethod
    def list_sessions(
        db: Session,
        *,
        user_id: Optional[int] = None,
        page: int = 1,
        page_size: int = 20,
        include_archived: bool = False,
        include_deleted: bool = False,
    ) -> Tuple[List[UserSession], int]:
        query = db.query(UserSession)
        if user_id is not None:
            query = query.filter(UserSession.user_id == user_id)
        if not include_archived:
            query = query.filter(UserSession.is_archived == 0)
        if not include_deleted:
            query = query.filter(UserSession.is_deleted == 0)

        total = query.count()
        sessions = (
            query.order_by(UserSession.pinned_at.desc(), UserSession.last_message_at.desc(), UserSession.updated_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
            .all()
        )
        return sessions, total

    @staticmethod
    def update_session(
        db: Session,
        session_id: str,
        *,
        title: Optional[str] = None,
        summary: Optional[str] = None,
        is_archived: Optional[bool] = None,
        pinned: Optional[bool] = None,
    ) -> UserSession:
        session = ChatSessionService.get_session(db, session_id, include_deleted=True)
        if title is not None:
            session.title = title
        if summary is not None:
            session.summary = summary
        if is_archived is not None:
            session.is_archived = 1 if is_archived else 0
        if pinned is not None:
            session.pinned_at = datetime.now() if pinned else None

        db.commit()
        db.refresh(session)
        return session

    @staticmethod
    def delete_session(db: Session, session_id: str) -> UserSession:
        session = ChatSessionService.get_session(db, session_id, include_deleted=True)
        session.is_deleted = 1
        session.deleted_at = datetime.now()
        db.commit()
        db.refresh(session)
        return session

    @staticmethod
    def claim_sessions(db: Session, *, user_id: int, session_ids: List[str]) -> int:
        if not session_ids:
            return 0

        sessions = (
            db.query(UserSession)
            .filter(
                UserSession.session_id.in_(session_ids),
                UserSession.is_deleted == 0,
            )
            .all()
        )

        claimed = 0
        for session in sessions:
            if session.user_id is None:
                session.user_id = user_id
                claimed += 1

        if claimed:
            db.commit()
        return claimed

    @staticmethod
    def get_session_detail(
        db: Session,
        session_id: str,
        *,
        page: int = 1,
        page_size: int = 50,
    ) -> Dict:
        session = ChatSessionService.get_session(db, session_id)
        query = db.query(SessionMessage).filter(SessionMessage.session_id == session_id)
        total = query.count()
        messages = (
            query.order_by(SessionMessage.message_index.asc(), SessionMessage.created_at.asc())
            .offset((page - 1) * page_size)
            .limit(page_size)
            .all()
        )

        return {
            "session": session,
            "messages": messages,
            "total": total,
            "page": page,
            "page_size": page_size,
        }

    @staticmethod
    def get_history_for_rag(db: Session, session_id: str, limit: int = 6) -> List[Dict[str, str]]:
        messages = (
            db.query(SessionMessage)
            .filter(
                SessionMessage.session_id == session_id,
                SessionMessage.role.in_(["user", "assistant"]),
            )
            .order_by(SessionMessage.message_index.desc())
            .limit(limit)
            .all()
        )

        history = [
            {"role": message.role, "content": message.content}
            for message in reversed(messages)
        ]
        return history

    @staticmethod
    def get_next_message_index(db: Session, session_id: str) -> int:
        max_index = (
            db.query(func.max(SessionMessage.message_index))
            .filter(SessionMessage.session_id == session_id)
            .scalar()
        )
        return int(max_index or 0) + 1
