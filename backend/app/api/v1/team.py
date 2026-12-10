from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.ip import (
    BusinessRoleCreate,
    BusinessRoleMemberCreate,
    BusinessRoleMemberUpdate,
    BusinessRoleUpdate,
    TeamMemberCreate,
    TeamMemberUpdate,
)
from app.services import ip_service

router = APIRouter(tags=["team"])


@router.get("/team")
def team_overview(request: Request, db: Session = Depends(get_db)) -> dict:
    """团队总览；current_operator 自动跟随登录用户的 display_name。"""
    return ip_service.team_page(db, request)


@router.post("/team", status_code=status.HTTP_201_CREATED)
def create_member(payload: TeamMemberCreate, db: Session = Depends(get_db)) -> dict:
    try:
        member = ip_service.create_team_member(db, payload)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if member is None:
        raise HTTPException(status_code=409, detail="登录账号、同名或同邮箱的成员已存在")
    return member


@router.post("/team/invite", status_code=status.HTTP_201_CREATED)
def invite_member(payload: TeamMemberCreate, db: Session = Depends(get_db)) -> dict:
    """兼容旧调用：与 POST /team 行为一致。"""
    return create_member(payload, db)


@router.put("/team/{member_id}")
def update_member(member_id: int, payload: TeamMemberUpdate, db: Session = Depends(get_db)) -> dict:
    try:
        member = ip_service.update_team_member(db, member_id, payload)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if member is None:
        raise HTTPException(status_code=404, detail="成员不存在")
    return member


class ResetPasswordPayload(BaseModel):
    new_password: str = Field(min_length=8, max_length=128)


@router.put("/team/{member_id}/password")
def reset_member_password(
    member_id: int, payload: ResetPasswordPayload, db: Session = Depends(get_db)
) -> dict:
    """管理员重置成员密码；该成员的全部登录会话立即失效。"""
    from app.services import auth_service
    from app.models.auth import User

    user = db.get(User, member_id)
    if user is None:
        raise HTTPException(status_code=404, detail="成员不存在")
    try:
        auth_service.reset_password(db, user, payload.new_password)
    except auth_service.AuthError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"ok": True, "member": user.display_name}


@router.delete("/team/{member_id}")
def delete_member(member_id: int, db: Session = Depends(get_db)) -> dict:
    try:
        name = ip_service.delete_team_member(db, member_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if name is None:
        raise HTTPException(status_code=404, detail="成员不存在")
    return {"deleted": name}


@router.get("/team/roles")
def list_roles(db: Session = Depends(get_db)) -> dict:
    return {"items": ip_service.role_dict(db)}


@router.post("/team/roles", status_code=status.HTTP_201_CREATED)
def create_role(payload: BusinessRoleCreate, db: Session = Depends(get_db)) -> dict:
    role = ip_service.create_business_role(db, payload)
    if role is None:
        raise HTTPException(status_code=409, detail="同名角色已存在")
    return role


@router.put("/team/roles/{role_id}")
def update_role(role_id: int, payload: BusinessRoleUpdate, db: Session = Depends(get_db)) -> dict:
    try:
        role = ip_service.update_business_role(db, role_id, payload)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if role is None:
        raise HTTPException(status_code=404, detail="角色不存在")
    return role


@router.post("/team/roles/{role_id}/active")
def set_role_active(role_id: int, payload: dict, db: Session = Depends(get_db)) -> dict:
    role = ip_service.set_business_role_active(db, role_id, bool(payload.get("active", True)))
    if role is None:
        raise HTTPException(status_code=404, detail="角色不存在")
    return role


@router.delete("/team/roles/{role_id}")
def delete_role(role_id: int, db: Session = Depends(get_db)) -> dict:
    try:
        name = ip_service.delete_business_role(db, role_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if name is None:
        raise HTTPException(status_code=404, detail="角色不存在")
    return {"deleted": name}


# ---- 业务角色下的独立业务人员 ----

@router.post("/team/roles/{role_id}/members", status_code=status.HTTP_201_CREATED)
def add_role_member(role_id: int, payload: BusinessRoleMemberCreate, db: Session = Depends(get_db)) -> dict:
    member = ip_service.create_business_role_member(
        db, role_id,
        name=payload.name,
        company=payload.company,
        department=payload.department,
        function=payload.function,
    )
    if member is None:
        raise HTTPException(status_code=404, detail="角色不存在")
    return member


@router.put("/team/roles/{role_id}/members/{member_id}")
def update_role_member(role_id: int, member_id: int, payload: BusinessRoleMemberUpdate, db: Session = Depends(get_db)) -> dict:
    # role_id 用于前端路由语义，服务层按 member_id 操作
    member = ip_service.update_business_role_member(
        db, member_id,
        name=payload.name,
        company=payload.company,
        department=payload.department,
        function=payload.function,
    )
    if member is None:
        raise HTTPException(status_code=404, detail="成员不存在")
    return member


@router.delete("/team/roles/{role_id}/members/{member_id}")
def remove_role_member(role_id: int, member_id: int, db: Session = Depends(get_db)) -> dict:
    name = ip_service.delete_business_role_member(db, member_id)
    if name is None:
        raise HTTPException(status_code=404, detail="成员不存在")
    return {"deleted": name}


@router.post("/team/roles/{role_id}/members/sync-from-owners")
def sync_role_members_from_owners(role_id: int, db: Session = Depends(get_db)) -> dict:
    """把案件 ip_assets.owner 字段的历史自由文本负责人补录进业务人员表（去重）。"""
    try:
        added = ip_service.sync_business_role_members_from_owners(db, role_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"message": f"已从历史案件同步 {added} 位负责人", "added": added}
