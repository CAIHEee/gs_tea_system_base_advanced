"""
混合检索器实现

检索流程：
1. 闲聊检测 → 返回预设回复
2. FAQ检索（向量相似） → 精确匹配直接返回，模糊匹配作为上下文
3. 文档检索（向量 + BM25 混合检索） → RRF融合 → 重排序
"""

import logging
import os
import re
import sys
from typing import List, Optional, Dict, Any, Tuple
from dataclasses import dataclass

_current_file = os.path.abspath(__file__)
_src_dir = os.path.dirname(os.path.dirname(os.path.dirname(_current_file)))
_advanced_rag_dir = os.path.dirname(_src_dir)

paths_to_add = [_src_dir, _advanced_rag_dir]
for p in paths_to_add:
    if p not in sys.path:
        sys.path.insert(0, p)

from langchain_core.documents import Document
from src.storage.vector_db_impl import VectorDatabaseManager
from src.retrieval.reranker_impl import RerankerManager
from src.retrieval.intent_recognition import IntentRecognizer
from src.config.config import (
    VECTOR_K,
    FINAL_K,
    FAQ_EXACT_MATCH_THRESHOLD,
    FAQ_FUZZY_MATCH_THRESHOLD
)

logger = logging.getLogger(__name__)

_BM25_AVAILABLE = False
try:
    from src.retrieval.bm25_retriever import BM25Manager, reciprocal_rank_fusion
    _BM25_AVAILABLE = True
except ImportError as e:
    logger.warning(f"BM25模块导入失败: {e}，将仅使用向量检索")


@dataclass
class RetrievalResult:
    """检索结果"""
    documents: List[Document]
    scores: List[float]
    strategy: str
    faq_answer: Optional[str] = None
    chitchat_response: Optional[str] = None
    retrieval_details: Optional[Dict[str, Any]] = None


