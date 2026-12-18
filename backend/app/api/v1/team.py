from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.auth import User
from app.schemas.ip import (
    BusinessRoleCreate,
    BusinessRoleMemberCreate,
    BusinessRoleMemberUpdate,
    BusinessRoleUpdate,
    TeamMemberCreate,
    TeamMemberUpdate,
)
from app.services import audit_service, auth_service, ip_service, permission_service

router = APIRouter(tags=["team"])


def _role_label(role: str) -> str:
    if role == "admin":
        return "管理员"
    if role == "operator":
        return "操作员"
    if role == "auditor":
        return "只读审计员"
    return "只读用户"


def _audit(
    db: Session,
    request: Request,
    action: str,
    summary: str,
    *,
    entity_id: int | str = "",
    detail: dict | None = None,
) -> None:
    """账号相关操作的语义化审计：记录操作人、对象、变更摘要与来源 IP。"""
    actor = getattr(request.state, "user", None)
    audit_service.record(
        db,
        action=action,
        actor_name=actor.display_name if actor else "",
        actor_id=actor.id if actor else None,
        entity_type="account",
        entity_id=str(entity_id or ""),
        summary=summary,
        detail=detail,
        client_ip=audit_service.client_ip(request),
        request_id=getattr(request.state, "request_id", ""),
    )
    db.commit()


@router.get("/team")
def team_overview(request: Request, db: Session = Depends(get_db)) -> dict:
    """团队总览；管理员与只读审计员可查看。"""
    auth_service.require_admin_or_auditor(request, db)
    return ip_service.team_page(db, request)


@router.post("/team", status_code=status.HTTP_201_CREATED)
def create_member(
    payload: TeamMemberCreate, request: Request, db: Session = Depends(get_db)
) -> dict:
    try:
        member = ip_service.create_team_member(db, payload)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if member is None:
        raise HTTPException(status_code=409, detail="登录账号、同名或同邮箱的成员已存在")
    _audit(
        db,
        request,
        "account.member.create",
        f"新增成员「{member['name']}」（账号 {member['username']}，角色：{_role_label(member['system_role'])}）",
        entity_id=member["id"],
        detail={
            "username": member["username"],
            "system_role": member["system_role"],
            "roles": member["roles"],
        },
    )
    return member


@router.post("/team/invite", status_code=status.HTTP_201_CREATED)
def invite_member(
    payload: TeamMemberCreate, request: Request, db: Session = Depends(get_db)
) -> dict:
    """兼容旧调用：与 POST /team 行为一致。"""
    return create_member(payload, request, db)


class PermissionDefaultsPayload(BaseModel):
    features: list[str] = Field(default_factory=list)


class MemberPermissionsPayload(BaseModel):
    mode: str = Field(pattern="^(default|custom)$")
    features: list[str] = Field(default_factory=list)


class PermissionTemplatePayload(BaseModel):
    name: str = Field(min_length=1, max_length=32)
    desc: str = Field(default="", max_length=120)
    features: list[str] = Field(default_factory=list)


@router.put("/team/permission-defaults")
def update_permission_defaults(
    payload: PermissionDefaultsPayload,
    request: Request,
    db: Session = Depends(get_db),
) -> dict:
    """设置操作员通用的默认开放功能。"""
    before = permission_service.get_default_permissions(db)
    try:
        features = permission_service.update_default_permissions(db, payload.features)
    except permission_service.PermissionConfigError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    _audit(
        db,
        request,
        "account.permission.defaults",
        f"更新操作员默认开放功能（{len(features)} 项）",
        detail={"before": before, "after": features},
    )
    return {"features": features}


@router.post("/team/permission-templates", status_code=status.HTTP_201_CREATED)
def create_permission_template(
    payload: PermissionTemplatePayload,
    request: Request,
    db: Session = Depends(get_db),
) -> dict:
    """新增权限模板，便于在配置默认/成员权限时一键套用。"""
    try:
        template = permission_service.create_template(
            db, payload.name, payload.desc, payload.features
        )
    except permission_service.PermissionConfigError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    _audit(
        db,
        request,
        "account.template.create",
        f"新增权限模板「{template['name']}」（{len(template['features'])} 项功能）",
        entity_id=template["id"],
        detail={"name": template["name"], "features": template["features"]},
    )
    return template


@router.put("/team/permission-templates/{template_id}")
def update_permission_template(
    template_id: str,
    payload: PermissionTemplatePayload,
    request: Request,
    db: Session = Depends(get_db),
) -> dict:
    try:
        template = permission_service.update_template(
            db, template_id, payload.name, payload.desc, payload.features
        )
    except permission_service.PermissionConfigError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if template is None:
        raise HTTPException(status_code=404, detail="权限模板不存在")
    _audit(
        db,
        request,
        "account.template.update",
        f"修改权限模板「{template['name']}」（{len(template['features'])} 项功能）",
        entity_id=template["id"],
        detail={"name": template["name"], "features": template["features"]},
    )
    return template


