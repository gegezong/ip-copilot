from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.auth import User
from app.schemas.ip import TeamMemberCreate, TeamMemberUpdate
from app.services import audit_service, auth_service, ip_service, permission_service

router = APIRouter(tags=["team"])


def _account_type_label(role: str) -> str:
    if role == "admin":
        return "管理员"
    if role == "operator":
        return "操作员"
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
    """团队总览；页面访问权限由统一鉴权中间件按页面策略校验。"""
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
        f"新增成员「{member['name']}」（账号 {member['username']}，账户类型：{_account_type_label(member['account_type'])}）",
        entity_id=member["id"],
        detail={"username": member["username"], "account_type": member["account_type"]},
    )
    return member


@router.post("/team/invite", status_code=status.HTTP_201_CREATED)
def invite_member(
    payload: TeamMemberCreate, request: Request, db: Session = Depends(get_db)
) -> dict:
    """兼容旧调用：与 POST /team 行为一致。"""
    return create_member(payload, request, db)


class PermissionDefaultsPayload(BaseModel):
    features: list[str] | None = None
    pages: list[str] | None = None
    case_fields: list[str] | None = None
    case_masked_fields: list[str] | None = None
    case_list_limit: int | None = None
    policy: dict | None = None


class MemberPermissionsPayload(BaseModel):
    mode: str = Field(pattern="^(default|custom)$")
    features: list[str] | None = None
    pages: list[str] | None = None
    case_fields: list[str] | None = None
    case_masked_fields: list[str] | None = None
    case_list_limit: int | None = None
    policy: dict | None = None


class PermissionTemplatePayload(BaseModel):
    name: str = Field(min_length=1, max_length=32)
    desc: str = Field(default="", max_length=120)
    features: list[str] = Field(default_factory=list)
    pages: list[str] | None = None
    case_fields: list[str] = Field(default_factory=list)
    case_masked_fields: list[str] = Field(default_factory=list)
    case_list_limit: int = 0


def _merge_policy_payload(payload: PermissionDefaultsPayload | MemberPermissionsPayload) -> dict:
    data = dict(payload.policy or {})
    for key in ("features", "pages", "case_fields", "case_masked_fields", "case_list_limit"):
        value = getattr(payload, key, None)
        if value is not None:
            data[key] = value
    return data


@router.put("/team/permission-defaults")
def update_permission_defaults(
    payload: PermissionDefaultsPayload,
    request: Request,
    db: Session = Depends(get_db),
) -> dict:
    """设置操作员通用的默认页面、功能与案件字段策略。"""
    data = _merge_policy_payload(payload)
    before = {
        "features": permission_service.get_default_permissions(db),
        "pages": permission_service.get_default_pages(db),
        "case_fields": permission_service.get_default_case_fields(db),
        "case_masked_fields": permission_service.get_default_masked_fields(db),
        "case_list_limit": permission_service.get_default_list_limit(db),
    }
    try:
        features = (
            permission_service.update_default_permissions(db, data["features"])
            if "features" in data
            else before["features"]
        )
        pages = (
            permission_service.update_default_pages(db, data["pages"])
            if "pages" in data
            else before["pages"]
        )
        case_fields = (
            permission_service.update_default_case_fields(db, data["case_fields"])
            if "case_fields" in data
            else before["case_fields"]
        )
        masked = (
            permission_service.update_default_masked_fields(db, data["case_masked_fields"])
            if "case_masked_fields" in data
            else permission_service.get_default_masked_fields(db)
        )
        limit = (
            permission_service.update_default_list_limit(db, data["case_list_limit"])
            if "case_list_limit" in data
            else before["case_list_limit"]
        )
    except permission_service.PermissionConfigError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    after = {
        "features": features,
        "pages": pages,
        "case_fields": case_fields,
        "case_masked_fields": masked,
        "case_list_limit": limit,
    }
    _audit(
        db,
        request,
        "account.permission.defaults",
        f"更新操作员默认策略（页面 {len(pages)} 项、功能 {len(features)} 项、案件字段 {len(case_fields)} 项）",
        detail={"before": before, "after": after},
    )
    return after


@router.post("/team/permission-templates", status_code=status.HTTP_201_CREATED)
def create_permission_template(
    payload: PermissionTemplatePayload,
    request: Request,
    db: Session = Depends(get_db),
) -> dict:
    """新增权限模板，便于在默认策略或指定成员权限时一键套用。"""
    try:
        template = permission_service.create_template(db, payload.model_dump())
    except permission_service.PermissionConfigError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    _audit(
        db,
        request,
        "account.template.create",
        f"新增权限模板「{template['name']}」（功能 {len(template['features'])} 项、页面 {len(template['pages'])} 项）",
        entity_id=template["id"],
        detail=template,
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
            db, template_id, payload.model_dump()
        )
    except permission_service.PermissionConfigError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if template is None:
        raise HTTPException(status_code=404, detail="权限模板不存在")
    _audit(
        db,
        request,
        "account.template.update",
        f"修改权限模板「{template['name']}」",
        entity_id=template["id"],
        detail=template,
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
    """管理员为指定非管理员成员设置页面 / 功能 / 案件字段策略。"""
    user = db.get(User, member_id)
    if user is None:
        raise HTTPException(status_code=404, detail="成员不存在")
    display_name = user.display_name
    before = permission_service.user_permission_payload(db, user)
    data = _merge_policy_payload(payload)
    try:
        info = permission_service.update_user_permissions(
            db, user, payload.mode, data.get("features"), data
        )
    except permission_service.PermissionConfigError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    policy = info["policy"]
    if info["mode"] == "default":
        summary = f"更新成员「{display_name}」权限：沿用账户类型默认策略"
    else:
        summary = (
            f"更新成员「{display_name}」权限：单独指定 "
            f"页面 {len(policy['pages'])} 项、功能 {len(policy['features'])} 项、"
            f"案件字段 {len(policy['case_fields'])} 项"
        )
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
            "before_policy": before["policy"],
            "mode": info["mode"],
            "policy": policy,
        },
    )
    return {"ok": True, "member_id": user.id, **info}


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
            "account_type": before_user.role,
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
        if before["account_type"] != member["account_type"]:
            changes.append(
                f"账户类型：{_account_type_label(before['account_type'])} → {_account_type_label(member['account_type'])}"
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
