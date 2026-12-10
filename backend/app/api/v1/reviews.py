from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.ip import ReviewDecision
from app.services import ip_service

router = APIRouter(prefix="/reviews", tags=["reviews"])


@router.get("")
def list_reviews(status: str = "待复核", db: Session = Depends(get_db)) -> dict:
    return ip_service.review_page(db, status)


@router.post("/{review_id}/decision")
def decide(
    review_id: int, payload: ReviewDecision, db: Session = Depends(get_db)
) -> dict:
    result = ip_service.decide_review(db, review_id, payload.decision, payload.note)
    if not result:
        raise HTTPException(status_code=404, detail="复核事项不存在")
    return result
