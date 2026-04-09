from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, Field

from app.models.knowledge_version import KnowledgeType


class KnowledgeStatusResponse(BaseModel):
    faq_count: int
    doc_count: int
    last_faq_update: Optional[datetime] = None
    last_doc_update: Optional[datetime] = None


class FAQItem(BaseModel):
    question: str = Field(..., min_length=1, max_length=500, description="问题")
    answer: str = Field(..., min_length=1, max_length=2000, description="答案")


class FAQImportRequest(BaseModel):
    faqs: List[FAQItem] = Field(..., min_length=1, description="FAQ 列表")
    description: Optional[str] = Field(None, max_length=500, description="导入描述")
    replace_all: bool = Field(False, description="是否覆盖重建")


class FAQUpdateRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=500, description="问题")
    answer: str = Field(..., min_length=1, max_length=2000, description="答案")
    source: Optional[str] = Field(None, max_length=100, description="来源")
    description: Optional[str] = Field(None, max_length=500, description="描述")


class FAQResponse(BaseModel):
    id: str
    question: str
    answer: str
    source: str = "faq_database"
    created_at: Optional[str] = None


class DocumentResponse(BaseModel):
    id: str
    content: str
    source: str
    created_at: Optional[str] = None


class KnowledgeVersionResponse(BaseModel):
    id: int
    version: str
    type: KnowledgeType
    file_path: Optional[str] = None
    record_count: int
    operator_id: Optional[int] = None
    description: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True


class RebuildRequest(BaseModel):
    type: KnowledgeType = Field(..., description="重建类型：faq/document")


class ImportResult(BaseModel):
    version_id: int
    version: str
    imported_count: Optional[int] = None
    total_count: int
    file_path: Optional[str] = None


class TextDocumentImportRequest(BaseModel):
    text: str = Field(..., min_length=1, description="文本内容")
    title: Optional[str] = Field(None, max_length=200, description="标题")
    source: Optional[str] = Field(None, max_length=200, description="来源标识")
    description: Optional[str] = Field(None, max_length=500, description="导入描述")
    replace_all: bool = Field(False, description="是否覆盖重建")


class FAQFromLogsRequest(BaseModel):
    log_ids: List[int] = Field(..., min_length=1, description="聊天日志 ID 列表")
    description: Optional[str] = Field(None, max_length=500, description="导入描述")


class FAQFromLogsResponse(BaseModel):
    version_id: int
    version: str
    imported_count: int
    total_count: int
    skipped: int


class BatchDocumentUploadResult(BaseModel):
    version_id: int
    version: str
    success_count: int
    failed_count: int
    total_count: int


class RebuildResponse(BaseModel):
    version_id: int
    version: str
    message: str


class KnowledgeExportItem(BaseModel):
    id: str
    source: Optional[str] = None
    created_at: Optional[str] = None
    question: Optional[str] = None
    answer: Optional[str] = None
    content: Optional[str] = None
    metadata: Optional[dict] = None


class KnowledgeExportResponse(BaseModel):
    type: str
    exported_at: str
    total_count: int
    items: List[KnowledgeExportItem]
