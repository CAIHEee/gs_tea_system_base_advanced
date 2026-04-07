"""
快捷启动脚本

最简单的启动方式
"""

import os
import sys

# 添加项目根目录到路径
current_dir = os.path.dirname(os.path.abspath(__file__))
parent_dir = os.path.dirname(current_dir)
sys.path.insert(0, parent_dir)

from main.main import main

if __name__ == "__main__":
    main()
