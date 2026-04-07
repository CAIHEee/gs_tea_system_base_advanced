#!/usr/bin/env python3
"""
启动 Streamlit 应用的辅助脚本
确保在正确的环境中运行
"""

import subprocess
import sys
import os
from pathlib import Path

def get_conda_python():
    """获取 conda 环境的 Python 路径"""
    # 尝试找到 conda 环境的 Python
    conda_env = os.environ.get('CONDA_DEFAULT_ENV', 'rasa')
    
    # 常见的 conda 路径
    possible_paths = [
        Path.home() / "anaconda3" / "envs" / conda_env / "python.exe",
        Path.home() / "miniconda3" / "envs" / conda_env / "python.exe",
        Path("E:") / "App" / "anaconda3" / "envs" / conda_env / "python.exe",
        Path("C:") / "ProgramData" / "anaconda3" / "envs" / conda_env / "python.exe",
    ]
    
    for path in possible_paths:
        if path.exists():
            return str(path)
    
    # 如果找不到，返回当前 Python
    return sys.executable

def main():
    """主函数"""
    print("=" * 50)
    print("茶叶知识问答助手 - Streamlit 启动器")
    print("=" * 50)
    print()
    
    # 获取正确的 Python 解释器
    python_exe = get_conda_python()
    print(f"使用 Python: {python_exe}")
    print(f"当前环境: {os.environ.get('CONDA_DEFAULT_ENV', '未知')}")
    print()
    
    # 检查依赖
    print("检查依赖...")
    result = subprocess.run(
        [python_exe, "-c", "import streamlit; import sentence_transformers; print('所有依赖已安装')"],
        capture_output=True,
        text=True
    )
    
    if result.returncode != 0:
        print("✗ 依赖检查失败")
        print(result.stderr)
        print("\n请确保在正确的 conda 环境中运行:")
        print("  conda activate rasa")
        return 1
    
    print("✓ 所有依赖已安装")
    print()
    print("启动 Streamlit 应用...")
    print()
    
    # 启动 Streamlit
    subprocess.call([python_exe, "-m", "streamlit", "run", "app.py"])
    
    return 0

if __name__ == "__main__":
    sys.exit(main())
