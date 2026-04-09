import json
import os
import sys
import tempfile
from datetime import datetime
from typing import Any, Dict, List, Optional
from uuid import uuid4

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from langchain_core.documents import Document
from pydantic import BaseModel, Field

from main.internal_auth import verify_internal_token
from main.vector_build_service import vector_build_service
from src.data_process.loader_impl import DocumentLoader, TextPreprocessor
from src.data_process.splitter_impl import TextSplitter
from src.storage.vector_db_impl import DocumentVectorDatabase, FAQVectorDatabase, VectorDatabaseManager

router = APIRouter(
    prefix="/api/admin/knowledge",
    tags=["admin-knowledge"],
    dependencies=[Depends(verify_internal_token)],
)


class FAQItem(BaseModel):
    question: str = Field(..., min_length=1, max_length=500)
    answer: str = Field(..., min_length=1, max_length=2000)


class FAQImportRequest(BaseModel):
    faqs: List[FAQItem] = Field(..., min_length=1)
    description: Optional[str] = Field(default=None, max_length=500)
    replace_all: bool = Field(default=False)


class FAQUpdateRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=500)
    answer: str = Field(..., min_length=1, max_length=2000)
    source: Optional[str] = Field(default=None, max_length=100)
    description: Optional[str] = Field(default=None, max_length=500)


class TextDocumentImportRequest(BaseModel):
    text: str = Field(..., min_length=1)
    title: Optional[str] = Field(default=None, max_length=200)
    source: Optional[str] = Field(default=None, max_length=200)
    description: Optional[str] = Field(default=None, max_length=500)
    replace_all: bool = Field(default=False)


class RebuildRequest(BaseModel):
    type: str = Field(..., pattern="^(faq|document)$")


def _now_iso() -> str:
    return datetime.utcnow().replace(microsecond=0).isoformat() + "Z"


def _bad_request(message: str) -> HTTPException:
    return HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=message)


def _load_json_bytes(content: bytes) -> Any:
    last_error: Optional[Exception] = None
    for encoding in ("utf-8-sig", "utf-8", "gb18030", "gbk"):
        try:
            return json.loads(content.decode(encoding))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            last_error = exc
    raise _bad_request("Invalid JSON file") from last_error


def _refresh_runtime_state() -> Dict[str, int]:
    VectorDatabaseManager.reset()

    try:
        from src.retrieval.bm25_retriever import BM25Manager

        BM25Manager.reset()
    except ImportError:
        pass

    try:
        from src.retrieval.hybrid_retriever_impl import RetrieverManager

        RetrieverManager.reset()
    except ImportError:
        pass

    try:
        from src.pipeline.dialogue_pipeline import DialogueService, get_dialogue_service

        DialogueService._instance = None
        DialogueService._pipeline = None

        main_module = sys.modules.get("main.main")
        if main_module is not None:
            main_module.dialogue_service = get_dialogue_service()
    except ImportError:
        pass

    faq_count = VectorDatabaseManager.get_faq_db().get_count()
    doc_count = VectorDatabaseManager.get_doc_db().get_count()
    return {"faq_count": faq_count, "doc_count": doc_count}


