from datetime import datetime

from app.models.session_message import SessionMessage
from app.models.user_session import UserSession
from app.models.web_user import WebUser
from app.services.web_user_service import WebUserService


def test_get_user_list_returns_session_counts_without_n_plus_one_shape(db_session):
    user_1 = WebUser(username="user1", nickname="User One", is_active=1, created_at=datetime.now(), updated_at=datetime.now())
    user_2 = WebUser(username="user2", nickname="User Two", is_active=1, created_at=datetime.now(), updated_at=datetime.now())
    db_session.add_all([user_1, user_2])
    db_session.commit()
    db_session.refresh(user_1)
    db_session.refresh(user_2)

    db_session.add_all(
        [
            UserSession(session_id="sess-1", user_id=user_1.id, source="web", message_count=2, turn_count=1, is_archived=0, is_deleted=0),
            UserSession(session_id="sess-2", user_id=user_1.id, source="web", message_count=4, turn_count=2, is_archived=0, is_deleted=0),
            UserSession(session_id="sess-3", user_id=user_2.id, source="web", message_count=2, turn_count=1, is_archived=0, is_deleted=0),
        ]
    )
    db_session.commit()

    users, total = WebUserService.get_user_list(db_session, page=1, page_size=10)

    assert total == 2
    user_map = {item["username"]: item for item in users}
    assert user_map["user1"]["session_count"] == 2
    assert user_map["user2"]["session_count"] == 1


def test_get_user_detail_returns_message_count_via_joined_aggregation(db_session):
    user = WebUser(username="detail-user", nickname="Detail User", is_active=1, created_at=datetime.now(), updated_at=datetime.now())
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)

    session = UserSession(
        session_id="detail-session",
        user_id=user.id,
        source="web",
        message_count=4,
        turn_count=2,
        is_archived=0,
        is_deleted=0,
    )
    db_session.add(session)
    db_session.commit()

    db_session.add_all(
        [
            SessionMessage(session_id="detail-session", user_id=user.id, role="user", message_index=1, content="Q1", content_type="text"),
            SessionMessage(session_id="detail-session", user_id=user.id, role="assistant", message_index=2, content="A1", content_type="text"),
            SessionMessage(session_id="detail-session", user_id=user.id, role="user", message_index=3, content="Q2", content_type="text"),
            SessionMessage(session_id="detail-session", user_id=user.id, role="assistant", message_index=4, content="A2", content_type="text"),
        ]
    )
    db_session.commit()

    detail = WebUserService.get_user_detail(db_session, user.id)

    assert detail["session_count"] == 1
    assert detail["message_count"] == 4


def test_get_user_sessions_excludes_deleted_sessions_by_default(db_session, seeded_web_user):
    db_session.add_all(
        [
            UserSession(
                session_id="active-session",
                user_id=seeded_web_user.id,
                source="web",
                message_count=2,
                turn_count=1,
                is_archived=0,
                is_deleted=0,
            ),
            UserSession(
                session_id="deleted-session",
                user_id=seeded_web_user.id,
                source="web",
                message_count=2,
                turn_count=1,
                is_archived=0,
                is_deleted=1,
            ),
        ]
    )
    db_session.commit()

    sessions, total = WebUserService.get_user_sessions(db_session, user_id=seeded_web_user.id, page=1, page_size=10)

    assert total == 1
    assert [item["session_id"] for item in sessions] == ["active-session"]
