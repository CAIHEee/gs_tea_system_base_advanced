"""
直接在 rasa 环境中运行 Streamlit
使用方法: 先激活 rasa 环境，然后运行此脚本
"""

import sys
import os

# 打印当前环境信息
print(f"Python 路径: {sys.executable}")
print(f"Python 版本: {sys.version}")
print(f"CONDA_DEFAULT_ENV: {os.environ.get('CONDA_DEFAULT_ENV', '未设置')}")
print()

# 检查依赖
try:
    import streamlit
    print(f"✓ streamlit 版本: {streamlit.__version__}")
except ImportError as e:
    print(f"✗ streamlit 未安装: {e}")
    sys.exit(1)

try:
    import sentence_transformers
    print(f"✓ sentence-transformers 已安装")
except ImportError as e:
    print(f"✗ sentence-transformers 未安装: {e}")
    sys.exit(1)

print()
print("=" * 50)
print("启动 Streamlit 应用...")
print("=" * 50)
print()

# 启动 streamlit
import subprocess
subprocess.call([sys.executable, "-m", "streamlit", "run", "app.py"])
