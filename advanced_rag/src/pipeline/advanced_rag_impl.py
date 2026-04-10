import logging
import os
import sys
from typing import List, Optional, Dict, Any
from datetime import datetime

# 修复导入路径 - 支持两种导入方式
_current_file = os.path.abspath(__file__)
_src_dir = os.path.dirname(os.path.dirname(os.path.dirname(_current_file)))  # src目录
_advanced_rag_dir = os.path.dirname(_src_dir)  # advanced_rag目录

paths_to_add = [_src_dir, _advanced_rag_dir]
for p in paths_to_add:
    if p not in sys.path:
        sys.path.insert(0, p)

from langchain_core.documents import Document
from src.storage.vector_db_impl import VectorDatabaseManager
from src.retrieval.hybrid_retriever_impl import HybridRetriever, RetrievalResult
from src.generation.llm_client_impl import ResponseGenerator, LLMManager
from src.config.config import LOG_LEVEL, LOG_FORMAT

logger = logging.getLogger(__name__)


class AdvancedRAGPipeline:
    """高级RAG管道
    
    整合检索和生成功能，实现完整的RAG流程
    """
    
    def __init__(self):
        """初始化RAG管道"""
        self.retriever = HybridRetriever()
        self.generator = LLMManager.get_generator()
        
        self.conversation_history = {}
        
        logger.info("初始化高级RAG管道")
    
    def query(
        self,
        query: str,
        conversation_id: Optional[str] = None,
        use_faq: bool = True,
        use_docs: bool = True,
        rerank: bool = True,
        return_sources: bool = True
    ) -> Dict[str, Any]:
        """执行查询
        
        Args:
            query: 用户查询
            conversation_id: 对话ID
            use_faq: 是否使用FAQ检索
            use_docs: 是否使用文档检索
            rerank: 是否重排序
            return_sources: 是否返回来源信息
            
        Returns:
            Dict[str, Any]: 查询结果
        """
        if not query:
            return {
                "answer": "请输入有效的问题",
                "success": False,
                "error": "空查询"
            }
        
        logger.info(f"执行查询: {query[:50]}...")
        
        try:
            retrieval_result = self.retriever.retrieve(
                query,
                use_faq=use_faq,
                use_docs=use_docs,
                rerank=rerank
            )
            
            if retrieval_result.strategy == "faq_exact" and retrieval_result.faq_answer:
                logger.info("使用FAQ精确匹配答案")
                
                if conversation_id:
                    self._update_history(conversation_id, query, retrieval_result.faq_answer)
                
                result = {
                    "answer": retrieval_result.faq_answer,
                    "success": True,
                    "strategy": "faq_exact",
                    "sources": ["FAQ库"]
                }
                
                return result
            
            history = self._get_history(conversation_id) if conversation_id else []
            
            context = self.generator.format_context(retrieval_result.documents)
            
            answer = self.generator.generate(
                query,
                context,
                history
            )
            
            if conversation_id:
                self._update_history(conversation_id, query, answer)
            
            result = {
                "answer": answer,
                "success": True,
                "strategy": retrieval_result.strategy,
                "context": context if return_sources else None,
                "documents": retrieval_result.documents if return_sources else None,
                "sources": [
                    (doc.metadata or {}).get("original_filename") or (doc.metadata or {}).get("source", "未知")
                    for doc in retrieval_result.documents
                ]
                if return_sources
                else None
            }
            
            logger.info(f"查询完成，策略: {retrieval_result.strategy}")
            return result
            
        except Exception as e:
            logger.error(f"查询失败: {e}")
            return {
                "answer": "抱歉，查询过程中出现错误，请稍后再试。",
                "success": False,
                "error": str(e)
            }
    
    def query_with_citations(
        self,
        query: str,
        conversation_id: Optional[str] = None,
        use_faq: bool = True,
        use_docs: bool = True,
        rerank: bool = True
    ) -> Dict[str, Any]:
        """执行查询并返回引用
        
        Args:
            query: 用户查询
            conversation_id: 对话ID
            use_faq: 是否使用FAQ检索
            use_docs: 是否使用文档检索
            rerank: 是否重排序
            
        Returns:
            Dict[str, Any]: 包含回答和引用的结果
        """
        if not query:
            return {
                "answer": "请输入有效的问题",
                "success": False,
                "error": "空查询"
            }
        
        logger.info(f"执行带引用的查询: {query[:50]}...")
        
        try:
            retrieval_result = self.retriever.retrieve(
                query,
                use_faq=use_faq,
                use_docs=use_docs,
                rerank=rerank
            )
            
            if retrieval_result.strategy == "faq_exact" and retrieval_result.faq_answer:
                logger.info("使用FAQ精确匹配答案")
                
                if conversation_id:
                    self._update_history(conversation_id, query, retrieval_result.faq_answer)
                
                return {
                    "answer": retrieval_result.faq_answer,
                    "success": True,
                    "strategy": "faq_exact",
                    "sources": ["FAQ库"],
                    "citations": []
                }
            
            history = self._get_history(conversation_id) if conversation_id else []
            
            result = self.generator.generate_with_citations(
                query,
                retrieval_result.documents,
                history
            )
            
            if conversation_id:
                self._update_history(conversation_id, query, result["answer"])
            
            result["success"] = True
            result["strategy"] = retrieval_result.strategy
            
            logger.info(f"带引用查询完成，策略: {retrieval_result.strategy}")
            return result
            
        except Exception as e:
            logger.error(f"带引用查询失败: {e}")
            return {
                "answer": "抱歉，查询过程中出现错误，请稍后再试。",
                "success": False,
                "error": str(e)
            }
    
    def _get_history(self, conversation_id: str) -> List[Dict[str, str]]:
        """获取对话历史
        
        Args:
            conversation_id: 对话ID
            
        Returns:
            List[Dict[str, str]]: 对话历史
        """
        return self.conversation_history.get(conversation_id, [])
    
    def _update_history(
        self,
        conversation_id: str,
        user_query: str,
        assistant_answer: str
    ):
        """更新对话历史
        
        Args:
            conversation_id: 对话ID
            user_query: 用户查询
            assistant_answer: 助手回答
        """
        if conversation_id not in self.conversation_history:
            self.conversation_history[conversation_id] = []
        
        self.conversation_history[conversation_id].append({
            "role": "user",
            "content": user_query
        })
        
        self.conversation_history[conversation_id].append({
            "role": "assistant",
            "content": assistant_answer
        })
        
        max_history = 6
        if len(self.conversation_history[conversation_id]) > max_history:
            self.conversation_history[conversation_id] = self.conversation_history[conversation_id][-max_history:]
    
    def clear_history(self, conversation_id: Optional[str] = None):
        """清除对话历史
        
        Args:
            conversation_id: 对话ID，如果为None则清除所有历史
        """
        if conversation_id:
            if conversation_id in self.conversation_history:
                del self.conversation_history[conversation_id]
                logger.info(f"清除对话历史: {conversation_id}")
        else:
            self.conversation_history.clear()
            logger.info("清除所有对话历史")
    
    def get_stats(self) -> Dict[str, Any]:
        """获取统计信息
        
        Returns:
            Dict[str, Any]: 统计信息
        """
        faq_db = VectorDatabaseManager.get_faq_db()
        doc_db = VectorDatabaseManager.get_doc_db()
        
        return {
            "faq_count": faq_db.get_count(),
            "doc_count": doc_db.get_count(),
            "active_conversations": len(self.conversation_history),
            "timestamp": datetime.now().isoformat()
        }


