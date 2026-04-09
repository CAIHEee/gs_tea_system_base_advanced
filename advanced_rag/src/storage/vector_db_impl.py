import json
import logging
import os
import shutil
import sys
import threading
from datetime import datetime
from typing import Any, Dict, List, Optional
from uuid import uuid4

from langchain_chroma import Chroma
from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings

_current_file = os.path.abspath(__file__)
_advanced_rag_dir = os.path.dirname(os.path.dirname(os.path.dirname(_current_file)))
if _advanced_rag_dir not in sys.path:
    sys.path.insert(0, _advanced_rag_dir)

from src.config.config import DOC_VECTORSTORE_PATH, FAQ_VECTORSTORE_PATH, VECTORSTORE_KEEP_VERSIONS, VECTOR_K
from src.storage.embedding import EmbeddingManager

logger = logging.getLogger(__name__)


def _utcnow_iso() -> str:
    return datetime.utcnow().replace(microsecond=0).isoformat() + "Z"


def _ensure_directory(path: str) -> None:
    os.makedirs(path, exist_ok=True)


def _write_json_atomic(path: str, payload: Dict[str, Any]) -> None:
    _ensure_directory(os.path.dirname(path))
    temp_path = f"{path}.tmp"
    with open(temp_path, "w", encoding="utf-8") as handle:
        json.dump(payload, handle, ensure_ascii=True, indent=2)
    os.replace(temp_path, path)


class VectorStoreVersionManager:
    def __init__(self, root_directory: str, keep_versions: int = VECTORSTORE_KEEP_VERSIONS):
        self.root_directory = root_directory
        self.keep_versions = keep_versions
        self.versions_directory = os.path.join(root_directory, "versions")
        self.active_version_file = os.path.join(root_directory, "active_version.json")
        self._lock = threading.RLock()

    def ensure_initialized(self) -> None:
        with self._lock:
            _ensure_directory(self.root_directory)
            _ensure_directory(self.versions_directory)

            if os.path.exists(self.active_version_file):
                active_version = self.get_active_version(create_if_missing=False)
                if active_version and os.path.isdir(self.get_version_path(active_version)):
                    return

            legacy_items = [
                name
                for name in os.listdir(self.root_directory)
                if name not in {"versions", "active_version.json"}
            ]
            if legacy_items:
                legacy_version = self.create_version_name("legacy")
                legacy_path = self.get_version_path(legacy_version)
                _ensure_directory(legacy_path)
                for name in legacy_items:
                    shutil.move(
                        os.path.join(self.root_directory, name),
                        os.path.join(legacy_path, name),
                    )
                self.activate(legacy_version)
                logger.info("Migrated legacy vector store at %s to version %s", self.root_directory, legacy_version)
                return

            bootstrap_version = self.create_version_name("bootstrap")
            _ensure_directory(self.get_version_path(bootstrap_version))
            self.activate(bootstrap_version)

    def create_version_name(self, prefix: str = "build") -> str:
        return f"{prefix}-{datetime.utcnow().strftime('%Y%m%d%H%M%S')}-{uuid4().hex[:8]}"

    def get_version_path(self, version_name: str) -> str:
        return os.path.join(self.versions_directory, version_name)

    def get_active_version(self, create_if_missing: bool = True) -> Optional[str]:
        if create_if_missing:
            self.ensure_initialized()
        if not os.path.exists(self.active_version_file):
            return None
        with open(self.active_version_file, "r", encoding="utf-8") as handle:
            payload = json.load(handle)
        return payload.get("active_version")

    def get_active_path(self, create_if_missing: bool = True) -> str:
        active_version = self.get_active_version(create_if_missing=create_if_missing)
        if not active_version:
            raise RuntimeError(f"No active vector store version for {self.root_directory}")
        return self.get_version_path(active_version)

    def activate(self, version_name: str) -> str:
        version_path = self.get_version_path(version_name)
        if not os.path.isdir(version_path):
            raise FileNotFoundError(f"Vector store version does not exist: {version_name}")
        _write_json_atomic(
            self.active_version_file,
            {"active_version": version_name, "updated_at": _utcnow_iso()},
        )
        return version_name

    def list_versions(self) -> List[str]:
        self.ensure_initialized()
        versions = [name for name in os.listdir(self.versions_directory) if os.path.isdir(self.get_version_path(name))]
        return sorted(versions, reverse=True)

    def cleanup_old_versions(self, keep_recent: Optional[int] = None) -> None:
        keep_recent = keep_recent or self.keep_versions
        if keep_recent <= 0:
            return
        active_version = self.get_active_version()
        versions = self.list_versions()
        preserved: List[str] = []
        if active_version:
            preserved.append(active_version)
        for version in versions:
            if version not in preserved:
                preserved.append(version)
            if len(preserved) >= keep_recent:
                break

        for version in versions:
            if version in preserved:
                continue
            version_path = self.get_version_path(version)
            shutil.rmtree(version_path, ignore_errors=True)
            logger.info("Removed old vector store version %s", version)


