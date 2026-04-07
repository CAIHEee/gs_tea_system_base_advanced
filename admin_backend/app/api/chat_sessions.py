from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas.chat_session import (
    ChatSessionCreate,
    ChatSessionDetailResponse,
    ChatSessionResponse,
    ChatSessionUpdate,
    SessionMessageItem,
)
from app.schemas.web_auth import ClaimSessionsRequest
from app.services.chat_session_service import ChatSessionService
from app.utils.exceptions import ForbiddenException
from app.utils.response import PaginatedResponse, ResponseModel, paginated_response, success_response
from app.web_dependencies import get_current_web_user, get_current_web_user_optional

router = APIRouter(prefix="/chat-sessions", tags=["chat-sessions"])


@router.post("", response_model=ResponseModel[ChatSessionResponse], summary="Create chat session")
def create_chat_session(
    data: ChatSessionCreate,
    current_user=Depends(get_current_web_user_optional),
    db: Session = Depends(get_db),
):
    resolved_user_id = current_user.id if current_user else None
    session = ChatSessionService.create_session(
        db,
        user_id=resolved_user_id,
        session_id=data.session_id,
        title=data.title,
        source=data.source,
    )
    return success_response(ChatSessionResponse.model_validate(session), "Session created")


@router.get("", response_model=PaginatedResponse[ChatSessionResponse], summary="List chat sessions")
def list_chat_sessions(
    user_id: int | None = Query(default=None, ge=1),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    include_archived: bool = Query(default=False),
    include_deleted: bool = Query(default=False),
    current_user=Depends(get_current_web_user_optional),
    db: Session = Depends(get_db),
):
    if current_user:
        if user_id is not None and user_id != current_user.id:
            raise ForbiddenException("不能查看其他用户的会话")
        user_id = current_user.id
    elif user_id is not None:
        raise ForbiddenException("匿名用户不能按 user_id 查询")

    sessions, total = ChatSessionService.list_sessions(
        db,
        user_id=user_id,
        page=page,
        page_size=page_size,
        include_archived=include_archived,
        include_deleted=include_deleted,
    )
    return paginated_response(
        [ChatSessionResponse.model_validate(item) for item in sessions],
        total,
        page,
        page_size,
    )


@router.get("/{session_id}", response_model=ResponseModel[ChatSessionDetailResponse], summary="Get session detail")
def get_chat_session_detail(
    session_id: str,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=200),
    current_user=Depends(get_current_web_user_optional),
    db: Session = Depends(get_db),
):
    detail = ChatSessionService.get_session_detail(db, session_id, page=page, page_size=page_size)
    session = detail["session"]
    if session.user_id is not None and (not current_user or current_user.id != session.user_id):
        raise ForbiddenException("无权访问该会话")
    return success_response(
        ChatSessionDetailResponse(
            session=ChatSessionResponse.model_validate(session),
            messages=[
                SessionMessageItem(
                    id=item.id,
                    session_id=item.session_id,
                    request_id=item.request_id,
                    sender=item.sender,
                    role=item.role,
                    message_index=item.message_index,
                    content=item.content,
                    content_type=item.content_type,
                    strategy=item.strategy,
                    sources=item.sources,
                    response_time_ms=item.response_time_ms,
                    token_count=item.token_count,
                    metadata=item.extra_metadata,
                    created_at=item.created_at,
                )
                for item in detail["messages"]
            ],
            total=detail["total"],
            page=detail["page"],
            page_size=detail["page_size"],
        )
    )


@router.patch("/{session_id}", response_model=ResponseModel[ChatSessionResponse], summary="Update chat session")
def update_chat_session(
    session_id: str,
    data: ChatSessionUpdate,
    current_user=Depends(get_current_web_user_optional),
    db: Session = Depends(get_db),
):
    session = ChatSessionService.get_session(db, session_id, include_deleted=True)
    if session.user_id is not None and (not current_user or current_user.id != session.user_id):
        raise ForbiddenException("无权修改该会话")
    session = ChatSessionService.update_session(
        db,
        session_id,
        title=data.title,
        summary=data.summary,
        is_archived=data.is_archived,
        pinned=data.pinned,
    )
    return success_response(ChatSessionResponse.model_validate(session), "Session updated")


@router.delete("/{session_id}", response_model=ResponseModel, summary="Delete chat session")
def delete_chat_session(
    session_id: str,
    current_user=Depends(get_current_web_user_optional),
    db: Session = Depends(get_db),
):
    session = ChatSessionService.get_session(db, session_id, include_deleted=True)
    if session.user_id is not None and (not current_user or current_user.id != session.user_id):
        raise ForbiddenException("无权删除该会话")
    ChatSessionService.delete_session(db, session_id)
    return success_response(message="Session deleted")


@router.post("/claim", response_model=ResponseModel, summary="Claim anonymous sessions")
def claim_chat_sessions(
    data: ClaimSessionsRequest,
    current_user=Depends(get_current_web_user),
    db: Session = Depends(get_db),
):
    claimed = ChatSessionService.claim_sessions(db, user_id=current_user.id, session_ids=data.session_ids)
    return success_response({"claimed_count": claimed}, "会话归档成功")
