"""
日志管理模块

提供对话日志记录、文件管理和清理功能
"""

import os
import glob
from datetime import datetime, timedelta
from typing import List, Optional


class ChatLogger:
    """对话日志管理器
    
    功能：
    - 记录对话日志到文件
    - 自动轮转大文件
    - 自动清理旧日志
    - 支持自定义日志目录
    """
    
    def __init__(self, log_dir: str = None, max_file_size: int = 10*1024*1024, keep_days: int = 90):
        """初始化日志管理器
        
        Args:
            log_dir: 日志目录路径，默认为项目根目录下的logs
            max_file_size: 单个日志文件最大大小（字节），默认10MB
            keep_days: 日志保留天数，默认90天
        """
        if log_dir is None:
            # 获取项目根目录（advanced_rag目录）
            current_file = os.path.abspath(__file__)
            main_dir = os.path.dirname(current_file)
            project_root = os.path.dirname(main_dir)
            log_dir = os.path.join(project_root, 'logs')
        
        self.log_dir = log_dir
        self.max_file_size = max_file_size
        self.keep_days = keep_days
        
        # 确保日志目录存在
        os.makedirs(self.log_dir, exist_ok=True)
    
    def _get_log_filename(self) -> str:
        """获取当前日志文件名"""
        return os.path.join(self.log_dir, f"chat_log_{datetime.now().strftime('%Y-%m-%d')}.txt")
    
    def _check_file_size(self, filepath: str) -> bool:
        """检查文件是否需要轮转
        
        Args:
            filepath: 文件路径
            
        Returns:
            bool: 是否需要轮转
        """
        if not os.path.exists(filepath):
            return False
        return os.path.getsize(filepath) > self.max_file_size
    
    def _rotate_file(self, filepath: str):
        """轮转日志文件
        
        Args:
            filepath: 当前日志文件路径
        """
        timestamp = datetime.now().strftime('%H%M%S')
        new_filename = os.path.join(
            self.log_dir, 
            f"chat_log_{datetime.now().strftime('%Y-%m-%d')}_{timestamp}.txt"
        )
        os.rename(filepath, new_filename)
        print(f"[日志轮转] 文件已重命名为: {new_filename}")
    
    def _clean_old_logs(self):
        """清理过期日志文件"""
        cutoff_date = datetime.now() - timedelta(days=self.keep_days)
        
        pattern = os.path.join(self.log_dir, 'chat_log_*.txt')
        for filepath in glob.glob(pattern):
            try:
                mtime = datetime.fromtimestamp(os.path.getmtime(filepath))
                if mtime < cutoff_date:
                    os.remove(filepath)
                    print(f"[日志清理] 已删除过期日志: {os.path.basename(filepath)}")
            except Exception as e:
                print(f"[日志清理] 删除失败 {filepath}: {e}")
    
    def save_log(self, user_query: str, ai_response: str, sources: Optional[List[str]] = None, 
                 strategy: str = None, sender: str = None):
        """保存对话日志
        
        Args:
            user_query: 用户问题
            ai_response: AI回答
            sources: 参考来源列表
            strategy: 处理策略
            sender: 发送者标识
        """
        log_filename = self._get_log_filename()
        
        # 构建日志内容
        log_content = f"""[{datetime.now().isoformat()}]
用户问题: {user_query}
AI回答: {ai_response}
""".strip()
        
        if sender:
            log_content += f"\n发送者: {sender}"
        
        if strategy:
            log_content += f"\n处理策略: {strategy}"
        
        if sources:
            log_content += f"\n参考来源: {', '.join(sources)}"
        
        log_content += "\n" + "-" * 80 + "\n"
        
        try:
            # 检查文件大小并轮转
            if self._check_file_size(log_filename):
                self._rotate_file(log_filename)
            
            # 写入日志
            with open(log_filename, 'a', encoding='utf-8') as f:
                f.write(log_content)
            
            # 清理旧日志
            self._clean_old_logs()
            
        except Exception as e:
            print(f"[日志保存] 失败: {e}")
    
    def get_recent_logs(self, days: int = 1) -> List[str]:
        """获取最近几天的日志文件列表
        
        Args:
            days: 天数
            
        Returns:
            List[str]: 日志文件路径列表
        """
        cutoff_date = datetime.now() - timedelta(days=days)
        log_files = []
        
        pattern = os.path.join(self.log_dir, 'chat_log_*.txt')
        for filepath in glob.glob(pattern):
            try:
                mtime = datetime.fromtimestamp(os.path.getmtime(filepath))
                if mtime >= cutoff_date:
                    log_files.append(filepath)
            except Exception:
                pass
        
        return sorted(log_files)
    
    def get_log_stats(self) -> dict:
        """获取日志统计信息
        
        Returns:
            dict: 统计信息
        """
        pattern = os.path.join(self.log_dir, 'chat_log_*.txt')
        files = glob.glob(pattern)
        
        total_size = 0
        for f in files:
            try:
                total_size += os.path.getsize(f)
            except Exception:
                pass
        
        return {
            "log_dir": self.log_dir,
            "file_count": len(files),
            "total_size_mb": round(total_size / (1024 * 1024), 2),
            "keep_days": self.keep_days,
            "max_file_size_mb": round(self.max_file_size / (1024 * 1024), 2)
        }


# 全局日志实例
chat_logger = ChatLogger()