def _serialize_faq_records(records: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    items: List[Dict[str, Any]] = []
    for record in records:
        document: Document = record["document"]
        metadata = document.metadata or {}
        items.append(
            {
                "id": record["id"],
                "question": metadata.get("question", document.page_content),
                "answer": metadata.get("answer", ""),
                "source": metadata.get("source", "faq_database"),
                "created_at": metadata.get("created_at", ""),
            }
        )
    return sorted(items, key=lambda item: item.get("created_at") or "", reverse=True)


def _serialize_document_records(records: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    items: List[Dict[str, Any]] = []
    for record in records:
        document: Document = record["document"]
        metadata = document.metadata or {}
        content = document.page_content or ""
        items.append(
            {
                "id": record["id"],
                "content": content[:200] + "..." if len(content) > 200 else content,
                "source": metadata.get("original_filename") or metadata.get("source", "unknown"),
                "created_at": metadata.get("created_at", ""),
            }
        )
    return sorted(items, key=lambda item: item.get("created_at") or "", reverse=True)


def _serialize_document_export_records(records: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    items: List[Dict[str, Any]] = []
    for record in records:
        document: Document = record["document"]
        metadata = dict(document.metadata or {})
        items.append(
            {
                "id": record["id"],
                "content": document.page_content,
                "metadata": metadata,
                "source": metadata.get("original_filename") or metadata.get("source", "unknown"),
                "created_at": metadata.get("created_at", ""),
            }
        )
    return sorted(items, key=lambda item: item.get("created_at") or "", reverse=True)


def _paginate_items(items: List[Dict[str, Any]], page: int, page_size: int) -> Dict[str, Any]:
    total = len(items)
    start = (page - 1) * page_size
    end = start + page_size
    return {
        "list": items[start:end],
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": (total + page_size - 1) // page_size if page_size > 0 else 0,
    }


def _get_faq_db() -> FAQVectorDatabase:
    return VectorDatabaseManager.get_faq_db()


def _get_doc_db() -> DocumentVectorDatabase:
    return VectorDatabaseManager.get_doc_db()


def _get_fresh_faq_db() -> FAQVectorDatabase:
    return FAQVectorDatabase()


def _get_fresh_doc_db() -> DocumentVectorDatabase:
    return DocumentVectorDatabase()


def _execute_versioned_build(
    *,
    knowledge_type: str,
    operation: str,
    records: List[Dict[str, Any]],
) -> Dict[str, Any]:
    db = _get_faq_db() if knowledge_type == "faq" else _get_doc_db()
    active_before = db.get_active_version()
    version_name, version_path = db.create_staging_version(operation)
    built_count = db.build_records(records, version_path)
    if built_count != len(records):
        raise RuntimeError(
            f"Built vector store count mismatch for {knowledge_type}: expected {len(records)}, got {built_count}"
        )
    active_after = db.activate_version(version_name)
    counts = _refresh_runtime_state()
    return {
        "knowledge_type": knowledge_type,
        "record_count": built_count,
        "active_version_before": active_before,
        "active_version_after": active_after,
        "total_count": counts["faq_count"] if knowledge_type == "faq" else counts["doc_count"],
        **counts,
    }


def _submit_and_wait(
    *,
    knowledge_type: str,
    operation: str,
    description: Optional[str],
    build_callable,
    timeout: float,
    request_key: Optional[str] = None,
) -> Dict[str, Any]:
    try:
        task = vector_build_service.submit_build(
            knowledge_type=knowledge_type,
            operation=operation,
            description=description,
            build_callable=build_callable,
            request_key=request_key,
        )
    except RuntimeError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc

    try:
        finished_task = vector_build_service.wait_for_task(task["task_id"], timeout=timeout)
    except TimeoutError as exc:
        raise HTTPException(status_code=status.HTTP_504_GATEWAY_TIMEOUT, detail=str(exc)) from exc

    if finished_task["status"] != "completed":
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=finished_task.get("error") or "Vector store build failed",
        )

    result = dict(finished_task.get("result") or {})
    result["task_id"] = finished_task["task_id"]
    result["reused"] = bool(task.get("reused"))
    if task.get("reused_reason"):
        result["reused_reason"] = task["reused_reason"]
    return result


def _new_faq_record(question: str, answer: str, source: str, index: int) -> Dict[str, Any]:
    created_at = _now_iso()
    record_id = f"faq_{datetime.utcnow().strftime('%Y%m%d%H%M%S')}_{index}_{uuid4().hex[:8]}"
    return {
        "id": record_id,
        "document": Document(
            page_content=question,
            metadata={
                "question": question,
                "answer": answer,
                "source": source,
                "faq_id": record_id,
                "created_at": created_at,
            },
        ),
    }


def _normalize_loaded_documents(documents: List[Document], default_source: str) -> List[Document]:
    normalized: List[Document] = []
    created_at = _now_iso()
    for document in documents:
        metadata = dict(document.metadata or {})
        metadata.setdefault("source", default_source)
        metadata.setdefault("original_filename", default_source)
        metadata.setdefault("created_at", created_at)
        normalized.append(Document(page_content=document.page_content, metadata=metadata))
    return normalized


def _new_document_records(documents: List[Document]) -> List[Dict[str, Any]]:
    records: List[Dict[str, Any]] = []
    for index, document in enumerate(documents):
        record_id = f"doc_{datetime.utcnow().strftime('%Y%m%d%H%M%S')}_{index}_{uuid4().hex[:8]}"
        records.append({"id": record_id, "document": document})
    return records


def _load_documents_from_file(file_path: str, source_name: Optional[str]) -> List[Document]:
    loader = DocumentLoader()
    preprocessor = TextPreprocessor()
    splitter = TextSplitter()

    loaded_documents = loader.load(file_path)
    if not loaded_documents:
        return []

    processed_documents = preprocessor.preprocess(loaded_documents)
    split_documents = splitter.split_documents(processed_documents)
    source = source_name or os.path.basename(file_path)
    return _normalize_loaded_documents(split_documents, source)


def _build_text_documents(text: str, metadata: Optional[Dict[str, Any]]) -> List[Document]:
    splitter = TextSplitter()
    chunks = splitter.split_text(text)
    created_at = _now_iso()
    normalized_metadata = {
        "source": "text_input",
        "title": "manual_text",
        "created_at": created_at,
    }
    if metadata:
        normalized_metadata.update({key: value for key, value in metadata.items() if value is not None})

    documents: List[Document] = []
    for index, chunk in enumerate(chunks):
        documents.append(
            Document(
                page_content=chunk,
                metadata={
                    **normalized_metadata,
                    "chunk_id": f"text_{datetime.utcnow().strftime('%Y%m%d%H%M%S')}_{index}",
                    "chunk_index": index,
                    "total_chunks": len(chunks),
                },
            )
        )
    return documents


@router.get("/status")
def get_knowledge_status() -> Dict[str, Any]:
    faq_db = _get_fresh_faq_db()
    doc_db = _get_fresh_doc_db()
    return {
        "faq_count": faq_db.get_count(),
        "doc_count": doc_db.get_count(),
        "faq_active_version": faq_db.get_active_version(),
        "document_active_version": doc_db.get_active_version(),
        "recent_builds": {
            "faq": vector_build_service.list_tasks(knowledge_type="faq", limit=1),
            "document": vector_build_service.list_tasks(knowledge_type="document", limit=1),
        },
    }


@router.get("/builds")
def list_builds(
    knowledge_type: Optional[str] = Query(default=None, pattern="^(faq|document)$"),
    limit: int = Query(default=20, ge=1, le=100),
) -> Dict[str, Any]:
    return {"items": vector_build_service.list_tasks(knowledge_type=knowledge_type, limit=limit)}


@router.get("/builds/{task_id}")
def get_build(task_id: str) -> Dict[str, Any]:
    task = vector_build_service.get_task(task_id)
    if not task:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Build task not found: {task_id}")
    return task


@router.get("/faq")
def get_faq_list(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
) -> Dict[str, Any]:
    items = _serialize_faq_records(_get_fresh_faq_db().snapshot_records())
    return _paginate_items(items, page, page_size)


@router.get("/faq/export")
def export_faq() -> Dict[str, Any]:
    records = _get_fresh_faq_db().snapshot_records()
    return {
        "type": "faq",
        "exported_at": _now_iso(),
        "total_count": len(records),
        "items": _serialize_faq_records(records),
    }


@router.post("/faq")
def import_faq(request: FAQImportRequest) -> Dict[str, Any]:
    faq_items = [{"question": item.question, "answer": item.answer} for item in request.faqs]
    if not faq_items:
        raise _bad_request("FAQ data cannot be empty")

    existing_records = [] if request.replace_all else _get_fresh_faq_db().snapshot_records()

    def build_callable(task_id: str) -> Dict[str, Any]:
        records = list(existing_records)
        added = 0
        for index, item in enumerate(faq_items):
            question = item["question"].strip()
            answer = item["answer"].strip()
            if not question or not answer:
                continue
            records.append(_new_faq_record(question, answer, source="admin_backend", index=index))
            added += 1
        if added == 0:
            raise RuntimeError("No valid FAQ items to import")
        result = _execute_versioned_build(knowledge_type="faq", operation="import-faq", records=records)
        result.update({"imported_count": added, "description": request.description, "task_id": task_id})
        return result

    return _submit_and_wait(
        knowledge_type="faq",
        operation="import-faq",
        description=request.description,
        build_callable=build_callable,
        timeout=180.0,
    )


@router.put("/faq/{faq_id}")
def update_faq(faq_id: str, request: FAQUpdateRequest) -> Dict[str, Any]:
    existing_records = _get_fresh_faq_db().snapshot_records()
    record = next((item for item in existing_records if item["id"] == faq_id), None)
    if record is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"FAQ not found: {faq_id}")

    def build_callable(task_id: str) -> Dict[str, Any]:
        records = [
            {
                "id": item["id"],
                "document": Document(
                    page_content=item["document"].page_content,
                    metadata=dict(item["document"].metadata or {}),
                ),
            }
            for item in existing_records
        ]
        updated = False
        for index, item in enumerate(records):
            if item["id"] != faq_id:
                continue
            previous_metadata = dict(item["document"].metadata or {})
            records[index] = {
                "id": faq_id,
                "document": Document(
                    page_content=request.question,
                    metadata={
                        "question": request.question,
                        "answer": request.answer,
                        "source": request.source or previous_metadata.get("source", "admin_backend"),
                        "faq_id": previous_metadata.get("faq_id", faq_id),
                        "created_at": previous_metadata.get("created_at", _now_iso()),
                        "updated_at": _now_iso(),
                    },
                ),
            }
            updated = True
            break
        if not updated:
            raise RuntimeError(f"FAQ not found during build: {faq_id}")
        result = _execute_versioned_build(knowledge_type="faq", operation="update-faq", records=records)
        result.update({"updated": True, "description": request.description, "task_id": task_id})
        return result

    return _submit_and_wait(
        knowledge_type="faq",
        operation="update-faq",
        description=request.description,
        build_callable=build_callable,
        timeout=180.0,
    )


@router.post("/faq/upload")
async def upload_faq_file(
    file: UploadFile = File(...),
    description: Optional[str] = Form(default=None),
    replace_all: bool = Form(default=False),
) -> Dict[str, Any]:
    if not (file.filename or "").lower().endswith(".json"):
        raise _bad_request("Only JSON files are supported")

    content = await file.read()
    data = _load_json_bytes(content)

    faq_items: List[Dict[str, str]] = []
    if isinstance(data, list):
        for item in data:
            if isinstance(item, dict):
                question = item.get("q") or item.get("question") or item.get("questions")
                answer = item.get("a") or item.get("answer") or item.get("answers")
                if isinstance(answer, list):
                    answer = answer[0] if answer else ""
                questions = question if isinstance(question, list) else [question]
                for single_question in questions:
                    if single_question and answer:
                        faq_items.append({"question": str(single_question), "answer": str(answer)})
    elif isinstance(data, dict) and "faqs" in data:
        for item in data["faqs"]:
            question = item.get("q") or item.get("question") or item.get("questions")
            answer = item.get("a") or item.get("answer") or item.get("answers")
            if isinstance(answer, list):
                answer = answer[0] if answer else ""
            questions = question if isinstance(question, list) else [question]
            for single_question in questions:
                if single_question and answer:
                    faq_items.append({"question": str(single_question), "answer": str(answer)})

    if not faq_items:
        raise _bad_request("No valid FAQ data found in file")

    existing_records = [] if replace_all else _get_fresh_faq_db().snapshot_records()

    def build_callable(task_id: str) -> Dict[str, Any]:
        records = list(existing_records)
        for index, item in enumerate(faq_items):
            records.append(_new_faq_record(item["question"], item["answer"], source="admin_backend_upload", index=index))
        result = _execute_versioned_build(knowledge_type="faq", operation="upload-faq", records=records)
        result.update(
            {
                "imported_count": len(faq_items),
                "description": description or f"Imported from file {file.filename}",
                "task_id": task_id,
            }
        )
        return result

    return _submit_and_wait(
        knowledge_type="faq",
        operation="upload-faq",
        description=description,
        build_callable=build_callable,
        timeout=300.0,
    )


@router.delete("/faq/{faq_id}")
def delete_faq(faq_id: str) -> Dict[str, Any]:
    existing_records = _get_fresh_faq_db().snapshot_records()
    if not any(item["id"] == faq_id for item in existing_records):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"FAQ not found: {faq_id}")

    def build_callable(task_id: str) -> Dict[str, Any]:
        records = [item for item in existing_records if item["id"] != faq_id]
        result = _execute_versioned_build(knowledge_type="faq", operation="delete-faq", records=records)
        result.update({"success": True, "task_id": task_id})
        return result

    return _submit_and_wait(
        knowledge_type="faq",
        operation="delete-faq",
        description=f"Delete FAQ {faq_id}",
        build_callable=build_callable,
        timeout=180.0,
        request_key=f"delete-faq:{faq_id}",
    )