class RAGService:
    """RAG服务类
    
    提供RAG服务的统一接口
    """
    
    _instance = None
    _pipeline = None
    
    def __new__(cls):
        """单例模式"""
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance
    
    def __init__(self):
        """初始化RAG服务"""
        if self._pipeline is None:
            self._pipeline = AdvancedRAGPipeline()
    
    @classmethod
    def get_pipeline(cls) -> AdvancedRAGPipeline:
        """获取RAG管道实例
        
        Returns:
            AdvancedRAGPipeline: RAG管道实例
        """
        if cls._pipeline is None:
            cls._pipeline = AdvancedRAGPipeline()
        return cls._pipeline
    
    @classmethod
    def query(cls, query: str, **kwargs) -> Dict[str, Any]:
        """执行查询
        
        Args:
            query: 用户查询
            **kwargs: 其他参数
            
        Returns:
            Dict[str, Any]: 查询结果
        """
        pipeline = cls.get_pipeline()
        return pipeline.query(query, **kwargs)
    
    @classmethod
    def query_with_citations(cls, query: str, **kwargs) -> Dict[str, Any]:
        """执行带引用的查询
        
        Args:
            query: 用户查询
            **kwargs: 其他参数
            
        Returns:
            Dict[str, Any]: 查询结果
        """
        pipeline = cls.get_pipeline()
        return pipeline.query_with_citations(query, **kwargs)
    
    @classmethod
    def get_stats(cls) -> Dict[str, Any]:
        """获取统计信息
        
        Returns:
            Dict[str, Any]: 统计信息
        """
        pipeline = cls.get_pipeline()
        return pipeline.get_stats()
    
    @classmethod
    def reset(cls):
        """重置RAG服务"""
        cls._instance = None
        cls._pipeline = None


def setup_logging(level: str = LOG_LEVEL, format_str: str = LOG_FORMAT):
    """配置日志
    
    Args:
        level: 日志级别
        format_str: 日志格式
    """
    logging.basicConfig(
        level=getattr(logging, level.upper()),
        format=format_str
    )


if __name__ == "__main__":
    setup_logging()
    
    service = RAGService()
    
    print("=" * 50)
    print("茶叶知识问答助手 - RAG系统")
    print("=" * 50)
    
    stats = service.get_stats()
    print(f"\n系统状态:")
    print(f"  FAQ数量: {stats['faq_count']}")
    print(f"  文档数量: {stats['doc_count']}")
    print(f"  活跃对话: {stats['active_conversations']}")
    
    test_queries = [
        "什么是茶叶？",
        "如何鉴别绿茶的好坏？",
        "茶叶分为哪六大基本茶类？"
    ]
    
    print("\n" + "=" * 50)
    print("测试查询")
    print("=" * 50)
    
    for query in test_queries:
        print(f"\n查询: {query}")
        
        result = service.query(query)
        
        print(f"策略: {result.get('strategy', 'unknown')}")
        print(f"回答: {result.get('answer', '')[:200]}...")
        
        if result.get('sources'):
            print(f"来源: {', '.join(result['sources'])}")
