from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.logging import logger
from app.core.time import utcnow
from app.db.session import get_db
from app.models.auth import User
from app.services import audit_service, auth_service, dingtalk_service, permission_service

router = APIRouter(prefix="/auth", tags=["auth"])


def _with_policy(db: Session, payload: dict) -> dict:
    """为登录与当前用户响应补充细粒度策略字段。"""
    db_user = db.get(User, payload.get("id") or 0)
    if db_user is None:
        return payload
    policy = permission_service.effective_policy(db, db_user)
    return {
        **payload,
        "account_type": permission_service.account_type(db_user),
        "permission_policy": policy,
        "pages": policy["pages"],
        "case_fields": policy["case_fields"],
        "case_masked_fields": policy["case_masked_fields"],
        "case_list_limit": policy["case_list_limit"],
    }


class LoginPayload(BaseModel):
    username: str
    password: str


class ChangePasswordPayload(BaseModel):
    old_password: str
    new_password: str = Field(min_length=1, max_length=128)


def _set_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        key=auth_service.COOKIE_NAME,
        value=token,
        max_age=auth_service.SESSION_HOURS * 3600,
        httponly=True,
        samesite="lax",
        secure=not settings.is_development,
        path="/",
    )


def _audit(
    db: Session,
    request: Request,
    *,
    action: str,
    actor_name: str = "",
    actor_id: int | None = None,
    summary: str = "",
) -> None:
    audit_service.record(
        db,
        action=action,
        actor_name=actor_name,
        actor_id=actor_id,
        summary=summary,
        client_ip=audit_service.client_ip(request),
        request_id=getattr(request.state, "request_id", ""),
    )
    db.commit()


@router.post("/login")
def login(
    payload: LoginPayload, request: Request, response: Response, db: Session = Depends(get_db)
) -> dict:
    username = payload.username.strip()
    ip = audit_service.client_ip(request)
    try:
        auth_service.check_login_allowed(db, username)
    except auth_service.AuthError as exc:
        logger.warning("登录被锁定：user=%s ip=%s", username, ip)
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail=str(exc)
        ) from exc

    user_agent = request.headers.get("user-agent", "")[:256]
    try:
        token, user = auth_service.login(
            db, username, payload.password, ip, user_agent
        )
    except auth_service.AuthError as exc:
        auth_service.record_login_attempt(db, username, ip, succeeded=False)
        _audit(
            db,
            request,
            action="auth.login_failed",
            actor_name=username,
            summary=f"登录失败：{username}",
        )
        logger.warning("登录失败：user=%s ip=%s", username, ip)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail=str(exc)
        ) from exc

    auth_service.record_login_attempt(db, username, ip, succeeded=True)
    _set_cookie(response, token)
    _audit(
        db,
        request,
        action="auth.login",
        actor_name=user["display_name"],
        actor_id=user["id"],
        summary=f"登录成功：{username}",
    )
    logger.info("登录成功：user=%s ip=%s", username, ip)
    return _with_policy(db, user)


@router.post("/logout")
def logout(request: Request, response: Response, db: Session = Depends(get_db)) -> dict:
    user = auth_service.optional_user(request, db)
    auth_service.logout(db, request.cookies.get(auth_service.COOKIE_NAME))
    response.delete_cookie(auth_service.COOKIE_NAME, path="/")
    if user is not None:
        _audit(
            db,
            request,
            action="auth.logout",
            actor_name=user.display_name,
            actor_id=user.id,
            summary=f"退出登录：{user.username}",
        )
    return {"ok": True}


@router.get("/me")
def me(request: Request, db: Session = Depends(get_db)) -> dict:
    return _with_policy(db, auth_service.user_payload(auth_service.current_user(request, db), db))


@router.post("/change-password")
def change_password(
    payload: ChangePasswordPayload, request: Request, db: Session = Depends(get_db)
) -> dict:
    """修改当前登录用户的密码；当前会话保持有效，其余会话全部吊销。"""
    user = auth_service.current_user(request, db)
    token = request.cookies.get(auth_service.COOKIE_NAME)
    try:
        auth_service.change_password(db, user, payload.old_password, payload.new_password, token)
    except auth_service.AuthError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    _audit(
        db,
        request,
        action="auth.change_password",
        actor_name=user.display_name,
        actor_id=user.id,
        summary=f"修改密码：{user.username}",
    )
    logger.info("修改密码：user=%s", user.username)
    return {"ok": True}


# ---------- 登录设备与会话管理 ----------


@router.get("/sessions")
def my_sessions(request: Request, db: Session = Depends(get_db)) -> dict:
    """当前登录用户的设备会话列表。"""
    user = auth_service.current_user(request, db)
    token = request.cookies.get(auth_service.COOKIE_NAME)
    return {"items": auth_service.list_user_sessions(db, user, token)}


@router.delete("/sessions/{session_id}")
def revoke_my_session(
    session_id: int, request: Request, db: Session = Depends(get_db)
) -> dict:
    """下线当前用户的其他设备。"""
    user = auth_service.current_user(request, db)
    token = request.cookies.get(auth_service.COOKIE_NAME)
    try:
        removed = auth_service.revoke_user_session(db, user, session_id, token)
    except auth_service.AuthError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    if not removed:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="会话不存在或已下线")
    _audit(
        db,
        request,
        action="auth.session.revoke",
        actor_name=user.display_name,
        actor_id=user.id,
        summary=f"下线其他登录设备：{user.username}",
    )
    return {"ok": True}


