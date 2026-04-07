from datetime import datetime

from sqlalchemy.orm import Session

from app.models.chat_log import ChatLog
from app.models.session_message import SessionMessage
from app.models.user_session import UserSession
from app.schemas.internal_log import InternalChatLogCreate
from app.services.chat_session_service import ChatSessionService


class ChatLogService:
    @staticmethod
    def create_from_rag(db: Session, payload: InternalChatLogCreate) -> ChatLog:
        session = db.query(UserSession).filter(UserSession.session_id == payload.session_id).first()

        if session is None:
            session = UserSession(
                session_id=payload.session_id,
                user_id=payload.user_id,
                title=payload.session_title or (payload.user_query[:80] if payload.user_query else payload.session_id),
                source=payload.session_source or "web",
                message_count=2 if payload.ai_response else 1,
                turn_count=1,
                last_message_at=datetime.now(),
                last_user_message=(payload.user_query[:500] if payload.user_query else None),
                last_ai_message=(payload.ai_response[:500] if payload.ai_response else None),
                is_archived=0,
                is_deleted=0,
            )
            db.add(session)
            db.flush()
        else:
            if payload.session_title and not session.title:
                session.title = payload.session_title
            if payload.session_source and not session.source:
                session.source = payload.session_source

            session.message_count = (session.message_count or 0) + (2 if payload.ai_response else 1)
            session.turn_count = (session.turn_count or 0) + 1
            session.last_message_at = datetime.now()
            session.last_user_message = payload.user_query[:500] if payload.user_query else session.last_user_message
            if payload.ai_response:
                session.last_ai_message = payload.ai_response[:500]
            if payload.user_id and session.user_id is None:
                session.user_id = payload.user_id
            if not session.title and payload.user_query:
                session.title = payload.user_query[:80]

        next_index = ChatSessionService.get_next_message_index(db, payload.session_id)
        user_message = SessionMessage(
            session_id=payload.session_id,
            user_id=payload.user_id,
            request_id=payload.request_id,
            sender=payload.sender,
            role="user",
            message_index=next_index,
            content=payload.user_query,
            content_type="text",
            extra_metadata=payload.metadata,
        )
        db.add(user_message)

        if payload.ai_response:
            assistant_message = SessionMessage(
                session_id=payload.session_id,
                user_id=payload.user_id,
                request_id=payload.request_id,
                sender="assistant",
                role="assistant",
                message_index=next_index + 1,
                content=payload.ai_response,
                content_type="text",
                strategy=payload.strategy,
                sources=payload.sources,
                response_time_ms=payload.response_time_ms,
                token_count=payload.token_count,
                extra_metadata=payload.metadata,
            )
            db.add(assistant_message)

        log = ChatLog(
            session_id=payload.session_id,
            user_id=payload.user_id,
            request_id=payload.request_id,
            sender=payload.sender,
            user_query=payload.user_query,
            ai_response=payload.ai_response,
            strategy=payload.strategy,
            sources=payload.sources,
            response_time_ms=payload.response_time_ms,
            token_count=payload.token_count,
        )
        db.add(log)
        db.commit()
        db.refresh(log)
        return log
