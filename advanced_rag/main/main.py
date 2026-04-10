"""
茶叶知识问答系统 - FastAPI 推理服务
基于 Advanced RAG 技术的 AI 问答系统
支持流式响应和多轮对话
使用 Uvicorn 启动服务
"""

import os
import json
import sys
import asyncio
import time
import uuid
import threading
import functools
import weakref
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures.thread import _worker, _threads_queues
from datetime import datetime
from typing import List, Optional

current_dir = os.path.dirname(os.path.abspath(__file__))
parent_dir = os.path.dirname(current_dir)
project_root = parent_dir
sys.path.insert(0, project_root)

from main.env_loader import load_local_env
from main.runtime_env import (
    get_cors_allow_credentials,
    get_cors_allow_origins,
    validate_runtime_environment,
)

load_local_env()
validate_runtime_environment(require_llm_key=False)

src_dir = os.path.join(project_root, 'src')
if src_dir not in sys.path:
    sys.path.insert(0, src_dir)

from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse, JSONResponse
from pydantic import BaseModel, Field
from starlette.middleware.base import BaseHTTPMiddleware
import uvicorn
from main.admin_knowledge_api import router as admin_knowledge_router
from main.admin_backend_client import AdminBackendClient
from main.internal_auth import verify_internal_token

from main.conversation_cache import conversation_cache
from main.logger import chat_logger
from main.utils import (
    clean_source_name,
    validate_message,
    sanitize_sender,
    format_strategy_name
)

from main.logging_config import get_logger, StructuredLogger
from main.monitoring import monitoring_service, AlertLevel
from main.rate_limiter import request_controller, RateLimitConfig, TimeoutConfig
from main.redis_client import redis_runtime


class MockDialogueService:
    def process(self, query, session_id=None, history_override=None):
        del session_id, history_override
        return {
            "answer": f"这是对您问题的模拟回答: {query}\n\n(注意：实际RAG服务未启动，这是模拟响应)",
            "sources": ["模拟来源1", "模拟来源2"],
            "strategy": "mock"
        }

    def prepare_response(self, query, session_id=None, history_override=None):
        del session_id, history_override
        return {
            "mode": "static",
            "answer": f"这是对您问题的模拟回答: {query}\n\n(注意：实际RAG服务未启动，这是模拟响应)",
            "success": True,
            "strategy": "mock",
            "sources": ["模拟来源1", "模拟来源2"],
            "references": [],
            "documents_count": 0,
            "original_query": query,
            "rewritten_query": query,
            "history": [],
        }

    def stream_answer(self, prepared):
        answer = prepared.get("answer", "")
        if answer:
            yield answer

    def finalize_response(self, session_id, user_query, answer):
        del session_id, user_query, answer

    def invoke(self, query, history=None):
        del history
        return self.process(query)

    def clear_history(self, session_id):
        del session_id

    def get_stats(self):
        return {"active_conversations": 0}


def normalize_reference_items(references):
    normalized = []
    for item in references or []:
        if not isinstance(item, dict):
            continue
        normalized_item = dict(item)
        source = normalized_item.get("source")
        normalized_item["source"] = clean_source_name(source) if isinstance(source, str) and source.strip() else "未知来源"
        normalized.append(normalized_item)
    return normalized


try:
    from src.pipeline.dialogue_pipeline import DialoguePipeline, get_dialogue_service
    print("成功导入 DialoguePipeline")
    DIALOGUE_SERVICE_AVAILABLE = True
except Exception as e:
    print(f"导入 DialoguePipeline 失败: {str(e)}")
    import traceback
    traceback.print_exc()
    DIALOGUE_SERVICE_AVAILABLE = False
    get_dialogue_service = MockDialogueService


