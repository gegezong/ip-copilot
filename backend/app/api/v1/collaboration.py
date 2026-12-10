from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.ip import TaskCreate, TaskUpdate
from app.services import ip_service

router = APIRouter(tags=["collaboration"])


@router.post("/tasks", status_code=201)
def create_task(payload: TaskCreate, db: Session = Depends(get_db)) -> dict:
    return ip_service.create_task(db, payload)


@router.patch("/tasks/{task_id}")
def update_task(task_id: int, payload: TaskUpdate, db: Session = Depends(get_db)) -> dict:
    result = ip_service.update_task(db, task_id, payload.status or "")
    if not result:
        raise HTTPException(status_code=404, detail="任务不存在")
    return result
