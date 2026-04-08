@echo off
chcp 65001 >nul
echo 🍵 启动茶叶客服助手 Web 服务...
echo.

REM 设置环境变量（可根据需要修改）
set WEB_PORT=8080
set RAG_API_URL=http://localhost:8000
set ADMIN_API_URL=http://localhost:8001

echo 📍 服务端口: %WEB_PORT%
echo 🔗 RAG API: %RAG_API_URL%
echo 🔗 Admin API: %ADMIN_API_URL%
echo.

REM 启动服务
python server.py

pause