APP_TITLE = "茶叶知识问答系统 AI服务"
APP_DESCRIPTION = """
基于 Advanced RAG 技术的 AI 推理服务

## 功能特性
- 🎯 意图识别与闲聊检测
- 💬 FAQ 精确/模糊匹配
- 🔍 文档检索与重排序
- 🧠 LLM 智能生成回答
- 📝 对话历史管理

## 处理策略
- `chitchat`: 闲聊模式
- `faq_exact`: FAQ精确匹配
- `faq_fuzzy`: FAQ模糊匹配
- `doc_retrieval`: 文档检索
"""
APP_VERSION = "2.0.0"

# 服务配置
HOST = os.getenv("HOST", "0.0.0.0")
PORT = int(os.getenv("PORT", 8000))
WORKERS = int(os.getenv("WORKERS", 1))
BLOCKING_IO_MAX_WORKERS = int(os.getenv("BLOCKING_IO_MAX_WORKERS", "16"))
LIMIT_CONCURRENCY = int(os.getenv("LIMIT_CONCURRENCY", "100"))
TIMEOUT_KEEP_ALIVE = int(os.getenv("TIMEOUT_KEEP_ALIVE", "5"))
class DaemonThreadPoolExecutor(ThreadPoolExecutor):
    """ThreadPoolExecutor with daemon worker threads to avoid shutdown hangs."""

    def _adjust_thread_count(self):
        if self._broken:
            return

        # Based on ThreadPoolExecutor._adjust_thread_count
        if self._idle_semaphore.acquire(timeout=0):
            return

        def _weakref_cb(_, q=self._work_queue):
            q.put(None)

        num_threads = len(self._threads)
        if num_threads < self._max_workers:
            thread_name = "%s_%d" % (self._thread_name_prefix or self, num_threads)
            t = threading.Thread(
                name=thread_name,
                target=_worker,
                args=(weakref.ref(self, _weakref_cb), self._work_queue, self._initializer, self._initargs),
            )
            t.daemon = True
            t.start()
            self._threads.add(t)
            _threads_queues[t] = self._work_queue


blocking_io_executor = DaemonThreadPoolExecutor(
    max_workers=max(4, BLOCKING_IO_MAX_WORKERS),
    thread_name_prefix="rag-blocking-io",
)

# 初始化结构化日志
logger: StructuredLogger = get_logger(
    name="tea-rag",
    level=os.getenv("LOG_LEVEL", "INFO"),
    json_format=os.getenv("LOG_FORMAT", "json").lower() == "json"
)


# ==================== 中间件 ====================

class RequestLoggingMiddleware(BaseHTTPMiddleware):
    """请求日志中间件"""
    
    async def dispatch(self, request: Request, call_next):
        # 生成请求ID
        request_id = request.headers.get("X-Request-ID", str(uuid.uuid4()))
        start_time = time.time()
        
        # 记录请求
        logger.log_request(
            request_id=request_id,
            method=request.method,
            path=request.url.path,
            user_id=request.headers.get("X-User-ID")
        )
        
        try:
            response = await call_next(request)
            
            # 记录响应
            duration_ms = (time.time() - start_time) * 1000
            logger.log_response(
                request_id=request_id,
                status_code=response.status_code,
                duration_ms=duration_ms,
                user_id=request.headers.get("X-User-ID")
            )
            
            # 记录监控指标
            monitoring_service.record_request(
                endpoint=request.url.path,
                method=request.method,
                status_code=response.status_code,
                duration_ms=duration_ms
            )
            
            # 添加请求ID到响应头
            response.headers["X-Request-ID"] = request_id
            response.headers["X-Response-Time"] = f"{duration_ms:.2f}ms"
            
            return response
            
        except Exception as e:
            duration_ms = (time.time() - start_time) * 1000
            logger.log_error(e, request_id=request_id)
            raise


