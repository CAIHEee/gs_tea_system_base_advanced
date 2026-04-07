import os
import sys
import logging
from typing import List, Optional
import requests

# 修复导入路径 - 将 advanced_rag 目录添加到路径
_current_file = os.path.abspath(__file__)
_advanced_rag_dir = os.path.dirname(os.path.dirname(os.path.dirname(_current_file)))
if _advanced_rag_dir not in sys.path:
    sys.path.insert(0, _advanced_rag_dir)

from langchain_core.embeddings import Embeddings
from src.config.config import (
    EMBEDDING_CONFIG, 
    EMBEDDING_PROVIDER, 
    LOCAL_EMBEDDING_MODEL_PATH,
    DEVICE
)

logger = logging.getLogger(__name__)


class SiliconFlowEmbedding(Embeddings):
    """硅基流动嵌入模型封装
    
    使用Qwen3-Embedding-0.6B模型生成文本嵌入向量
    """
    
    def __init__(self, config: Optional[dict] = None):
        """初始化嵌入模型
        
        Args:
            config: 配置字典，如果为None则使用默认配置
        """
        self.config = config or EMBEDDING_CONFIG
        self.api_key = self.config.get("api_key")
        self.base_url = self.config.get("base_url")
        self.model = self.config.get("model")
        
        if not self.api_key:
            raise ValueError("API密钥未配置")
        
        self.embedding_url = f"{self.base_url}/embeddings"
        
        logger.info(f"初始化SiliconFlow嵌入模型: {self.model}")
    
    def _call_api(self, texts: List[str]) -> List[List[float]]:
        """调用嵌入API
        
        Args:
            texts: 文本列表
            
        Returns:
            List[List[float]]: 嵌入向量列表
        """
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }
        
        data = {
            "model": self.model,
            "input": texts,
            "encoding_format": "float"
        }
        
        try:
            response = requests.post(
                self.embedding_url,
                headers=headers,
                json=data,
                timeout=60
            )
            response.raise_for_status()
            
            result = response.json()
            embeddings = [item["embedding"] for item in result["data"]]
            
            logger.debug(f"成功生成 {len(embeddings)} 个嵌入向量")
            return embeddings
            
        except requests.exceptions.RequestException as e:
            logger.error(f"调用嵌入API失败: {e}")
            raise
        except Exception as e:
            logger.error(f"处理嵌入响应失败: {e}")
            raise
    
    def embed_documents(self, texts: List[str]) -> List[List[float]]:
        """嵌入文档列表
        
        Args:
            texts: 文档文本列表
            
        Returns:
            List[List[float]]: 嵌入向量列表
        """
        if not texts:
            return []
        
        logger.info(f"嵌入 {len(texts)} 个文档")
        return self._call_api(texts)
    
    def embed_query(self, text: str) -> List[float]:
        """嵌入查询文本
        
        Args:
            text: 查询文本
            
        Returns:
            List[float]: 嵌入向量
        """
        if not text:
            return []
        
        logger.debug(f"嵌入查询: {text[:50]}...")
        embeddings = self._call_api([text])
        return embeddings[0] if embeddings else []
    
    def embed_texts(self, texts: List[str]) -> List[List[float]]:
        """批量嵌入文本（兼容方法）
        
        Args:
            texts: 文本列表
            
        Returns:
            List[List[float]]: 嵌入向量列表
        """
        return self.embed_documents(texts)


class EmbeddingManager:
    """嵌入管理器
    
    管理嵌入模型的创建和使用
    支持本地模型和SiliconFlow API两种模式
    """
    
    _instance = None
    _embedding_model = None
    
    def __new__(cls):
        """单例模式"""
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance
    
    def __init__(self):
        """初始化嵌入管理器"""
        if self._embedding_model is None:
            self._embedding_model = self._create_embedding_model()
    
    def _create_embedding_model(self):
        """根据配置创建嵌入模型"""
        if EMBEDDING_PROVIDER == "local":
            logger.info(f"使用本地嵌入模型: {LOCAL_EMBEDDING_MODEL_PATH}")
            from langchain_huggingface import HuggingFaceEmbeddings
            return HuggingFaceEmbeddings(
                model_name=LOCAL_EMBEDDING_MODEL_PATH,
                model_kwargs={"device": DEVICE},
                encode_kwargs={"normalize_embeddings": True}
            )
        else:
            logger.info(f"使用SiliconFlow嵌入模型: {EMBEDDING_CONFIG.get('model')}")
            return SiliconFlowEmbedding()
    
    @classmethod
    def get_embedding_model(cls):
        """获取嵌入模型实例
        
        Returns:
            嵌入模型实例
        """
        if cls._embedding_model is None:
            instance = cls()
            cls._embedding_model = instance._embedding_model
        return cls._embedding_model
    
    @classmethod
    def reset(cls):
        """重置嵌入管理器"""
        cls._instance = None
        cls._embedding_model = None


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    
    manager = EmbeddingManager()
    embedding_model = manager.get_embedding_model()
    
    test_texts = [
        "什么是茶叶？",
        "茶叶的分类有哪些？",
        "如何鉴别绿茶的好坏？"
    ]
    
    embeddings = embedding_model.embed_documents(test_texts)
    
    print(f"生成了 {len(embeddings)} 个嵌入向量")
    print(f"每个向量的维度: {len(embeddings[0])}")
    
    query_embedding = embedding_model.embed_query("茶的种类")
    print(f"查询向量维度: {len(query_embedding)}")
