from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy import desc, func
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import require_admin, require_operator_or_admin
from app.models.chat_log import ChatLog
from app.models.user import User
from app.schemas.log import ChatLogResponse, LogStatsResponse
from app.utils.exceptions import NotFoundException
from app.utils.response import PaginatedResponse, ResponseModel, paginated_response, success_response

router = APIRouter(prefix="/logs", tags=["logs"])


@router.get("", response_model=PaginatedResponse[ChatLogResponse], summary="Get chat logs")
def get_logs(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    session_id: Optional[str] = Query(default=None),
    sender: Optional[str] = Query(default=None),
    strategy: Optional[str] = Query(default=None),
    start_date: Optional[datetime] = Query(default=None),
    end_date: Optional[datetime] = Query(default=None),
    keyword: Optional[str] = Query(default=None),
    current_user: User = Depends(require_operator_or_admin),
    db: Session = Depends(get_db),
):
    query = db.query(ChatLog)

    if session_id:
        query = query.filter(ChatLog.session_id == session_id)
    if sender:
        query = query.filter(ChatLog.sender == sender)
    if strategy:
        query = query.filter(ChatLog.strategy == strategy)
    if start_date:
        query = query.filter(ChatLog.created_at >= start_date)
    if end_date:
        query = query.filter(ChatLog.created_at <= end_date)
    if keyword:
        query = query.filter(ChatLog.user_query.contains(keyword))

    total = query.count()
    logs = query.order_by(desc(ChatLog.created_at)).offset((page - 1) * page_size).limit(page_size).all()
    return paginated_response([ChatLogResponse.model_validate(log) for log in logs], total, page, page_size)


@router.get("/stats", response_model=ResponseModel[LogStatsResponse], summary="Get log statistics")
def get_log_stats(current_user: User = Depends(require_operator_or_admin), db: Session = Depends(get_db)):
    today = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
    total_count = db.query(ChatLog).count()
    today_count = db.query(ChatLog).filter(ChatLog.created_at >= today).count()
    strategy_query = db.query(ChatLog.strategy, func.count(ChatLog.id)).group_by(ChatLog.strategy).all()
    avg_response = db.query(func.avg(ChatLog.response_time_ms)).filter(ChatLog.response_time_ms.isnot(None)).scalar()

    return success_response(
        LogStatsResponse(
            total_count=total_count,
            today_count=today_count,
            strategy_distribution={strategy: count for strategy, count in strategy_query if strategy},
            avg_response_time_ms=float(avg_response) if avg_response else None,
        )
    )


@router.get("/{log_id}", response_model=ResponseModel[ChatLogResponse], summary="Get log detail")
def get_log_detail(
    log_id: int,
    current_user: User = Depends(require_operator_or_admin),
    db: Session = Depends(get_db),
):
    log = db.query(ChatLog).filter(ChatLog.id == log_id).first()
    if not log:
        raise NotFoundException("Log not found")
    return success_response(ChatLogResponse.model_validate(log))


@router.delete("/{log_id}", response_model=ResponseModel, summary="Delete log")
def delete_log(
    log_id: int,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    log = db.query(ChatLog).filter(ChatLog.id == log_id).first()
    if not log:
        raise NotFoundException("Log not found")

    db.delete(log)
    db.commit()
    return success_response(message="Log deleted")
