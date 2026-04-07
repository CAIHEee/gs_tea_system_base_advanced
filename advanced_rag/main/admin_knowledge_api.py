import json
import os
import sys
import tempfile
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from pydantic import BaseModel, Field

from main.internal_auth import verify_internal_token
from src.data_process.data_importer import DataImporter
from src.storage.vector_db_impl import VectorDatabaseManager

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


class TextDocumentImportRequest(BaseModel):
    text: str = Field(..., min_length=1)
    title: Optional[str] = Field(default=None, max_length=200)
    source: Optional[str] = Field(default=None, max_length=200)
    description: Optional[str] = Field(default=None, max_length=500)


class RebuildRequest(BaseModel):
    type: str = Field(..., pattern="^(faq|document)$")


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


def _sort_by_created_at_desc(items: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    return sorted(items, key=lambda item: item.get("created_at") or "", reverse=True)


def _paginate_items(items: List[Dict[str, Any]], page: int, page_size: int) -> Tuple[List[Dict[str, Any]], int]:
    total = len(items)
    start = (page - 1) * page_size
    end = start + page_size
    return items[start:end], total


def _faq_list(limit: int) -> List[Dict[str, Any]]:
    faq_db = VectorDatabaseManager.get_faq_db()
    count = faq_db.get_count()
    if count == 0:
        return []

    results = faq_db.vectorstore._collection.get(limit=min(limit, count))
    ids = results.get("ids", [])
    metadatas = results.get("metadatas", [])
    documents = results.get("documents", [])

    items: List[Dict[str, Any]] = []
    for index, doc_id in enumerate(ids):
        metadata = metadatas[index] if index < len(metadatas) else {}
        content = documents[index] if index < len(documents) else ""
        items.append(
            {
                "id": doc_id,
                "question": metadata.get("question", content),
                "answer": metadata.get("answer", ""),
                "source": metadata.get("source", "faq_database"),
                "created_at": metadata.get("created_at", ""),
            }
        )
    return _sort_by_created_at_desc(items)


def _document_list(limit: int) -> List[Dict[str, Any]]:
    doc_db = VectorDatabaseManager.get_doc_db()
    count = doc_db.get_count()
    if count == 0:
        return []

    results = doc_db.vectorstore._collection.get(limit=min(limit, count))
    ids = results.get("ids", [])
    metadatas = results.get("metadatas", [])
    documents = results.get("documents", [])

    items: List[Dict[str, Any]] = []
    for index, doc_id in enumerate(ids):
        metadata = metadatas[index] if index < len(metadatas) else {}
        content = documents[index] if index < len(documents) else ""
        items.append(
            {
                "id": doc_id,
                "content": content[:200] + "..." if len(content) > 200 else content,
                "source": metadata.get("original_filename") or metadata.get("source", "unknown"),
                "created_at": metadata.get("created_at", ""),
            }
        )
    return _sort_by_created_at_desc(items)


@router.get("/status")
def get_knowledge_status() -> Dict[str, Any]:
    faq_db = VectorDatabaseManager.get_faq_db()
    doc_db = VectorDatabaseManager.get_doc_db()
    return {
        "faq_count": faq_db.get_count(),
        "doc_count": doc_db.get_count(),
    }


@router.get("/faq")
def get_faq_list(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
) -> Dict[str, Any]:
    items = _faq_list(limit=5000)
    paged_items, total = _paginate_items(items, page, page_size)
    return {
        "list": paged_items,
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": (total + page_size - 1) // page_size,
    }


@router.post("/faq")
def import_faq(request: FAQImportRequest) -> Dict[str, Any]:
    importer = DataImporter()
    result = importer.add_faq_items(
        [{"question": item.question, "answer": item.answer} for item in request.faqs],
        source="admin_backend",
    )
    if not result.get("success"):
        raise _bad_request("FAQ import failed")
    counts = _refresh_runtime_state()

    return {
        "imported_count": result["added"],
        "total_count": counts["faq_count"],
        "description": request.description,
    }


@router.post("/faq/upload")
async def upload_faq_file(
    file: UploadFile = File(...),
    description: Optional[str] = Form(default=None),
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

    importer = DataImporter()
    result = importer.add_faq_items(faq_items, source="admin_backend_upload")
    if not result.get("success"):
        raise _bad_request("FAQ import failed")
    counts = _refresh_runtime_state()

    return {
        "imported_count": result["added"],
        "total_count": counts["faq_count"],
        "description": description or f"Imported from file {file.filename}",
    }


@router.delete("/faq/{faq_id}")
def delete_faq(faq_id: str) -> Dict[str, Any]:
    faq_db = VectorDatabaseManager.get_faq_db()
    if not faq_db.delete([faq_id]):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"FAQ not found: {faq_id}")
    counts = _refresh_runtime_state()
    return {"success": True, "total_count": counts["faq_count"]}


@router.delete("/documents/{document_id}")
def delete_document(document_id: str) -> Dict[str, Any]:
    doc_db = VectorDatabaseManager.get_doc_db()
    if not doc_db.delete([document_id]):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Document not found: {document_id}")
    counts = _refresh_runtime_state()
    return {"success": True, "total_count": counts["doc_count"]}


@router.get("/documents")
def get_document_list(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
) -> Dict[str, Any]:
    items = _document_list(limit=5000)
    paged_items, total = _paginate_items(items, page, page_size)
    return {
        "list": paged_items,
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": (total + page_size - 1) // page_size,
    }


@router.post("/documents/upload")
async def upload_document(
    file: UploadFile = File(...),
    description: Optional[str] = Form(default=None),
) -> Dict[str, Any]:
    allowed_extensions = {".txt", ".md", ".pdf", ".docx"}
    file_ext = os.path.splitext(file.filename or "")[1].lower()
    if file_ext not in allowed_extensions:
        raise _bad_request(f"Unsupported file type: {file_ext}")

    with tempfile.NamedTemporaryFile(delete=False, suffix=file_ext) as temp_file:
        temp_file.write(await file.read())
        temp_path = temp_file.name

    try:
        importer = DataImporter()
        if not importer.import_single_document(temp_path, source_name=file.filename, force_rebuild=False):
            raise _bad_request("Document import failed")
        counts = _refresh_runtime_state()
        return {
            "file_path": file.filename,
            "imported_count": 1,
            "total_count": counts["doc_count"],
            "description": description or f"Uploaded file: {file.filename}",
        }
    finally:
        if os.path.exists(temp_path):
            os.remove(temp_path)


@router.post("/documents/batch-upload")
async def batch_upload_documents(
    files: List[UploadFile] = File(...),
    description: Optional[str] = Form(default=None),
) -> Dict[str, Any]:
    allowed_extensions = {".txt", ".md", ".pdf", ".docx"}
    temp_files: List[str] = []
    file_paths: List[str] = []

    try:
        for file in files:
            file_ext = os.path.splitext(file.filename or "")[1].lower()
            if file_ext not in allowed_extensions:
                continue
            with tempfile.NamedTemporaryFile(delete=False, suffix=file_ext) as temp_file:
                temp_file.write(await file.read())
                temp_files.append(temp_file.name)
                file_paths.append(temp_file.name)

        if not file_paths:
            raise _bad_request("No valid document files found")

        importer = DataImporter()
        result = importer.import_multiple_documents(
            file_paths,
            source_names=[file.filename for file in files if os.path.splitext(file.filename or "")[1].lower() in allowed_extensions],
            force_rebuild=False,
        )
        if result.get("success", 0) == 0:
            raise _bad_request("All document imports failed")
        counts = _refresh_runtime_state()

        return {
            "success_count": result["success"],
            "failed_count": result["failed"],
            "total_count": counts["doc_count"],
            "chunks": result.get("chunks", 0),
            "description": description,
        }
    finally:
        for temp_file in temp_files:
            if os.path.exists(temp_file):
                os.remove(temp_file)


@router.post("/documents/text")
def import_text_document(request: TextDocumentImportRequest) -> Dict[str, Any]:
    metadata: Dict[str, Any] = {"created_at": datetime.now().isoformat()}
    if request.title:
        metadata["title"] = request.title
    if request.source:
        metadata["source"] = request.source

    importer = DataImporter()
    if not importer.import_text(request.text, metadata):
        raise _bad_request("Text import failed")
    counts = _refresh_runtime_state()
    return {
        "imported_count": 1,
        "total_count": counts["doc_count"],
        "description": request.description,
    }


@router.post("/rebuild")
def rebuild_knowledge(request: RebuildRequest) -> Dict[str, Any]:
    if request.type == "faq":
        faq_db = VectorDatabaseManager.get_faq_db()
        if not faq_db.clear():
            raise _bad_request("Failed to rebuild FAQ vector store")
        counts = _refresh_runtime_state()
        return {"message": "FAQ vector store rebuilt"}

    doc_db = VectorDatabaseManager.get_doc_db()
    if not doc_db.clear():
        raise _bad_request("Failed to rebuild document vector store")
    counts = _refresh_runtime_state()
    return {"message": "Document vector store rebuilt", "doc_count": counts["doc_count"]}

