"""
服务器启动脚本

提供多种方式启动 Uvicorn 服务
"""

import os
import sys
import argparse

# 添加项目根目录到路径
current_dir = os.path.dirname(os.path.abspath(__file__))
parent_dir = os.path.dirname(current_dir)
sys.path.insert(0, parent_dir)

import uvicorn
from main.config import ServerConfig


def start_development():
    """开发模式启动 - 支持热重载"""
    print("""
╔══════════════════════════════════════════════════════════════╗
║                    🍵 开发模式启动                             ║
║              (支持热重载，适用于开发环境)                         ║
╚══════════════════════════════════════════════════════════════╝
    """)
    
    uvicorn.run(
        "main.main:app",
        host=ServerConfig.HOST,
        port=ServerConfig.PORT,
        reload=True,
        log_level="debug",
        access_log=True
    )


def start_production():
    """生产模式启动 - 单进程高性能模式
    
    注意：由于模型加载占用大量内存，不使用多进程模式。
    使用单进程 + 异步方式处理并发，配合外部负载均衡实现扩展。
    """
    print("""
╔══════════════════════════════════════════════════════════════╗
║                    🍵 生产模式启动                             ║
║           (单进程异步模式，避免多进程内存爆炸)                    ║
╚══════════════════════════════════════════════════════════════╝
    """)
    
    print("⚠️  注意：模型加载占用大量内存，已禁用多进程模式")
    print("💡 建议：如需扩展，请使用多个服务实例 + 负载均衡")
    print()
    
    uvicorn.run(
        "main.main:app",
        host=ServerConfig.HOST,
        port=ServerConfig.PORT,
        workers=1,  # 强制单进程，避免模型重复加载
        reload=False,
        log_level="info",
        access_log=True,
        # 性能优化参数
        limit_concurrency=100,  # 限制并发连接数
        timeout_keep_alive=5,   # 连接保持超时
    )


def start_single():
    """单进程模式启动 - 适用于调试"""
    print("""
╔══════════════════════════════════════════════════════════════╗
║                   🍵 单进程模式启动                            ║
║              (单进程单线程，适用于调试)                          ║
╚══════════════════════════════════════════════════════════════╝
    """)
    
    uvicorn.run(
        "main.main:app",
        host=ServerConfig.HOST,
        port=ServerConfig.PORT,
        workers=1,
        reload=False,
        log_level="debug",
        access_log=True
    )


def main():
    """主函数"""
    parser = argparse.ArgumentParser(
        description="茶叶知识问答系统 - 服务启动器",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  python start_server.py              # 默认单进程模式
  python start_server.py --dev        # 开发模式（热重载）
  python start_server.py --prod       # 生产模式（多进程）
  python start_server.py --port 8080  # 指定端口
        """
    )
    
    parser.add_argument(
        "--dev", "-d",
        action="store_true",
        help="开发模式（启用热重载）"
    )
    
    parser.add_argument(
        "--prod", "-p",
        action="store_true",
        help="生产模式（多工作进程）"
    )
    
    parser.add_argument(
        "--host",
        type=str,
        default=None,
        help=f"服务主机地址 (默认: {ServerConfig.HOST})"
    )
    
    parser.add_argument(
        "--port",
        type=int,
        default=None,
        help=f"服务端口 (默认: {ServerConfig.PORT})"
    )
    
    parser.add_argument(
        "--workers",
        type=int,
        default=None,
        help=f"工作进程数 (默认: {ServerConfig.WORKERS})"
    )
    
    args = parser.parse_args()
    
    # 应用命令行参数
    if args.host:
        os.environ["HOST"] = args.host
        ServerConfig.HOST = args.host
    
    if args.port:
        os.environ["PORT"] = str(args.port)
        ServerConfig.PORT = args.port
    
    if args.workers:
        os.environ["WORKERS"] = str(args.workers)
        ServerConfig.WORKERS = args.workers
    
    # 打印配置
    ServerConfig.print_config()
    
    # 根据参数选择启动模式
    if args.dev:
        start_development()
    elif args.prod:
        start_production()
    else:
        start_single()


if __name__ == "__main__":
    main()
