import requests
from typing import Optional
from app.config import settings
from app.utils.logger import logger


class RAGNotifier:
    _base_url: str
    
    @classmethod
    def _get_headers(cls) -> dict:
        return {"X-Internal-Token": settings.RAG_INTERNAL_API_TOKEN}
    
    @classmethod
    def _get_base_url(cls) -> str:
        if not hasattr(cls, '_base_url'):
            cls._base_url = settings.RAG_SERVICE_URL
        return cls._base_url
    
    @classmethod
    def notify_config_reload(cls) -> bool:
        """通知 RAG 服务重新加载配置
        
        Returns:
            bool: 是否成功
        """
        try:
            url = f"{cls._get_base_url()}/api/config/reload"
            response = requests.post(url, headers=cls._get_headers(), timeout=10)
            
            if response.status_code == 200:
                logger.info(f"RAG服务配置重载成功: {response.json()}")
                return True
            else:
                logger.warning(f"RAG服务配置重载失败: {response.status_code}")
                return False
        except requests.exceptions.ConnectionError:
            logger.warning("RAG服务不可用，跳过配置同步")
            return False
        except Exception as e:
            logger.error(f"通知RAG服务失败: {e}")
            return False
    
    @classmethod
    def notify_vectorstore_reload(cls) -> bool:
        """通知 RAG 服务重新加载向量数据库
        
        Returns:
            bool: 是否成功
        """
        try:
            url = f"{cls._get_base_url()}/api/vectorstore/reload"
            response = requests.post(url, headers=cls._get_headers(), timeout=10)
            
            if response.status_code == 200:
                logger.info(f"RAG服务向量库重载成功: {response.json()}")
                return True
            else:
                logger.warning(f"RAG服务向量库重载失败: {response.status_code}")
                return False
        except requests.exceptions.ConnectionError:
            logger.warning("RAG服务不可用，跳过向量库同步")
            return False
        except Exception as e:
            logger.error(f"通知RAG服务失败: {e}")
            return False
    
    @classmethod
    def notify_knowledge_update(cls, knowledge_type: str, count: int = 0) -> bool:
        """通知 RAG 服务知识库已更新
        
        Args:
            knowledge_type: 知识类型 (faq/document)
            count: 更新的数量
            
        Returns:
            bool: 是否成功
        """
        try:
            url = f"{cls._get_base_url()}/api/vectorstore/reload"
            response = requests.post(url, headers=cls._get_headers(), timeout=10)
            
            if response.status_code == 200:
                logger.info(f"RAG服务知识库更新通知成功: {knowledge_type}, 数量: {count}")
                return True
            else:
                logger.warning(f"RAG服务知识库更新通知失败: {response.status_code}")
                return False
        except requests.exceptions.ConnectionError:
            logger.warning("RAG服务不可用，跳过知识库同步")
            return False
        except Exception as e:
            logger.error(f"通知RAG服务失败: {e}")
            return False
    
    @classmethod
    def health_check(cls) -> Optional[dict]:
        """检查 RAG 服务健康状态
        
        Returns:
            Optional[dict]: 健康状态信息，如果服务不可用返回 None
        """
        try:
            url = f"{cls._get_base_url()}/health"
            response = requests.get(url, timeout=5)
            
            if response.status_code == 200:
                return response.json()
            return None
        except Exception:
            return None
