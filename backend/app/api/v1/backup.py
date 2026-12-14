"""备份管理：列表、创建、恢复、删除。仅管理员可访问。"""

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.services import audit_service, auth_service, backup_service
from app.services.backup_service import BackupError

router = APIRouter(prefix="/backup", tags=["backup"])


def _audit(db: Session, request: Request, user, action: str, summary: str) -> None:
    audit_service.record(
        db,
        action=action,
        actor_name=user.display_name,
        actor_id=user.id,
        summary=summary,
        client_ip=audit_service.client_ip(request),
        request_id=getattr(request.state, "request_id", ""),
    )
    db.commit()


@router.get("")
def list_backups(request: Request, db: Session = Depends(get_db)) -> dict:
    auth_service.require_admin(request, db)
    return {"items": backup_service.list_backups()}


@router.post("", status_code=201)
def create_backup(request: Request, db: Session = Depends(get_db)) -> dict:
    user = auth_service.require_admin(request, db)
    try:
        item = backup_service.create_backup()
    except BackupError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    _audit(db, request, user, "backup.create", f"创建备份：{item['name']}")
    return item


@router.post("/{name}/restore")
def restore_backup(name: str, request: Request, db: Session = Depends(get_db)) -> dict:
    user = auth_service.require_admin(request, db)
    try:
        result = backup_service.restore_backup(name)
    except BackupError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    _audit(db, request, user, "backup.restore", f"从备份恢复：{name}")
    return result


@router.delete("/{name}", status_code=204)
def delete_backup(name: str, request: Request, db: Session = Depends(get_db)) -> None:
    user = auth_service.require_admin(request, db)
    try:
        backup_service.delete_backup(name)
    except BackupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    _audit(db, request, user, "backup.delete", f"删除备份：{name}")