class VectorDatabase:
    def __init__(
        self,
        persist_directory: str,
        collection_name: str = "default_collection",
        embedding_model: Optional[Embeddings] = None,
    ):
        self.persist_directory = persist_directory
        self.collection_name = collection_name
        self.embedding_model = embedding_model or EmbeddingManager.get_embedding_model()
        self.version_manager = VectorStoreVersionManager(self.persist_directory)
        self.vectorstore: Optional[Chroma] = None
        self._loaded_active_version: Optional[str] = None
        self._load_vectorstore()

    def _create_vectorstore(self, directory: str) -> Chroma:
        _ensure_directory(directory)
        return Chroma(
            persist_directory=directory,
            embedding_function=self.embedding_model,
            collection_name=self.collection_name,
        )

    def _load_vectorstore(self) -> None:
        active_path = self.version_manager.get_active_path(create_if_missing=True)
        logger.info("Loading vector store collection=%s path=%s", self.collection_name, active_path)
        self.vectorstore = self._create_vectorstore(active_path)
        self._loaded_active_version = self.version_manager.get_active_version()
        logger.info(
            "Loaded vector store collection=%s active_version=%s count=%s",
            self.collection_name,
            self.get_active_version(),
            self.get_count(),
        )

    def refresh(self) -> None:
        self._load_vectorstore()

    def ensure_current_version(self) -> None:
        current_active_version = self.version_manager.get_active_version()
        if current_active_version != self._loaded_active_version:
            logger.info(
                "Detected vector store version change collection=%s from=%s to=%s; refreshing local cache",
                self.collection_name,
                self._loaded_active_version,
                current_active_version,
            )
            self.refresh()

    def create_staging_version(self, prefix: str = "build") -> tuple[str, str]:
        version_name = self.version_manager.create_version_name(prefix)
        version_path = self.version_manager.get_version_path(version_name)
        if os.path.exists(version_path):
            shutil.rmtree(version_path, ignore_errors=True)
        _ensure_directory(version_path)
        return version_name, version_path

    def activate_version(self, version_name: str) -> str:
        activated_version = self.version_manager.activate(version_name)
        self.refresh()
        self.version_manager.cleanup_old_versions()
        return activated_version

    def build_records(self, records: List[Dict[str, Any]], target_path: str) -> int:
        if os.path.exists(target_path):
            shutil.rmtree(target_path, ignore_errors=True)
        _ensure_directory(target_path)

        vectorstore = self._create_vectorstore(target_path)
        if not records:
            return vectorstore._collection.count()

        batch_size = 100
        for index in range(0, len(records), batch_size):
            batch = records[index:index + batch_size]
            documents = [item["document"] for item in batch]
            ids = [item["id"] for item in batch]
            vectorstore.add_documents(documents, ids=ids)
        return vectorstore._collection.count()

    def snapshot_records(self) -> List[Dict[str, Any]]:
        count = self.get_count()
        if count == 0:
            return []

        results = self.vectorstore._collection.get(include=["metadatas", "documents"])
        ids = results.get("ids", [])
        metadatas = results.get("metadatas", [])
        documents = results.get("documents", [])

        records: List[Dict[str, Any]] = []
        for index, doc_id in enumerate(ids):
            metadata = dict(metadatas[index] if index < len(metadatas) else {})
            page_content = documents[index] if index < len(documents) else ""
            records.append({"id": doc_id, "document": Document(page_content=page_content, metadata=metadata)})
        return records

    def get_active_version(self) -> Optional[str]:
        return self.version_manager.get_active_version()

    def add_documents(self, documents: List[Document], ids: Optional[List[str]] = None) -> bool:
        if not documents:
            logger.warning("Skip empty document batch for %s", self.collection_name)
            return False
        if ids is not None and len(ids) != len(documents):
            logger.error("Document ids length mismatch for %s", self.collection_name)
            return False

        try:
            batch_size = 100
            for index in range(0, len(documents), batch_size):
                batch_documents = documents[index:index + batch_size]
                batch_ids = ids[index:index + batch_size] if ids else None
                self.vectorstore.add_documents(batch_documents, ids=batch_ids)
            return True
        except Exception as exc:
            logger.error("Failed to add documents to %s: %s", self.collection_name, exc, exc_info=True)
            return False

    def search(
        self,
        query: str,
        top_k: Optional[int] = None,
        filter_dict: Optional[Dict[str, Any]] = None,
    ) -> List[Document]:
        if not query:
            return []
        top_k = top_k or VECTOR_K
        try:
            search_kwargs: Dict[str, Any] = {"k": top_k}
            if filter_dict:
                search_kwargs["filter"] = filter_dict
            return self.vectorstore.similarity_search(query, **search_kwargs)
        except Exception as exc:
            logger.error("Vector search failed for %s: %s", self.collection_name, exc, exc_info=True)
            return []

    def search_with_score(
        self,
        query: str,
        top_k: Optional[int] = None,
        filter_dict: Optional[Dict[str, Any]] = None,
    ) -> List[tuple]:
        if not query:
            return []
        top_k = top_k or VECTOR_K
        try:
            search_kwargs: Dict[str, Any] = {"k": top_k}
            if filter_dict:
                search_kwargs["filter"] = filter_dict
            return self.vectorstore.similarity_search_with_score(query, **search_kwargs)
        except Exception as exc:
            logger.error("Vector search with score failed for %s: %s", self.collection_name, exc, exc_info=True)
            return []

    def delete(self, document_ids: List[str]) -> bool:
        if not document_ids:
            return False
        try:
            self.vectorstore.delete(ids=document_ids)
            return True
        except Exception as exc:
            logger.error("Failed to delete documents from %s: %s", self.collection_name, exc, exc_info=True)
            return False

    def update(self, document_id: str, document: Document) -> bool:
        try:
            self.vectorstore.update_document(document_id, document)
            return True
        except Exception as exc:
            logger.error("Failed to update document %s in %s: %s", document_id, self.collection_name, exc, exc_info=True)
            return False

    def clear(self) -> bool:
        try:
            version_name, version_path = self.create_staging_version("clear")
            self.build_records([], version_path)
            self.activate_version(version_name)
            return True
        except Exception as exc:
            logger.error("Failed to clear vector store %s: %s", self.collection_name, exc, exc_info=True)
            return False

    def get_count(self) -> int:
        try:
            return self.vectorstore._collection.count() if self.vectorstore else 0
        except Exception as exc:
            logger.error("Failed to get count for %s: %s", self.collection_name, exc, exc_info=True)
            return 0

    def is_empty(self) -> bool:
        return self.get_count() == 0


