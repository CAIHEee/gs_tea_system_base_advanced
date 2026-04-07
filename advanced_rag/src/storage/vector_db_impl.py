import os
import logging
import sys
import threading
from typing import List, Optional, Dict, Any

# 修复导入路径 - 将 advanced_rag 目录添加到路径
_current_file = os.path.abspath(__file__)
_advanced_rag_dir = os.path.dirname(os.path.dirname(os.path.dirname(_current_file)))
if _advanced_rag_dir not in sys.path:
    sys.path.insert(0, _advanced_rag_dir)

from langchain_core.documents import Document
from langchain_chroma import Chroma
from langchain_core.embeddings import Embeddings
from src.storage.embedding import EmbeddingManager
from src.config.config import (
    FAQ_VECTORSTORE_PATH,
    DOC_VECTORSTORE_PATH,
    VECTOR_K
)

logger = logging.getLogger(__name__)


class VectorDatabase:
    """向量数据库管理类
    
    管理Chroma向量数据库的创建、加载、查询和更新
    """
    
    def __init__(
        self,
        persist_directory: str,
        collection_name: str = "default_collection",
        embedding_model: Optional[Embeddings] = None
    ):
        """初始化向量数据库
        
        Args:
            persist_directory: 持久化目录路径
            collection_name: 集合名称
            embedding_model: 嵌入模型，如果为None则使用默认模型
        """
        self.persist_directory = persist_directory
        self.collection_name = collection_name
        
        if embedding_model is None:
            embedding_model = EmbeddingManager.get_embedding_model()
        
        self.embedding_model = embedding_model
        self.vectorstore = None
        
        self._ensure_directory()
        self._load_vectorstore()
    
    def _ensure_directory(self):
        """确保持久化目录存在"""
        if not os.path.exists(self.persist_directory):
            os.makedirs(self.persist_directory, exist_ok=True)
            logger.info(f"创建向量数据库目录: {self.persist_directory}")
    
    def _load_vectorstore(self):
        """加载向量数据库"""
        try:
            db_path = os.path.join(self.persist_directory, "chroma.sqlite3")
            logger.info(f"检查向量数据库文件：{db_path}")
            logger.info(f"持久化目录：{self.persist_directory}")
            
            # 检查目录是否存在
            if not os.path.exists(self.persist_directory):
                logger.warning(f"向量数据库目录不存在，将创建新数据库：{self.persist_directory}")
                os.makedirs(self.persist_directory, exist_ok=True)
                self.vectorstore = Chroma(
                    persist_directory=self.persist_directory,
                    embedding_function=self.embedding_model,
                    collection_name=self.collection_name
                )
                count = self.vectorstore._collection.count()
                logger.info(f"创建新数据库：{self.collection_name}, 文档数：{count}")
                return
            
            # 检查数据库文件是否存在
            if os.path.exists(db_path):
                logger.info(f"数据库文件存在，加载 collection: {self.collection_name}")
                self.vectorstore = Chroma(
                    persist_directory=self.persist_directory,
                    embedding_function=self.embedding_model,
                    collection_name=self.collection_name
                )
                count = self.vectorstore._collection.count()
                logger.info(f"加载向量数据库：{self.collection_name}, 文档数：{count}, collection ID: {self.vectorstore._collection.id}")
                
                # 如果数据库为空，记录警告
                if count == 0:
                    logger.warning(f"向量数据库为空：{self.collection_name}，请确认已正确构建知识库")
            else:
                logger.warning(f"数据库文件不存在，将创建新数据库：{self.collection_name}")
                self.vectorstore = Chroma(
                    persist_directory=self.persist_directory,
                    embedding_function=self.embedding_model,
                    collection_name=self.collection_name
                )
                count = self.vectorstore._collection.count()
                logger.info(f"创建新数据库：{self.collection_name}, 文档数：{count}")
        except Exception as e:
            logger.error(f"加载向量数据库失败：{e}", exc_info=True)
            raise
    
    def add_documents(self, documents: List[Document]) -> bool:
        """添加文档到向量数据库
        
        Args:
            documents: 文档列表
            
        Returns:
            bool: 是否成功
        """
        if not documents:
            logger.warning("文档列表为空，跳过添加")
            return False
        
        try:
            logger.info(f"开始添加 {len(documents)} 个文档到向量数据库")
            
            batch_size = 100
            for i in range(0, len(documents), batch_size):
                batch = documents[i:i + batch_size]
                self.vectorstore.add_documents(batch)
                logger.debug(f"已添加 {i + len(batch)}/{len(documents)} 个文档")
            
            total_count = self.vectorstore._collection.count()
            logger.info(f"成功添加文档，向量数据库总文档数: {total_count}")
            return True
            
        except Exception as e:
            logger.error(f"添加文档失败: {e}")
            return False
    
    def search(
        self,
        query: str,
        top_k: Optional[int] = None,
        filter_dict: Optional[Dict[str, Any]] = None
    ) -> List[Document]:
        """搜索相关文档
        
        Args:
            query: 查询文本
            top_k: 返回的文档数量
            filter_dict: 过滤条件
            
        Returns:
            List[Document]: 相关文档列表
        """
        if not query:
            logger.warning("查询文本为空")
            return []
        
        top_k = top_k or VECTOR_K
        
        try:
            search_kwargs = {"k": top_k}
            if filter_dict:
                search_kwargs["filter"] = filter_dict
            
            results = self.vectorstore.similarity_search(
                query,
                **search_kwargs
            )
            
            logger.debug(f"搜索返回 {len(results)} 个文档")
            return results
            
        except Exception as e:
            logger.error(f"搜索失败: {e}")
            return []
    
    def search_with_score(
        self,
        query: str,
        top_k: Optional[int] = None,
        filter_dict: Optional[Dict[str, Any]] = None
    ) -> List[tuple]:
        """搜索相关文档并返回相似度分数
        
        Args:
            query: 查询文本
            top_k: 返回的文档数量
            filter_dict: 过滤条件
            
        Returns:
            List[tuple]: (Document, 相似度分数)列表
        """
        if not query:
            logger.warning("查询文本为空")
            return []
        
        top_k = top_k or VECTOR_K
        
        try:
            search_kwargs = {"k": top_k}
            if filter_dict:
                search_kwargs["filter"] = filter_dict
            
            results = self.vectorstore.similarity_search_with_score(
                query,
                **search_kwargs
            )
            
            logger.debug(f"搜索返回 {len(results)} 个文档（带分数）")
            return results
            
        except Exception as e:
            logger.error(f"搜索失败: {e}")
            return []
    
    def delete(self, document_ids: List[str]) -> bool:
        """删除文档
        
        Args:
            document_ids: 文档ID列表
            
        Returns:
            bool: 是否成功
        """
        if not document_ids:
            logger.warning("文档ID列表为空，跳过删除")
            return False
        
        try:
            self.vectorstore.delete(ids=document_ids)
            logger.info(f"成功删除 {len(document_ids)} 个文档")
            return True
        except Exception as e:
            logger.error(f"删除文档失败: {e}")
            return False
    
    def update(self, document_id: str, document: Document) -> bool:
        """更新文档
        
        Args:
            document_id: 文档ID
            document: 新的文档内容
            
        Returns:
            bool: 是否成功
        """
        try:
            self.vectorstore.update_document(document_id, document)
            logger.info(f"成功更新文档: {document_id}")
            return True
        except Exception as e:
            logger.error(f"更新文档失败: {e}")
            return False
    
    def clear(self) -> bool:
        """清空向量数据库（删除磁盘数据）
        
        Returns:
            bool: 是否成功
        """
        try:
            import shutil
            if os.path.exists(self.persist_directory):
                shutil.rmtree(self.persist_directory)
            
            self._ensure_directory()
            self._load_vectorstore()
            
            logger.info(f"成功清空向量数据库: {self.collection_name}")
            return True
        except Exception as e:
            logger.error(f"清空向量数据库失败: {e}")
            return False
    
    def get_count(self) -> int:
        """获取文档总数
        
        Returns:
            int: 文档数量
        """
        try:
            return self.vectorstore._collection.count()
        except Exception as e:
            logger.error(f"获取文档数量失败: {e}")
            return 0
    
    def is_empty(self) -> bool:
        """检查向量数据库是否为空
        
        Returns:
            bool: 是否为空
        """
        return self.get_count() == 0