class HybridRetriever:
    """混合检索器
    
    检索流程：
    1. 闲聊检测 → 返回预设回复
    2. FAQ检索（向量相似度） → 精确匹配直接返回
    3. 文档检索（向量 + BM25 混合检索）：
       - 向量检索：语义相似度
       - BM25检索：关键词匹配
       - RRF融合：合并两种检索结果
       - 重排序：精排最终结果
    """
    
    def __init__(self, use_bm25: bool = True):
        """初始化混合检索器
        
        Args:
            use_bm25: 是否启用BM25检索
        """
        self.faq_db = VectorDatabaseManager.get_faq_db()
        self.doc_db = VectorDatabaseManager.get_doc_db()
        self.reranker = RerankerManager.get_reranker()
        self.intent_recognizer = IntentRecognizer()
        self.use_bm25 = use_bm25 and _BM25_AVAILABLE
        
        if self.use_bm25:
            logger.info("初始化混合检索器（向量 + BM25 + 重排序）")
        else:
            logger.info("初始化混合检索器（仅向量 + 重排序）")

    def _refresh_databases(self) -> None:
        """确保使用最新的向量库实例。"""
        self.faq_db = VectorDatabaseManager.get_faq_db()
        self.doc_db = VectorDatabaseManager.get_doc_db()

    @staticmethod
    def _score_to_similarity(score: float) -> float:
        """将向量库返回的距离/分数统一转换为相似度(0-1)。"""
        if score is None:
            return 0.0
        try:
            score_value = float(score)
        except (TypeError, ValueError):
            return 0.0

        if score_value < 0:
            return 0.0
        if score_value <= 1.0:
            return 1.0 - score_value
        return 1.0 / (1.0 + score_value)

    @staticmethod
    def _normalize_faq_text(text: Optional[str]) -> str:
        """Normalize FAQ text before exact-match comparison."""
        if not text:
            return ""

        normalized = str(text).strip().lower().replace("\u3000", " ")
        return re.sub(r"\s+", "", normalized)

    def _find_exact_faq_match(self, query: str) -> Optional[Document]:
        """Prefer exact question match before semantic FAQ retrieval."""
        normalized_query = self._normalize_faq_text(query)
        if not normalized_query:
            return None

        try:
            records = self.faq_db.snapshot_records()
        except Exception as exc:
            logger.warning("FAQ exact text scan failed: %s", exc)
            return None

        for record in records:
            document = record.get("document")
            if document is None:
                continue

            metadata = document.metadata or {}
            candidate_question = metadata.get("question") or document.page_content
            if self._normalize_faq_text(candidate_question) == normalized_query:
                logger.info("FAQ exact text match hit")
                return document

        return None
    
    def retrieve_faq(
        self,
        query: str,
        top_k: int = 3
    ) -> Optional[Tuple[Document, float, str]]:
        """检索FAQ（向量相似度）
        
        Args:
            query: 查询文本
            top_k: 返回的FAQ数量
            
        Returns:
            Optional[Tuple]: (Document, 相似度分数, 策略)
        """
        self._refresh_databases()
        if self.faq_db.is_empty():
            logger.debug("FAQ数据库为空，跳过FAQ检索")
            return None
        
        exact_match = self._find_exact_faq_match(query)
        if exact_match is not None:
            return (exact_match, 1.0, "faq_exact")

        try:
            results = self.faq_db.search_faq(query, top_k=top_k)
            
            if not results:
                return None
            
            best_doc, best_score = results[0]
            similarity = self._score_to_similarity(best_score)
            
            logger.info(
                "FAQ匹配检查: similarity=%.3f exact>=%.2f fuzzy>=%.2f",
                similarity,
                FAQ_EXACT_MATCH_THRESHOLD,
                FAQ_FUZZY_MATCH_THRESHOLD,
            )
            if similarity >= FAQ_EXACT_MATCH_THRESHOLD:
                logger.info("FAQ精确匹配命中")
                return (best_doc, similarity, "faq_exact")
            elif similarity >= FAQ_FUZZY_MATCH_THRESHOLD:
                logger.info("FAQ模糊匹配命中")
                return (best_doc, similarity, "faq_fuzzy")
            else:
                logger.debug("FAQ相似度过低: %.3f", similarity)
                return None
                
        except Exception as e:
            logger.error(f"FAQ检索失败: {e}")
            return None
    
    def _retrieve_vector(
        self,
        query: str,
        top_k: int = 10
    ) -> List[Tuple[Document, float]]:
        """向量检索
        
        Args:
            query: 查询文本
            top_k: 返回数量
            
        Returns:
            List[Tuple[Document, float]]: (文档，相似度分数) 列表
        """
        # 检查数据库是否为空
        try:
            self._refresh_databases()
            doc_count = self.doc_db.get_count()
            logger.debug(f"文档数据库文档数：{doc_count}")
            if doc_count == 0:
                logger.warning("文档数据库为空，跳过向量检索")
                return []
        except Exception as e:
            logger.error(f"检查文档数据库失败：{e}")
            return []
        
        try:
            results = self.doc_db.search_with_score(query, top_k=top_k)
            logger.debug(f"向量检索返回 {len(results)} 个文档")
            return [(doc, self._score_to_similarity(score)) for doc, score in results]
        except Exception as e:
            logger.error(f"向量检索失败：{e}")
            return []
    
    def _retrieve_bm25(
        self,
        query: str,
        top_k: int = 10
    ) -> List[Tuple[Document, float]]:
        """BM25检索
        
        Args:
            query: 查询文本
            top_k: 返回数量
            
        Returns:
            List[Tuple[Document, float]]: (文档, BM25分数)列表
        """
        if not self.use_bm25:
            return []
        
        try:
            bm25_retriever = BM25Manager.get_doc_bm25()
            if bm25_retriever.get_document_count() == 0:
                return []
            
            results = bm25_retriever.search(query, top_k=top_k)
            return results
        except Exception as e:
            logger.error(f"BM25检索失败: {e}")
            return []
    
    def retrieve_documents_hybrid(
        self,
        query: str,
        top_k: int = VECTOR_K,
        rerank: bool = True,
        vector_weight: float = 0.5,
        bm25_weight: float = 0.5
    ) -> Tuple[List[Document], Dict[str, Any]]:
        """混合文档检索（向量 + BM25）
        
        Args:
            query: 查询文本
            top_k: 最终返回数量
            rerank: 是否重排序
            vector_weight: 向量检索权重（用于日志，RRF 本身是排名融合）
            bm25_weight: BM25 检索权重
            
        Returns:
            Tuple[List[Document], Dict]: (文档列表，检索详情)
        """
        # 检查数据库状态
        try:
            doc_count = self.doc_db.get_count()
            logger.info(f"文档数据库状态检查：文档数={doc_count}")
            if doc_count == 0:
                logger.warning("文档数据库为空")
                return [], {"vector_count": 0, "bm25_count": 0, "fused_count": 0}
        except Exception as e:
            logger.error(f"检查文档数据库状态失败：{e}")
            return [], {"vector_count": 0, "bm25_count": 0, "fused_count": 0}
        
        details = {
            "vector_count": 0,
            "bm25_count": 0,
            "fused_count": 0,
            "reranked": False
        }
        
        vector_results = self._retrieve_vector(query, top_k=top_k * 2)
        details["vector_count"] = len(vector_results)
        logger.debug(f"向量检索返回 {len(vector_results)} 个文档")
        
        bm25_results = []
        if self.use_bm25:
            bm25_results = self._retrieve_bm25(query, top_k=top_k * 2)
            details["bm25_count"] = len(bm25_results)
            logger.debug(f"BM25 检索返回 {len(bm25_results)} 个文档")
        
        if not vector_results and not bm25_results:
            logger.debug("未检索到相关文档")
            return [], details
        
        if bm25_results:
            fused_results = reciprocal_rank_fusion(
                [vector_results, bm25_results],
                k=60
            )
            details["fused_count"] = len(fused_results)
            logger.info(f"RRF 融合：向量{len(vector_results)} + BM25{len(bm25_results)} = {len(fused_results)}个文档")
        else:
            fused_results = [(doc, score) for doc, score in vector_results]
            details["fused_count"] = len(fused_results)
        
        documents = [doc for doc, score in fused_results[:top_k * 2]]
        
        if rerank and len(documents) > 1:
            documents = self.reranker.rerank(query, documents, top_k=top_k)
            details["reranked"] = True
            logger.info(f"重排序后保留 {len(documents)} 个文档")
        
        return documents, details
    
    def retrieve_documents(
        self,
        query: str,
        top_k: int = VECTOR_K,
        rerank: bool = True
    ) -> List[Document]:
        """检索文档（兼容旧接口）
        
        Args:
            query: 查询文本
            top_k: 返回的文档数量
            rerank: 是否重排序
            
        Returns:
            List[Document]: 检索到的文档列表
        """
        documents, _ = self.retrieve_documents_hybrid(query, top_k=top_k, rerank=rerank)
        return documents
    
    def retrieve(
        self,
        query: str,
        use_faq: bool = True,
        use_docs: bool = True,
        doc_top_k: int = VECTOR_K,
        rerank: bool = True
    ) -> RetrievalResult:
        """执行混合检索
        
        检索流程：
        1. 闲聊检测 → 返回预设回复
        2. FAQ检索 → 精确匹配直接返回
        3. 文档混合检索（向量 + BM25 + RRF融合 + 重排序）
        
        Args:
            query: 查询文本
            use_faq: 是否使用FAQ检索
            use_docs: 是否使用文档检索
            doc_top_k: 文档检索返回数量
            rerank: 是否重排序
            
        Returns:
            RetrievalResult: 检索结果
        """
        if not query:
            logger.warning("查询文本为空")
            return RetrievalResult([], [], "none")
        
        self._refresh_databases()
        intent = self.intent_recognizer.classify_intent(query)
        
        if intent == "chitchat":
            chitchat_response = self.intent_recognizer.generate_chitchat_response(query)
            logger.info(f"闲聊检测: {query[:30]}...")
            return RetrievalResult(
                documents=[],
                scores=[],
                strategy="chitchat",
                chitchat_response=chitchat_response
            )
        
        faq_result = None
        if use_faq:
            faq_result = self.retrieve_faq(query)
            if faq_result:
                logger.info("FAQ检索结果: strategy=%s score=%.3f", faq_result[2], faq_result[1])
        
        if faq_result and faq_result[2] == "faq_exact":
            doc, score, strategy = faq_result
            answer = doc.metadata.get("answer", "")

            return RetrievalResult(
                documents=[doc],
                scores=[score],
                strategy=strategy,
                faq_answer=answer
            )
        
        documents = []
        scores = []
        strategy = "doc_retrieval"
        retrieval_details = None
        
        if use_docs:
            documents, retrieval_details = self.retrieve_documents_hybrid(
                query, 
                top_k=doc_top_k, 
                rerank=rerank
            )
            scores = [doc.metadata.get("rerank_score", 0.0) for doc in documents]
        
        if faq_result and faq_result[2] == "faq_fuzzy":
            doc, score, _ = faq_result
            documents.insert(0, doc)
            scores.insert(0, score)
            strategy = "faq_fuzzy"
        
        return RetrievalResult(
            documents=documents,
            scores=scores,
            strategy=strategy,
            retrieval_details=retrieval_details
        )
    
    def retrieve_with_context(
        self,
        query: str,
        use_faq: bool = True,
        use_docs: bool = True,
        doc_top_k: int = VECTOR_K,
        rerank: bool = True
    ) -> Dict[str, Any]:
        """检索并返回上下文信息
        
        Args:
            query: 查询文本
            use_faq: 是否使用FAQ检索
            use_docs: 是否使用文档检索
            doc_top_k: 文档检索返回数量
            rerank: 是否重排序
            
        Returns:
            Dict[str, Any]: 包含检索结果和上下文信息的字典
        """
        result = self.retrieve(
            query,
            use_faq=use_faq,
            use_docs=use_docs,
            doc_top_k=doc_top_k,
            rerank=rerank
        )
        
        if result.strategy == "chitchat":
            return {
                "context": "",
                "documents": [],
                "strategy": result.strategy,
                "chitchat_response": result.chitchat_response
            }
        
        if result.strategy == "faq_exact" and result.faq_answer:
            context = f"根据常见问题库：\n{result.faq_answer}"
            return {
                "context": context,
                "documents": result.documents,
                "strategy": result.strategy,
                "faq_answer": result.faq_answer
            }
        
        context_parts = []
        
        for i, (doc, score) in enumerate(zip(result.documents, result.scores), 1):
            source = doc.metadata.get("source", "未知")
            context_parts.append(f"[文档 {i}] 来源: {source}\n{doc.page_content}")
        
        context = "\n\n".join(context_parts) if context_parts else "未找到相关信息"
        
        response = {
            "context": context,
            "documents": result.documents,
            "strategy": result.strategy,
            "scores": result.scores
        }
        
        if result.retrieval_details:
            response["retrieval_details"] = result.retrieval_details
        
        return response