class RateLimitMiddleware(BaseHTTPMiddleware):
    """限流中间件"""
    
    EXEMPT_PATHS = ["/health", "/docs", "/redoc", "/openapi.json"]
    
    async def dispatch(self, request: Request, call_next):
        # 跳过豁免路径
        if request.url.path in self.EXEMPT_PATHS:
            return await call_next(request)
        
        # 获取客户端标识
        client_ip = self._get_client_ip(request)
        user_id = request.headers.get("X-User-ID")
        
        # 检查限流
        allowed, info = request_controller.check_rate_limit(ip=client_ip, user_id=user_id)
        
        if not allowed:
            logger.warning(
                f"请求被限流: IP={client_ip}, User={user_id}",
                extra={"client_ip": client_ip, "user_id": user_id, "rate_limit_info": info}
            )
            return JSONResponse(
                status_code=429,
                content={
                    "success": False,
                    "error": "请求过于频繁，请稍后重试",
                    "retry_after": info.get("retry_after", 1),
                    "detail": info
                },
                headers={
                    "X-RateLimit-Remaining": str(info.get("ip_remaining", 0)),
                    "X-RateLimit-Backend": str(info.get("backend", "unknown")),
                    "Retry-After": str(info.get("retry_after", 1))
                }
            )
        
        response = await call_next(request)
        
        # 添加限流信息到响应头
        if info.get("ip_remaining") is not None:
            response.headers["X-RateLimit-Remaining"] = str(info["ip_remaining"])
        response.headers["X-RateLimit-Backend"] = str(info.get("backend", "unknown"))

        return response
    
    def _get_client_ip(self, request: Request) -> str:
        """获取客户端真实IP"""
        forwarded = request.headers.get("X-Forwarded-For")
        if forwarded:
            return forwarded.split(",")[0].strip()
        return request.client.host if request.client else "unknown"


# ==================== FastAPI 应用 ====================

app = FastAPI(
    title=APP_TITLE,
    description=APP_DESCRIPTION,
    version=APP_VERSION,
    docs_url="/docs",
    redoc_url="/redoc",
)

# 添加中间件（顺序重要：后添加的先执行）
app.add_middleware(RateLimitMiddleware)
app.add_middleware(RequestLoggingMiddleware)

# 配置CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=get_cors_allow_origins(),
    allow_credentials=get_cors_allow_credentials(),
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(admin_knowledge_router)

# 初始化RAG服务
dialogue_service = None


async def run_blocking_io(func, *args, **kwargs):
    """Run blocking I/O on a dedicated thread pool."""
    loop = asyncio.get_running_loop()
    bound_call = functools.partial(func, *args, **kwargs)
    return await loop.run_in_executor(blocking_io_executor, bound_call)


def schedule_background_task(coro, *, name: str) -> None:
    """Schedule a background task and surface failures in logs."""
    task = asyncio.create_task(coro, name=name)

    def _handle_completion(completed_task: asyncio.Task) -> None:
        try:
            completed_task.result()
        except Exception as exc:
            logger.error("后台任务执行失败: %s", exc, exc_info=True)

    task.add_done_callback(_handle_completion)

@app.on_event("startup")
async def startup_event():
    """应用启动时执行"""
    global dialogue_service
    
    logger.info(f"启动 {APP_TITLE}")
    logger.info(
        f"服务启动时间 startup_at={datetime.now().isoformat()} "
        f"pid={os.getpid()} host={HOST} port={PORT} workers={WORKERS}"
    )
    
    # 启动监控服务
    monitoring_service.start(system_monitor_interval=10, alert_check_interval=30)
    logger.info("监控服务已启动")

    redis_health = redis_runtime.ping()
    logger.info(
        f"Redis dependency status={redis_health['status']} "
        f"latency_ms={redis_health['latency_ms']} "
        f"error={redis_health['error']}"
    )
    
    if DIALOGUE_SERVICE_AVAILABLE:
        try:
            dialogue_service = get_dialogue_service()
            logger.info("RAG 服务初始化成功")
        except Exception as e:
            logger.error(f"RAG 服务初始化失败: {e}", exc_info=True)
            dialogue_service = MockDialogueService()
            logger.warning("使用模拟服务")
    else:
        dialogue_service = MockDialogueService()
        logger.warning("使用模拟服务")
    
    # 显示访问地址
    display_host = "localhost" if HOST == "0.0.0.0" else HOST
    print("=" * 60)
    print(f"🚀 启动 {APP_TITLE}")
    print("=" * 60)
    print(f"📍 服务地址: http://{display_host}:{PORT}")
    print(f"📖 API文档: http://{display_host}:{PORT}/docs")
    print(f"🔍 健康检查: http://{display_host}:{PORT}/health")
    print(f"📊 监控指标: http://{display_host}:{PORT}/metrics")
    if HOST == "0.0.0.0":
        print(f"   (监听所有接口: 0.0.0.0:{PORT})")
    print("=" * 60)


