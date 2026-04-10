"""
Dialogue pipeline for the tea RAG service.
"""

import logging
import os
import re
import sys
from datetime import datetime
from typing import Any, Dict, Iterator, List, Optional

from langchain_core.documents import Document
from langchain_core.prompts import PromptTemplate

_current_file = os.path.abspath(__file__)
_src_dir = os.path.dirname(os.path.dirname(os.path.dirname(_current_file)))
_advanced_rag_dir = os.path.dirname(_src_dir)

for path in (_src_dir, _advanced_rag_dir):
    if path not in sys.path:
        sys.path.insert(0, path)

from src.generation.llm_client_impl import LLMManager
from src.retrieval.hybrid_retriever_impl import HybridRetriever
from src.retrieval.intent_recognition import IntentRecognizer
from src.storage.vector_db_impl import VectorDatabaseManager

logger = logging.getLogger(__name__)

MAX_HISTORY_ROUNDS = 3


class DialoguePipeline:
    def __init__(self):
        self.intent_recognizer = IntentRecognizer()
        self.retriever = HybridRetriever()
        self.generator = LLMManager.get_generator()
        self.conversation_history: Dict[str, List[Dict[str, str]]] = {}
        logger.info("Dialogue pipeline initialized")

    def _clean_text(self, text: str) -> str:
        if not text:
            return text
        try:
            text.encode("utf-8")
        except UnicodeEncodeError:
            text = text.encode("utf-8", errors="surrogatepass").decode("utf-8", errors="ignore")
        text = re.sub(r"[\ud800-\udfff]", "", text)
        text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f]", "", text)
        return text.strip()

    def _rephrase_query(self, query: str, history: List[Dict[str, str]]) -> str:
        if not history:
            return query

        generator = LLMManager.get_generator()
        formatted_history = "\n".join(
            f"{item['role']}: {item['content']}" for item in history[-2 * MAX_HISTORY_ROUNDS :]
        )
        rephrase_prompt = PromptTemplate.from_template(
            """请根据对话历史，将用户的最新问题改写为独立完整的问题。
要求：
1. 如果问题中包含代词，请结合上下文替换为明确对象。
2. 保持简洁，不要补充无关信息。
3. 如果原问题已经完整，直接返回原问题。
4. 只返回改写后的问题。

对话历史：
{history}

最新问题：
{query}

改写结果："""
        )

        try:
            rewritten = generator.generate_with_prompt(
                prompt=rephrase_prompt,
                variables={"history": formatted_history, "query": query},
            )
            rewritten = self._clean_text(rewritten)
            return rewritten or query
        except Exception as exc:
            logger.warning("Query rewrite failed, use original query: %s", exc)
            return query

    def _get_history(self, conversation_id: str) -> List[Dict[str, str]]:
        return self.conversation_history.get(conversation_id, [])

    def _update_history(self, conversation_id: str, user_query: str, assistant_answer: str):
        if conversation_id not in self.conversation_history:
            self.conversation_history[conversation_id] = []

        self.conversation_history[conversation_id].append({"role": "user", "content": user_query})
        self.conversation_history[conversation_id].append({"role": "assistant", "content": assistant_answer})

        max_history = 2 * MAX_HISTORY_ROUNDS
        if len(self.conversation_history[conversation_id]) > max_history:
            self.conversation_history[conversation_id] = self.conversation_history[conversation_id][-max_history:]

    def set_history(self, conversation_id: str, history: List[Dict[str, str]]):
        self.conversation_history[conversation_id] = history[-(2 * MAX_HISTORY_ROUNDS) :]

    def _build_references(self, documents: List[Document]) -> tuple[List[str], List[dict]]:
        sources: List[str] = []
        references: List[dict] = []
        for doc in documents:
            metadata = doc.metadata or {}
            source = metadata.get("original_filename") or metadata.get("source", "unknown")
            if source not in sources:
                sources.append(source)
            references.append(
                {
                    "source": source,
                    "snippet": doc.page_content[:400],
                    "created_at": metadata.get("created_at", ""),
                }
            )
        return sources[:3], references[:5]

    @staticmethod
    def _normalize_faq_text(text: Optional[str]) -> str:
        if not text:
            return ""
        text = str(text).strip().lower().replace("\u3000", " ")
        return re.sub(r"\s+", "", text)

    def _find_exact_faq_answer(self, query: str) -> Optional[str]:
        normalized_query = self._normalize_faq_text(query)
        if not normalized_query:
            return None

        faq_db = VectorDatabaseManager.get_faq_db()

        def scan_records() -> Optional[str]:
            for record in faq_db.snapshot_records():
                document = record.get("document")
                if document is None:
                    continue
                metadata = document.metadata or {}
                candidate_question = metadata.get("question") or document.page_content
                if self._normalize_faq_text(candidate_question) == normalized_query:
                    return metadata.get("answer") or document.page_content
            return None

        answer = scan_records()
        if answer:
            logger.info("Dialogue exact FAQ hit on original query")
            return answer

        try:
            faq_db.refresh()
        except Exception as exc:
            logger.warning("FAQ DB refresh before exact scan failed: %s", exc)
            return None

        answer = scan_records()
        if answer:
            logger.info("Dialogue exact FAQ hit after FAQ DB refresh")
        return answer

    def prepare_response(
        self,
        query: str,
        conversation_id: Optional[str] = None,
        history_override: Optional[List[Dict[str, str]]] = None,
    ) -> Dict[str, Any]:
        if not query:
            return {"mode": "static", "answer": "请输入有效的问题", "success": False, "strategy": "none"}

        logger.info("Dialogue pipeline start query=%s", query[:100])

        exact_faq_answer = self._find_exact_faq_answer(query)
        if exact_faq_answer:
            return {
                "mode": "static",
                "answer": exact_faq_answer,
                "success": True,
                "strategy": "faq_exact",
                "sources": ["FAQ"],
                "references": [
                    {
                        "source": "FAQ",
                        "snippet": exact_faq_answer[:400],
                        "created_at": "",
                    }
                ],
                "documents_count": 1,
                "original_query": query,
                "rewritten_query": query,
                "history": [],
            }

        intent = self.intent_recognizer.classify_intent(query)
        if intent == "chitchat":
            return {
                "mode": "static",
                "answer": self.intent_recognizer.generate_chitchat_response(query),
                "success": True,
                "strategy": "chitchat",
                "sources": [],
                "references": [],
                "documents_count": 0,
                "original_query": query,
                "rewritten_query": query,
                "history": [],
            }

        if conversation_id and history_override is not None:
            self.set_history(conversation_id, history_override)

        history = self._get_history(conversation_id) if conversation_id else []
        rewritten_query = self._rephrase_query(query, history) if history else query
        retrieval_result = self.retriever.retrieve(rewritten_query)
        logger.info(
            "Dialogue retrieve done strategy=%s docs=%s has_faq_answer=%s",
            retrieval_result.strategy,
            len(retrieval_result.documents),
            bool(retrieval_result.faq_answer),
        )

        if retrieval_result.strategy == "chitchat":
            return {
                "mode": "static",
                "answer": retrieval_result.chitchat_response or "你好，有什么可以帮你的？",
                "success": True,
                "strategy": "chitchat",
                "sources": [],
                "references": [],
                "documents_count": 0,
                "original_query": query,
                "rewritten_query": rewritten_query,
                "history": history,
            }

        if retrieval_result.strategy == "faq_exact" and retrieval_result.faq_answer:
            return {
                "mode": "static",
                "answer": retrieval_result.faq_answer,
                "success": True,
                "strategy": "faq_exact",
                "sources": ["FAQ"],
                "references": [
                    {
                        "source": "FAQ",
                        "snippet": retrieval_result.faq_answer[:400],
                        "created_at": "",
                    }
                ],
                "documents_count": 1,
                "original_query": query,
                "rewritten_query": rewritten_query,
                "history": history,
            }

        sources, references = self._build_references(retrieval_result.documents)
        if not retrieval_result.documents:
            return {
                "mode": "static",
                "answer": "抱歉，我没有找到相关信息。请换一种说法再试一次。",
                "success": True,
                "strategy": retrieval_result.strategy,
                "sources": [],
                "references": [],
                "documents_count": 0,
                "original_query": query,
                "rewritten_query": rewritten_query,
                "history": history,
            }

        context = self.generator.format_context(retrieval_result.documents)
        return {
            "mode": "llm",
            "success": True,
            "strategy": retrieval_result.strategy,
            "sources": sources,
            "references": references,
            "documents_count": len(retrieval_result.documents),
            "original_query": query,
            "rewritten_query": rewritten_query,
            "history": history,
            "context": context,
        }

    def finalize_response(self, conversation_id: Optional[str], user_query: str, answer: str):
        if conversation_id:
            self._update_history(conversation_id, user_query, answer)

    def stream_answer(self, prepared: Dict[str, Any]) -> Iterator[str]:
        if prepared.get("mode") != "llm":
            logger.info("Stream answer bypass LLM mode=%s", prepared.get("mode"))
            answer = prepared.get("answer", "")
            if answer:
                yield answer
            return

        yield from self.generator.stream_generate(
            prepared["rewritten_query"],
            prepared["context"],
            prepared.get("history"),
        )

    def process(
        self,
        query: str,
        conversation_id: Optional[str] = None,
        history_override: Optional[List[Dict[str, str]]] = None,
    ) -> Dict[str, Any]:
        prepared = self.prepare_response(query, conversation_id, history_override=history_override)

        if prepared.get("mode") == "llm":
            answer = self.generator.generate(
                prepared["rewritten_query"],
                prepared["context"],
                prepared.get("history"),
            )
        else:
            answer = prepared.get("answer", "")

        self.finalize_response(conversation_id, query, answer)
        return {
            "answer": answer,
            "success": prepared.get("success", True),
            "strategy": prepared.get("strategy", "unknown"),
            "sources": prepared.get("sources", []),
            "references": prepared.get("references", []),
            "documents_count": prepared.get("documents_count", 0),
            "original_query": prepared.get("original_query", query),
            "rewritten_query": prepared.get("rewritten_query", query),
        }

    def clear_history(self, conversation_id: Optional[str] = None):
        if conversation_id:
            self.conversation_history.pop(conversation_id, None)
            logger.info("Cleared conversation history: %s", conversation_id)
        else:
            self.conversation_history.clear()
            logger.info("Cleared all conversation history")

    def get_stats(self) -> Dict[str, Any]:
        faq_db = VectorDatabaseManager.get_faq_db()
        doc_db = VectorDatabaseManager.get_doc_db()
        return {
            "faq_count": faq_db.get_count(),
            "doc_count": doc_db.get_count(),
            "active_conversations": len(self.conversation_history),
            "timestamp": datetime.now().isoformat(),
        }


