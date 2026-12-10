from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.ip import DeadlineCreate
from app.services import ip_service

router = APIRouter(tags=["deadlines"])


@router.get("/deadlines")
def list_deadlines(
    scope: str = Query("all", pattern="^(all|week|attention|done)$"),
    db: Session = Depends(get_db),
) -> dict:
    return ip_service.deadline_page(db, scope)


@router.post("/deadlines", status_code=status.HTTP_201_CREATED)
def create_deadline(payload: DeadlineCreate, db: Session = Depends(get_db)) -> dict:
    item = ip_service.create_deadline(db, payload)
    if item is None:
        raise HTTPException(status_code=404, detail="案件不存在，无法添加期限")
    return item


@router.get("/tasks")
def list_tasks(status: str = "", db: Session = Depends(get_db)) -> dict:
    return ip_service.task_page(db, status)
