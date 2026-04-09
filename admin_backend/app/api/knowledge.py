import json
import os
import tempfile
from typing import List, Optional

from fastapi import APIRouter, Depends, File, Form, Query, UploadFile
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import require_admin, require_operator_or_admin
from app.models.knowledge_version import KnowledgeType
from app.models.user import User
from app.schemas.knowledge import (
    BatchDocumentUploadResult,
    DocumentResponse,
    FAQFromLogsRequest,
    FAQFromLogsResponse,
    FAQImportRequest,
    KnowledgeExportResponse,
    FAQResponse,
    FAQUpdateRequest,
    ImportResult,
    KnowledgeStatusResponse,
    KnowledgeVersionResponse,
    RebuildRequest,
    RebuildResponse,
    TextDocumentImportRequest,
)
from app.services.knowledge_service import KnowledgeService
from app.utils.exceptions import ValidationException
from app.utils.response import PaginatedResponse, ResponseModel, paginated_response, success_response

router = APIRouter(prefix="/knowledge", tags=["knowledge"])


def _load_json_bytes(content: bytes):
    last_error = None
    for encoding in ("utf-8-sig", "utf-8", "gb18030", "gbk"):
        try:
            return json.loads(content.decode(encoding))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            last_error = exc
    raise ValidationException("Invalid JSON file") from last_error


@router.get("/status", response_model=ResponseModel[KnowledgeStatusResponse], summary="Get knowledge status")
def get_knowledge_status(
    current_user: User = Depends(require_operator_or_admin),
    db: Session = Depends(get_db),
):
    return success_response(KnowledgeStatusResponse(**KnowledgeService.get_status(db)))


@router.get("/faq", response_model=PaginatedResponse[FAQResponse], summary="Get FAQ list")
def get_faq_list(
    page: int = Query(default=1, ge=1, description="page"),
    page_size: int = Query(default=20, ge=1, le=100, description="page size"),
    current_user: User = Depends(require_operator_or_admin),
):
    result = KnowledgeService.get_faq_list(page=page, page_size=page_size)
    return paginated_response(
        [FAQResponse(**item) for item in result.get("list", [])],
        result.get("total", 0),
        result.get("page", page),
        result.get("page_size", page_size),
    )


