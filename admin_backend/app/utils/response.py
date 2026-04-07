from pydantic import BaseModel
from typing import Generic, TypeVar, Optional, Any
from datetime import datetime
from app.utils.code import Code, Message

T = TypeVar("T")


class ResponseModel(BaseModel, Generic[T]):
    code: int = Code.SUCCESS
    message: str = Message.SUCCESS
    data: Optional[T] = None
    timestamp: str = datetime.now().isoformat()

    class Config:
        json_schema_extra = {
            "example": {
                "code": 200,
                "message": "操作成功",
                "data": None,
                "timestamp": "2024-01-01T12:00:00"
            }
        }


class PaginatedResponse(BaseModel, Generic[T]):
    code: int = Code.SUCCESS
    message: str = Message.QUERY_SUCCESS
    data: list[T] = []
    total: int = 0
    page: int = 1
    page_size: int = 20
    total_pages: int = 0
    timestamp: str = datetime.now().isoformat()


def success_response(data: Any = None, message: str = Message.SUCCESS, code: int = Code.SUCCESS) -> ResponseModel:
    return ResponseModel(code=code, message=message, data=data)


def error_response(message: str, code: int = Code.BAD_REQUEST, data: Any = None) -> ResponseModel:
    return ResponseModel(code=code, message=message, data=data)


def paginated_response(
    data: list,
    total: int,
    page: int = 1,
    page_size: int = 20,
    message: str = Message.QUERY_SUCCESS
) -> PaginatedResponse:
    total_pages = (total + page_size - 1) // page_size if page_size > 0 else 0
    return PaginatedResponse(
        code=Code.SUCCESS,
        message=message,
        data=data,
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages
    )
