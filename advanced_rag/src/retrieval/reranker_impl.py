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
            raise ValueError("SiliconFlow reranker api key is not configured")

        self.rerank_url = f"{self.base_url}/rerank"
        logger.info("Initialized SiliconFlow reranker model=%s", self.model)

    def _call_api(self, query: str, documents: List[str], top_k: Optional[int] = None) -> List[Tuple[int, float]]:
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        data = {
            "model": self.model,
            "query": query,
            "documents": documents,
            "top_k": top_k if top_k else len(documents),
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
        score_threshold: Optional[float] = None,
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
            logger.error("Remote rerank failed, fallback to original order: %s", exc)
            return documents[:top_k]

    def rerank_with_scores(
        self,
        query: str,
        documents: List[Document],
        top_k: Optional[int] = None,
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
            logger.error("Remote rerank with scores failed: %s", exc)
            return [(doc, 0.0) for doc in documents[:top_k]]


class LocalCrossEncoderReranker:
    def __init__(self, model_path: Optional[str] = None):
        from sentence_transformers import CrossEncoder

        self.model_path = model_path or config_module.LOCAL_RERANKER_MODEL_PATH
        self.batch_size = config_module.LOCAL_RERANKER_BATCH_SIZE
        self.model = CrossEncoder(self.model_path, device=config_module.DEVICE)
        logger.info(
            "Initialized local reranker model=%s device=%s batch_size=%s",
            self.model_path,
            config_module.DEVICE,
            self.batch_size,
        )

    def _score_pairs(self, query: str, documents: List[Document]) -> List[float]:
        pairs = [(query, doc.page_content) for doc in documents]
        scores = self.model.predict(
            pairs,
            batch_size=self.batch_size,
            show_progress_bar=False,
            convert_to_numpy=True,
        )
        return [float(score) for score in scores]

    def rerank(
        self,
        query: str,
        documents: List[Document],
        top_k: Optional[int] = None,
        score_threshold: Optional[float] = None,
    ) -> List[Document]:
        scored_docs = self.rerank_with_scores(query, documents, top_k=top_k)
        threshold = config_module.RERANK_SCORE_THRESHOLD if score_threshold is None else score_threshold
        filtered_docs = [doc for doc, score in scored_docs if score >= threshold]
        if filtered_docs:
            return filtered_docs
        return [doc for doc, _ in scored_docs]

    def rerank_with_scores(
        self,
        query: str,
        documents: List[Document],
        top_k: Optional[int] = None,
    ) -> List[Tuple[Document, float]]:
        if not documents:
            return []
        if not query:
            limit = top_k or config_module.RERANK_TOP_K
            return [(doc, 0.0) for doc in documents[:limit]]

        limit = top_k or config_module.RERANK_TOP_K
        scores = self._score_pairs(query, documents)
        ranked = sorted(
            zip(documents, scores),
            key=lambda item: item[1],
            reverse=True,
        )[:limit]
        for doc, score in ranked:
            doc.metadata["rerank_score"] = score
        return ranked


class FallbackReranker:
    def rerank(
        self,
        query: str,
        documents: List[Document],
        top_k: Optional[int] = None,
        score_threshold: Optional[float] = None,
    ) -> List[Document]:
        del query, score_threshold
        return documents[: (top_k or config_module.RERANK_TOP_K)]

    def rerank_with_scores(
        self,
        query: str,
        documents: List[Document],
        top_k: Optional[int] = None,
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
        provider = getattr(config_module, "RERANKER_PROVIDER", "local").strip().lower()

        if provider == "local":
            try:
                return LocalCrossEncoderReranker()
            except Exception as exc:
                logger.warning("Local reranker unavailable, fallback to passthrough: %s", exc)
                return FallbackReranker()

        if provider == "siliconflow":
            try:
                return SiliconFlowReranker()
            except Exception as exc:
                logger.warning("Remote reranker unavailable, fallback to local/passthrough: %s", exc)
                try:
                    return LocalCrossEncoderReranker()
                except Exception as local_exc:
                    logger.warning("Local reranker unavailable after remote failure: %s", local_exc)
                    return FallbackReranker()

        logger.warning("Unknown reranker provider=%s, fallback to local/passthrough", provider)
        try:
            return LocalCrossEncoderReranker()
        except Exception as exc:
            logger.warning("Local reranker unavailable, fallback to passthrough: %s", exc)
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