@router.post("/faq", response_model=ResponseModel[ImportResult], summary="Import FAQ")
def import_faq(
    faq_data: FAQImportRequest,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    result = KnowledgeService.import_faq(
        db=db,
        faq_data=[{"question": item.question, "answer": item.answer} for item in faq_data.faqs],
        operator_id=current_user.id,
        description=faq_data.description,
        replace_all=faq_data.replace_all,
    )
    return success_response(ImportResult(**result), "FAQ import succeeded")


@router.put("/faq/{faq_id}", response_model=ResponseModel[ImportResult], summary="Update FAQ")
def update_faq(
    faq_id: str,
    faq_data: FAQUpdateRequest,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    result = KnowledgeService.update_faq(
        db=db,
        faq_id=faq_id,
        question=faq_data.question,
        answer=faq_data.answer,
        operator_id=current_user.id,
        source=faq_data.source,
        description=faq_data.description,
    )
    return success_response(ImportResult(**result), "FAQ update succeeded")


@router.post("/faq/upload", response_model=ResponseModel[ImportResult], summary="Upload FAQ file")
async def upload_faq_file(
    file: UploadFile = File(..., description="faq json file"),
    description: Optional[str] = Form(None, description="import description"),
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    if not file.filename.endswith(".json"):
        raise ValidationException("Only JSON files are supported")

    content = await file.read()
    data = _load_json_bytes(content)

    faqs = []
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
                        faqs.append({"question": str(single_question), "answer": str(answer)})
    elif isinstance(data, dict) and "faqs" in data:
        for item in data["faqs"]:
            question = item.get("q") or item.get("question") or item.get("questions")
            answer = item.get("answer")
            questions = question if isinstance(question, list) else [question]
            for single_question in questions:
                if single_question and answer:
                    faqs.append({"question": str(single_question), "answer": str(answer)})

    if not faqs:
        raise ValidationException("No valid FAQ data found in file")

    result = KnowledgeService.import_faq(
        db=db,
        faq_data=faqs,
        operator_id=current_user.id,
        description=description or f"Imported from file {file.filename}",
    )
    return success_response(ImportResult(**result), f"Imported {result['imported_count']} FAQ items")


@router.delete("/faq/{faq_id}", response_model=ResponseModel, summary="Delete FAQ")
def delete_faq(faq_id: str, current_user: User = Depends(require_admin)):
    KnowledgeService.delete_faq(faq_id)
    return success_response(message="FAQ deleted successfully")


@router.delete("/documents/{document_id}", response_model=ResponseModel, summary="Delete document")
def delete_document(document_id: str, current_user: User = Depends(require_admin)):
    KnowledgeService.delete_document(document_id)
    return success_response(message="Document deleted successfully")


@router.delete("/documents/source/{source}", response_model=ResponseModel, summary="Delete document by source")
def delete_document_by_source(
    source: str,
    current_user: User = Depends(require_admin),
):
    result = KnowledgeService.delete_document_by_source(source)
    return success_response(result, "Document source deleted successfully")


@router.delete("/documents/by-source", response_model=ResponseModel, summary="Delete document by source query")
def delete_document_by_source_query(
    source: str = Query(..., min_length=1, description="document source"),
    current_user: User = Depends(require_admin),
):
    result = KnowledgeService.delete_document_by_source(source)
    return success_response(result, "Document source deleted successfully")


@router.get("/documents", response_model=PaginatedResponse[DocumentResponse], summary="Get document list")
def get_document_list(
    page: int = Query(default=1, ge=1, description="page"),
    page_size: int = Query(default=20, ge=1, le=100, description="page size"),
    current_user: User = Depends(require_operator_or_admin),
):
    result = KnowledgeService.get_document_list(page=page, page_size=page_size)
    return paginated_response(
        [DocumentResponse(**item) for item in result.get("list", [])],
        result.get("total", 0),
        result.get("page", page),
        result.get("page_size", page_size),
    )


@router.post("/documents/upload", response_model=ResponseModel[ImportResult], summary="Upload single document")
async def upload_document(
    file: UploadFile = File(..., description="document file"),
    description: Optional[str] = Form(None, description="import description"),
    replace_all: bool = Form(False, description="replace all existing documents"),
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    allowed_extensions = [".txt", ".md", ".pdf", ".docx"]
    file_ext = os.path.splitext(file.filename)[1].lower()
    if file_ext not in allowed_extensions:
        raise ValidationException(f"Unsupported file type: {file_ext}; supported: {allowed_extensions}")

    with tempfile.NamedTemporaryFile(delete=False, suffix=file_ext) as temp_file:
        temp_file.write(await file.read())
        temp_path = temp_file.name

    try:
        result = KnowledgeService.import_documents(
            db=db,
            file_path=temp_path,
            original_filename=file.filename,
            operator_id=current_user.id,
            description=description or f"Uploaded file: {file.filename}",
            replace_all=replace_all,
        )
        return success_response(ImportResult(**result), "Document import succeeded")
    finally:
        if os.path.exists(temp_path):
            os.remove(temp_path)


@router.post("/documents/batch-upload", response_model=ResponseModel[BatchDocumentUploadResult], summary="Batch upload documents")
async def batch_upload_documents(
    files: List[UploadFile] = File(..., description="document files"),
    description: Optional[str] = Form(None, description="import description"),
    replace_all: bool = Form(False, description="replace all existing documents"),
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    allowed_extensions = [".txt", ".md", ".pdf", ".docx"]
    temp_files: List[str] = []
    file_paths: List[str] = []

    try:
        for file in files:
            file_ext = os.path.splitext(file.filename)[1].lower()
            if file_ext not in allowed_extensions:
                continue
            with tempfile.NamedTemporaryFile(delete=False, suffix=file_ext) as temp_file:
                temp_file.write(await file.read())
                temp_files.append(temp_file.name)
                file_paths.append(temp_file.name)

        if not file_paths:
            raise ValidationException("No valid document files found")

        result = KnowledgeService.import_multiple_documents(
            db=db,
            file_paths=file_paths,
            original_filenames=[file.filename for file in files if os.path.splitext(file.filename)[1].lower() in allowed_extensions],
            operator_id=current_user.id,
            description=description,
            replace_all=replace_all,
        )
        return success_response(BatchDocumentUploadResult(**result), f"Imported {result['success_count']} documents")
    finally:
        for temp_file in temp_files:
            if os.path.exists(temp_file):
                os.remove(temp_file)


@router.post("/documents/text", response_model=ResponseModel[ImportResult], summary="Import text")
def import_text_document(
    request: TextDocumentImportRequest,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    metadata = {}
    if request.title:
        metadata["title"] = request.title
    if request.source:
        metadata["source"] = request.source

    result = KnowledgeService.import_text_document(
        db=db,
        text=request.text,
        metadata=metadata if metadata else None,
        operator_id=current_user.id,
        description=request.description,
        replace_all=request.replace_all,
    )
    return success_response(ImportResult(**result), "Text import succeeded")


@router.get("/faq/export", response_model=ResponseModel[KnowledgeExportResponse], summary="Export FAQ data")
def export_faq(
    current_user: User = Depends(require_operator_or_admin),
):
    return success_response(KnowledgeExportResponse(**KnowledgeService.export_faq()))


@router.get("/documents/export", response_model=ResponseModel[KnowledgeExportResponse], summary="Export document data")
def export_documents(
    current_user: User = Depends(require_operator_or_admin),
):
    return success_response(KnowledgeExportResponse(**KnowledgeService.export_documents()))


@router.post("/faq/from-logs", response_model=ResponseModel[FAQFromLogsResponse], summary="Import FAQ from logs")
def import_faq_from_logs(
    request: FAQFromLogsRequest,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    result = KnowledgeService.import_faq_from_logs(
        db=db,
        log_ids=request.log_ids,
        operator_id=current_user.id,
        description=request.description,
    )
    return success_response(FAQFromLogsResponse(**result), f"Imported {result['imported_count']} FAQ items from logs")


@router.get("/versions", response_model=PaginatedResponse[KnowledgeVersionResponse], summary="Get version history")
def get_versions(
    type: Optional[KnowledgeType] = Query(default=None, description="knowledge type"),
    page: int = Query(default=1, ge=1, description="page"),
    page_size: int = Query(default=20, ge=1, le=100, description="page size"),
    current_user: User = Depends(require_operator_or_admin),
    db: Session = Depends(get_db),
):
    versions, total = KnowledgeService.get_versions(db=db, knowledge_type=type, page=page, page_size=page_size)
    return paginated_response([KnowledgeVersionResponse.model_validate(v) for v in versions], total, page, page_size)


@router.post("/rebuild", response_model=ResponseModel[RebuildResponse], summary="Rebuild vector store")
def rebuild_knowledge(
    request: RebuildRequest,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    if request.type == KnowledgeType.FAQ:
        result = KnowledgeService.rebuild_faq(db, current_user.id)
    else:
        result = KnowledgeService.rebuild_documents(db, current_user.id)
    return success_response(RebuildResponse(**result), "Vector store rebuilt successfully")