@router.delete("/team/permission-templates/{template_id}")
def delete_permission_template(
    template_id: str, request: Request, db: Session = Depends(get_db)
) -> dict:
    try:
        name = permission_service.delete_template(db, template_id)
    except permission_service.PermissionConfigError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if name is None:
        raise HTTPException(status_code=404, detail="权限模板不存在")
    _audit(
        db,
        request,
        "account.template.delete",
        f"删除权限模板「{name}」",
        entity_id=template_id,
        detail={"name": name},
    )
    return {"deleted": name}


@router.put("/team/{member_id}/permissions")
def update_member_permissions(
    member_id: int,
    payload: MemberPermissionsPayload,
    request: Request,
    db: Session = Depends(get_db),
) -> dict:
    """针对指定操作员设置个性化功能权限（沿用默认或自定义）。"""
    user = db.get(User, member_id)
    if user is None:
        raise HTTPException(status_code=404, detail="成员不存在")
    display_name = user.display_name
    before = permission_service.user_permission_payload(db, user)
    try:
        info = permission_service.update_user_permissions(
            db, user, payload.mode, payload.features
        )
    except permission_service.PermissionConfigError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if info["mode"] == "default":
        summary = f"更新成员「{display_name}」功能权限：沿用默认配置（生效 {len(info['effective'])} 项）"
    else:
        summary = f"更新成员「{display_name}」功能权限：自定义开放 {len(info['effective'])} 项"
    _audit(
        db,
        request,
        "account.permission.update",
        summary,
        entity_id=member_id,
        detail={
            "member_id": member_id,
            "username": user.username,
            "before_mode": before["mode"],
            "before_effective": before["effective"],
            "mode": info["mode"],
            "custom": info["custom"],
            "effective": info["effective"],
        },
    )
    return {
        "ok": True,
        "member_id": user.id,
        "mode": info["mode"],
        "custom": info["custom"],
        "effective": info["effective"],
    }


