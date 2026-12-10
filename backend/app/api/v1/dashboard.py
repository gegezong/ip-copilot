from fastapi import APIRouter, Depends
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
