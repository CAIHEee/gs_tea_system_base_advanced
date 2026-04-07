@echo off
setlocal

cd /d "%~dp0"

echo ========================================
echo Tea Bot Knowledge QA System - Admin Backend
echo ========================================
echo.

set "PYTHON_CMD="
where python >nul 2>&1
if not errorlevel 1 set "PYTHON_CMD=python"

if not defined PYTHON_CMD (
    where py >nul 2>&1
    if not errorlevel 1 set "PYTHON_CMD=py -3"
)

if not defined PYTHON_CMD (
    echo [ERROR] Python was not found in PATH.
    echo Please install Python or activate the correct virtual environment first.
    pause
    exit /b 1
)

echo Checking Python environment...
call %PYTHON_CMD% --version
if errorlevel 1 (
    echo [ERROR] Failed to run Python.
    pause
    exit /b 1
)

echo Checking dependencies...
call %PYTHON_CMD% -c "import fastapi, uvicorn" >nul 2>&1
if errorlevel 1 (
    echo Installing dependencies...
    call %PYTHON_CMD% -m pip install -r requirements.txt
    if errorlevel 1 (
        echo [ERROR] Failed to install dependencies.
        pause
        exit /b 1
    )
)

echo.
echo Starting service...
echo Service URL: http://localhost:8001
echo API Docs:    http://localhost:8001/docs
echo.

call %PYTHON_CMD% -m uvicorn app.main:app --host 0.0.0.0 --port 8001
set "EXIT_CODE=%ERRORLEVEL%"

if not "%EXIT_CODE%"=="0" (
    echo.
    echo [ERROR] Service exited with code %EXIT_CODE%.
)

pause
exit /b %EXIT_CODE%