@router.put("/team/{member_id}")
def update_member(
    member_id: int,
    payload: TeamMemberUpdate,
    request: Request,
    db: Session = Depends(get_db),
) -> dict:
    current = getattr(request.state, "user", None)
    before_user = db.get(User, member_id)
    before = None
    if before_user is not None:
        before = {
            "name": before_user.display_name,
            "email": before_user.email,
            "system_role": before_user.role,
            "roles": ip_service._split_names(before_user.business_roles),
            "active": bool(before_user.active),
        }
    try:
        member = ip_service.update_team_member(
            db, member_id, payload, current_user_id=current.id if current else None
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if member is None:
        raise HTTPException(status_code=404, detail="成员不存在")
    if before is not None:
        changes: list[str] = []
        if before["name"] != member["name"]:
            changes.append(f"姓名：{before['name']} → {member['name']}")
        if before["email"] != member["email"]:
            changes.append(
                f"邮箱：{before['email'] or '未填写'} → {member['email'] or '未填写'}"
            )
        if before["system_role"] != member["system_role"]:
            changes.append(
                f"系统角色：{_role_label(before['system_role'])} → {_role_label(member['system_role'])}"
            )
        if before["roles"] != member["roles"]:
            changes.append(
                f"业务角色：{'、'.join(before['roles']) or '无'} → {'、'.join(member['roles']) or '无'}"
            )
        status_changed = before["active"] != bool(member["active"])
        if status_changed:
            changes.append(
                f"状态：{'启用' if before['active'] else '停用'} → {'启用' if member['active'] else '停用'}"
            )
        if status_changed:
            action = "account.member.enable" if member["active"] else "account.member.disable"
            verb = "启用" if member["active"] else "停用"
            summary = f"{verb}成员「{member['name']}」"
        else:
            action = "account.member.update"
            summary = f"修改成员「{member['name']}」"
        if changes:
            summary = f"{summary}：{'；'.join(changes)}"
        _audit(
            db,
            request,
            action,
            summary,
            entity_id=member_id,
            detail={"changes": changes, "before": before, "after": member},
        )
    return member


class ResetPasswordPayload(BaseModel):
    # 二次确认：管理员必须重新输入自己的当前密码，防止误操作或会话被冒用
    admin_password: str = Field(min_length=1, max_length=128)
    reason: str = Field(default="", max_length=100)


@router.put("/team/{member_id}/password")
def reset_member_password(
    member_id: int,
    payload: ResetPasswordPayload,
    request: Request,
    db: Session = Depends(get_db),
) -> dict:
    """管理员发起重置：系统生成一次性临时密码并吊销成员全部会话。"""
    current = auth_service.current_user(request, db)
    if current.id == member_id:
        raise HTTPException(
            status_code=400, detail="请在右上角用户菜单中修改自己的密码"
        )
    if not auth_service.verify_password(payload.admin_password, current.password_hash):
        raise HTTPException(status_code=400, detail="管理员密码不正确，无法重置")
    user = db.get(User, member_id)
    if user is None:
        raise HTTPException(status_code=404, detail="成员不存在")
    display_name = user.display_name
    username = user.username
    temp_password, expires_at = auth_service.reset_password(db, user)
    reason = payload.reason.strip()
    summary = f"重置成员「{display_name}」的登录密码，生成一次性临时密码（24 小时内有效）"
    if reason:
        summary += f"；原因：{reason}"
    _audit(
        db,
        request,
        "account.member.reset_password",
        summary,
        entity_id=member_id,
        detail={
            "member_id": member_id,
            "username": username,
            "reason": reason,
            "expires_at": expires_at.isoformat(),
        },
    )
    return {
        "ok": True,
        "member": display_name,
        "temp_password": temp_password,
        "temp_password_expires_at": expires_at.isoformat(),
    }


class HandoverPayload(BaseModel):
    to_member_id: int
    disable: bool = False


@router.get("/team/{member_id}/handover")
def get_member_handover(
    member_id: int, request: Request, db: Session = Depends(get_db)
) -> dict:
    """交接预览：统计成员负责的案件与未完成待办。"""
    summary = ip_service.member_handover_summary(db, member_id)
    if summary is None:
        raise HTTPException(status_code=404, detail="成员不存在")
    return summary


@router.post("/team/{member_id}/handover")
def run_member_handover(
    member_id: int,
    payload: HandoverPayload,
    request: Request,
    db: Session = Depends(get_db),
) -> dict:
    """离职交接：把负责案件与未完成待办转交给接手人，可选交接后停用。"""
    if member_id == payload.to_member_id:
        raise HTTPException(status_code=400, detail="请选择其他成员作为接手人")
    current = getattr(request.state, "user", None)
    try:
        result = ip_service.handover_member(
            db,
            member_id,
            payload.to_member_id,
            disable=payload.disable,
            current_user_id=current.id if current else None,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if result is None:
        raise HTTPException(status_code=404, detail="成员不存在")
    summary = (
        f"离职交接：「{result['name']}」→「{result['to_name']}」，"
        f"转交案件 {result['asset_count']} 件、未完成待办 {result['task_count']} 项"
    )
    if result["disabled"]:
        summary += "，并停用原账号"
    _audit(
        db,
        request,
        "account.member.handover",
        summary,
        entity_id=member_id,
        detail=result,
    )
    return result


@router.delete("/team/{member_id}/sessions")
def force_logout_member(
    member_id: int, request: Request, db: Session = Depends(get_db)
) -> dict:
    """强制下线：吊销指定成员会话；操作自己时保留当前设备，仅下线其余设备。"""
    user = db.get(User, member_id)
    if user is None:
        raise HTTPException(status_code=404, detail="成员不存在")
    current = auth_service.current_user(request, db)
    is_self = current.id == member_id
    token = request.cookies.get(auth_service.COOKIE_NAME)
    if is_self:
        others = auth_service.count_active_sessions(db, member_id) - 1
        if others <= 0:
            raise HTTPException(
                status_code=400, detail="当前账号没有其他登录设备需要下线"
            )
        revoked = auth_service.revoke_all_sessions(
            db, member_id, exclude_token=token
        )
        summary = f"下线当前账号「{user.display_name}」的其他登录设备（清理 {revoked} 个会话）"
    else:
        revoked = auth_service.revoke_all_sessions(db, member_id)
        summary = f"强制下线成员「{user.display_name}」的全部登录设备（清理 {revoked} 个会话）"
    _audit(
        db,
        request,
        "account.member.force_logout",
        summary,
        entity_id=member_id,
        detail={
            "member_id": member_id,
            "username": user.username,
            "revoked": revoked,
            "self": is_self,
        },
    )
    return {"ok": True, "revoked": revoked}


@router.delete("/team/{member_id}")
def delete_member(
    member_id: int, request: Request, db: Session = Depends(get_db)
) -> dict:
    current = getattr(request.state, "user", None)
    target = db.get(User, member_id)
    target_username = target.username if target else ""
    try:
        name = ip_service.delete_team_member(
            db, member_id, current_user_id=current.id if current else None
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if name is None:
        raise HTTPException(status_code=404, detail="成员不存在")
    _audit(
        db,
        request,
        "account.member.delete",
        f"删除成员「{name}」（账号 {target_username}）",
        entity_id=member_id,
        detail={"username": target_username},
    )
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
