"""
BM25 检索器实现

基于 langchain_community 的 BM25Retriever
与向量检索配合实现真正的混合检索
"""

import logging
import os
import sys
import threading
from typing import List, Dict, Any, Optional, Tuple

_current_file = os.path.abspath(__file__)
_src_dir = os.path.dirname(os.path.dirname(os.path.dirname(_current_file)))
_advanced_rag_dir = os.path.dirname(_src_dir)

paths_to_add = [_src_dir, _advanced_rag_dir]
for p in paths_to_add:
    if p not in sys.path:
        sys.path.insert(0, p)

from langchain_core.documents import Document
from langchain_community.retrievers import BM25Retriever as LangchainBM25Retriever

logger = logging.getLogger(__name__)


class BM25Retriever:
    """BM25 检索器
    
    基于 langchain_community 的 BM25Retriever 封装
    支持中文分词（使用 jieba）
    """
    
    def __init__(
        self,
        documents: Optional[List[Document]] = None,
        k: int = 5,
        score_threshold: float = 0.0
    ):
        """初始化 BM25 检索器
        
        Args:
            documents: 文档列表
            k: 默认返回的文档数量
            score_threshold: 分数阈值
        """
        self.k = k
        self.score_threshold = score_threshold
        self.documents: List[Document] = []
        self.retriever: Optional[LangchainBM25Retriever] = None
        self._lock = threading.Lock()
        
        if documents:
            self.index_documents(documents)
    
    def index_documents(self, documents: List[Document]) -> int:
        """索引文档
        
        Args:
            documents: 文档列表
            
        Returns:
            int: 索引的文档数量
        """
        if not documents:
            logger.warning("文档列表为空，跳过索引")
            return 0
        
        with self._lock:
            self.documents = documents
            
            self.retriever = LangchainBM25Retriever.from_documents(
                documents=documents,
            )
            
            logger.info(f"BM25 索引完成，共 {len(documents)} 个文档")
            return len(documents)
    
    def search(
        self,
        query: str,
        top_k: int = 10,
        score_threshold: float = 0.0
    ) -> List[Tuple[Document, float]]:
        """搜索文档
        
        Args:
            query: 查询文本
            top_k: 返回的文档数量
            score_threshold: 分数阈值
            
        Returns:
            List[Tuple[Document, float]]: (文档，分数)列表
        """
        if not self.retriever or not self.documents:
            logger.warning("BM25 索引为空，请先索引文档")
            return []
        
        if not query:
            return []
        
        with self._lock:
            try:
                # langchain BM25Retriever 返回 List[Document]
                docs = self.retriever.invoke(query, k=top_k)
                
                results = []
                for doc in docs:
                    # BM25 不返回分数，统一设为 1.0
                    score = 1.0
                    if score >= score_threshold:
                        results.append((doc, score))
                
                logger.debug(f"BM25 检索返回 {len(results)} 个文档")
                return results
                
            except Exception as e:
                logger.error(f"BM25 检索失败：{e}")
                return []
    
    def get_document_count(self) -> int:
        """获取索引文档数量"""
        return len(self.documents)
    
    def clear(self):
        """清空索引"""
        with self._lock:
            self.documents = []
            self.retriever = None
            logger.info("BM25 索引已清空")


