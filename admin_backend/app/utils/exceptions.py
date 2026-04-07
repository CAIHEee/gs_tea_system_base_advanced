from fastapi import HTTPException, status
from typing import Optional
from app.utils.code import Code, Message


class AppException(Exception):
    def __init__(
        self,
        message: str,
        status_code: int = Code.BAD_REQUEST,
        details: Optional[dict] = None
    ):
        self.message = message
        self.status_code = status_code
        self.details = details or {}
        super().__init__(self.message)


class UnauthorizedException(AppException):
    def __init__(self, message: str = Message.UNAUTHORIZED):
        super().__init__(message, Code.UNAUTHORIZED)


class ForbiddenException(AppException):
    def __init__(self, message: str = Message.FORBIDDEN):
        super().__init__(message, Code.FORBIDDEN)


class NotFoundException(AppException):
    def __init__(self, message: str = Message.NOT_FOUND):
        super().__init__(message, Code.NOT_FOUND)


class ConflictException(AppException):
    def __init__(self, message: str = Message.CONFLICT):
        super().__init__(message, Code.CONFLICT)


class ValidationException(AppException):
    def __init__(self, message: str = Message.VALIDATION_ERROR):
        super().__init__(message, Code.UNPROCESSABLE_ENTITY)


class DatabaseException(AppException):
    def __init__(self, message: str = Message.INTERNAL_ERROR):
        super().__init__(message, Code.INTERNAL_ERROR)


def raise_not_found(resource: str = "资源"):
    raise NotFoundException(f"{resource}不存在")


def raise_unauthorized(message: str = Message.UNAUTHORIZED):
    raise UnauthorizedException(message)


def raise_forbidden(message: str = Message.FORBIDDEN):
    raise ForbiddenException(message)
