@echo off
chcp 65001 >nul
title 茶叶知识问答系统 - AI服务 (开发模式)

echo.
echo ╔══════════════════════════════════════════════════════════════╗
echo ║                    🍵 开发模式启动                           ║
echo ║              (支持热重载，适用于开发环境)                      ║
echo ╚══════════════════════════════════════════════════════════════╝
echo.

cd /d "%~dp0"
cd ..

echo [启动] 开发模式 (热重载已启用)...
echo [信息] 默认地址: http://localhost:8000
echo [信息] API文档: http://localhost:8000/docs
echo [信息] 按 Ctrl+C 停止服务
echo.

python -m main.start_server --dev

pause
