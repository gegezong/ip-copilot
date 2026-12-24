from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.ip import DeadlineCreate, DeadlineHandle, DeadlineOverdueHandle, DeadlineUpdate
from app.services import ip_service
from app.services.ip_service import OverdueError

router = APIRouter(tags=["deadlines"])


def _operator(request: Request, given: str = "") -> str:
    current = getattr(request.state, "user", None)
    return (
        given
        or getattr(current, "display_name", "")
        or getattr(current, "username", "")
        or ""
    ).strip()[:64]


@router.get("/deadlines")
def list_deadlines(
    scope: str = Query("all", pattern="^(all|week|attention|done)$"),
    category: str | None = Query(None, pattern="^(workflow|fee)$"),
    db: Session = Depends(get_db),
) -> dict:
    return ip_service.deadline_page(db, scope, category)


@router.get("/deadlines/{deadline_id}")
def get_deadline(deadline_id: int, db: Session = Depends(get_db)) -> dict:
    item = ip_service.get_deadline(db, deadline_id)
    if item is None:
        raise HTTPException(status_code=404, detail="期限不存在")
    return item


@router.post("/deadlines", status_code=status.HTTP_201_CREATED)
def create_deadline(payload: DeadlineCreate, db: Session = Depends(get_db)) -> dict:
    item = ip_service.create_deadline(db, payload)
    if item is None:
        raise HTTPException(status_code=404, detail="案件不存在，无法添加期限")
    return item


@router.patch("/deadlines/{deadline_id}")
def update_deadline(
    deadline_id: int,
    payload: DeadlineUpdate,
    request: Request,
    db: Session = Depends(get_db),
) -> dict:
    payload.operator = _operator(request, payload.operator)
    item = ip_service.update_deadline(db, deadline_id, payload)
    if item is None:
        raise HTTPException(status_code=404, detail="期限不存在")
    return item


@router.delete("/deadlines/{deadline_id}")
def delete_deadline(
    deadline_id: int, request: Request, db: Session = Depends(get_db)
) -> dict:
    deleted = ip_service.delete_deadline(db, deadline_id, _operator(request))
    if deleted is None:
        raise HTTPException(status_code=404, detail="期限不存在")
    return {"deleted": deadline_id}


@router.post("/deadlines/{deadline_id}/handle")
def handle_deadline(
    deadline_id: int,
    payload: DeadlineHandle,
    request: Request,
    db: Session = Depends(get_db),
) -> dict:
    payload.operator = _operator(request, payload.operator)
    try:
        item = ip_service.handle_deadline(db, deadline_id, payload)
    except OverdueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if item is None:
        raise HTTPException(status_code=404, detail="期限不存在")
    return item


@router.post("/deadlines/{deadline_id}/overdue-handle")
def handle_deadline_overdue(
    deadline_id: int,
    payload: DeadlineOverdueHandle,
    request: Request,
    db: Session = Depends(get_db),
) -> dict:
    payload.operator = _operator(request, payload.operator)
    try:
        item = ip_service.handle_deadline_overdue(db, deadline_id, payload)
    except OverdueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if item is None:
        raise HTTPException(status_code=404, detail="期限不存在")
    return item


@router.get("/tasks")
def list_tasks(status: str = "", db: Session = Depends(get_db)) -> dict:
    return ip_service.task_page(db, status)
