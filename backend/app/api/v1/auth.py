from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.logging import logger
from app.db.session import get_db
from app.services import audit_service, auth_service

router = APIRouter(prefix="/auth", tags=["auth"])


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

    try:
        token, user = auth_service.login(db, username, payload.password)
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
    return user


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
    return auth_service.user_payload(auth_service.current_user(request, db))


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