class DialogueService:
    _instance = None
    _pipeline = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self):
        if self._pipeline is None:
            self._pipeline = DialoguePipeline()

    def chat(self, query: str, conversation_id: Optional[str] = None) -> str:
        result = self._pipeline.process(query, conversation_id)
        return result.get("answer", "抱歉，处理出现问题")

    def process(
        self,
        query: str,
        conversation_id: Optional[str] = None,
        history_override: Optional[List[Dict[str, str]]] = None,
    ) -> Dict[str, Any]:
        return self._pipeline.process(query, conversation_id, history_override=history_override)

    def prepare_response(
        self,
        query: str,
        conversation_id: Optional[str] = None,
        history_override: Optional[List[Dict[str, str]]] = None,
    ) -> Dict[str, Any]:
        return self._pipeline.prepare_response(query, conversation_id, history_override=history_override)

    def stream_answer(self, prepared: Dict[str, Any]) -> Iterator[str]:
        return self._pipeline.stream_answer(prepared)

    def finalize_response(self, conversation_id: Optional[str], user_query: str, answer: str):
        self._pipeline.finalize_response(conversation_id, user_query, answer)

    def get_stats(self) -> Dict[str, Any]:
        return self._pipeline.get_stats()

    def clear_history(self, conversation_id: Optional[str] = None):
        self._pipeline.clear_history(conversation_id)


def get_dialogue_service() -> DialogueService:
    return DialogueService()
