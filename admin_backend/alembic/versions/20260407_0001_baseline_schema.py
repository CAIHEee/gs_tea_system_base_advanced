"""baseline schema

Revision ID: 20260407_0001
Revises:
Create Date: 2026-04-07 17:10:00
"""

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = "20260407_0001"
down_revision = None
branch_labels = None
depends_on = None


config_type_enum = sa.Enum("STRING", "INT", "FLOAT", "BOOL", "JSON", name="configtype")


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("username", sa.String(length=50), nullable=False),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column("role", sa.String(length=20), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.Column("last_login", sa.DateTime(), nullable=True),
        sa.Column("deleted_at", sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_users_id", "users", ["id"], unique=False)
    op.create_index("ix_users_username", "users", ["username"], unique=True)

    op.create_table(
        "web_users",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("username", sa.String(length=50), nullable=True),
        sa.Column("phone", sa.String(length=20), nullable=True),
        sa.Column("openid", sa.String(length=100), nullable=True),
        sa.Column("nickname", sa.String(length=100), nullable=True),
        sa.Column("avatar_url", sa.String(length=500), nullable=True),
        sa.Column("password_hash", sa.String(length=255), nullable=True),
        sa.Column("is_active", sa.Integer(), nullable=False),
        sa.Column("last_login", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("openid"),
        sa.UniqueConstraint("phone"),
    )
    op.create_index("ix_web_users_id", "web_users", ["id"], unique=False)
    op.create_index("ix_web_users_username", "web_users", ["username"], unique=False)

    op.create_table(
        "api_keys",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("provider", sa.String(length=20), nullable=False),
        sa.Column("encrypted_key", sa.Text(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.Column("deleted_at", sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_api_keys_id", "api_keys", ["id"], unique=False)

    op.create_table(
        "chat_logs",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("session_id", sa.String(length=64), nullable=False),
        sa.Column("user_id", sa.BigInteger(), nullable=True),
        sa.Column("request_id", sa.String(length=64), nullable=True),
        sa.Column("sender", sa.String(length=100), nullable=True),
        sa.Column("user_query", sa.Text(), nullable=False),
        sa.Column("ai_response", sa.Text(), nullable=True),
        sa.Column("strategy", sa.String(length=50), nullable=True),
        sa.Column("sources", sa.JSON(), nullable=True),
        sa.Column("response_time_ms", sa.Integer(), nullable=True),
        sa.Column("token_count", sa.Integer(), nullable=True),
        sa.Column("error_message", sa.String(length=1000), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["web_users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_chat_logs_created_at", "chat_logs", ["created_at"], unique=False)
    op.create_index("ix_chat_logs_id", "chat_logs", ["id"], unique=False)
    op.create_index("ix_chat_logs_request_id", "chat_logs", ["request_id"], unique=False)
    op.create_index("ix_chat_logs_sender", "chat_logs", ["sender"], unique=False)
    op.create_index("ix_chat_logs_session_id", "chat_logs", ["session_id"], unique=False)
    op.create_index("ix_chat_logs_strategy", "chat_logs", ["strategy"], unique=False)
    op.create_index("ix_chat_logs_user_id", "chat_logs", ["user_id"], unique=False)

    op.create_table(
        "knowledge_versions",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("version", sa.String(length=20), nullable=False),
        sa.Column("type", sa.String(length=20), nullable=False),
        sa.Column("file_path", sa.String(length=500), nullable=True),
        sa.Column("record_count", sa.Integer(), nullable=False),
        sa.Column("operator_id", sa.Integer(), nullable=True),
        sa.Column("description", sa.String(length=500), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_knowledge_versions_created_at", "knowledge_versions", ["created_at"], unique=False)
    op.create_index("ix_knowledge_versions_id", "knowledge_versions", ["id"], unique=False)
    op.create_index("ix_knowledge_versions_operator_id", "knowledge_versions", ["operator_id"], unique=False)
    op.create_index("ix_knowledge_versions_type", "knowledge_versions", ["type"], unique=False)
    op.create_index("ix_knowledge_versions_version", "knowledge_versions", ["version"], unique=False)

    op.create_table(
        "operation_logs",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=True),
        sa.Column("module", sa.String(length=50), nullable=False),
        sa.Column("action", sa.String(length=50), nullable=False),
        sa.Column("target_type", sa.String(length=50), nullable=True),
        sa.Column("target_id", sa.Integer(), nullable=True),
        sa.Column("detail", sa.JSON(), nullable=True),
        sa.Column("ip_address", sa.String(length=45), nullable=True),
        sa.Column("user_agent", sa.String(length=500), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_operation_logs_action", "operation_logs", ["action"], unique=False)
    op.create_index("ix_operation_logs_created_at", "operation_logs", ["created_at"], unique=False)
    op.create_index("ix_operation_logs_id", "operation_logs", ["id"], unique=False)
    op.create_index("ix_operation_logs_module", "operation_logs", ["module"], unique=False)
    op.create_index("ix_operation_logs_user_id", "operation_logs", ["user_id"], unique=False)

    op.create_table(
        "system_configs",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("config_key", sa.String(length=100), nullable=False),
        sa.Column("config_value", sa.Text(), nullable=False),
        sa.Column("config_type", config_type_enum, nullable=False),
        sa.Column("description", sa.String(length=500), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("config_key"),
    )
    op.create_index("ix_system_configs_id", "system_configs", ["id"], unique=False)

    op.create_table(
        "user_sessions",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("session_id", sa.String(length=64), nullable=False),
        sa.Column("user_id", sa.BigInteger(), nullable=True),
        sa.Column("title", sa.String(length=200), nullable=True),
        sa.Column("summary", sa.String(length=1000), nullable=True),
        sa.Column("source", sa.String(length=20), nullable=False),
        sa.Column("message_count", sa.Integer(), nullable=False),
        sa.Column("turn_count", sa.Integer(), nullable=False),
        sa.Column("last_message_at", sa.DateTime(), nullable=True),
        sa.Column("last_user_message", sa.String(length=500), nullable=True),
        sa.Column("last_ai_message", sa.String(length=500), nullable=True),
        sa.Column("pinned_at", sa.DateTime(), nullable=True),
        sa.Column("is_archived", sa.Integer(), nullable=False),
        sa.Column("is_deleted", sa.Integer(), nullable=False),
        sa.Column("deleted_at", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["web_users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("session_id"),
    )
    op.create_index("ix_user_sessions_created_at", "user_sessions", ["created_at"], unique=False)
    op.create_index("ix_user_sessions_id", "user_sessions", ["id"], unique=False)
    op.create_index("ix_user_sessions_is_deleted", "user_sessions", ["is_deleted"], unique=False)
    op.create_index("ix_user_sessions_last_message_at", "user_sessions", ["last_message_at"], unique=False)
    op.create_index("ix_user_sessions_pinned_at", "user_sessions", ["pinned_at"], unique=False)
    op.create_index("ix_user_sessions_session_id", "user_sessions", ["session_id"], unique=True)
    op.create_index("ix_user_sessions_source", "user_sessions", ["source"], unique=False)
    op.create_index("ix_user_sessions_user_id", "user_sessions", ["user_id"], unique=False)

    op.create_table(
        "session_messages",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("session_id", sa.String(length=64), nullable=False),
        sa.Column("user_id", sa.BigInteger(), nullable=True),
        sa.Column("request_id", sa.String(length=64), nullable=True),
        sa.Column("parent_message_id", sa.BigInteger(), nullable=True),
        sa.Column("sender", sa.String(length=100), nullable=True),
        sa.Column("role", sa.String(length=20), nullable=False),
        sa.Column("message_index", sa.Integer(), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("content_type", sa.String(length=20), nullable=False),
        sa.Column("strategy", sa.String(length=50), nullable=True),
        sa.Column("sources", sa.JSON(), nullable=True),
        sa.Column("response_time_ms", sa.Integer(), nullable=True),
        sa.Column("token_count", sa.Integer(), nullable=True),
        sa.Column("metadata", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.ForeignKeyConstraint(["parent_message_id"], ["session_messages.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["session_id"], ["user_sessions.session_id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["web_users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_session_messages_content_type", "session_messages", ["content_type"], unique=False)
    op.create_index("ix_session_messages_created_at", "session_messages", ["created_at"], unique=False)
    op.create_index("ix_session_messages_id", "session_messages", ["id"], unique=False)
    op.create_index("ix_session_messages_request_id", "session_messages", ["request_id"], unique=False)
    op.create_index("ix_session_messages_role", "session_messages", ["role"], unique=False)
    op.create_index("ix_session_messages_sender", "session_messages", ["sender"], unique=False)
    op.create_index("ix_session_messages_session_id", "session_messages", ["session_id"], unique=False)
    op.create_index("ix_session_messages_strategy", "session_messages", ["strategy"], unique=False)
    op.create_index("ix_session_messages_user_id", "session_messages", ["user_id"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_session_messages_user_id", table_name="session_messages")
    op.drop_index("ix_session_messages_strategy", table_name="session_messages")
    op.drop_index("ix_session_messages_session_id", table_name="session_messages")
    op.drop_index("ix_session_messages_sender", table_name="session_messages")
    op.drop_index("ix_session_messages_role", table_name="session_messages")
    op.drop_index("ix_session_messages_request_id", table_name="session_messages")
    op.drop_index("ix_session_messages_id", table_name="session_messages")
    op.drop_index("ix_session_messages_created_at", table_name="session_messages")
    op.drop_index("ix_session_messages_content_type", table_name="session_messages")
    op.drop_table("session_messages")

    op.drop_index("ix_user_sessions_user_id", table_name="user_sessions")
    op.drop_index("ix_user_sessions_source", table_name="user_sessions")
    op.drop_index("ix_user_sessions_session_id", table_name="user_sessions")
    op.drop_index("ix_user_sessions_pinned_at", table_name="user_sessions")
    op.drop_index("ix_user_sessions_last_message_at", table_name="user_sessions")
    op.drop_index("ix_user_sessions_is_deleted", table_name="user_sessions")
    op.drop_index("ix_user_sessions_id", table_name="user_sessions")
    op.drop_index("ix_user_sessions_created_at", table_name="user_sessions")
    op.drop_table("user_sessions")

    op.drop_index("ix_system_configs_id", table_name="system_configs")
    op.drop_table("system_configs")
    config_type_enum.drop(op.get_bind(), checkfirst=False)

    op.drop_index("ix_operation_logs_user_id", table_name="operation_logs")
    op.drop_index("ix_operation_logs_module", table_name="operation_logs")
    op.drop_index("ix_operation_logs_id", table_name="operation_logs")
    op.drop_index("ix_operation_logs_created_at", table_name="operation_logs")
    op.drop_index("ix_operation_logs_action", table_name="operation_logs")
    op.drop_table("operation_logs")

    op.drop_index("ix_knowledge_versions_version", table_name="knowledge_versions")
    op.drop_index("ix_knowledge_versions_type", table_name="knowledge_versions")
    op.drop_index("ix_knowledge_versions_operator_id", table_name="knowledge_versions")
    op.drop_index("ix_knowledge_versions_id", table_name="knowledge_versions")
    op.drop_index("ix_knowledge_versions_created_at", table_name="knowledge_versions")
    op.drop_table("knowledge_versions")

    op.drop_index("ix_chat_logs_user_id", table_name="chat_logs")
    op.drop_index("ix_chat_logs_strategy", table_name="chat_logs")
    op.drop_index("ix_chat_logs_session_id", table_name="chat_logs")
    op.drop_index("ix_chat_logs_sender", table_name="chat_logs")
    op.drop_index("ix_chat_logs_request_id", table_name="chat_logs")
    op.drop_index("ix_chat_logs_id", table_name="chat_logs")
    op.drop_index("ix_chat_logs_created_at", table_name="chat_logs")
    op.drop_table("chat_logs")

    op.drop_index("ix_api_keys_id", table_name="api_keys")
    op.drop_table("api_keys")

    op.drop_index("ix_web_users_username", table_name="web_users")
    op.drop_index("ix_web_users_id", table_name="web_users")
    op.drop_table("web_users")

    op.drop_index("ix_users_username", table_name="users")
    op.drop_index("ix_users_id", table_name="users")
    op.drop_table("users")
