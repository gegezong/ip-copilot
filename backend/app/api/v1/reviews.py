"""旧复核接口兼容层：内部转发到待办中心，响应保持旧 ReviewPayload 形状。"""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.ip import ReviewDecision
from app.services import ip_service
from app.services.todo_service import TodoError

router = APIRouter(prefix="/reviews", tags=["reviews"])


@router.get("")
def list_reviews(status: str = "待复核", db: Session = Depends(get_db)) -> dict:
    return ip_service.review_page(db, status)


@router.post("/{review_id}/decision")
def decide(
    review_id: int, payload: ReviewDecision, db: Session = Depends(get_db)
) -> dict:
    try:
        result = ip_service.decide_review(db, review_id, payload.decision, payload.note)
    except TodoError as exc:
        raise HTTPException(status_code=exc.code, detail=exc.detail) from exc
    if not result:
        raise HTTPException(status_code=404, detail="复核事项不存在")
    return result
