from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.fee import (
    FeePayPayload,
    FeePlanGeneratePayload,
    FeeRecordCreate,
    FeeRecordUpdate,
)
from app.services import fee_service
from app.services.fee_service import FeeError

router = APIRouter(tags=["fees"])


def _operator(request: Request, given: str = "") -> str:
    current = getattr(request.state, "user", None)
    return (
        given
        or getattr(current, "display_name", "")
        or getattr(current, "username", "")
        or ""
    ).strip()[:64]


def _raise(exc: FeeError) -> None:
    code = status.HTTP_404_NOT_FOUND if "不存在" in str(exc) else status.HTTP_400_BAD_REQUEST
    raise HTTPException(status_code=code, detail=str(exc)) from exc


@router.get("/fees")
def list_fees(
    year: int | None = Query(None, ge=2000, le=2100),
    fee_type: str = Query("", max_length=32),
    status_filter: str = Query("", alias="status", max_length=16),
    keyword: str = Query("", max_length=128),
    db: Session = Depends(get_db),
) -> dict:
    return fee_service.fee_page(
        db, year=year, fee_type=fee_type, status=status_filter, keyword=keyword
    )


@router.get("/fees/plan-candidates")
def fee_plan_candidates(
    source_year: int = Query(ge=2000, le=2100),
    target_year: int = Query(ge=2000, le=2100),
    db: Session = Depends(get_db),
) -> dict:
    if target_year <= source_year:
        raise HTTPException(status_code=400, detail="目标年度必须晚于来源年度")
    return fee_service.plan_candidates(db, source_year, target_year)


@router.post("/fees", status_code=status.HTTP_201_CREATED)
def create_fee(payload: FeeRecordCreate, request: Request, db: Session = Depends(get_db)) -> dict:
    payload.operator = _operator(request, payload.operator)
    try:
        return fee_service.create_fee(db, payload)
    except FeeError as exc:
        _raise(exc)


@router.patch("/fees/{fee_id}")
def update_fee(
    fee_id: int, payload: FeeRecordUpdate, request: Request, db: Session = Depends(get_db)
) -> dict:
    payload.operator = _operator(request, payload.operator)
    try:
        return fee_service.update_fee(db, fee_id, payload)
    except FeeError as exc:
        _raise(exc)


@router.post("/fees/{fee_id}/pay")
def pay_fee(
    fee_id: int, payload: FeePayPayload, request: Request, db: Session = Depends(get_db)
) -> dict:
    payload.operator = _operator(request, payload.operator)
    try:
        return fee_service.set_fee_paid(db, fee_id, payload)
    except FeeError as exc:
        _raise(exc)


@router.delete("/fees/{fee_id}")
def delete_fee(fee_id: int, request: Request, db: Session = Depends(get_db)) -> dict:
    try:
        return fee_service.delete_fee(db, fee_id, _operator(request))
    except FeeError as exc:
        _raise(exc)


@router.post("/fees/generate-plan")
def generate_fee_plan(
    payload: FeePlanGeneratePayload, request: Request, db: Session = Depends(get_db)
) -> dict:
    payload.operator = _operator(request, payload.operator)
    try:
        return fee_service.generate_plan(db, payload)
    except FeeError as exc:
        _raise(exc)
