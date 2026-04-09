import os
from pathlib import Path

from pydantic_settings import BaseSettings


BASE_DIR = Path(__file__).resolve().parent.parent
ENV_FILE = BASE_DIR / ".env"


def _load_local_env(env_file: Path) -> None:
    if not env_file.exists():
        return

    for raw_line in env_file.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue

        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


_load_local_env(ENV_FILE)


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


def _is_dangerous_secret(value: str | None, defaults: set[str]) -> bool:
    candidate = (value or "").strip()
    return not candidate or candidate in defaults


class Settings(BaseSettings):
    APP_ENV: str = _normalize_environment(os.getenv("APP_ENV") or os.getenv("ENVIRONMENT"))
    APP_NAME: str = "茶叶知识问答系统 - 管理后台"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = os.getenv("DEBUG", "false").lower() == "true"
    LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO").upper()

    MYSQL_HOST: str = os.getenv("MYSQL_HOST", "192.168.10.150")
    MYSQL_PORT: int = int(os.getenv("MYSQL_PORT", "3306"))
    MYSQL_USER: str = os.getenv("MYSQL_USER", "root")
    MYSQL_PASSWORD: str = os.getenv("MYSQL_PASSWORD", "123456")
    MYSQL_DATABASE: str = os.getenv("MYSQL_DATABASE", "GS_database")
    DB_POOL_SIZE: int = int(os.getenv("DB_POOL_SIZE", "10"))
    DB_MAX_OVERFLOW: int = int(os.getenv("DB_MAX_OVERFLOW", "20"))
    DB_POOL_TIMEOUT: int = int(os.getenv("DB_POOL_TIMEOUT", "30"))
    DB_POOL_RECYCLE: int = int(os.getenv("DB_POOL_RECYCLE", "3600"))
    DB_POOL_PRE_PING: bool = os.getenv("DB_POOL_PRE_PING", "true").lower() == "true"
    DB_CONNECT_TIMEOUT: int = int(os.getenv("DB_CONNECT_TIMEOUT", "10"))

    @property
    def DATABASE_URL(self) -> str:
        explicit_url = os.getenv("DATABASE_URL")
        if explicit_url:
            return explicit_url
        return (
            f"mysql+pymysql://{self.MYSQL_USER}:{self.MYSQL_PASSWORD}"
            f"@{self.MYSQL_HOST}:{self.MYSQL_PORT}/{self.MYSQL_DATABASE}"
        )

    JWT_SECRET_KEY: str = os.getenv("JWT_SECRET_KEY", "tea-admin-secret-key-change-in-production")
    JWT_ALGORITHM: str = os.getenv("JWT_ALGORITHM", "HS256")
    JWT_EXPIRE_HOURS: int = int(os.getenv("JWT_EXPIRE_HOURS", "24"))
    JWT_REFRESH_EXPIRE_DAYS: int = int(os.getenv("JWT_REFRESH_EXPIRE_DAYS", "7"))

    ENCRYPTION_KEY: str = os.getenv("ENCRYPTION_KEY", "tea-encryption-key-32-characters!!")

    RAG_SERVICE_URL: str = os.getenv("RAG_SERVICE_URL", "http://localhost:8000")
    ADMIN_BACKEND_URL: str = os.getenv("ADMIN_BACKEND_URL", "http://localhost:8001")
    RAG_INTERNAL_API_TOKEN: str = os.getenv("RAG_INTERNAL_API_TOKEN") or os.getenv("INTERNAL_API_TOKEN", "tea-rag-internal-token")
    REDIS_ENABLED: bool = os.getenv("REDIS_ENABLED", "false").lower() == "true"
    REDIS_URL: str = os.getenv("REDIS_URL", "")
    REDIS_HOST: str = os.getenv("REDIS_HOST", "127.0.0.1")
    REDIS_PORT: int = int(os.getenv("REDIS_PORT", "6379"))
    REDIS_PASSWORD: str = os.getenv("REDIS_PASSWORD", "")
    REDIS_DB: int = int(os.getenv("REDIS_DB", "0"))
    REDIS_MAX_CONNECTIONS: int = int(os.getenv("REDIS_MAX_CONNECTIONS", "50"))
    REDIS_SOCKET_CONNECT_TIMEOUT: float = float(os.getenv("REDIS_SOCKET_CONNECT_TIMEOUT", "3"))
    REDIS_SOCKET_TIMEOUT: float = float(os.getenv("REDIS_SOCKET_TIMEOUT", "3"))
    REDIS_KEY_PREFIX: str = os.getenv("REDIS_KEY_PREFIX", "tea_bot")
    REDIS_TTL_SESSION: int = int(os.getenv("REDIS_TTL_SESSION", "86400"))
    REDIS_TTL_RATE_LIMIT: int = int(os.getenv("REDIS_TTL_RATE_LIMIT", "60"))
    CORS_ALLOW_ORIGINS: str = os.getenv(
        "CORS_ALLOW_ORIGINS",
        "http://localhost:5173,http://127.0.0.1:5173,http://localhost:8000,http://127.0.0.1:8000",
    )
    CORS_ALLOW_CREDENTIALS: bool = os.getenv("CORS_ALLOW_CREDENTIALS", "true").lower() == "true"
    DEV_AUTH_BYPASS_ENABLED: bool = os.getenv("DEV_AUTH_BYPASS_ENABLED", "false").lower() == "true"
    OBS_SLOW_REQUEST_THRESHOLD_MS: int = int(os.getenv("OBS_SLOW_REQUEST_THRESHOLD_MS", "1500"))

    @property
    def is_production(self) -> bool:
        return self.APP_ENV == "production"

    @property
    def cors_allow_origins_list(self) -> list[str]:
        return _parse_csv(self.CORS_ALLOW_ORIGINS)

    def validate_runtime(self) -> None:
        if not self.is_production:
            return

        errors: list[str] = []

        if self.DEBUG:
            errors.append("DEBUG must be false in production")

        if self.DB_POOL_SIZE <= 0:
            errors.append("DB_POOL_SIZE must be greater than 0")
        if self.DB_MAX_OVERFLOW < 0:
            errors.append("DB_MAX_OVERFLOW must be greater than or equal to 0")
        if self.DB_POOL_TIMEOUT <= 0:
            errors.append("DB_POOL_TIMEOUT must be greater than 0")
        if self.DB_POOL_RECYCLE <= 0:
            errors.append("DB_POOL_RECYCLE must be greater than 0")
        if self.DB_CONNECT_TIMEOUT <= 0:
            errors.append("DB_CONNECT_TIMEOUT must be greater than 0")

        if not os.getenv("DATABASE_URL"):
            if self.MYSQL_USER.strip().lower() == "root":
                errors.append("MYSQL_USER must not use root in production")
            if _is_dangerous_secret(self.MYSQL_PASSWORD, {"123456", "password", "root", "admin"}):
                errors.append("MYSQL_PASSWORD is missing or uses a weak default value")

        if _is_dangerous_secret(
            self.JWT_SECRET_KEY,
            {"tea-admin-secret-key-change-in-production", "your-secret-key", "your-secret-key-change-in-production"},
        ) or len(self.JWT_SECRET_KEY.strip()) < 32:
            errors.append("JWT_SECRET_KEY must be explicitly configured with at least 32 characters")

        if _is_dangerous_secret(
            self.ENCRYPTION_KEY,
            {"tea-encryption-key-32-characters!!", "tea_bot_secret_key_2024"},
        ) or len(self.ENCRYPTION_KEY.strip()) < 16:
            errors.append("ENCRYPTION_KEY must be explicitly configured in production")

        if _is_dangerous_secret(self.RAG_INTERNAL_API_TOKEN, {"tea-rag-internal-token"}) or len(self.RAG_INTERNAL_API_TOKEN.strip()) < 16:
            errors.append("RAG_INTERNAL_API_TOKEN must be explicitly configured in production")

        cors_allow_origins = self.cors_allow_origins_list
        if not cors_allow_origins:
            errors.append("CORS_ALLOW_ORIGINS must explicitly list trusted origins in production")
        elif "*" in cors_allow_origins:
            errors.append("CORS_ALLOW_ORIGINS must not contain wildcard entries in production")

        if self.DEV_AUTH_BYPASS_ENABLED:
            errors.append("DEV_AUTH_BYPASS_ENABLED must be false in production")

        if errors:
            raise RuntimeError(f"Invalid production configuration: {'; '.join(errors)}")

    class Config:
        env_file = str(ENV_FILE)
        case_sensitive = True


settings = Settings()
settings.validate_runtime()
