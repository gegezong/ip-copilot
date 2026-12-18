"""待办中心统一接口。写操作由 main.py 全局中间件限制为管理员。"""

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.todo import TodoBatch, TodoCreate, TodoDecision, TodoPatch, TodoTagIn
from app.services import todo_service
from app.services.todo_service import TodoError

router = APIRouter(prefix="/todos", tags=["todos"])


def _operator(request: Request) -> str:
    user = getattr(request.state, "user", None)
    return user.display_name if user is not None else ""


def _handle(error: TodoError) -> HTTPException:
    return HTTPException(status_code=error.code, detail=error.detail)


@router.get("")
def list_todos(
    request: Request,
    view: str = "priority",
    status: str = "",
    source_type: str = "",
    asset_id: int | None = None,
    tag: str = "",
    keyword: str = "",
    due_range: str = "",
    sort: str = "priority",
    page: int = 1,
    page_size: int = 20,
    db: Session = Depends(get_db),
) -> dict:
    return todo_service.todo_page(
        db,
        operator=_operator(request),
        view=view,
        status=status,
        source_type=source_type,
        asset_id=asset_id,
        tag=tag,
        keyword=keyword,
        due_range=due_range,
        sort=sort,
        page=page,
        page_size=page_size,
    )


@router.get("/summary")
def todo_summary(request: Request, db: Session = Depends(get_db)) -> dict:
    return todo_service.todo_summary(db, operator=_operator(request))


@router.post("", status_code=201)
def create_todo(payload: TodoCreate, request: Request, db: Session = Depends(get_db)) -> dict:
    try:
        return todo_service.create_manual_todo(
            db, payload.model_dump(), operator=_operator(request)
        )
    except TodoError as exc:
        raise _handle(exc) from exc


@router.post("/batch")
def batch_todos(payload: TodoBatch, request: Request, db: Session = Depends(get_db)) -> dict:
    try:
        updated = todo_service.batch_todos(
            db, payload.ids, payload.op, payload.value, operator=_operator(request)
        )
    except TodoError as exc:
        raise _handle(exc) from exc
    return {"updated": updated}


@router.get("/{todo_id}")
def get_todo(todo_id: int, request: Request, db: Session = Depends(get_db)) -> dict:
    detail = todo_service.todo_detail(db, todo_id, operator=_operator(request))
    if detail is None:
        raise HTTPException(status_code=404, detail="待办事项不存在")
    return detail


@router.patch("/{todo_id}")
def patch_todo(
    todo_id: int, payload: TodoPatch, request: Request, db: Session = Depends(get_db)
) -> dict:
    try:
        return todo_service.patch_todo(
            db, todo_id, payload.changed_fields(), operator=_operator(request)
        )
    except TodoError as exc:
        raise _handle(exc) from exc


@router.delete("/{todo_id}", status_code=204)
def delete_todo(todo_id: int, request: Request, db: Session = Depends(get_db)) -> None:
    if not todo_service.delete_todo(db, todo_id, operator=_operator(request)):
        raise HTTPException(status_code=404, detail="待办事项不存在")


@router.post("/{todo_id}/decision")
def decide_todo(
    todo_id: int, payload: TodoDecision, request: Request, db: Session = Depends(get_db)
) -> dict:
    try:
        result = todo_service.decide_review(
            db,
            todo_id,
            payload.decision,
            payload.note,
            checklist_checked=payload.checklist_checked,
            operator=_operator(request),
        )
    except TodoError as exc:
        raise _handle(exc) from exc
    if result is None:
        raise HTTPException(status_code=404, detail="待办事项不存在")
    return result


# ---------------------------------------------------------------------------
# 标签
# ---------------------------------------------------------------------------

tag_router = APIRouter(prefix="/todo-tags", tags=["todo-tags"])


@tag_router.get("")
def list_tags(db: Session = Depends(get_db)) -> dict:
    return {"items": todo_service.list_tags(db)}


@tag_router.post("", status_code=201)
def create_tag(payload: TodoTagIn, db: Session = Depends(get_db)) -> dict:
    try:
        tag = todo_service.save_tag(db, payload.model_dump())
    except TodoError as exc:
        raise _handle(exc) from exc
    return tag


@tag_router.patch("/{tag_id}")
def update_tag(tag_id: int, payload: TodoTagIn, db: Session = Depends(get_db)) -> dict:
    try:
        tag = todo_service.save_tag(db, payload.model_dump(), tag_id=tag_id)
    except TodoError as exc:
        raise _handle(exc) from exc
    if tag is None:
        raise HTTPException(status_code=404, detail="标签不存在")
    return tag


@tag_router.delete("/{tag_id}", status_code=204)
def delete_tag(tag_id: int, db: Session = Depends(get_db)) -> None:
    if not todo_service.delete_tag(db, tag_id):
        raise HTTPException(status_code=404, detail="标签不存在")
