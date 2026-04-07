@echo off
chcp 65001 >nul
echo ==========================================
echo 启动茶叶知识问答助手 - Streamlit 版
echo ==========================================
echo.

REM 激活 conda 环境
call conda activate rasa

REM 检查 sentence-transformers 是否安装
python -c "import sentence_transformers" 2>nul
if errorlevel 1 (
    echo 正在安装 sentence-transformers...
    pip install sentence-transformers
)

echo.
echo 启动 Streamlit 应用...
echo.

REM 启动 Streamlit
streamlit run app.py

pause
