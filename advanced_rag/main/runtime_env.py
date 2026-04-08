import os


def _parse_csv(value: str | None) -> list[str]:
    return [item.strip() for item in (value or "").split(",") if item.strip()]


def _normalize_environment(value: str | None) -> str:
    normalized = (value or "development").strip().lower()
    aliases = {
        "dev": "development",
        "prod": "production",
        "test": "testing",
    }
    return aliases.get(normalized, normalized)


def is_production_environment() -> bool:
    return _normalize_environment(os.getenv("APP_ENV") or os.getenv("ENVIRONMENT")) == "production"


def get_cors_allow_origins() -> list[str]:
    return _parse_csv(
        os.getenv(
            "CORS_ALLOW_ORIGINS",
            "http://localhost:5173,http://127.0.0.1:5173,http://localhost:8001,http://127.0.0.1:8001",
        )
    )


def get_cors_allow_credentials() -> bool:
    return (os.getenv("CORS_ALLOW_CREDENTIALS", "true").strip().lower() == "true")


def validate_runtime_environment(
    *,
    db_backed_llm_keys_available: bool = False,
    require_llm_key: bool = True,
) -> None:
    if not is_production_environment():
        return

    errors: list[str] = []

    internal_token = (os.getenv("INTERNAL_API_TOKEN") or "").strip()
    if not internal_token or internal_token == "tea-rag-internal-token" or len(internal_token) < 16:
        errors.append("INTERNAL_API_TOKEN must be explicitly configured in production")

    encryption_key = (os.getenv("ENCRYPTION_KEY") or os.getenv("ENCRYPTION_SECRET") or "").strip()
    if not encryption_key or encryption_key in {"tea_bot_secret_key_2024", "tea-encryption-key-32-characters!!"}:
        errors.append("ENCRYPTION_KEY/ENCRYPTION_SECRET must be explicitly configured in production")

    if not os.getenv("DATABASE_URL"):
        mysql_user = (os.getenv("MYSQL_USER") or "").strip().lower()
        mysql_password = (os.getenv("MYSQL_PASSWORD") or "").strip()
        if mysql_user == "root":
            errors.append("MYSQL_USER must not use root in production")
        if mysql_password in {"", "123456", "password", "root", "admin"}:
            errors.append("MYSQL_PASSWORD is missing or uses a weak default value")

    env_tongyi_key = (os.getenv("TONGYI_API_KEY") or "").strip()
    env_siliconflow_key = (os.getenv("SILICONFLOW_API_KEY") or "").strip()
    if require_llm_key and not db_backed_llm_keys_available and not env_tongyi_key and not env_siliconflow_key:
        errors.append("At least one LLM API key must be provided via env or database in production")

    cors_allow_origins = get_cors_allow_origins()
    if not cors_allow_origins:
        errors.append("CORS_ALLOW_ORIGINS must explicitly list trusted origins in production")
    elif "*" in cors_allow_origins:
        errors.append("CORS_ALLOW_ORIGINS must not contain wildcard entries in production")

    if errors:
        raise RuntimeError(f"Invalid production configuration: {'; '.join(errors)}")
