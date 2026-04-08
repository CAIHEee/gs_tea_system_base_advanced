"""query performance indexes

Revision ID: 20260407_0002
Revises: 20260407_0001
Create Date: 2026-04-07 17:45:00
"""

from alembic import op


# revision identifiers, used by Alembic.
revision = "20260407_0002"
down_revision = "20260407_0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_index(
        "ix_chat_logs_session_created_at",
        "chat_logs",
        ["session_id", "created_at"],
        unique=False,
    )
    op.create_index(
        "ix_chat_logs_user_created_at",
        "chat_logs",
        ["user_id", "created_at"],
        unique=False,
    )
    op.create_index(
        "ix_session_messages_session_message_index",
        "session_messages",
        ["session_id", "message_index"],
        unique=False,
    )
    op.create_index(
        "ix_session_messages_session_role_message_index",
        "session_messages",
        ["session_id", "role", "message_index"],
        unique=False,
    )
    op.create_index(
        "ix_user_sessions_user_archived_deleted_updated",
        "user_sessions",
        ["user_id", "is_archived", "is_deleted", "updated_at"],
        unique=False,
    )
    op.create_index(
        "ix_user_sessions_user_deleted_last_message",
        "user_sessions",
        ["user_id", "is_deleted", "last_message_at"],
        unique=False,
    )
    op.create_index(
        "ix_web_users_is_active_created_at",
        "web_users",
        ["is_active", "created_at"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_web_users_is_active_created_at", table_name="web_users")
    op.drop_index("ix_user_sessions_user_deleted_last_message", table_name="user_sessions")
    op.drop_index("ix_user_sessions_user_archived_deleted_updated", table_name="user_sessions")
    op.drop_index("ix_session_messages_session_role_message_index", table_name="session_messages")
    op.drop_index("ix_session_messages_session_message_index", table_name="session_messages")
    op.drop_index("ix_chat_logs_user_created_at", table_name="chat_logs")
    op.drop_index("ix_chat_logs_session_created_at", table_name="chat_logs")
