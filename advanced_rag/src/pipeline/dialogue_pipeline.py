"""
对话 Pipeline - 完整的 RAG 对话流程

参考流程：
1. 意图识别（闲聊检测）
2. 查询重写（基于历史对话，使用 LLM 进行指代消解）
3. FAQ 检索（精确/模糊匹配）
4. 文档检索（向量+BM25）
5. 重排序
6. LLM 生成回答
"""

import logging
import os
import sys
from typing import List, Dict, Any, Optional
from datetime import datetime

# 修复导入路径
_current_file = os.path.abspath(__file__)
_src_dir = os.path.dirname(os.path.dirname(os.path.dirname(_current_file)))
_advanced_rag_dir = os.path.dirname(_src_dir)

paths_to_add = [_src_dir, _advanced_rag_dir]
for p in paths_to_add:
    if p not in sys.path:
        sys.path.insert(0, p)

from langchain_core.documents import Document
from langchain_core.prompts import PromptTemplate
from src.retrieval.intent_recognition import IntentRecognizer
from src.retrieval.hybrid_retriever_impl import HybridRetriever, RetrievalResult
from src.generation.llm_client_impl import LLMManager, ResponseGenerator
from src.storage.vector_db_impl import VectorDatabaseManager

logger = logging.getLogger(__name__)

MAX_HISTORY_ROUNDS = 3  # 保留最近 3 轮对话


