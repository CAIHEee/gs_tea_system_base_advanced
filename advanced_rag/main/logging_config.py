"""
日志规范模块

实现企业级日志管理，包括：
- 结构化JSON日志格式
- 日志级别划分
- 关键信息记录
- 日志轮转和清理策略
"""

import os
import sys
import json
import logging
import traceback
from datetime import datetime
from typing import Dict, Any, Optional
from functools import wraps
import threading


class LogLevel:
    """日志级别定义"""
    DEBUG = "DEBUG"
    INFO = "INFO"
    WARNING = "WARNING"
    ERROR = "ERROR"
    CRITICAL = "CRITICAL"


class JSONFormatter(logging.Formatter):
    """JSON格式日志格式化器
    
    输出结构化JSON日志，便于日志系统解析和分析
    """
    
    def __init__(self, service_name: str = "tea-rag-service", environment: str = "production"):
        super().__init__()
        self.service_name = service_name
        self.environment = environment
    
    def format(self, record: logging.LogRecord) -> str:
        exc_info = record.exc_info if isinstance(record.exc_info, tuple) else None
        log_data = {
            "timestamp": datetime.now().isoformat(),
            "level": record.levelname,
            "level_num": record.levelno,
            "message": record.getMessage(),
            "logger": record.name,
            "module": record.module,
            "function": record.funcName,
            "line": record.lineno,
            "service": self.service_name,
            "environment": self.environment,
            "thread_id": threading.current_thread().ident,
            "thread_name": threading.current_thread().name,
        }
        
        if hasattr(record, 'extra_data') and record.extra_data:
            log_data["extra"] = record.extra_data
        
        if hasattr(record, 'request_id'):
            log_data["request_id"] = record.request_id
        
        if hasattr(record, 'user_id'):
            log_data["user_id"] = record.user_id
        
        if exc_info:
            log_data["exception"] = {
                "type": exc_info[0].__name__ if exc_info[0] else None,
                "message": str(exc_info[1]) if exc_info[1] else None,
                "traceback": traceback.format_exception(*exc_info) if exc_info[0] else None
            }
        
        return json.dumps(log_data, ensure_ascii=False, default=str)


class TextFormatter(logging.Formatter):
    """文本格式日志格式化器（开发环境使用）
    
    输出人类可读的文本格式日志
    """
    
    COLORS = {
        'DEBUG': '\033[36m',     # 青色
        'INFO': '\033[32m',      # 绿色
        'WARNING': '\033[33m',   # 黄色
        'ERROR': '\033[31m',     # 红色
        'CRITICAL': '\033[35m',  # 紫色
    }
    RESET = '\033[0m'
    
    def format(self, record: logging.LogRecord) -> str:
        exc_info = record.exc_info if isinstance(record.exc_info, tuple) else None
        color = self.COLORS.get(record.levelname, '')
        timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S.%f')[:-3]
        
        base_msg = f"[{timestamp}] {color}{record.levelname:8}{self.RESET} [{record.name}] {record.getMessage()}"
        
        if hasattr(record, 'extra_data') and record.extra_data:
            base_msg += f" | extra: {json.dumps(record.extra_data, ensure_ascii=False)}"
        
        if exc_info:
            base_msg += f"\n{''.join(traceback.format_exception(*exc_info))}"
        
        return base_msg


