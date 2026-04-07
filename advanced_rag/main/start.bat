@echo off
chcp 65001 >nul
title 茶叶知识问答系统 - AI服务

echo.
echo ╔══════════════════════════════════════════════════════════════╗
echo ║                                                              ║
echo ║           🍵 茶叶知识问答系统 - AI服务启动器                     ║
echo ║                                                              ║
echo ╚══════════════════════════════════════════════════════════════╝
echo.

REM 设置工作目录
cd /d "%~dp0"
cd ..

REM 检查Python环境
echo [检查] Python环境...
python --version >nul 2>&1
if errorlevel 1 (
    echo [错误] 未找到Python，请确保Python已安装并添加到PATH
    pause
    exit /b 1
)
echo [成功] Python环境正常

REM 检查依赖
echo [检查] 依赖包...
python -c "import fastapi, uvicorn, pydantic" >nul 2>&1
if errorlevel 1 (
    echo [警告] 缺少依赖包，正在安装...
    pip install fastapi uvicorn pydantic -q
    if errorlevel 1 (
        echo [错误] 依赖安装失败
        pause
        exit /b 1
    )
)
echo [成功] 依赖包已安装

echo.
echo [启动] 正在启动服务...
echo [信息] 默认地址: http://localhost:8000
echo [信息] API文档: http://localhost:8000/docs
echo [信息] 按 Ctrl+C 停止服务
echo.

REM 启动服务
python -m main.run

if errorlevel 1 (
    echo.
    echo [错误] 服务启动失败
    pause
)
