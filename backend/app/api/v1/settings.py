from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.system import (
    AnnualFeeRule,
    AssetColumnsUpdate,
    DictGroupUpdate,
    DICT_GROUPS,
    OverdueCleanupRule,
    TemplateCreate,
    TemplateUpdate,
    UsefulLinksUpdate,
    WorkflowPolicy,
    LifecycleChartUpdate,
)
from app.services import ip_service, overdue_cleanup_service, settings_service
from app.services.settings_service import SettingsError

router = APIRouter(tags=["settings"])


@router.get("/settings")
def read_settings(db: Session = Depends(get_db)) -> dict:
    return settings_service.get_settings(db)


@router.put("/settings/dict/{group}")
def update_dict(group: str, payload: DictGroupUpdate, db: Session = Depends(get_db)) -> dict:
    if group not in DICT_GROUPS:
        raise HTTPException(status_code=404, detail=f"未知的字典分组：{group}")
    try:
        items = settings_service.update_dict(db, group, [item.model_dump() for item in payload.items])
    except SettingsError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return {"group": group, "items": items}


@router.put("/settings/useful-links")
def update_useful_links(payload: UsefulLinksUpdate, db: Session = Depends(get_db)) -> dict:
    try:
        groups = settings_service.update_useful_links(
            db, [group.model_dump() for group in payload.groups]
        )
    except SettingsError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return {"groups": groups}


@router.get("/settings/lifecycle-chart")
def read_lifecycle_chart(db: Session = Depends(get_db)) -> dict:
    return settings_service.get_lifecycle_chart(db)


@router.put("/settings/lifecycle-chart")
def update_lifecycle_chart(
    payload: LifecycleChartUpdate, db: Session = Depends(get_db)
) -> dict:
    try:
        return settings_service.update_lifecycle_chart(db, payload.model_dump())
    except SettingsError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.get("/settings/asset-columns")
def read_asset_columns(db: Session = Depends(get_db)) -> dict:
    return settings_service.get_asset_columns(db)


@router.put("/settings/asset-columns")
def update_asset_columns(
    payload: AssetColumnsUpdate, db: Session = Depends(get_db)
) -> dict:
    try:
        return settings_service.update_asset_columns(db, payload.model_dump())
    except SettingsError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.put("/settings/annual-fee")
def update_annual_fee(payload: AnnualFeeRule, db: Session = Depends(get_db)) -> dict:
    try:
        return settings_service.update_annual_fee_rule(db, payload.model_dump())
    except SettingsError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.get("/settings/todo-rules")
def read_todo_rules(db: Session = Depends(get_db)) -> dict:
    return settings_service.get_todo_rules(db)


@router.get("/settings/overdue-cleanup")
def read_overdue_cleanup(db: Session = Depends(get_db)) -> dict:
    rule = settings_service.get_overdue_cleanup(db)
    return {**rule, "preview": overdue_cleanup_service.preview(db, rule)}


@router.put("/settings/overdue-cleanup")
def update_overdue_cleanup(
    payload: OverdueCleanupRule, db: Session = Depends(get_db)
) -> dict:
    try:
        rule = settings_service.update_overdue_cleanup(db, payload.model_dump())
    except SettingsError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return {**rule, "preview": overdue_cleanup_service.preview(db, rule)}


@router.post("/settings/overdue-cleanup/run")
def run_overdue_cleanup(db: Session = Depends(get_db)) -> dict:
    """管理员手动立即执行一次清理（按当前配置的天数与范围）。"""
    return overdue_cleanup_service.run(db)


@router.put("/settings/todo-rules")
def update_todo_rules(payload: dict, db: Session = Depends(get_db)) -> dict:
    try:
        return settings_service.update_todo_rules(db, payload)
    except SettingsError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.put("/settings/workflow-policy")
def update_workflow_policy(payload: WorkflowPolicy, db: Session = Depends(get_db)) -> dict:
    try:
        return settings_service.update_workflow_policy(db, payload.model_dump())
    except SettingsError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.post("/settings/workflow-policy/sync-legal-status")
def sync_legal_status(db: Session = Depends(get_db)) -> dict:
    """按当前阶段映射校准全部案件的法律状态。"""
    return ip_service.sync_all_legal_status(db)


@router.get("/settings/templates")
def list_templates(db: Session = Depends(get_db)) -> dict:
    return {"items": settings_service.list_templates(db)}


@router.post("/settings/templates", status_code=201)
def create_template(payload: TemplateCreate, db: Session = Depends(get_db)) -> dict:
    try:
        return settings_service.create_template(
            db, payload.name, payload.description, payload.stages
        )
    except SettingsError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.put("/settings/templates/{template_id}")
def update_template(
    template_id: int, payload: TemplateUpdate, db: Session = Depends(get_db)
) -> dict:
    try:
        item = settings_service.update_template(
            db, template_id, payload.name, payload.description, payload.stages
        )
    except SettingsError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    if item is None:
        raise HTTPException(status_code=404, detail="模板不存在")
    return item


@router.delete("/settings/templates/{template_id}", status_code=204)
def delete_template(template_id: int, db: Session = Depends(get_db)) -> None:
    try:
        deleted = settings_service.delete_template(db, template_id)
    except SettingsError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    if not deleted:
        raise HTTPException(status_code=404, detail="模板不存在")
