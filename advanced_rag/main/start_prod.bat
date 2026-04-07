@echo off
chcp 65001 >nul
title 茶叶知识问答系统 - AI服务 (生产模式)

echo.
echo ╔══════════════════════════════════════════════════════════════╗
echo ║                    🍵 生产模式启动                           ║
echo ║              (多工作进程，适用于生产环境)                      ║
echo ╚══════════════════════════════════════════════════════════════╝
echo.

cd /d "%~dp0"
cd ..

echo [启动] 生产模式 (多工作进程)...
echo [信息] 默认地址: http://localhost:8000
echo [信息] API文档: http://localhost:8000/docs
echo [信息] 按 Ctrl+C 停止服务
echo.

python -m main.start_server --prod

pause
