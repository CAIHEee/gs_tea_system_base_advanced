from fastapi import Header

from app.config import settings
from app.utils.code import Message
from app.utils.exceptions import AppException


def verify_internal_token(x_internal_token: str | None = Header(default=None, alias="X-Internal-Token")) -> None:
    expected_token = settings.RAG_INTERNAL_API_TOKEN.strip()

    if not expected_token:
        raise AppException("Internal API token is not configured", 503)

    if x_internal_token != expected_token:
        raise AppException(Message.UNAUTHORIZED, 401)