@router.delete("/documents/{document_id}")
def delete_document(document_id: str) -> Dict[str, Any]:
    existing_records = _get_fresh_doc_db().snapshot_records()
    if not any(item["id"] == document_id for item in existing_records):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Document not found: {document_id}")

    def build_callable(task_id: str) -> Dict[str, Any]:
        records = [item for item in existing_records if item["id"] != document_id]
        result = _execute_versioned_build(knowledge_type="document", operation="delete-document", records=records)
        result.update({"success": True, "task_id": task_id})
        return result

    return _submit_and_wait(
        knowledge_type="document",
        operation="delete-document",
        description=f"Delete document {document_id}",
        build_callable=build_callable,
        timeout=300.0,
        request_key=f"delete-document:{document_id}",
    )


@router.get("/documents")
def get_document_list(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
) -> Dict[str, Any]:
    items = _serialize_document_records(_get_fresh_doc_db().snapshot_records())
    return _paginate_items(items, page, page_size)


@router.get("/documents/export")
def export_documents() -> Dict[str, Any]:
    records = _get_fresh_doc_db().snapshot_records()
    return {
        "type": "document",
        "exported_at": _now_iso(),
        "total_count": len(records),
        "items": _serialize_document_export_records(records),
    }


@router.post("/documents/upload")
async def upload_document(
    file: UploadFile = File(...),
    description: Optional[str] = Form(default=None),
    replace_all: bool = Form(default=False),
) -> Dict[str, Any]:
    allowed_extensions = {".txt", ".md", ".pdf", ".docx"}
    file_ext = os.path.splitext(file.filename or "")[1].lower()
    if file_ext not in allowed_extensions:
        raise _bad_request(f"Unsupported file type: {file_ext}")

    with tempfile.NamedTemporaryFile(delete=False, suffix=file_ext) as temp_file:
        temp_file.write(await file.read())
        temp_path = temp_file.name

    try:
        documents = _load_documents_from_file(temp_path, file.filename)
    finally:
        if os.path.exists(temp_path):
            os.remove(temp_path)

    if not documents:
        raise _bad_request("Document import failed")

    existing_records = [] if replace_all else _get_fresh_doc_db().snapshot_records()

    def build_callable(task_id: str) -> Dict[str, Any]:
        records = list(existing_records)
        new_records = _new_document_records(documents)
        records.extend(new_records)
        result = _execute_versioned_build(knowledge_type="document", operation="upload-document", records=records)
        result.update(
            {
                "file_path": file.filename,
                "imported_count": 1,
                "total_count": result["doc_count"],
                "description": description or f"Uploaded file: {file.filename}",
                "task_id": task_id,
            }
        )
        return result

    return _submit_and_wait(
        knowledge_type="document",
        operation="upload-document",
        description=description,
        build_callable=build_callable,
        timeout=600.0,
    )