class BM25Manager:
    """BM25 管理器
    
    管理 FAQ 和文档的 BM25 索引
    """
    
    _instance = None
    _faq_bm25: Optional[BM25Retriever] = None
    _doc_bm25: Optional[BM25Retriever] = None
    _faq_active_version: Optional[str] = None
    _doc_active_version: Optional[str] = None
    _lock = threading.Lock()
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance
    
    @classmethod
    def get_faq_bm25(cls) -> BM25Retriever:
        """获取 FAQ BM25 检索器
        
        Returns:
            BM25Retriever: FAQ BM25 检索器实例
        """
        with cls._lock:
            from src.storage.vector_db_impl import VectorDatabaseManager

            faq_db = VectorDatabaseManager.get_faq_db()
            active_version = faq_db.get_active_version()
            if cls._faq_bm25 is None:
                cls._faq_bm25 = BM25Retriever()
                cls._build_faq_index(cls._faq_bm25)
                cls._faq_active_version = active_version
            elif cls._faq_active_version != active_version:
                cls._faq_bm25 = BM25Retriever()
                cls._build_faq_index(cls._faq_bm25)
                cls._faq_active_version = active_version
            return cls._faq_bm25
    
    @classmethod
    def get_doc_bm25(cls) -> BM25Retriever:
        """获取文档 BM25 检索器
        
        Returns:
            BM25Retriever: 文档 BM25 检索器实例
        """
        with cls._lock:
            from src.storage.vector_db_impl import VectorDatabaseManager

            doc_db = VectorDatabaseManager.get_doc_db()
            active_version = doc_db.get_active_version()
            if cls._doc_bm25 is None:
                cls._doc_bm25 = BM25Retriever()
                cls._build_doc_index(cls._doc_bm25)
                cls._doc_active_version = active_version
            elif cls._doc_active_version != active_version:
                cls._doc_bm25 = BM25Retriever()
                cls._build_doc_index(cls._doc_bm25)
                cls._doc_active_version = active_version
            return cls._doc_bm25
    
    @classmethod
    def _build_faq_index(cls, retriever: BM25Retriever):
        """构建 FAQ BM25 索引"""
        try:
            from src.storage.vector_db_impl import VectorDatabaseManager
            faq_db = VectorDatabaseManager.get_faq_db()
            
            if faq_db.is_empty():
                logger.info("FAQ 向量数据库为空，跳过 BM25 索引构建")
                return
            
            documents = faq_db.vectorstore.similarity_search("", k=10000)
            if documents:
                retriever.index_documents(documents)
                logger.info(f"FAQ BM25 索引构建完成，共 {len(documents)} 个文档")
        except Exception as e:
            logger.error(f"构建 FAQ BM25 索引失败：{e}")
    
    @classmethod
    def _build_doc_index(cls, retriever: BM25Retriever):
        """构建文档 BM25 索引"""
        try:
            from src.storage.vector_db_impl import VectorDatabaseManager
            doc_db = VectorDatabaseManager.get_doc_db()
            
            if doc_db.is_empty():
                logger.info("文档向量数据库为空，跳过 BM25 索引构建")
                return
            
            documents = doc_db.vectorstore.similarity_search("", k=10000)
            if documents:
                retriever.index_documents(documents)
                logger.info(f"文档 BM25 索引构建完成，共 {len(documents)} 个文档")
        except Exception as e:
            logger.error(f"构建文档 BM25 索引失败：{e}")
    
    @classmethod
    def reset(cls):
        """重置所有 BM25 索引"""
        with cls._lock:
            cls._instance = None
            cls._faq_bm25 = None
            cls._doc_bm25 = None
            cls._faq_active_version = None
            cls._doc_active_version = None
            logger.info("BM25 管理器已重置")
    
    @classmethod
    def rebuild_faq_index(cls):
        """重建 FAQ BM25 索引"""
        with cls._lock:
            cls._faq_bm25 = BM25Retriever()
            cls._build_faq_index(cls._faq_bm25)
            from src.storage.vector_db_impl import VectorDatabaseManager
            cls._faq_active_version = VectorDatabaseManager.get_faq_db().get_active_version()
    
    @classmethod
    def rebuild_doc_index(cls):
        """重建文档 BM25 索引"""
        with cls._lock:
            cls._doc_bm25 = BM25Retriever()
            cls._build_doc_index(cls._doc_bm25)
            from src.storage.vector_db_impl import VectorDatabaseManager
            cls._doc_active_version = VectorDatabaseManager.get_doc_db().get_active_version()


def reciprocal_rank_fusion(
    results_list: List[List[Tuple[Document, float]]],
    k: int = 60
) -> List[Tuple[Document, float]]:
    """倒数排名融合 (RRF)
    
    将多个检索结果融合为一个排序结果
    
    Args:
        results_list: 多个检索结果列表，每个元素是 (Document, score) 元组列表
        k: RRF 参数，默认 60
        
    Returns:
        List[Tuple[Document, float]]: 融合后的结果列表
    """
    doc_scores: Dict[str, Tuple[Document, float]] = {}
    
    for results in results_list:
        for rank, (doc, score) in enumerate(results, 1):
            doc_id = doc.metadata.get("id", doc.page_content[:100])
            
            rrf_score = 1.0 / (k + rank)
            
            if doc_id in doc_scores:
                existing_doc, existing_score = doc_scores[doc_id]
                doc_scores[doc_id] = (existing_doc, existing_score + rrf_score)
            else:
                doc_scores[doc_id] = (doc, rrf_score)
    
    sorted_results = sorted(doc_scores.values(), key=lambda x: x[1], reverse=True)
    
    return sorted_results


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    
    test_documents = [
        Document(page_content="绿茶是不发酵茶，制作工艺关键在于杀青。", metadata={"source": "tea1"}),
        Document(page_content="红茶是全发酵茶，制作关键在于发酵。", metadata={"source": "tea2"}),
        Document(page_content="乌龙茶也称青茶，属于半发酵茶。", metadata={"source": "tea3"}),
    ]
    
    retriever = BM25Retriever(test_documents)
    
    query = "什么是绿茶"
    results = retriever.search(query, top_k=3)
    
    print(f"\n查询：{query}")
    print("-" * 50)
    for doc, score in results:
        print(f"[分数：{score:.3f}] {doc.page_content}")
