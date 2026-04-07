from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.internal_auth import verify_internal_token
from app.schemas.chat_session import SessionHistoryResponse
from app.schemas.internal_log import InternalChatLogCreate
from app.services.chat_session_service import ChatSessionService
from app.services.chat_log_service import ChatLogService
from app.utils.response import success_response

router = APIRouter(
    prefix="/internal/rag/logs",
    tags=["internal-logs"],
    dependencies=[Depends(verify_internal_token)],
)


@router.post("")
def ingest_chat_log(payload: InternalChatLogCreate, db: Session = Depends(get_db)):
    log = ChatLogService.create_from_rag(db, payload)
    return success_response({"id": log.id, "session_id": log.session_id}, "Log stored")


@router.get("/sessions/{session_id}/history")
def get_session_history(
    session_id: str,
    limit: int = Query(default=6, ge=1, le=50),
    db: Session = Depends(get_db),
):
    history = ChatSessionService.get_history_for_rag(db, session_id, limit=limit)
    return success_response(SessionHistoryResponse(session_id=session_id, history=history))