# ---------- 钉钉扫码登录（OAuth2） ----------


def _frontend_origin() -> str:
    origins = settings.cors_origin_list
    return origins[0].rstrip("/") if origins else ""


def _dingtalk_redirect(path: str) -> RedirectResponse:
    return RedirectResponse(
        url=f"{_frontend_origin()}{path}", status_code=status.HTTP_302_FOUND
    )


@router.get("/providers")
def auth_providers() -> dict:
    """登录页可见的第三方登录方式；未配置时不展示入口。"""
    return {"dingtalk": dingtalk_service.is_enabled()}


@router.get("/dingtalk/login-url")
def dingtalk_login_url(redirect: str = "/dashboard") -> dict:
    if not dingtalk_service.is_enabled():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="尚未配置钉钉扫码登录"
        )
    state = dingtalk_service.build_state(
        "login", redirect=dingtalk_service.sanitize_redirect(redirect)
    )
    return {"url": dingtalk_service.build_authorize_url(state)}


@router.get("/dingtalk/bind-url")
def dingtalk_bind_url(request: Request, db: Session = Depends(get_db)) -> dict:
    user = auth_service.current_user(request, db)
    if not dingtalk_service.is_enabled():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="尚未配置钉钉扫码登录"
        )
    state = dingtalk_service.build_state("bind", user_id=user.id)
    return {"url": dingtalk_service.build_authorize_url(state)}


@router.delete("/dingtalk/bind")
def dingtalk_unbind(request: Request, db: Session = Depends(get_db)) -> dict:
    user = auth_service.current_user(request, db)
    user.dingtalk_union_id = None
    user.dingtalk_nick = ""
    db.commit()
    _audit(
        db,
        request,
        action="account.dingtalk.unbind",
        actor_name=user.display_name,
        actor_id=user.id,
        summary=f"解绑钉钉账号：{user.username}",
    )
    return {"ok": True}


@router.get("/dingtalk/callback")
def dingtalk_callback(
    request: Request,
    code: str = "",
    state: str = "",
    error: str = "",
    db: Session = Depends(get_db),
) -> RedirectResponse:
    """钉钉 OAuth 回调：换取 unionId → 绑定或建立登录会话。"""
    try:
        payload = dingtalk_service.parse_state(state)
    except auth_service.AuthError:
        return _dingtalk_redirect("/login?dingtalk=error")
    if error or not code.strip():
        return _dingtalk_redirect("/login?dingtalk=denied")
    try:
        access_token = dingtalk_service.exchange_code(code.strip())
        info = dingtalk_service.fetch_user(access_token)
    except Exception as exc:  # noqa: BLE001 - 外部接口异常统一转登录失败提示
        logger.warning("钉钉扫码登录失败：%s", exc)
        return _dingtalk_redirect("/login?dingtalk=error")
    union_id = (info.get("union_id") or "").strip()
    if not union_id:
        return _dingtalk_redirect("/login?dingtalk=error")
    nick = (info.get("nick") or "").strip()[:64]
    action = payload.get("a")

    if action == "bind":
        uid = payload.get("u")
        user = db.get(User, int(uid)) if uid else None
        if user is None or not user.active:
            return _dingtalk_redirect("/login?dingtalk=error")
        conflict = db.scalar(
            select(User).where(
                User.dingtalk_union_id == union_id, User.id != user.id
            )
        )
        if conflict is not None:
            return _dingtalk_redirect("/dashboard?dingtalk=bind_conflict")
        user.dingtalk_union_id = union_id
        user.dingtalk_nick = nick
        db.commit()
        _audit(
            db,
            request,
            action="account.dingtalk.bind",
            actor_name=user.display_name,
            actor_id=user.id,
            summary=f"绑定钉钉账号：{user.username}（{nick or union_id[:8]}）",
        )
        return _dingtalk_redirect("/dashboard?dingtalk=bound")

    if action != "login":
        return _dingtalk_redirect("/login?dingtalk=error")
    user = db.scalar(select(User).where(User.dingtalk_union_id == union_id))
    if user is None:
        return _dingtalk_redirect("/login?dingtalk=unbound")
    if not user.active:
        return _dingtalk_redirect("/login?dingtalk=disabled")

    ip = audit_service.client_ip(request)
    user_agent = request.headers.get("user-agent", "")[:256]
    # 钉钉已证明本人身份：清除管理员重置留下的强制改密标记，避免不知道临时密码时被卡住
    if user.must_change_password:
        user.must_change_password = False
        user.temp_password_expires_at = None
    user.last_login_at = utcnow()
    if ip:
        user.last_login_ip = ip[:64]
    token = auth_service.create_session(
        db, user, client_ip=ip, user_agent=user_agent
    )
    auth_service.record_login_attempt(db, user.username, ip, succeeded=True)
    _audit(
        db,
        request,
        action="auth.login",
        actor_name=user.display_name,
        actor_id=user.id,
        summary=f"钉钉扫码登录成功：{user.username}",
    )
    logger.info("钉钉扫码登录成功：user=%s ip=%s", user.username, ip)
    response = _dingtalk_redirect(
        dingtalk_service.sanitize_redirect(payload.get("r") or "/dashboard")
    )
    _set_cookie(response, token)
    return response
