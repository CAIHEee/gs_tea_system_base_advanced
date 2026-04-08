from sqlalchemy import create_engine, inspect
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
from app.config import settings

engine_kwargs = {
    "pool_pre_ping": settings.DB_POOL_PRE_PING,
    "pool_recycle": settings.DB_POOL_RECYCLE,
    "pool_size": settings.DB_POOL_SIZE,
    "max_overflow": settings.DB_MAX_OVERFLOW,
    "pool_timeout": settings.DB_POOL_TIMEOUT,
    "echo": settings.DEBUG,
}

if settings.DATABASE_URL.startswith("mysql"):
    engine_kwargs["connect_args"] = {"connect_timeout": settings.DB_CONNECT_TIMEOUT}

engine = create_engine(
    settings.DATABASE_URL,
    **engine_kwargs,
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()


def load_model_metadata():
    from app.models import (
        api_key,
        chat_log,
        knowledge_version,
        operation_log,
        session_message,
        system_config,
        user,
        user_session,
        web_user,
    )

    return (
        api_key,
        chat_log,
        knowledge_version,
        operation_log,
        session_message,
        system_config,
        user,
        user_session,
        web_user,
    )


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def validate_schema_ready():
    load_model_metadata()
    inspector = inspect(engine)

    if not inspector.has_table("alembic_version"):
        raise RuntimeError(
            "Database migrations have not been applied. Run `python scripts/migrate.py upgrade head` first."
        )

    missing_tables = [
        table_name
        for table_name in Base.metadata.tables.keys()
        if not inspector.has_table(table_name)
    ]
    if missing_tables:
        raise RuntimeError(
            "Database schema is missing tables after migration: "
            + ", ".join(sorted(missing_tables))
        )


def init_db():
    validate_schema_ready()