class StructuredLogger:
    """结构化日志记录器
    
    提供企业级日志功能：
    - 支持JSON和文本两种格式
    - 支持请求追踪
    - 支持业务指标记录
    - 支持性能监控
    """
    
    _instance = None
    _lock = threading.Lock()
    
    def __new__(cls, *args, **kwargs):
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
        return cls._instance
    
    def __init__(
        self,
        name: str = "tea-rag",
        level: str = "INFO",
        log_dir: str = None,
        json_format: bool = True,
        service_name: str = "tea-rag-service",
        environment: str = "production"
    ):
        if hasattr(self, '_initialized') and self._initialized:
            return
        
        self.name = name
        self.level = getattr(logging, level.upper(), logging.INFO)
        self.service_name = service_name
        self.environment = environment
        
        if log_dir is None:
            current_file = os.path.abspath(__file__)
            main_dir = os.path.dirname(current_file)
            project_root = os.path.dirname(main_dir)
            log_dir = os.path.join(project_root, 'logs')
        
        self.log_dir = log_dir
        os.makedirs(log_dir, exist_ok=True)
        
        self.logger = logging.getLogger(name)
        self.logger.setLevel(self.level)
        self.logger.handlers.clear()
        
        self._setup_handlers(json_format)
        
        self._initialized = True
    
    def _setup_handlers(self, json_format: bool):
        """设置日志处理器"""
        formatter = JSONFormatter(self.service_name, self.environment) if json_format else TextFormatter()
        
        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setLevel(self.level)
        console_handler.setFormatter(formatter)
        self.logger.addHandler(console_handler)
        
        info_handler = logging.FileHandler(
            os.path.join(self.log_dir, 'app.log'),
            encoding='utf-8'
        )
        info_handler.setLevel(logging.INFO)
        info_handler.setFormatter(formatter)
        self.logger.addHandler(info_handler)
        
        error_handler = logging.FileHandler(
            os.path.join(self.log_dir, 'error.log'),
            encoding='utf-8'
        )
        error_handler.setLevel(logging.ERROR)
        error_handler.setFormatter(formatter)
        self.logger.addHandler(error_handler)
    
    def _log(self, level: str, message: str, extra: Dict[str, Any] = None, 
             exc_info: bool = False, **kwargs):
        """内部日志方法"""
        log_level = getattr(logging, level.upper(), logging.INFO)
        
        resolved_exc_info = None
        if exc_info is True:
            resolved_exc_info = sys.exc_info()
        elif isinstance(exc_info, tuple):
            resolved_exc_info = exc_info

        record = self.logger.makeRecord(
            self.name, log_level, "", 0, message, (), resolved_exc_info
        )
        
        if extra:
            record.extra_data = extra
        
        for key, value in kwargs.items():
            setattr(record, key, value)
        
        self.logger.handle(record)
    
    def debug(self, message: str, extra: Dict[str, Any] = None, **kwargs):
        """调试日志"""
        self._log('DEBUG', message, extra, **kwargs)
    
    def info(self, message: str, extra: Dict[str, Any] = None, **kwargs):
        """信息日志"""
        self._log('INFO', message, extra, **kwargs)
    
    def warning(self, message: str, extra: Dict[str, Any] = None, **kwargs):
        """警告日志"""
        self._log('WARNING', message, extra, **kwargs)
    
    def error(self, message: str, extra: Dict[str, Any] = None, 
              exc_info: bool = False, **kwargs):
        """错误日志"""
        self._log('ERROR', message, extra, exc_info=exc_info, **kwargs)
    
    def critical(self, message: str, extra: Dict[str, Any] = None, 
                 exc_info: bool = False, **kwargs):
        """严重错误日志"""
        self._log('CRITICAL', message, extra, exc_info=exc_info, **kwargs)
    
    def log_request(self, request_id: str, method: str, path: str, 
                    user_id: str = None, extra: Dict[str, Any] = None):
        """记录请求日志"""
        data = {
            "type": "request",
            "method": method,
            "path": path,
        }
        if extra:
            data.update(extra)
        
        self.info(f"Request: {method} {path}", extra=data, request_id=request_id, user_id=user_id)
    
    def log_response(self, request_id: str, status_code: int, duration_ms: float,
                     user_id: str = None, extra: Dict[str, Any] = None):
        """记录响应日志"""
        data = {
            "type": "response",
            "status_code": status_code,
            "duration_ms": round(duration_ms, 2),
        }
        if extra:
            data.update(extra)
        
        level = 'WARNING' if status_code >= 400 else 'INFO'
        self._log(level, f"Response: {status_code} ({duration_ms:.2f}ms)", 
                  extra=data, request_id=request_id, user_id=user_id)
    
    def log_llm_call(self, model: str, prompt_tokens: int, completion_tokens: int,
                     duration_ms: float, success: bool = True, extra: Dict[str, Any] = None):
        """记录LLM调用日志"""
        data = {
            "type": "llm_call",
            "model": model,
            "prompt_tokens": prompt_tokens,
            "completion_tokens": completion_tokens,
            "total_tokens": prompt_tokens + completion_tokens,
            "duration_ms": round(duration_ms, 2),
            "success": success,
        }
        if extra:
            data.update(extra)
        
        level = 'ERROR' if not success else 'INFO'
        self._log(level, f"LLM Call: {model} ({prompt_tokens + completion_tokens} tokens)", extra=data)
    
    def log_retrieval(self, query: str, num_results: int, duration_ms: float,
                      strategy: str = None, extra: Dict[str, Any] = None):
        """记录检索日志"""
        data = {
            "type": "retrieval",
            "query_length": len(query),
            "num_results": num_results,
            "duration_ms": round(duration_ms, 2),
            "strategy": strategy,
        }
        if extra:
            data.update(extra)
        
        self.info(f"Retrieval: {num_results} results ({duration_ms:.2f}ms)", extra=data)
    
    def log_error(self, error: Exception, context: Dict[str, Any] = None,
                  request_id: str = None, user_id: str = None):
        """记录错误日志"""
        data = {
            "type": "error",
            "error_type": type(error).__name__,
            "error_message": str(error),
        }
        if context:
            data["context"] = context
        
        self.error(f"Error: {type(error).__name__}: {str(error)}", 
                   extra=data, exc_info=True, request_id=request_id, user_id=user_id)
    
    def log_performance(self, operation: str, duration_ms: float, 
                        extra: Dict[str, Any] = None):
        """记录性能日志"""
        data = {
            "type": "performance",
            "operation": operation,
            "duration_ms": round(duration_ms, 2),
        }
        if extra:
            data.update(extra)
        
        level = 'WARNING' if duration_ms > 5000 else 'INFO'  # 超过5秒警告
        self._log(level, f"Performance: {operation} ({duration_ms:.2f}ms)", extra=data)
    
    def log_business_metric(self, metric_name: str, value: float, 
                            tags: Dict[str, str] = None):
        """记录业务指标"""
        data = {
            "type": "business_metric",
            "metric_name": metric_name,
            "value": value,
            "tags": tags or {},
        }
        self.info(f"Metric: {metric_name}={value}", extra=data)


def log_execution_time(operation: str = None):
    """函数执行时间装饰器"""
    import time
    
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            start_time = time.time()
            try:
                result = func(*args, **kwargs)
                duration_ms = (time.time() - start_time) * 1000
                logger.log_performance(
                    operation=operation or func.__name__,
                    duration_ms=duration_ms
                )
                return result
            except Exception as e:
                duration_ms = (time.time() - start_time) * 1000
                logger.log_error(e, context={"operation": operation or func.__name__, "duration_ms": duration_ms})
                raise
        return wrapper
    return decorator


def get_logger(name: str = "tea-rag", **kwargs) -> StructuredLogger:
    """获取日志实例"""
    return StructuredLogger(name=name, **kwargs)


logger = get_logger()