@router.post("/documents/batch-upload")
async def batch_upload_documents(
    files: List[UploadFile] = File(...),
    description: Optional[str] = Form(default=None),
    replace_all: bool = Form(default=False),
) -> Dict[str, Any]:
    allowed_extensions = {".txt", ".md", ".pdf", ".docx"}
    temp_files: List[str] = []
    all_documents: List[Document] = []
    success_count = 0
    failed_count = 0

    try:
        for upload in files:
            file_ext = os.path.splitext(upload.filename or "")[1].lower()
            if file_ext not in allowed_extensions:
                failed_count += 1
                continue
            with tempfile.NamedTemporaryFile(delete=False, suffix=file_ext) as temp_file:
                temp_file.write(await upload.read())
                temp_files.append(temp_file.name)
                loaded = _load_documents_from_file(temp_file.name, upload.filename)
                if loaded:
                    success_count += 1
                    all_documents.extend(loaded)
                else:
                    failed_count += 1

        if not all_documents:
            raise _bad_request("No valid document files found")
    finally:
        for temp_file in temp_files:
            if os.path.exists(temp_file):
                os.remove(temp_file)

    existing_records = [] if replace_all else _get_fresh_doc_db().snapshot_records()

    def build_callable(task_id: str) -> Dict[str, Any]:
        records = list(existing_records)
        new_records = _new_document_records(all_documents)
        records.extend(new_records)
        result = _execute_versioned_build(knowledge_type="document", operation="batch-upload-document", records=records)
        result.update(
            {
                "success_count": success_count,
                "failed_count": failed_count,
                "chunks": len(new_records),
                "total_count": result["doc_count"],
                "description": description,
                "task_id": task_id,
            }
        )
        return result

    return _submit_and_wait(
        knowledge_type="document",
        operation="batch-upload-document",
        description=description,
        build_callable=build_callable,
        timeout=600.0,
    )


