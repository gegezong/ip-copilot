"""认证服务：密码哈希、服务端会话与当前用户解析。

安全约定：
- 密码用 PBKDF2-HMAC-SHA256 加盐哈希，绝不存明文。
- 会话令牌为高熵随机串，数据库只存 SHA-256 哈希；令牌本体只经 httpOnly Cookie 传输。
- 令牌不写入 localStorage，不出现在 URL 查询参数中。
"""

import hashlib
import hmac
import math
import secrets
from datetime import timedelta

from fastapi import HTTPException, Request, status
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.time import utcnow
from app.models.audit import LoginAttempt
from app.models.auth import User, UserSession

COOKIE_NAME = "ipc_session"
SESSION_HOURS = settings.session_hours
_PBKDF2_ROUNDS = 200_000
MIN_PASSWORD_LENGTH = 8
_ATTEMPT_KEEP_DAYS = 30


class AuthError(Exception):
    """认证相关业务错误，路由层负责转成规范响应。"""


def validate_new_password(password: str) -> str | None:
    """校验新密码强度，返回错误提示；通过时返回 None。"""
    if len(password) < MIN_PASSWORD_LENGTH:
        return f"新密码长度至少 {MIN_PASSWORD_LENGTH} 位"
    if len(password.encode("utf-8")) > 128:
        return "新密码过长"
    if password.strip() != password:
        return "密码首尾不能包含空白字符"
    return None


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, _PBKDF2_ROUNDS)
    return f"pbkdf2_sha256${_PBKDF2_ROUNDS}${salt.hex()}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        algorithm, rounds, salt_hex, digest_hex = stored.split("$")
        if algorithm != "pbkdf2_sha256":
            return False
        digest = hashlib.pbkdf2_hmac(
            "sha256", password.encode("utf-8"), bytes.fromhex(salt_hex), int(rounds)
        )
        return hmac.compare_digest(digest.hex(), digest_hex)
    except (ValueError, TypeError):
        return False


def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def login(session: Session, username: str, password: str) -> tuple[str, dict]:
    """校验账号密码并创建服务端会话，返回 (令牌本体, 用户信息)。"""
    user = session.scalar(select(User).where(User.username == username.strip()))
    if user is None or not user.active or not verify_password(password, user.password_hash):
        raise AuthError("账号或密码不正确")
    return create_session(session, user), user_payload(user)


def create_session(session: Session, user: User) -> str:
    token = secrets.token_urlsafe(32)
    session.add(
        UserSession(
            user_id=user.id,
            token_hash=_token_hash(token),
            expires_at=utcnow() + timedelta(hours=SESSION_HOURS),
        )
    )
    session.commit()
    return token


def logout(session: Session, token: str | None) -> None:
    if not token:
        return
    session.execute(delete(UserSession).where(UserSession.token_hash == _token_hash(token)))
    session.commit()


def change_password(
    session: Session, user: User, old_password: str, new_password: str, current_token: str | None
) -> None:
    """修改当前登录用户密码：验证旧密码，保留当前会话，吊销其它会话。"""
    if not verify_password(old_password, user.password_hash):
        raise AuthError("旧密码不正确")
    if verify_password(new_password, user.password_hash):
        raise AuthError("新密码不能与当前密码相同")
    problem = validate_new_password(new_password)
    if problem:
        raise AuthError(problem)
    user.password_hash = hash_password(new_password)
    # 吊销除当前会话外的所有会话，防止旧会话残留
    if current_token:
        current_hash = _token_hash(current_token)
        session.execute(
            delete(UserSession).where(
                UserSession.user_id == user.id,
                UserSession.token_hash != current_hash,
            )
        )
    else:
        session.execute(delete(UserSession).where(UserSession.user_id == user.id))
    session.commit()


def reset_password(session: Session, user: User, new_password: str) -> None:
    """管理员重置成员密码：吊销该成员全部会话，强制重新登录。"""
    problem = validate_new_password(new_password)
    if problem:
        raise AuthError(problem)
    if verify_password(new_password, user.password_hash):
        raise AuthError("新密码与当前密码相同，无需重置")
    user.password_hash = hash_password(new_password)
    session.execute(delete(UserSession).where(UserSession.user_id == user.id))
    session.commit()


def user_payload(user: User) -> dict:
    return {
        "id": user.id,
        "username": user.username,
        "display_name": user.display_name,
        "role": user.role,
        "is_admin": user.role == "admin",
    }


def current_user(request: Request, session: Session) -> User:
    """从 httpOnly Cookie 解析会话，返回登录用户；未登录或过期抛 401。"""
    token = request.cookies.get(COOKIE_NAME, "")
    if not token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="请先登录")
    token_hash = _token_hash(token)
    record = session.scalar(select(UserSession).where(UserSession.token_hash == token_hash))
    if record is None or record.expires_at.replace(tzinfo=None) < utcnow():
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="登录已过期，请重新登录")
    user = session.get(User, record.user_id)
    if user is None or not user.active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="账号已停用")
    return user


def require_admin(request: Request, session: Session) -> User:
    """写操作校验：仅管理员可执行。"""
    user = current_user(request, session)
    if user.role != "admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="只读账号无权执行此操作")
    return user


def optional_user(request: Request, session: Session) -> User | None:
    """不强制登录的场景（如会话探测）使用。"""
    try:
        return current_user(request, session)
    except HTTPException:
        return None


# ---------- 登录风控 ----------


def check_login_allowed(session: Session, username: str) -> None:
    """窗口内失败次数达到上限则临时锁定该账号，抛出带剩余分钟数的提示。"""
    since = utcnow() - timedelta(minutes=settings.login_window_minutes)
    failures = session.scalars(
        select(LoginAttempt)
        .where(
            LoginAttempt.username == username,
            LoginAttempt.succeeded.is_(False),
            LoginAttempt.created_at >= since,
        )
        .order_by(LoginAttempt.created_at.asc())
    ).all()
    if len(failures) < settings.login_max_failures:
        return
    unlock_at = failures[0].created_at + timedelta(minutes=settings.login_lock_minutes)
    remaining = (unlock_at - utcnow()).total_seconds()
    if remaining <= 0:
        return
    minutes = max(1, math.ceil(remaining / 60))
    raise AuthError(f"密码错误次数过多，请 {minutes} 分钟后重试")


def record_login_attempt(
    session: Session, username: str, client_ip: str, succeeded: bool
) -> None:
    """记录一次登录尝试；成功后清空该账号的历史失败，避免残留计数误锁定。"""
    session.add(
        LoginAttempt(username=username, client_ip=client_ip, succeeded=succeeded)
    )
    if succeeded:
        session.execute(
            delete(LoginAttempt).where(
                LoginAttempt.username == username,
                LoginAttempt.succeeded.is_(False),
            )
        )
    # 顺带清理过期记录，避免表无限增长
    session.execute(
        delete(LoginAttempt).where(
            LoginAttempt.created_at < utcnow() - timedelta(days=_ATTEMPT_KEEP_DAYS)
        )
    )
    session.commit()
