import os
import sys
import time
import uuid
from datetime import datetime

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(__file__))))

from app.api import api_config, auth, chat_sessions, internal_logs, knowledge, logs, monitoring, users, web_auth, web_users
from app.config import settings
from app.database import init_db
from app.monitoring_runtime import monitoring_runtime
from app.redis_client import redis_runtime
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
    allow_origins=settings.cors_allow_origins_list,
    allow_credentials=settings.CORS_ALLOW_CREDENTIALS,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def request_observability_middleware(request: Request, call_next):
    request_id = request.headers.get("X-Request-ID", str(uuid.uuid4()))
    request.state.request_id = request_id
    started_at = time.perf_counter()

    try:
        response = await call_next(request)
        status_code = response.status_code
    except Exception:
        duration_ms = (time.perf_counter() - started_at) * 1000
        monitoring_runtime.record_request(
            path=request.url.path,
            method=request.method,
            status_code=500,
            duration_ms=duration_ms,
            slow_threshold_ms=settings.OBS_SLOW_REQUEST_THRESHOLD_MS,
        )
        logger.exception(
            "Unhandled request failure request_id=%s method=%s path=%s duration_ms=%.2f",
            request_id,
            request.method,
            request.url.path,
            duration_ms,
        )
        raise

    duration_ms = (time.perf_counter() - started_at) * 1000
    response.headers["X-Request-ID"] = request_id
    response.headers["X-Response-Time"] = f"{duration_ms:.2f}ms"
    monitoring_runtime.record_request(
        path=request.url.path,
        method=request.method,
        status_code=status_code,
        duration_ms=duration_ms,
        slow_threshold_ms=settings.OBS_SLOW_REQUEST_THRESHOLD_MS,
    )

    if duration_ms >= settings.OBS_SLOW_REQUEST_THRESHOLD_MS:
        logger.warning(
            "Slow request request_id=%s method=%s path=%s status=%s duration_ms=%.2f",
            request_id,
            request.method,
            request.url.path,
            status_code,
            duration_ms,
        )
    else:
        logger.info(
            "Request completed request_id=%s method=%s path=%s status=%s duration_ms=%.2f",
            request_id,
            request.method,
            request.url.path,
            status_code,
            duration_ms,
        )

    return response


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
            "request_id": getattr(request.state, "request_id", None),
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
            "request_id": getattr(request.state, "request_id", None),
            "timestamp": datetime.now().isoformat(),
        },
    )


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    request_id = getattr(request.state, "request_id", None)
    logger.error("Global exception request_id=%s error=%s", request_id, str(exc), exc_info=True)
    return JSONResponse(
        status_code=500,
        content={
            "code": 500,
            "message": "服务器内部错误",
            "data": None,
            "request_id": request_id,
            "timestamp": datetime.now().isoformat(),
        },
    )


@app.on_event("startup")
async def startup_event():
    startup_at = datetime.now().isoformat()
    logger.info("Starting %s v%s", settings.APP_NAME, settings.APP_VERSION)
    logger.info(
        "Service startup timestamp startup_at=%s pid=%s host=%s port=%s",
        startup_at,
        os.getpid(),
        os.getenv("ADMIN_HOST", "127.0.0.1"),
        os.getenv("ADMIN_PORT", "8001"),
    )
    init_db()
    logger.info("Database schema validation completed")

    redis_health = redis_runtime.ping()
    monitoring_runtime.update_dependency(
        "redis",
        status=redis_health["status"],
        latency_ms=redis_health["latency_ms"],
        error=redis_health["error"],
    )
    logger.info("Redis dependency status=%s", redis_health["status"])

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
    redis_runtime.close()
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
    redis_health = redis_runtime.ping()
    monitoring_runtime.update_dependency(
        "redis",
        status=redis_health["status"],
        latency_ms=redis_health["latency_ms"],
        error=redis_health["error"],
    )
    metrics = monitoring_runtime.snapshot()
    service_status = "healthy"
    if redis_health["enabled"] and redis_health["status"] not in {"ok", "disabled"}:
        service_status = "degraded"
    return {
        "code": 200,
        "message": "ok",
        "data": {
            "status": service_status,
            "version": settings.APP_VERSION,
            "uptime_seconds": metrics["uptime_seconds"],
            "request_total": metrics["request_total"],
            "error_total": metrics["error_total"],
            "slow_request_total": metrics["slow_request_total"],
            "dependencies": metrics["dependencies"],
        },
        "timestamp": datetime.now().isoformat(),
    }


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("app.main:app", host="0.0.0.0", port=8001, reload=settings.DEBUG)