class DialoguePipeline:
    """多阶段对话Pipeline
    
    执行顺序：闲聊判断 → 查询重写 → FAQ检索 → 文档检索 → 重排序 → LLM生成
    """
    
    def __init__(self):
        """初始化对话Pipeline"""
        # 1. 意图识别器（含闲聊检测）
        self.intent_recognizer = IntentRecognizer()
        
        # 2. 混合检索器（FAQ + 文档）
        self.retriever = HybridRetriever()
        
        # 3. 响应生成器
        self.generator = LLMManager.get_generator()
        
        # 对话历史
        self.conversation_history = {}
        
        logger.info("=" * 50)
        logger.info("对话Pipeline初始化完成")
        logger.info("=" * 50)
    
    def process(
        self,
        query: str,
        conversation_id: Optional[str] = None,
        history_override: Optional[List[Dict[str, str]]] = None,
    ) -> Dict[str, Any]:
        """处理用户查询
        
        Pipeline执行流程：
        1. 判断是否为闲聊 → 是：返回预设回复
        2. 查询重写 → 基于历史对话完善用户查询
        3. FAQ检索 → 精确匹配：直接返回标准答案
        4. FAQ模糊匹配：将FAQ上下文加入RAG流程
        5. 执行文档检索 → 重排序
        6. LLM生成回答
        
        Args:
            query: 用户查询
            conversation_id: 对话ID
            
        Returns:
            Dict: 处理结果
        """
        if not query:
            return {
                "answer": "请输入有效的问题",
                "success": False,
                "strategy": "none"
            }
        
        logger.info(f"\n{'='*50}")
        logger.info(f"原始查询: {query}")
        logger.info('='*50)
        
        # ========== Stage 1: 闲聊判断 ==========
        logger.info("[Stage 1] 闲聊判断...")
        intent = self.intent_recognizer.classify_intent(query)
        
        if intent == "chitchat":
            logger.info("  → 判定为闲聊，返回预设回复")
            chitchat_response = self.intent_recognizer.generate_chitchat_response(query)
            
            if conversation_id:
                self._update_history(conversation_id, query, chitchat_response)
            
            return {
                "answer": chitchat_response,
                "success": True,
                "strategy": "chitchat",
                "sources": [],
                "references": [],
                "original_query": query,
                "rewritten_query": query
            }
        
        logger.info(f"  → 非闲聊，意图: {intent}")
        
        # ========== Stage 2: 查询重写 ==========
        logger.info("[Stage 2] 查询重写...")
        if conversation_id and history_override is not None:
            self.set_history(conversation_id, history_override)

        history = self._get_history(conversation_id) if conversation_id else []
        
        if history:
            rewritten_query = self._rephrase_query(query, history)
            logger.info(f"  → 重写后查询: {rewritten_query}")
        else:
            rewritten_query = query
            logger.info("  → 无历史对话，跳过重写")
        
        # ========== Stage 3: 混合检索 ==========
        logger.info("[Stage 3] 执行混合检索...")
        retrieval_result = self.retriever.retrieve(rewritten_query)
        
        # Stage 3a: 闲聊（再次检测）
        if retrieval_result.strategy == "chitchat":
            response = retrieval_result.chitchat_response or "你好！有什么可以帮你的吗？"
            
            if conversation_id:
                self._update_history(conversation_id, query, response)
            
            return {
                "answer": response,
                "success": True,
                "strategy": "chitchat",
                "sources": [],
                "references": [],
                "original_query": query,
                "rewritten_query": rewritten_query
            }
        
        # Stage 3b: FAQ精确匹配
        if retrieval_result.strategy == "faq_exact" and retrieval_result.faq_answer:
            logger.info(f"  → FAQ精确匹配，直接返回标准答案")
            
            if conversation_id:
                self._update_history(conversation_id, query, retrieval_result.faq_answer)
            
            return {
                "answer": retrieval_result.faq_answer,
                "success": True,
                "strategy": "faq_exact",
                "sources": ["FAQ库"],
                "references": [
                    {
                        "source": "FAQ?",
                        "snippet": retrieval_result.faq_answer[:400],
                        "created_at": "",
                    }
                ],
                "original_query": query,
                "rewritten_query": rewritten_query
            }
        
        # Stage 3c: FAQ模糊匹配或文档检索
        logger.info(f"  → 检索策略: {retrieval_result.strategy}")
        logger.info(f"  → 检索到 {len(retrieval_result.documents)} 个文档")
        
        # ========== Stage 4: 生成回答 ==========
        logger.info("[Stage 4] LLM生成回答...")
        
        if not retrieval_result.documents:
            answer = "抱歉，我没有找到相关的信息。请尝试用其他方式描述您的问题。"
        else:
            # 格式化上下文
            context = self.generator.format_context(retrieval_result.documents)
            
            # 生成回答
            answer = self.generator.generate(rewritten_query, context, history)
        
        # 更新对话历史
        if conversation_id:
            self._update_history(conversation_id, query, answer)
        
        # 构建来源信息
        sources = []
        references = []
        for doc in retrieval_result.documents:
            source = doc.metadata.get("source", "未知")
            if source not in sources:
                sources.append(source)
            references.append({
                "source": source,
                "snippet": doc.page_content[:400],
                "created_at": doc.metadata.get("created_at", ""),
            })
        
        logger.info(f"  → 答案生成完成")
        
        return {
            "answer": answer,
            "success": True,
            "strategy": retrieval_result.strategy,
            "sources": sources[:3],  # 最多返回3个来源
            "references": references[:5],
            "documents_count": len(retrieval_result.documents),
            "original_query": query,
            "rewritten_query": rewritten_query
        }
    
    def _clean_text(self, text: str) -> str:
        """清理文本中的非法字符，包括 surrogate 字符
        
        Args:
            text: 待清理文本
            
        Returns:
            str: 清理后的文本
        """
        if not text:
            return text
        
        import re
        try:
            text.encode('utf-8')
        except UnicodeEncodeError:
            text = text.encode('utf-8', errors='surrogatepass').decode('utf-8', errors='ignore')
        
        text = re.sub(r'[\ud800-\udfff]', '', text)
        text = re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f]', '', text)
        
        return text.strip()
    
    def _rephrase_query(self, query: str, history: List[Dict[str, str]]) -> str:
        """使用 LLM 重写查询，解决指代消解问题
        
        Args:
            query: 当前查询
            history: 对话历史
            
        Returns:
            str: 重写后的查询
        """
        if not history:
            return query
        
        generator = LLMManager.get_generator()
        
        # 格式化历史对话（最近 3 轮）
        formatted_history = "\n".join([
            f"{item['role']}：{item['content']}" 
            for item in history[-2*MAX_HISTORY_ROUNDS:]
        ])
        
        # 优化查询重写 prompt
        rephrase_prompt = PromptTemplate.from_template(
            """请根据对话历史，将用户的最新问题改写为独立的、完整的问题。

要求：
1. 如果问题中包含代词（如"它"、"这个"、"那个"等），请根据上下文替换为具体的名词
2. 保持问题简洁，不要添加额外信息
3. 如果问题已经是完整的，直接输出原问题
4. 只输出改写后的问题，不要输出其他内容

对话历史：
{history}

最新问题：{query}

改写后的问题："""
        )
        
        try:
            rephrased_query = generator.generate_with_prompt(
                prompt=rephrase_prompt,
                variables={"history": formatted_history, "query": query}
            )
            
            rephrased_query = self._clean_text(rephrased_query)
            
            # 如果重写结果为空，使用原查询
            if not rephrased_query:
                return query
            
            logger.info(f"重写后的查询：{rephrased_query}")
            return rephrased_query
            
        except Exception as e:
            logger.warning(f"查询重写失败：{e}，使用原始查询")
            return query
    
    def _get_history(self, conversation_id: str) -> List[Dict[str, str]]:
        """获取对话历史
        
        Args:
            conversation_id: 对话ID
            
        Returns:
            List[Dict[str, str]]: 对话历史
        """
        return self.conversation_history.get(conversation_id, [])
    
    def _update_history(self, conversation_id: str, user_query: str, assistant_answer: str):
        """更新对话历史
        
        Args:
            conversation_id: 对话 ID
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
        
        # 保留最近 6 条消息（3 轮对话）
        max_history = 2 * MAX_HISTORY_ROUNDS
        if len(self.conversation_history[conversation_id]) > max_history:
            self.conversation_history[conversation_id] = \
                self.conversation_history[conversation_id][-max_history:]

    def set_history(self, conversation_id: str, history: List[Dict[str, str]]):
        """Set cached conversation history for one conversation."""
        self.conversation_history[conversation_id] = history[-(2 * MAX_HISTORY_ROUNDS):]
    
    def clear_history(self, conversation_id: Optional[str] = None):
        """清除对话历史
        
        Args:
            conversation_id: 对话ID，如果为None则清除所有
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


