"""审计日志查询：管理员与只读审计员可读。"""

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.services import audit_service, auth_service

router = APIRouter(prefix="/audit", tags=["audit"])


@router.get("")
def list_logs(
    request: Request,
    limit: int = Query(default=100, ge=1, le=500),
    action: str = "",
    db: Session = Depends(get_db),
) -> dict:
    auth_service.require_admin_or_auditor(request, db)
    return {"items": audit_service.list_logs(db, limit, action)}