class RetrieverManager:
    """检索器管理器
    
    管理检索器的创建和使用
    """
    
    _instance = None
    _retriever = None
    _lock = None
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance
    
    def __init__(self):
        if self._retriever is None:
            self._retriever = HybridRetriever()
    
    @classmethod
    def get_retriever(cls) -> HybridRetriever:
        if cls._retriever is None:
            cls._retriever = HybridRetriever()
        return cls._retriever
    
    @classmethod
    def reset(cls):
        cls._instance = None
        cls._retriever = None
        if _BM25_AVAILABLE:
            BM25Manager.reset()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    
    manager = RetrieverManager()
    retriever = manager.get_retriever()
    
    test_queries = [
        "你好",
        "什么是茶叶？",
        "如何鉴别绿茶的好坏？",
        "茶叶分为哪六大基本茶类？",
        "谢谢",
        "再见"
    ]
    
    for query in test_queries:
        print(f"\n{'='*50}")
        print(f"查询: {query}")
        
        result = retriever.retrieve(query)
        
        print(f"策略: {result.strategy}")
        print(f"文档数: {len(result.documents)}")
        
        if result.chitchat_response:
            print(f"闲聊回复: {result.chitchat_response[:100]}...")
        
        if result.faq_answer:
            print(f"FAQ答案: {result.faq_answer[:100]}...")
        
        if result.retrieval_details:
            print(f"检索详情: {result.retrieval_details}")
        
        for i, (doc, score) in enumerate(zip(result.documents, result.scores), 1):
            print(f"\n文档 {i} [分数: {score:.3f}]:")
            print(f"  {doc.page_content[:80]}...")
