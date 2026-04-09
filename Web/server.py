"""
茶叶客服助手 Web 服务
使用 FastAPI + Uvicorn 提供静态文件服务和 API 代理
"""

import os
import logging
from pathlib import Path
from typing import Optional
from datetime import datetime

import httpx
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware

# 配置
WEB_PORT = int(os.getenv("WEB_PORT", "8080"))
RAG_API_URL = os.getenv("RAG_API_URL", "http://localhost:8000")
ADMIN_API_URL = os.getenv("ADMIN_API_URL", "http://localhost:8001")

# 获取当前文件所在目录
BASE_DIR = Path(__file__).parent.resolve()

app = FastAPI(
    title="茶叶客服助手 Web",
    description="茶叶知识问答系统前端服务",
    version="1.0.0"
)

logger = logging.getLogger("tea-web")
if not logger.handlers:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    )

# CORS 配置（允许所有来源，生产环境应限制）
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# HTTP 客户端
http_client = httpx.AsyncClient(timeout=60.0)


@app.on_event("shutdown")
async def shutdown_event():
    """关闭时清理HTTP客户端"""
    await http_client.aclose()


@app.on_event("startup")
async def startup_event():
    """记录 Web 服务启动时间"""
    logger.info(
        "Service startup timestamp startup_at=%s pid=%s host=%s port=%s rag_api=%s admin_api=%s",
        datetime.now().isoformat(),
        os.getpid(),
        "0.0.0.0",
        WEB_PORT,
        RAG_API_URL,
        ADMIN_API_URL,
    )


@app.get("/health")
async def health_check():
    """健康检查接口"""
    return {"status": "ok", "service": "tea-web"}


@app.get("/api/config")
async def get_config():
    """获取前端配置（API地址等）"""
    return {
        "rag_api_base_url": "",  # 空字符串表示使用相对路径（同域）
        "admin_api_base_url": "",
    }


# 代理 RAG API 请求
@app.api_route("/rag/{path:path}", methods=["GET", "POST", "PUT", "DELETE", "PATCH"])
async def proxy_rag_api(request: Request, path: str):
    """代理到 RAG 服务"""
    target_url = f"{RAG_API_URL}/{path}"

    # 获取请求方法和内容
    method = request.method
    headers = dict(request.headers)
    headers.pop("host", None)  # 移除host头
    headers.pop("content-length", None)
    headers.pop("transfer-encoding", None)

    try:
        body = await request.body()

        # 流式响应用来处理聊天流
        if path == "api/chat/ai/stream":
            async def stream_response():
                async with httpx.AsyncClient(timeout=300.0) as client:
                    async with client.stream(
                        method=method,
                        url=target_url,
                        headers=headers,
                        content=body,
                        params=request.query_params
                    ) as response:
                        async for chunk in response.aiter_raw():
                            yield chunk

            return StreamingResponse(
                stream_response(),
                media_type="text/plain",
                headers={
                    "Cache-Control": "no-cache",
                    "X-Accel-Buffering": "no",
                }
            )

        # 普通请求
        response = await http_client.request(
            method=method,
            url=target_url,
            headers=headers,
            content=body,
            params=request.query_params
        )

        # 使用普通Response避免内容长度不匹配问题
        from fastapi.responses import Response
        response_headers = {
            k: v for k, v in response.headers.items()
            if k.lower() not in ['content-length', 'transfer-encoding', 'content-encoding']
        }

        return Response(
            content=response.content,
            status_code=response.status_code,
            headers=response_headers,
            media_type=response.headers.get('content-type')
        )
    except httpx.RequestError as e:
        raise HTTPException(status_code=503, detail=f"RAG服务不可用: {str(e)}")


# 代理 Admin API 请求
@app.api_route("/admin/{path:path}", methods=["GET", "POST", "PUT", "DELETE", "PATCH"])
async def proxy_admin_api(request: Request, path: str):
    """代理到 Admin 服务"""
    target_url = f"{ADMIN_API_URL}/{path}"

    method = request.method
    headers = dict(request.headers)
    headers.pop("host", None)
    # 移除可能导致问题的头
    headers.pop("content-length", None)
    headers.pop("transfer-encoding", None)

    try:
        body = await request.body()

        response = await http_client.request(
            method=method,
            url=target_url,
            headers=headers,
            content=body,
            params=request.query_params
        )

        # 使用普通Response而不是StreamingResponse，避免内容长度不匹配问题
        from fastapi.responses import Response
        response_headers = {
            k: v for k, v in response.headers.items()
            if k.lower() not in ['content-length', 'transfer-encoding', 'content-encoding']
        }

        return Response(
            content=response.content,
            status_code=response.status_code,
            headers=response_headers,
            media_type=response.headers.get('content-type')
        )
    except httpx.RequestError as e:
        raise HTTPException(status_code=503, detail=f"Admin服务不可用: {str(e)}")


# 静态文件服务
@app.get("/", response_class=HTMLResponse)
async def serve_index():
    """提供首页"""
    index_path = BASE_DIR / "index.html"
    if index_path.exists():
        return FileResponse(index_path)
    raise HTTPException(status_code=404, detail="首页未找到")


@app.get("/{file_path:path}")
async def serve_static(file_path: str):
    """提供静态文件"""
    # 排除API路径
    if file_path.startswith(("api/", "rag/", "admin/")):
        raise HTTPException(status_code=404, detail="Not found")
    
    file_full_path = BASE_DIR / file_path
    
    # 安全检查：确保文件在BASE_DIR内
    try:
        file_full_path.relative_to(BASE_DIR)
    except ValueError:
        raise HTTPException(status_code=403, detail="Access denied")
    
    if file_full_path.exists() and file_full_path.is_file():
        return FileResponse(file_full_path)
    
    # 如果是目录或不存在，返回首页（支持前端路由）
    index_path = BASE_DIR / "index.html"
    if index_path.exists():
        return FileResponse(index_path)
    
    raise HTTPException(status_code=404, detail="文件未找到")


if __name__ == "__main__":
    import uvicorn
    
    print(f"🍵 茶叶客服助手 Web 服务启动中...")
    print(f"📍 服务地址: http://localhost:{WEB_PORT}")
    print(f"🔗 RAG API: {RAG_API_URL}")
    print(f"🔗 Admin API: {ADMIN_API_URL}")
    print(f"📁 静态文件目录: {BASE_DIR}")
    
    uvicorn.run(
        "server:app",
        host="0.0.0.0",
        port=WEB_PORT,
        reload=False,
        access_log=True
    )