@router.post("/documents/text")
def import_text_document(request: TextDocumentImportRequest) -> Dict[str, Any]:
    documents = _build_text_documents(
        request.text,
        {
            "title": request.title,
            "source": request.source or "text_input",
            "original_filename": request.title or request.source or "text_input",
        },
    )
    if not documents:
        raise _bad_request("Text import failed")

    existing_records = [] if request.replace_all else _get_fresh_doc_db().snapshot_records()

    def build_callable(task_id: str) -> Dict[str, Any]:
        records = list(existing_records)
        new_records = _new_document_records(documents)
        records.extend(new_records)
        result = _execute_versioned_build(knowledge_type="document", operation="import-text-document", records=records)
        result.update(
            {
                "imported_count": 1,
                "total_count": result["doc_count"],
                "description": request.description,
                "task_id": task_id,
            }
        )
        return result

    return _submit_and_wait(
        knowledge_type="document",
        operation="import-text-document",
        description=request.description,
        build_callable=build_callable,
        timeout=300.0,
    )


@router.delete("/documents/source/{source}")
def delete_documents_by_source(source: str) -> Dict[str, Any]:
    existing_records = _get_fresh_doc_db().snapshot_records()
    matched_records = [
        item for item in existing_records
        if (item["document"].metadata or {}).get("original_filename", (item["document"].metadata or {}).get("source")) == source
        or (item["document"].metadata or {}).get("source") == source
    ]
    if not matched_records:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Document source not found: {source}")

    def build_callable(task_id: str) -> Dict[str, Any]:
        records = [
            item for item in existing_records
            if (
                (item["document"].metadata or {}).get("original_filename", (item["document"].metadata or {}).get("source")) != source
                and (item["document"].metadata or {}).get("source") != source
            )
        ]
        result = _execute_versioned_build(knowledge_type="document", operation="delete-document-source", records=records)
        result.update({"success": True, "deleted_count": len(matched_records), "source": source, "task_id": task_id})
        return result

    return _submit_and_wait(
        knowledge_type="document",
        operation="delete-document-source",
        description=f"Delete document source {source}",
        build_callable=build_callable,
        timeout=300.0,
        request_key=f"delete-document-source:{source}",
    )