@app.on_event("shutdown")
async def shutdown_event():
    """应用关闭时执行"""
    logger.info("服务正在关闭...")
    conversation_cache.stop()
    AdminBackendClient.stop_retry_worker()
    monitoring_service.stop()
    redis_runtime.close()
    blocking_io_executor.shutdown(wait=False, cancel_futures=True)
    logger.info("服务已安全关闭")


# ==================== 数据模型 ====================

class AIChatRequest(BaseModel):
    """AI对话请求模型"""
    message: str = Field(..., min_length=1, max_length=2000, description="用户问题")
    session_id: Optional[str] = Field(default=None, description="会话ID")
    user_id: Optional[int] = Field(default=None, description="用户ID")
    sender: str = Field(default="anonymous", description="发送者标识")
    session_title: Optional[str] = Field(default=None, description="会话标题")
    stream: bool = Field(default=False, description="是否使用流式响应")
    
    class Config:
        json_schema_extra = {
            "example": {
                "message": "什么是绿茶？",
                "session_id": "sess_demo_001",
                "user_id": 1,
                "sender": "user_001",
                "session_title": "绿茶问题",
                "stream": False
            }
        }


class AIChatResponse(BaseModel):
    """AI chat response model."""
    success: bool = Field(..., description="request status")
    answer: str = Field(..., description="answer text")
    sources: List[str] = Field(default=[], description="source names")
    references: List[dict] = Field(default=[], description="retrieved snippets")
    strategy: str = Field(default="unknown", description="pipeline strategy")
    timestamp: str = Field(..., description="response timestamp")

    class Config:
        json_schema_extra = {
            "example": {
                "success": True,
                "answer": "绿茶属于不发酵茶。",
                "sources": ["茶叶知识库", "FAQ数据库"],
                "references": [
                    {"source": "茶叶知识库", "snippet": "示例命中文本片段", "created_at": "2026-04-01T00:00:00"}
                ],
                "strategy": "faq_exact",
                "timestamp": "2024-01-01T12:00:00"
            }
        }


class ClearSessionRequest(BaseModel):
    """清除会话请求模型"""
    session_id: str = Field(..., description="会话ID")


class HealthResponse(BaseModel):
    """健康检查响应模型"""
    status: str = Field(..., description="服务状态")
    message: str = Field(..., description="状态信息")
    version: str = Field(..., description="服务版本")
    timestamp: str = Field(..., description="检查时间")
    active_sessions: int = Field(..., description="活跃会话数")
    rag_service_available: bool = Field(..., description="RAG服务是否可用")


# ==================== API 路由 ====================

@app.get("/", tags=["根路径"])
async def root():
    """根路径 - 返回服务信息"""
    return {
        "name": APP_TITLE,
        "version": APP_VERSION,
        "description": "茶叶知识问答系统 AI服务",
        "docs": "/docs",
        "health": "/health"
    }


@app.get("/health", response_model=HealthResponse, tags=["健康检查"])
async def health_check():
    """健康检查端点"""
    active_sessions = conversation_cache.get_active_sessions_count()
    if dialogue_service is not None:
        try:
            active_sessions = dialogue_service.get_stats().get("active_conversations", active_sessions)
        except Exception:
            pass

    return HealthResponse(
        status="ok",
        message="AI服务运行正常",
        version=APP_VERSION,
        timestamp=datetime.now().isoformat(),
        active_sessions=active_sessions,
        rag_service_available=DIALOGUE_SERVICE_AVAILABLE
    )


