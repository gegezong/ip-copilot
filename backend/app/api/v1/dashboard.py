from datetime import date

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.services import ip_service

router = APIRouter(tags=["dashboard"])


@router.get("/dashboard/overview")
def overview(db: Session = Depends(get_db)) -> dict:
    return ip_service.dashboard(db)


@router.get("/workflow/board")
def board(db: Session = Depends(get_db)) -> dict:
    return ip_service.workflow_board(db)


@router.get("/activities")
def activities(
    category: str = Query(default=""),
    keyword: str = Query(default=""),
    asset_id: int | None = Query(default=None, ge=1),
    date_from: date | None = Query(default=None),
    date_to: date | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
) -> dict:
    return ip_service.list_activities(
        db,
        category=category,
        keyword=keyword,
        asset_id=asset_id,
        date_from=date_from,
        date_to=date_to,
        page=page,
        page_size=page_size,
    )
