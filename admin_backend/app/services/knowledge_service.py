import os
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

import httpx
from sqlalchemy.orm import Session

from app.config import settings
from app.models.chat_log import ChatLog
from app.models.knowledge_version import KnowledgeType, KnowledgeVersion
from app.utils.code import Code
from app.utils.exceptions import AppException, NotFoundException, ValidationException
from app.utils.logger import logger


class KnowledgeService:
    @staticmethod
    def _headers() -> Dict[str, str]:
        return {"X-Internal-Token": settings.RAG_INTERNAL_API_TOKEN}

    @staticmethod
    def _base_url(path: str) -> str:
        return f"{settings.RAG_SERVICE_URL}{path}"

    @staticmethod
    def _extract_error(response: httpx.Response) -> str:
        try:
            payload = response.json()
        except ValueError:
            return response.text or "RAG service request failed"

        if isinstance(payload, dict):
            detail = payload.get("detail")
            if isinstance(detail, str):
                return detail
            if isinstance(detail, dict):
                return detail.get("message") or str(detail)
            return payload.get("message") or payload.get("error") or str(payload)
        return str(payload)

    @classmethod
    def _request(
        cls,
        method: str,
        path: str,
        *,
        params: Optional[Dict[str, Any]] = None,
        json_body: Optional[Dict[str, Any]] = None,
        files: Optional[List[Tuple[str, tuple]]] = None,
        data: Optional[Dict[str, Any]] = None,
        timeout: float = 60.0,
    ) -> Any:
        try:
            with httpx.Client(timeout=timeout) as client:
                response = client.request(
                    method=method,
                    url=cls._base_url(path),
                    headers=cls._headers(),
                    params=params,
                    json=json_body,
                    files=files,
                    data=data,
                )
        except httpx.RequestError as exc:
            raise AppException(
                message="Failed to connect to RAG service",
                status_code=Code.SERVICE_UNAVAILABLE,
                details={"error": str(exc)},
            ) from exc

        if response.status_code >= 400:
            raise AppException(
                message=cls._extract_error(response),
                status_code=Code.SERVICE_UNAVAILABLE if response.status_code >= 500 else response.status_code,
                details={"status_code": response.status_code},
            )

        if not response.content:
            return None

        try:
            return response.json()
        except ValueError as exc:
            raise AppException(
                message="Invalid response from RAG service",
                status_code=Code.SERVICE_UNAVAILABLE,
                details={"error": str(exc)},
            ) from exc

    @staticmethod
    def _create_version(
        db: Session,
        *,
        knowledge_type: KnowledgeType,
        operator_id: int,
        description: Optional[str],
        file_path: Optional[str] = None,
        record_count: int = 0,
    ) -> KnowledgeVersion:
        version = KnowledgeVersion(
            version=datetime.now().strftime("%Y%m%d%H%M%S"),
            type=knowledge_type.value,
            file_path=file_path,
            record_count=record_count,
            operator_id=operator_id,
            description=description,
        )
        db.add(version)
        db.commit()
        db.refresh(version)
        return version

    @staticmethod
    def get_status(db: Session) -> Dict[str, Any]:
        remote_status = KnowledgeService._request("GET", "/api/admin/knowledge/status", timeout=30.0)

        last_faq = (
            db.query(KnowledgeVersion)
            .filter(KnowledgeVersion.type == KnowledgeType.FAQ.value)
            .order_by(KnowledgeVersion.created_at.desc())
            .first()
        )
        last_doc = (
            db.query(KnowledgeVersion)
            .filter(KnowledgeVersion.type == KnowledgeType.DOCUMENT.value)
            .order_by(KnowledgeVersion.created_at.desc())
            .first()
        )

        return {
            "faq_count": remote_status.get("faq_count", 0),
            "doc_count": remote_status.get("doc_count", 0),
            "last_faq_update": last_faq.created_at if last_faq else None,
            "last_doc_update": last_doc.created_at if last_doc else None,
        }

    @staticmethod
    def get_faq_list(page: int = 1, page_size: int = 20) -> Dict[str, Any]:
        return KnowledgeService._request(
            "GET",
            "/api/admin/knowledge/faq",
            params={"page": page, "page_size": page_size},
            timeout=30.0,
        )

    @staticmethod
    def get_document_list(page: int = 1, page_size: int = 20) -> Dict[str, Any]:
        return KnowledgeService._request(
            "GET",
            "/api/admin/knowledge/documents",
            params={"page": page, "page_size": page_size},
            timeout=30.0,
        )

    @staticmethod
    def import_faq(
        db: Session,
        faq_data: List[Dict[str, str]],
        operator_id: int,
        description: Optional[str] = None,
        replace_all: bool = False,
    ) -> Dict[str, Any]:
        if not faq_data:
            raise ValidationException("FAQ data cannot be empty")

        remote_result = KnowledgeService._request(
            "POST",
            "/api/admin/knowledge/faq",
            json_body={"faqs": faq_data, "description": description, "replace_all": replace_all},
            timeout=60.0,
        )

        version = KnowledgeService._create_version(
            db,
            knowledge_type=KnowledgeType.FAQ,
            operator_id=operator_id,
            description=description or f"Imported {remote_result.get('imported_count', len(faq_data))} FAQ items",
            record_count=remote_result.get("imported_count", len(faq_data)),
        )

        return {
            "version_id": version.id,
            "version": version.version,
            "imported_count": remote_result.get("imported_count", len(faq_data)),
            "total_count": remote_result.get("total_count", 0),
        }

    @staticmethod
    def update_faq(
        db: Session,
        faq_id: str,
        question: str,
        answer: str,
        operator_id: int,
        source: Optional[str] = None,
        description: Optional[str] = None,
    ) -> Dict[str, Any]:
        remote_result = KnowledgeService._request(
            "PUT",
            f"/api/admin/knowledge/faq/{faq_id}",
            json_body={
                "question": question,
                "answer": answer,
                "source": source,
                "description": description,
            },
            timeout=60.0,
        )

        version = KnowledgeService._create_version(
            db,
            knowledge_type=KnowledgeType.FAQ,
            operator_id=operator_id,
            description=description or f"Updated FAQ: {question[:50]}",
            record_count=1,
        )

        return {
            "version_id": version.id,
            "version": version.version,
            "imported_count": 1,
            "total_count": remote_result.get("total_count", 0),
        }

    @staticmethod
    def import_documents(
        db: Session,
        file_path: str,
        original_filename: Optional[str],
        operator_id: int,
        description: Optional[str] = None,
        replace_all: bool = False,
    ) -> Dict[str, Any]:
        if not os.path.exists(file_path):
            raise NotFoundException(f"File not found: {file_path}")

        display_name = original_filename or os.path.basename(file_path)

        with open(file_path, "rb") as file_handle:
            files = [
                (
                    "file",
                    (
                        display_name,
                        file_handle.read(),
                        "application/octet-stream",
                    ),
                )
            ]
            data = {
                "description": description or f"Uploaded file: {display_name}",
                "replace_all": str(replace_all).lower(),
            }
            remote_result = KnowledgeService._request(
                "POST",
                "/api/admin/knowledge/documents/upload",
                files=files,
                data=data,
                timeout=300.0,
            )

        version = KnowledgeService._create_version(
            db,
            knowledge_type=KnowledgeType.DOCUMENT,
            operator_id=operator_id,
            description=description or f"Imported document: {display_name}",
            file_path=display_name,
            record_count=remote_result.get("imported_count", 1),
        )

        return {
            "version_id": version.id,
            "version": version.version,
            "file_path": display_name,
            "imported_count": remote_result.get("imported_count", 1),
            "total_count": remote_result.get("total_count", 0),
        }

    @staticmethod
    def import_multiple_documents(
        db: Session,
        file_paths: List[str],
        original_filenames: Optional[List[str]],
        operator_id: int,
        description: Optional[str] = None,
        replace_all: bool = False,
    ) -> Dict[str, Any]:
        if not file_paths:
            raise ValidationException("File path list cannot be empty")

        files: List[Tuple[str, tuple]] = []
        handles = []
        try:
            for index, file_path in enumerate(file_paths):
                if not os.path.exists(file_path):
                    continue
                handle = open(file_path, "rb")
                handles.append(handle)
                display_name = (
                    original_filenames[index]
                    if original_filenames and index < len(original_filenames) and original_filenames[index]
                    else os.path.basename(file_path)
                )
                files.append(
                    (
                        "files",
                        (
                            display_name,
                            handle.read(),
                            "application/octet-stream",
                        ),
                    )
                )

            if not files:
                raise ValidationException("No valid document files found")

            remote_result = KnowledgeService._request(
                "POST",
                "/api/admin/knowledge/documents/batch-upload",
                files=files,
                data={"description": description or "", "replace_all": str(replace_all).lower()},
                timeout=600.0,
            )
        finally:
            for handle in handles:
                handle.close()

        version = KnowledgeService._create_version(
            db,
            knowledge_type=KnowledgeType.DOCUMENT,
            operator_id=operator_id,
            description=description or f"Batch imported {remote_result.get('success_count', 0)} documents",
            file_path=", ".join(original_filenames or [os.path.basename(path) for path in file_paths]),
            record_count=remote_result.get("chunks", 0),
        )

        return {
            "version_id": version.id,
            "version": version.version,
            "success_count": remote_result.get("success_count", 0),
            "failed_count": remote_result.get("failed_count", 0),
            "total_count": remote_result.get("total_count", 0),
        }

    @staticmethod
    def import_text_document(
        db: Session,
        text: str,
        metadata: Optional[Dict[str, Any]],
        operator_id: int,
        description: Optional[str] = None,
        replace_all: bool = False,
    ) -> Dict[str, Any]:
        if not text or not text.strip():
            raise ValidationException("Text content cannot be empty")

        payload = {
            "text": text,
            "title": metadata.get("title") if metadata else None,
            "source": metadata.get("source") if metadata else None,
            "description": description,
            "replace_all": replace_all,
        }
        remote_result = KnowledgeService._request(
            "POST",
            "/api/admin/knowledge/documents/text",
            json_body=payload,
            timeout=120.0,
        )

        version = KnowledgeService._create_version(
            db,
            knowledge_type=KnowledgeType.DOCUMENT,
            operator_id=operator_id,
            description=description or "Imported text content",
            file_path=payload.get("title") or "text_input",
            record_count=remote_result.get("imported_count", 1),
        )

        return {
            "version_id": version.id,
            "version": version.version,
            "imported_count": remote_result.get("imported_count", 1),
            "total_count": remote_result.get("total_count", 0),
        }

    @staticmethod
    def import_faq_from_logs(
        db: Session,
        log_ids: List[int],
        operator_id: int,
        description: Optional[str] = None,
    ) -> Dict[str, Any]:
        if not log_ids:
            raise ValidationException("Log IDs cannot be empty")

        logs = db.query(ChatLog).filter(ChatLog.id.in_(log_ids)).all()
        if not logs:
            raise NotFoundException("Specified chat logs were not found")

        faq_items = [
            {"question": log.user_query.strip(), "answer": log.ai_response.strip()}
            for log in logs
            if log.user_query and log.ai_response
        ]
        if not faq_items:
            raise ValidationException("Selected logs do not contain valid FAQ data")

        remote_result = KnowledgeService._request(
            "POST",
            "/api/admin/knowledge/faq",
            json_body={"faqs": faq_items, "description": description},
            timeout=60.0,
        )

        version = KnowledgeService._create_version(
            db,
            knowledge_type=KnowledgeType.FAQ,
            operator_id=operator_id,
            description=description or f"Imported {remote_result.get('imported_count', 0)} FAQ items from logs",
            record_count=remote_result.get("imported_count", 0),
        )

        return {
            "version_id": version.id,
            "version": version.version,
            "imported_count": remote_result.get("imported_count", 0),
            "total_count": remote_result.get("total_count", 0),
            "skipped": len(log_ids) - len(faq_items),
        }

    @staticmethod
    def delete_faq(faq_id: str) -> bool:
        KnowledgeService._request("DELETE", f"/api/admin/knowledge/faq/{faq_id}", timeout=30.0)
        return True

    @staticmethod
    def delete_document(document_id: str) -> bool:
        KnowledgeService._request("DELETE", f"/api/admin/knowledge/documents/{document_id}", timeout=30.0)
        return True

    @staticmethod
    def delete_document_by_source(source: str) -> Dict[str, Any]:
        return KnowledgeService._request(
            "DELETE",
            "/api/admin/knowledge/documents/by-source",
            params={"source": source},
            timeout=60.0,
        )

    @staticmethod
    def rebuild_faq(db: Session, operator_id: int) -> Dict[str, Any]:
        remote_result = KnowledgeService._request(
            "POST",
            "/api/admin/knowledge/rebuild",
            json_body={"type": KnowledgeType.FAQ.value},
            timeout=120.0,
        )

        version = KnowledgeService._create_version(
            db,
            knowledge_type=KnowledgeType.FAQ,
            operator_id=operator_id,
            description="Rebuilt FAQ vector store",
            record_count=0,
        )

        return {
            "version_id": version.id,
            "version": version.version,
            "message": remote_result.get("message", "FAQ vector store rebuilt"),
        }

    @staticmethod
    def rebuild_documents(db: Session, operator_id: int) -> Dict[str, Any]:
        remote_result = KnowledgeService._request(
            "POST",
            "/api/admin/knowledge/rebuild",
            json_body={"type": KnowledgeType.DOCUMENT.value},
            timeout=300.0,
        )

        version = KnowledgeService._create_version(
            db,
            knowledge_type=KnowledgeType.DOCUMENT,
            operator_id=operator_id,
            description="Rebuilt document vector store",
            record_count=0,
        )

        return {
            "version_id": version.id,
            "version": version.version,
            "message": remote_result.get("message", "Document vector store rebuilt"),
        }

    @staticmethod
    def export_faq() -> Dict[str, Any]:
        return KnowledgeService._request("GET", "/api/admin/knowledge/faq/export", timeout=60.0)

    @staticmethod
    def export_documents() -> Dict[str, Any]:
        return KnowledgeService._request("GET", "/api/admin/knowledge/documents/export", timeout=60.0)

    @staticmethod
    def get_versions(
        db: Session,
        knowledge_type: Optional[KnowledgeType] = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple:
        query = db.query(KnowledgeVersion)
        if knowledge_type:
            type_value = knowledge_type.value if isinstance(knowledge_type, KnowledgeType) else knowledge_type
            query = query.filter(KnowledgeVersion.type == type_value)

        total = query.count()
        versions = (
            query.order_by(KnowledgeVersion.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
            .all()
        )
        return versions, total