class FAQVectorDatabase(VectorDatabase):
    def __init__(self, embedding_model: Optional[Embeddings] = None):
        super().__init__(
            persist_directory=FAQ_VECTORSTORE_PATH,
            collection_name="faq_collection",
            embedding_model=embedding_model,
        )

    def add_faq(self, question: str, answer: str, faq_id: int) -> bool:
        document = Document(
            page_content=question,
            metadata={"answer": answer, "question": question, "faq_id": faq_id, "source": "faq_database"},
        )
        return self.add_documents([document], ids=[str(faq_id)])

    def search_faq(self, query: str, top_k: int = 3) -> List[tuple]:
        return self.search_with_score(query, top_k=top_k)


class DocumentVectorDatabase(VectorDatabase):
    def __init__(self, vectorstore_path: Optional[str] = None, embedding_model: Optional[Embeddings] = None):
        super().__init__(
            persist_directory=vectorstore_path or DOC_VECTORSTORE_PATH,
            collection_name="document_collection",
            embedding_model=embedding_model,
        )

    def search_documents(self, query: str, top_k: int = 8, source_filter: Optional[str] = None) -> List[Document]:
        filter_dict = {"source": source_filter} if source_filter else None
        return self.search(query, top_k=top_k, filter_dict=filter_dict)


class VectorDatabaseManager:
    _instance = None
    _faq_db: Optional[FAQVectorDatabase] = None
    _doc_db: Optional[DocumentVectorDatabase] = None
    _lock = threading.Lock()
    _reload_in_progress = False

    def __new__(cls):
        with cls._lock:
            if cls._instance is None:
                cls._instance = super().__new__(cls)
        return cls._instance

    @classmethod
    def get_faq_db(cls) -> FAQVectorDatabase:
        with cls._lock:
            if cls._faq_db is None:
                cls._faq_db = FAQVectorDatabase()
            else:
                cls._faq_db.ensure_current_version()
            return cls._faq_db

    @classmethod
    def get_doc_db(cls) -> DocumentVectorDatabase:
        with cls._lock:
            if cls._doc_db is None:
                cls._doc_db = DocumentVectorDatabase()
            else:
                cls._doc_db.ensure_current_version()
            return cls._doc_db

    @classmethod
    def get_active_versions(cls) -> Dict[str, Optional[str]]:
        return {
            "faq": cls.get_faq_db().get_active_version(),
            "document": cls.get_doc_db().get_active_version(),
        }

    @classmethod
    def reset(cls) -> None:
        with cls._lock:
            cls._instance = None
            cls._faq_db = None
            cls._doc_db = None

    @classmethod
    def is_reloading(cls) -> bool:
        return cls._reload_in_progress


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    manager = VectorDatabaseManager()
    print("FAQ count:", manager.get_faq_db().get_count())
    print("Document count:", manager.get_doc_db().get_count())
