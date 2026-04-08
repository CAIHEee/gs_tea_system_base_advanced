"""
服务配置文件

包含 Uvicorn 服务器配置和环境变量设置
"""

import os
from typing import Dict, Any

from main.env_loader import load_local_env

load_local_env()


class ServerConfig:
    """服务器配置类"""
    
    # 基础配置
    HOST: str = os.getenv("HOST", "0.0.0.0")
    PORT: int = int(os.getenv("PORT", 8000))
    WORKERS: int = int(os.getenv("WORKERS", 1))
    
    # Uvicorn 配置
    RELOAD: bool = os.getenv("RELOAD", "false").lower() == "true"
    LOG_LEVEL: str = os.getenv("LOG_LEVEL", "info")
    ACCESS_LOG: bool = os.getenv("ACCESS_LOG", "true").lower() == "true"
    
    # 性能配置
    LIMIT_CONCURRENCY: int = int(os.getenv("LIMIT_CONCURRENCY", 100))
    TIMEOUT_KEEP_ALIVE: int = int(os.getenv("TIMEOUT_KEEP_ALIVE", 5))
    BLOCKING_IO_MAX_WORKERS: int = int(os.getenv("BLOCKING_IO_MAX_WORKERS", 16))
    
    # SSL 配置（生产环境）
    SSL_KEYFILE: str = os.getenv("SSL_KEYFILE", "")
    SSL_CERTFILE: str = os.getenv("SSL_CERTFILE", "")
    
    @classmethod
    def get_uvicorn_config(cls) -> Dict[str, Any]:
        """获取 Uvicorn 配置字典"""
        config = {
            "host": cls.HOST,
            "port": cls.PORT,
            "workers": cls.WORKERS,
            "reload": cls.RELOAD,
            "log_level": cls.LOG_LEVEL,
            "access_log": cls.ACCESS_LOG,
            "limit_concurrency": cls.LIMIT_CONCURRENCY,
            "timeout_keep_alive": cls.TIMEOUT_KEEP_ALIVE,
        }
        
        # 如果配置了 SSL
        if cls.SSL_KEYFILE and cls.SSL_CERTFILE:
            config["ssl_keyfile"] = cls.SSL_KEYFILE
            config["ssl_certfile"] = cls.SSL_CERTFILE
        
        return config
    
    @classmethod
    def print_config(cls):
        """打印当前配置"""
        print("=" * 50)
        print("服务器配置:")
        print(f"  HOST: {cls.HOST}")
        print(f"  PORT: {cls.PORT}")
        print(f"  WORKERS: {cls.WORKERS}")
        print(f"  RELOAD: {cls.RELOAD}")
        print(f"  LOG_LEVEL: {cls.LOG_LEVEL}")
        print(f"  ACCESS_LOG: {cls.ACCESS_LOG}")
        print(f"  LIMIT_CONCURRENCY: {cls.LIMIT_CONCURRENCY}")
        print(f"  TIMEOUT_KEEP_ALIVE: {cls.TIMEOUT_KEEP_ALIVE}")
        print(f"  BLOCKING_IO_MAX_WORKERS: {cls.BLOCKING_IO_MAX_WORKERS}")
        print("=" * 50)


# 便捷访问
config = ServerConfig