@app.get("/health/detailed", tags=["健康检查"])
async def detailed_health_check():
    """详细健康检查端点"""
    import psutil

    redis_health = redis_runtime.ping()
    admin_backend_sync = AdminBackendClient.get_runtime_status()

    health_status = {
        "status": "ok",
        "timestamp": datetime.now().isoformat(),
        "version": APP_VERSION,
        "components": {
            "rag_service": {
                "status": "ok" if DIALOGUE_SERVICE_AVAILABLE else "degraded",
                "available": DIALOGUE_SERVICE_AVAILABLE
            },
            "conversation_cache": {
                "status": "ok",
                "active_sessions": conversation_cache.get_active_sessions_count()
            },
            "redis": {
                "status": redis_health["status"],
                "enabled": redis_health["enabled"],
                "latency_ms": redis_health["latency_ms"],
                "error": redis_health["error"],
            },
            "admin_backend_sync": {
                "status": "ok",
                **admin_backend_sync,
            }
        },
        "system": {
            "cpu_percent": psutil.cpu_percent(interval=0.1),
            "memory_percent": psutil.virtual_memory().percent,
            "disk_percent": psutil.disk_usage('/').percent if os.name != 'nt' else psutil.disk_usage('C:\\').percent
        }
    }
    
    all_ok = all(
        comp.get("status") in ["ok", "degraded", "disabled"]
        for comp in health_status["components"].values()
    )
    health_status["status"] = "ok" if all_ok else "unhealthy"
    
    return health_status


def resolve_session_id(request: AIChatRequest) -> str:
    """Resolve one stable chat session ID."""
    return sanitize_sender(request.session_id or request.sender)


def load_session_history(session_id: str) -> List[dict]:
    """Load recent persisted history from admin backend."""
    cached_remote_history = AdminBackendClient.get_cached_history(session_id=session_id, limit=6)
    if cached_remote_history:
        return cached_remote_history

    cached_history = conversation_cache.get_history(session_id)
    if cached_history:
        return cached_history[-6:]

    return AdminBackendClient.get_session_history(session_id=session_id, limit=6)


async def load_session_history_async(session_id: str) -> List[dict]:
    """Load recent persisted history without blocking the event loop."""
    return await run_blocking_io(load_session_history, session_id)


async def process_dialogue_async(message: str, session_id: str, history: List[dict]) -> dict:
    """Run the blocking dialogue pipeline on the blocking I/O pool."""
    return await run_blocking_io(
        dialogue_service.process,
        message,
        session_id,
        history_override=history,
    )


async def prepare_dialogue_async(message: str, session_id: str, history: List[dict]) -> dict:
    """Prepare one response plan before sync/stream generation."""
    return await run_blocking_io(
        dialogue_service.prepare_response,
        message,
        session_id,
        history_override=history,
    )


async def finalize_dialogue_async(session_id: str, user_query: str, answer: str) -> None:
    await run_blocking_io(dialogue_service.finalize_response, session_id, user_query, answer)


async def iterate_dialogue_stream(prepared: dict):
    """Bridge blocking token streaming from the dialogue service into asyncio."""
    loop = asyncio.get_running_loop()
    queue: asyncio.Queue = asyncio.Queue()
    sentinel = object()

    def worker():
        try:
            for chunk in dialogue_service.stream_answer(prepared):
                asyncio.run_coroutine_threadsafe(queue.put(chunk), loop).result()
        except Exception as exc:
            asyncio.run_coroutine_threadsafe(queue.put(exc), loop).result()
        finally:
            asyncio.run_coroutine_threadsafe(queue.put(sentinel), loop).result()

    threading.Thread(target=worker, daemon=True, name="rag-token-stream").start()

    while True:
        item = await queue.get()
        if item is sentinel:
            break
        if isinstance(item, Exception):
            raise item
        yield item


