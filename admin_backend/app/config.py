import os
from pydantic_settings import BaseSettings
from typing import Optional


class Settings(BaseSettings):
    APP_NAME: str = "茶叶知识问答系统 - 管理后台"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = os.getenv("DEBUG", "false").lower() == "true"
    LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO").upper()
    
    MYSQL_HOST: str = "192.168.10.150"
    MYSQL_PORT: int = 3306
    MYSQL_USER: str = "root"
    MYSQL_PASSWORD: str = "123456"
    MYSQL_DATABASE: str = "GS_database"
    
    @property
    def DATABASE_URL(self) -> str:
        return f"mysql+pymysql://{self.MYSQL_USER}:{self.MYSQL_PASSWORD}@{self.MYSQL_HOST}:{self.MYSQL_PORT}/{self.MYSQL_DATABASE}"
    
    JWT_SECRET_KEY: str = os.getenv("JWT_SECRET_KEY", "tea-admin-secret-key-change-in-production")
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRE_HOURS: int = 24
    JWT_REFRESH_EXPIRE_DAYS: int = 7
    
    ENCRYPTION_KEY: str = os.getenv("ENCRYPTION_KEY", "tea-encryption-key-32-characters!!")
    
    RAG_SERVICE_URL: str = os.getenv("RAG_SERVICE_URL", "http://localhost:8000")
    ADMIN_BACKEND_URL: str = os.getenv("ADMIN_BACKEND_URL", "http://localhost:8001")
    RAG_INTERNAL_API_TOKEN: str = os.getenv("RAG_INTERNAL_API_TOKEN", "tea-rag-internal-token")
    
    class Config:
        env_file = ".env"
        case_sensitive = True


settings = Settings()
