import logging
import os
import sys
from typing import List, Optional, Tuple

import requests
from langchain_core.documents import Document

_current_file = os.path.abspath(__file__)
_src_dir = os.path.dirname(os.path.dirname(os.path.dirname(_current_file)))
_advanced_rag_dir = os.path.dirname(_src_dir)

for path in (_src_dir, _advanced_rag_dir):
    if path not in sys.path:
        sys.path.insert(0, path)

from src.config import config as config_module

logger = logging.getLogger(__name__)


class SiliconFlowReranker:
    def __init__(self, config: Optional[dict] = None):
        self.config = config or config_module.RERANKER_CONFIG
        self.api_key = self.config.get("api_key")
        self.base_url = self.config.get("base_url")
        self.model = self.config.get("model")

        if not self.api_key:
            raise ValueError("API密钥未配置")

        self.rerank_url = f"{self.base_url}/rerank"
        logger.info(f"初始化 SiliconFlow 重排模型: {self.model}")

    def _call_api(self, query: str, documents: List[str], top_k: Optional[int] = None) -> List[Tuple[int, float]]:
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }
        data = {
            "model": self.model,
            "query": query,
            "documents": documents,
            "top_k": top_k if top_k else len(documents)
        }

        response = requests.post(self.rerank_url, headers=headers, json=data, timeout=60)
        response.raise_for_status()
        result = response.json()
        return [(item["index"], item["relevance_score"]) for item in result.get("results", [])]

    def rerank(
        self,
        query: str,
        documents: List[Document],
        top_k: Optional[int] = None,
        score_threshold: Optional[float] = None
    ) -> List[Document]:
        if not documents:
            return []
        if not query:
            return documents

        top_k = top_k or config_module.RERANK_TOP_K
        score_threshold = score_threshold or config_module.RERANK_SCORE_THRESHOLD
        doc_texts = [doc.page_content for doc in documents]

        try:
            reranked_indices = self._call_api(query, doc_texts, top_k)
            filtered_docs = []
            for idx, score in reranked_indices:
                if score >= score_threshold:
                    doc = documents[idx]
                    doc.metadata["rerank_score"] = score
                    filtered_docs.append(doc)
            return filtered_docs
        except Exception as exc:
            logger.error(f"重排失败，回退原始结果: {exc}")
            return documents[:top_k]

    def rerank_with_scores(
        self,
        query: str,
        documents: List[Document],
        top_k: Optional[int] = None
    ) -> List[Tuple[Document, float]]:
        if not documents:
            return []
        if not query:
            return [(doc, 0.0) for doc in documents]

        top_k = top_k or config_module.RERANK_TOP_K
        doc_texts = [doc.page_content for doc in documents]

        try:
            reranked_indices = self._call_api(query, doc_texts, top_k)
            results = []
            for idx, score in reranked_indices:
                doc = documents[idx]
                doc.metadata["rerank_score"] = score
                results.append((doc, score))
            return results
        except Exception as exc:
            logger.error(f"重排失败，返回默认分数: {exc}")
            return [(doc, 0.0) for doc in documents[:top_k]]


class FallbackReranker:
    def rerank(
        self,
        query: str,
        documents: List[Document],
        top_k: Optional[int] = None,
        score_threshold: Optional[float] = None
    ) -> List[Document]:
        del query, score_threshold
        return documents[: (top_k or config_module.RERANK_TOP_K)]

    def rerank_with_scores(
        self,
        query: str,
        documents: List[Document],
        top_k: Optional[int] = None
    ) -> List[Tuple[Document, float]]:
        del query
        limit = top_k or config_module.RERANK_TOP_K
        return [(doc, 0.0) for doc in documents[:limit]]


class RerankerManager:
    _instance = None
    _reranker = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self):
        if self._reranker is None:
            self._reranker = self._build_reranker()

    @classmethod
    def _build_reranker(cls):
        try:
            return SiliconFlowReranker()
        except Exception as exc:
            logger.warning(f"重排模型不可用，自动降级为直通模式: {exc}")
            return FallbackReranker()

    @classmethod
    def get_reranker(cls):
        if cls._reranker is None:
            cls._reranker = cls._build_reranker()
        return cls._reranker

    @classmethod
    def reset(cls):
        cls._instance = None
        cls._reranker = None