class DialogueService:
    """对话服务类
    
    提供对话服务的统一接口
    """
    
    _instance = None
    _pipeline = None
    
    def __new__(cls):
        """单例模式"""
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance
    
    def __init__(self):
        """初始化对话服务"""
        if self._pipeline is None:
            self._pipeline = DialoguePipeline()
    
    def chat(self, query: str, conversation_id: Optional[str] = None) -> str:
        """简化版对话接口
        
        Args:
            query: 用户查询
            conversation_id: 对话ID
            
        Returns:
            str: 回答文本
        """
        result = self._pipeline.process(query, conversation_id)
        return result.get("answer", "抱歉，处理出现问题")
    
    def process(
        self,
        query: str,
        conversation_id: Optional[str] = None,
        history_override: Optional[List[Dict[str, str]]] = None,
    ) -> Dict[str, Any]:
        """完整版对话接口
        
        Args:
            query: 用户查询
            conversation_id: 对话ID
            
        Returns:
            Dict: 完整处理结果
        """
        return self._pipeline.process(query, conversation_id, history_override=history_override)
    
    def get_stats(self) -> Dict[str, Any]:
        """获取统计信息"""
        return self._pipeline.get_stats()
    
    def clear_history(self, conversation_id: Optional[str] = None):
        """清除对话历史"""
        self._pipeline.clear_history(conversation_id)


# 便捷函数
def get_dialogue_service() -> DialogueService:
    """获取对话服务单例
    
    Returns:
        DialogueService: 对话服务实例
    """
    return DialogueService()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    
    # 测试对话Pipeline
    pipeline = DialoguePipeline()
    
    test_queries = [
        "你好",  # 闲聊
        "谢谢",  # 闲聊
        "什么是绿茶？",  # 知识查询
        "它有什么功效？",  # 指代查询
        "再见",  # 闲聊
    ]
    
    conversation_id = "test_session"
    
    for query in test_queries:
        print(f"\n{'='*60}")
        print(f"用户: {query}")
        print('-'*60)
        
        result = pipeline.process(query, conversation_id)
        
        print(f"策略: {result['strategy']}")
        print(f"来源: {result.get('sources', [])}")
        print(f"\n助手: {result['answer'][:200]}...")
        print('='*60)