class FAQVectorDatabase(VectorDatabase):
    """FAQ向量数据库
    
    专门用于存储和管理FAQ数据
    """
    
    def __init__(self, embedding_model: Optional[Embeddings] = None):
        """初始化FAQ向量数据库
        
        Args:
            embedding_model: 嵌入模型
        """
        super().__init__(
            persist_directory=FAQ_VECTORSTORE_PATH,
            collection_name="faq_collection",
            embedding_model=embedding_model
        )
    
    def add_faq(self, question: str, answer: str, faq_id: int) -> bool:
        """添加FAQ条目
        
        Args:
            question: 问题
            answer: 答案
            faq_id: FAQ ID
            
        Returns:
            bool: 是否成功
        """
        doc = Document(
            page_content=question,
            metadata={
                "answer": answer,
                "question": question,
                "faq_id": faq_id,
                "source": "faq_database"
            }
        )
        return self.add_documents([doc])
    
    def search_faq(self, query: str, top_k: int = 3) -> List[tuple]:
        """搜索FAQ
        
        Args:
            query: 查询文本
            top_k: 返回的FAQ数量
            
        Returns:
            List[tuple]: (Document, 相似度分数)列表
        """
        return self.search_with_score(query, top_k=top_k)


class DocumentVectorDatabase(VectorDatabase):
    """文档向量数据库
    
    专门用于存储和管理原始文档数据
    """
    
    def __init__(self, vectorstore_path: Optional[str] = None, embedding_model: Optional[Embeddings] = None):
        """初始化文档向量数据库
        
        Args:
            vectorstore_path: 向量存储路径，默认使用配置中的路径
            embedding_model: 嵌入模型
        """
        persist_dir = vectorstore_path or DOC_VECTORSTORE_PATH
        super().__init__(
            persist_directory=persist_dir,
            collection_name="document_collection",
            embedding_model=embedding_model
        )
    
    def search_documents(
        self,
        query: str,
        top_k: int = 8,
        source_filter: Optional[str] = None
    ) -> List[Document]:
        """搜索文档
        
        Args:
            query: 查询文本
            top_k: 返回的文档数量
            source_filter: 来源过滤条件
            
        Returns:
            List[Document]: 相关文档列表
        """
        filter_dict = None
        if source_filter:
            filter_dict = {"source": source_filter}
        
        return self.search(query, top_k=top_k, filter_dict=filter_dict)