async def persist_chat_artifacts_async(
    *,
    user_query: str,
    ai_response: str,
    sources: List[str],
    strategy: str,
    session_id: str,
    request_id: str,
    sender: str,
    response_time_ms: int,
    user_id: Optional[int],
    session_title: Optional[str],
    stream: bool,
) -> None:
    """Persist chat logs without blocking the event loop."""
    await asyncio.gather(
        run_blocking_io(
            chat_logger.save_log,
            user_query=user_query,
            ai_response=ai_response,
            sources=sources,
            strategy=strategy,
            sender=session_id,
        ),
        run_blocking_io(
            AdminBackendClient.sync_chat_log,
            session_id=session_id,
            request_id=request_id,
            sender=sender,
            user_query=user_query,
            ai_response=ai_response,
            strategy=strategy,
            sources=sources,
            response_time_ms=response_time_ms,
            user_id=user_id,
            session_title=session_title,
            metadata={"stream": stream},
        ),
    )
    conversation_cache.update_history(session_id, user_query, ai_response)


@app.get("/metrics", tags=["监控"])
async def get_metrics():
    """获取监控指标"""
    metrics = monitoring_service.get_metrics_summary()
    metrics["redis"] = redis_runtime.ping()
    metrics["admin_backend_sync"] = AdminBackendClient.get_runtime_status()
    return metrics


@app.get("/alerts", tags=["监控"])
async def get_alerts():
    """获取活跃告警"""
    alerts = monitoring_service.alert_manager.get_active_alerts()
    return {
        "count": len(alerts),
        "alerts": [
            {
                "rule": a.rule_name,
                "level": a.level.value,
                "message": a.message,
                "metric_value": a.metric_value,
                "threshold": a.threshold,
                "timestamp": a.timestamp.isoformat(),
            }
            for a in alerts
        ]
    }


@app.post("/api/chat/ai", response_model=AIChatResponse, tags=["AI对话"])
async def ai_chat_sync(request: AIChatRequest):
    """
    AI对话接口（同步非流式）
    
    处理用户问题并返回完整回答
    
    - **message**: 用户问题（必填，1-2000字符）
    - **session_id**: 会话ID（建议传入）
    - **sender**: 发送者标识（兼容旧接口）
    - **stream**: 是否流式响应（可选，默认false）
    """
    # 验证消息
    is_valid, error_msg = validate_message(request.message)
    if not is_valid:
        raise HTTPException(status_code=400, detail=error_msg)
    
    session_id = resolve_session_id(request)
    sender = sanitize_sender(request.sender)
    history = await load_session_history_async(session_id)
    request_id = str(uuid.uuid4())
    
    try:
        start_time = time.time()
        result = await process_dialogue_async(request.message, session_id, history)
        response_time_ms = int((time.time() - start_time) * 1000)
        
        answer = result.get("answer", "")
        sources = [clean_source_name(s) for s in result.get("sources", [])]
        references = normalize_reference_items(result.get("references", []))
        strategy = result.get("strategy", "unknown")
        
        # 打印策略信息（用于调试）
        print(f"[策略] {format_strategy_name(strategy)}: {request.message[:50]}...")
        
        schedule_background_task(
            persist_chat_artifacts_async(
                user_query=request.message,
                ai_response=answer,
                sources=sources,
                strategy=strategy,
                session_id=session_id,
                request_id=request_id,
                sender=sender,
                response_time_ms=response_time_ms,
                user_id=request.user_id,
                session_title=request.session_title,
                stream=False,
            ),
            name=f"persist-chat-{request_id}",
        )
        
        return AIChatResponse(
            success=True,
            answer=answer,
            sources=sources,
            references=references,
            strategy=strategy,
            timestamp=datetime.now().isoformat()
        )
        
    except Exception as e:
        print(f"❌ AI推理出错: {str(e)}")
        raise HTTPException(status_code=500, detail=f"AI服务出错: {str(e)}")


