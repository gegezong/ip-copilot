from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.session import get_db
from app.services import auth_service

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


@router.post("/login")
def login(payload: LoginPayload, response: Response, db: Session = Depends(get_db)) -> dict:
    try:
        token, user = auth_service.login(db, payload.username, payload.password)
    except auth_service.AuthError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail=str(exc)
        ) from exc
    _set_cookie(response, token)
    return user


@router.post("/logout")
def logout(request: Request, response: Response, db: Session = Depends(get_db)) -> dict:
    auth_service.logout(db, request.cookies.get(auth_service.COOKIE_NAME))
    response.delete_cookie(auth_service.COOKIE_NAME, path="/")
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
    return {"ok": True}