class VectorDatabaseManager:
    """向量数据库管理器
    
    统一管理FAQ和文档向量数据库
    线程安全：使用锁确保在reload期间服务仍可用
    """
    
    _instance = None
    _faq_db = None
    _doc_db = None
    _lock = threading.Lock()
    _reload_in_progress = False
    
    def __new__(cls):
        """单例模式"""
        with cls._lock:
            if cls._instance is None:
                cls._instance = super().__new__(cls)
        return cls._instance
    
    def __init__(self):
        """初始化向量数据库管理器"""
        pass
    
    @classmethod
    def get_faq_db(cls) -> FAQVectorDatabase:
        """获取 FAQ 向量数据库
        
        Returns:
            FAQVectorDatabase: FAQ 向量数据库实例
        """
        with cls._lock:
            if cls._faq_db is None:
                cls._faq_db = FAQVectorDatabase()
            return cls._faq_db
    
    @classmethod
    def get_doc_db(cls) -> DocumentVectorDatabase:
        """获取文档向量数据库
        
        Returns:
            DocumentVectorDatabase: 文档向量数据库实例
        """
        with cls._lock:
            if cls._doc_db is None:
                cls._doc_db = DocumentVectorDatabase()
            return cls._doc_db
    
    @classmethod
    def reset(cls):
        """重置向量数据库管理器（线程安全）
        
        在reload期间，其他线程会阻塞等待，确保数据一致性
        """
        with cls._lock:
            cls._instance = None
            cls._faq_db = None
            cls._doc_db = None
    
    @classmethod
    def is_reloading(cls) -> bool:
        """检查是否正在重载"""
        return cls._reload_in_progress


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    
    manager = VectorDatabaseManager()
    
    faq_db = manager.get_faq_db()
    doc_db = manager.get_doc_db()
    
    print(f"FAQ数据库文档数: {faq_db.get_count()}")
    print(f"文档数据库文档数: {doc_db.get_count()}")
    
    test_query = "什么是茶叶？"
    
    faq_results = faq_db.search_faq(test_query, top_k=3)
    print(f"\nFAQ搜索结果:")
    for doc, score in faq_results:
        print(f"  [分数: {1-score:.3f}] {doc.page_content}")
    
    doc_results = doc_db.search_documents(test_query, top_k=3)
    print(f"\n文档搜索结果:")
    for doc in doc_results:
        print(f"  {doc.page_content[:80]}...")