@app.post("/api/chat/ai/stream", tags=["AI对话"])
async def ai_chat_stream(request: AIChatRequest):
    """
    AI对话接口（流式响应）
    
    以流式方式返回AI回答，适合长文本输出
    
    - **message**: 用户问题（必填，1-2000字符）
    - **session_id**: 会话ID（建议传入）
    - **sender**: 发送者标识（兼容旧接口）
    """
    # 验证消息
    is_valid, error_msg = validate_message(request.message)
    if not is_valid:
        raise HTTPException(status_code=400, detail=error_msg)
    
    session_id = resolve_session_id(request)
    sender = sanitize_sender(request.sender)
    history = await load_session_history_async(session_id)
    request_id = str(uuid.uuid4())
    
    async def generate_stream():
        try:
            start_time = time.time()
            prepared = await prepare_dialogue_async(request.message, session_id, history)

            strategy = prepared.get("strategy", "unknown")
            sources = [clean_source_name(s) for s in prepared.get("sources", [])]
            references = normalize_reference_items(prepared.get("references", []))
            print(f"[策略] {format_strategy_name(strategy)} (流式): {request.message[:50]}...")

            answer_chunks: List[str] = []
            async for chunk in iterate_dialogue_stream(prepared):
                answer_chunks.append(chunk)
                yield chunk

            answer = "".join(answer_chunks)
            response_time_ms = int((time.time() - start_time) * 1000)

            if sources:
                yield f"\n\n[参考来源: {', '.join(sources)}]"
            if references:
                yield f"\n\n[参考资料JSON]{json.dumps(references, ensure_ascii=False)}[/参考资料JSON]"

            await finalize_dialogue_async(session_id, request.message, answer)
            
            schedule_background_task(
                persist_chat_artifacts_async(
                    user_query=request.message,
                    ai_response=answer,
                    sources=sources,
                    strategy=strategy,
                    session_id=session_id,
                    request_id=request_id,
                    sender=sender,
                    response_time_ms=response_time_ms,
                    user_id=request.user_id,
                    session_title=request.session_title,
                    stream=True,
                ),
                name=f"persist-chat-stream-{request_id}",
            )
            
        except Exception as e:
            print(f"❌ 流式AI推理出错: {str(e)}")
            yield f"\n\n[错误] AI服务暂时不可用: {str(e)}"
    
    return StreamingResponse(
        generate_stream(),
        media_type="text/plain; charset=utf-8"
    )


@app.post("/api/session/clear", tags=["会话管理"])
async def clear_session(request: ClearSessionRequest):
    """
    清除指定会话的缓存
    
    - **session_id**: 会话ID（必填）
    """
    session_id = sanitize_sender(request.session_id)
    conversation_cache.clear_session(session_id)
    if dialogue_service is not None:
        try:
            dialogue_service.clear_history(session_id)
        except Exception:
            pass
    
    return {
        "success": True,
        "message": f"session {session_id} 的会话已清除",
        "timestamp": datetime.now().isoformat()
    }


@app.get("/api/session/stats", tags=["会话管理"])
async def get_session_stats():
    """获取会话统计信息"""
    from main.conversation_cache import ConversationCache
    
    return {
        "active_sessions": conversation_cache.get_active_sessions_count(),
        "max_history_rounds": ConversationCache.MAX_HISTORY_ROUNDS,
        "session_timeout_minutes": ConversationCache.SESSION_TIMEOUT_MINUTES,
        "timestamp": datetime.now().isoformat()
    }


@app.get("/api/logs/stats", tags=["日志管理"])
async def get_log_stats():
    """获取日志统计信息"""
    return chat_logger.get_log_stats()


