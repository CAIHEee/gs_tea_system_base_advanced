from datetime import datetime

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker

from app.models.chat_log import ChatLog
from app.models.session_message import SessionMessage
from app.models.user_session import UserSession
from app.schemas.internal_log import InternalChatLogCreate
from app.services.chat_log_service import ChatLogService


def _build_payload(**overrides):
    payload = {
        "session_id": "sess_load_test_001",
        "request_id": "req_load_test_001",
        "sender": "tester",
        "user_query": "仓味",
        "ai_response": "仓味是指茶叶仓储过程中形成的气味。",
        "strategy": "faq_exact",
        "sources": ["FAQ"],
        "response_time_ms": 120,
        "user_id": None,
        "session_title": "仓味",
        "session_source": "web",
        "metadata": {"stream": False},
    }
    payload.update(overrides)
    return InternalChatLogCreate(**payload)


def test_create_from_rag_is_idempotent_by_request_id(db_session):
    payload = _build_payload()

    first_log = ChatLogService.create_from_rag(db_session, payload)
    second_log = ChatLogService.create_from_rag(db_session, payload)

    assert first_log.id == second_log.id
    assert db_session.query(UserSession).count() == 1
    assert db_session.query(ChatLog).count() == 1
    assert db_session.query(SessionMessage).count() == 2


def test_get_or_create_session_for_update_recovers_from_insert_race(db_session, monkeypatch):
    payload = _build_payload(session_id="sess_race_001", request_id="req_race_001")
    now = datetime.now()
    original_flush = db_session.flush
    competing_session_factory = sessionmaker(bind=db_session.bind, autocommit=False, autoflush=False)
    state = {"triggered": False}

    def racing_flush(*args, **kwargs):
        pending_session = next(
            (
                item
                for item in db_session.new
                if isinstance(item, UserSession) and item.session_id == payload.session_id
            ),
            None,
        )
        if state["triggered"] or pending_session is None:
            return original_flush(*args, **kwargs)

        state["triggered"] = True
        other_session = competing_session_factory()
        try:
            other_session.add(
                UserSession(
                    session_id=payload.session_id,
                    user_id=payload.user_id,
                    title=payload.session_title,
                    source=payload.session_source or "web",
                    message_count=0,
                    turn_count=0,
                    last_message_at=now,
                    last_user_message=None,
                    last_ai_message=None,
                    is_archived=0,
                    is_deleted=0,
                )
            )
            other_session.commit()
        finally:
            other_session.close()

        raise IntegrityError("INSERT INTO user_sessions ...", {}, Exception("duplicate session_id"))

    monkeypatch.setattr(db_session, "flush", racing_flush)

    session = ChatLogService._get_or_create_session_for_update(db_session, payload, now)

    assert session.session_id == payload.session_id
    assert db_session.query(UserSession).filter(UserSession.session_id == payload.session_id).count() == 1
