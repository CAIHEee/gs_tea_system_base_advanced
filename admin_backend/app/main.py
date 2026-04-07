import os
import sys
from datetime import datetime

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(__file__))))

from app.api import api_config, auth, chat_sessions, internal_logs, knowledge, logs, monitoring, users, web_auth, web_users
from app.config import settings
from app.database import init_db
from app.utils.exceptions import AppException
from app.utils.logger import logger, setup_logging

setup_logging()

app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="Tea Bot admin backend API",
    docs_url="/docs",
    redoc_url="/redoc",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router, prefix="/api")
app.include_router(web_auth.router, prefix="/api")
app.include_router(users.router, prefix="/api")
app.include_router(logs.router, prefix="/api")
app.include_router(chat_sessions.router, prefix="/api")
app.include_router(internal_logs.router, prefix="/api")
app.include_router(monitoring.router, prefix="/api")
app.include_router(knowledge.router, prefix="/api")
app.include_router(web_users.router, prefix="/api")
app.include_router(api_config.router, prefix="/api")


@app.exception_handler(AppException)
async def app_exception_handler(request: Request, exc: AppException):
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "code": exc.status_code,
            "message": exc.message,
            "data": exc.details if exc.details else None,
            "timestamp": datetime.now().isoformat(),
        },
    )


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    return JSONResponse(
        status_code=422,
        content={
            "code": 422,
            "message": "数据验证失败",
            "data": {"errors": exc.errors()},
            "timestamp": datetime.now().isoformat(),
        },
    )


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.error(f"Global exception: {str(exc)}", exc_info=True)
    return JSONResponse(
        status_code=500,
        content={
            "code": 500,
            "message": "服务器内部错误",
            "data": None,
            "timestamp": datetime.now().isoformat(),
        },
    )


@app.on_event("startup")
async def startup_event():
    logger.info(f"Starting {settings.APP_NAME} v{settings.APP_VERSION}")
    init_db()
    logger.info("Database initialization completed")

    print("\n" + "=" * 60)
    print(f"  {settings.APP_NAME} v{settings.APP_VERSION}")
    print("=" * 60)
    print("  Base URL:    http://localhost:8001")
    print("  API Docs:    http://localhost:8001/docs")
    print("  ReDoc:       http://localhost:8001/redoc")
    print("  Health:      http://localhost:8001/health")
    print("=" * 60 + "\n")


@app.on_event("shutdown")
async def shutdown_event():
    logger.info("Service shutdown")


@app.get("/", tags=["root"])
def root():
    return {
        "code": 200,
        "message": "ok",
        "data": {
            "name": settings.APP_NAME,
            "version": settings.APP_VERSION,
            "docs": "/docs",
        },
        "timestamp": datetime.now().isoformat(),
    }


@app.get("/health", tags=["health"])
def health_check():
    return {
        "code": 200,
        "message": "ok",
        "data": {
            "status": "healthy",
            "version": settings.APP_VERSION,
        },
        "timestamp": datetime.now().isoformat(),
    }


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("app.main:app", host="0.0.0.0", port=8001, reload=settings.DEBUG)