@router.delete("/documents/by-source")
def delete_documents_by_source_query(
    source: str = Query(..., min_length=1),
) -> Dict[str, Any]:
    return delete_documents_by_source(source)


@router.post("/rebuild")
def rebuild_knowledge(request: RebuildRequest) -> Dict[str, Any]:
    knowledge_type = request.type
    existing_records = (
        _get_fresh_faq_db().snapshot_records()
        if knowledge_type == "faq"
        else _get_fresh_doc_db().snapshot_records()
    )

    def build_callable(task_id: str) -> Dict[str, Any]:
        result = _execute_versioned_build(
            knowledge_type=knowledge_type,
            operation=f"rebuild-{knowledge_type}",
            records=list(existing_records),
        )
        result.update(
            {
                "message": f"{knowledge_type.capitalize()} vector store rebuilt",
                "task_id": task_id,
            }
        )
        return result

    timeout = 300.0 if knowledge_type == "document" else 180.0
    result = _submit_and_wait(
        knowledge_type=knowledge_type,
        operation=f"rebuild-{knowledge_type}",
        description=f"Rebuild {knowledge_type} vector store",
        build_callable=build_callable,
        timeout=timeout,
        request_key=f"rebuild:{knowledge_type}",
    )

    if knowledge_type == "document":
        result["doc_count"] = result.get("doc_count", 0)
    return result