@app.post("/api/config/reload", tags=["配置管理"])
async def reload_config(_: None = Depends(verify_internal_token)):
    """
    重新加载配置（API密钥等）
    
    从数据库重新加载API密钥配置，无需重启服务
    """
    try:
        from src.config.config import reload_api_keys
        from src.generation.llm_client_impl import LLMManager, mask_key_fingerprint
        from src.pipeline.dialogue_pipeline import DialogueService, get_dialogue_service
        from src.retrieval.hybrid_retriever_impl import RetrieverManager
        from src.retrieval.reranker_impl import RerankerManager

        reload_api_keys()
        LLMManager.reset()
        RetrieverManager.reset()
        RerankerManager.reset()
        DialogueService._instance = None
        DialogueService._pipeline = None

        global dialogue_service
        dialogue_service = get_dialogue_service()
        llm = LLMManager.get_llm()
        logger.info(
            f"Config reload applied pid={os.getpid()} "
            f"provider={getattr(llm, 'provider', 'unknown')} "
            f"key_fp={mask_key_fingerprint(getattr(llm, 'api_key', ''))}"
        )
        
        return {
            "success": True,
            "message": "配置重载成功",
            "timestamp": datetime.now().isoformat()
        }
    except Exception as e:
        logger.error(f"配置重载失败: {e}")
        raise HTTPException(status_code=500, detail=f"配置重载失败: {str(e)}")


@app.post("/api/vectorstore/reload", tags=["配置管理"])
async def reload_vectorstore(_: None = Depends(verify_internal_token)):
    """
    重新加载向量数据库
    
    重置向量数据库管理器缓存，重新加载磁盘数据。
    同时重置 BM25 索引和检索器缓存。
    线程安全：在重载期间，其他请求会短暂等待，不会失败。
    """
    try:
        from src.storage.vector_db_impl import VectorDatabaseManager
        
        VectorDatabaseManager._reload_in_progress = True
        start_time = time.time()
        
        VectorDatabaseManager.reset()
        
        try:
            from src.retrieval.bm25_retriever import BM25Manager
            BM25Manager.reset()
            logger.info("BM25 索引已重置")
        except ImportError:
            pass
        
        try:
            from src.retrieval.hybrid_retriever_impl import RetrieverManager
            RetrieverManager.reset()
            logger.info("检索器缓存已重置")
        except ImportError:
            pass
        
        faq_count = VectorDatabaseManager.get_faq_db().get_count()
        doc_count = VectorDatabaseManager.get_doc_db().get_count()
        
        duration_ms = (time.time() - start_time) * 1000
        VectorDatabaseManager._reload_in_progress = False
        
        return {
            "success": True,
            "message": "向量数据库重载成功",
            "faq_count": faq_count,
            "doc_count": doc_count,
            "duration_ms": round(duration_ms, 2),
            "timestamp": datetime.now().isoformat()
        }
    except Exception as e:
        VectorDatabaseManager._reload_in_progress = False
        logger.error(f"向量数据库重载失败: {e}")
        raise HTTPException(status_code=500, detail=f"向量数据库重载失败: {str(e)}")


# ==================== 错误处理 ====================

@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """全局异常处理"""
    print(f"❌ 全局异常: {str(exc)}")
    return JSONResponse(
        status_code=500,
        content={
            "success": False,
            "error": "服务器内部错误",
            "detail": str(exc),
            "timestamp": datetime.now().isoformat()
        }
    )


# ==================== 主入口 ====================

def main():
    """主函数 - 启动Uvicorn服务器"""
    print("""
╔══════════════════════════════════════════════════════════════╗
║                                                              ║
║           🍵 茶叶知识问答系统 - AI服务启动器                     ║
║                                                              ║
╚══════════════════════════════════════════════════════════════╝
    """)
    
    # 启动Uvicorn服务器
    uvicorn.run(
        "main.main:app",
        host=HOST,
        port=PORT,
        workers=WORKERS,
        reload=False,
        log_level="info",
        access_log=True,
        limit_concurrency=LIMIT_CONCURRENCY,
        timeout_keep_alive=TIMEOUT_KEEP_ALIVE,
    )


if __name__ == "__main__":
    main()
