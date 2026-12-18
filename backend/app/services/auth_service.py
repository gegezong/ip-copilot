"""认证服务：密码哈希、服务端会话与当前用户解析。

安全约定：
- 密码用 PBKDF2-HMAC-SHA256 加盐哈希，绝不存明文。
- 会话令牌为高熵随机串，数据库只存 SHA-256 哈希；令牌本体只经 httpOnly Cookie 传输。
- 令牌不写入 localStorage，不出现在 URL 查询参数中。
"""

import hashlib
import hmac
import math
import re
import secrets
from datetime import datetime, timedelta

from fastapi import HTTPException, Request, status
from sqlalchemy import delete, func, select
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
# 一次性临时密码有效期（小时）
TEMP_PASSWORD_HOURS = 24
# 常见弱密码黑名单（小写比较）
_WEAK_PASSWORDS = {
    "12345678",
    "123456789",
    "1234567890",
    "password",
    "password1",
    "password123",
    "qwerty123",
    "abc12345",
    "11111111",
    "88888888",
    "admin123",
    "admin1234",
    "iloveyou",
}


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
    if not re.search(r"[A-Za-z]", password) or not re.search(r"\d", password):
        return "新密码需同时包含字母和数字"
    if password.lower() in _WEAK_PASSWORDS:
        return "密码过于简单，请更换更复杂的密码"
    return None


def generate_temp_password(length: int = 12) -> str:
    """生成满足强度要求的一次性临时密码（大小写字母 + 数字 + 符号）。"""
    upper = "ABCDEFGHJKLMNPQRSTUVWXYZ"
    lower = "abcdefghijkmnpqrstuvwxyz"
    digits = "23456789"
    symbols = "!@#$%&*"
    pool = upper + lower + digits + symbols
    chars = [
        secrets.choice(upper),
        secrets.choice(lower),
        secrets.choice(digits),
        secrets.choice(symbols),
    ]
    chars += [secrets.choice(pool) for _ in range(max(0, length - len(chars)))]
    # Fisher-Yates 洗牌，避免固定位置暴露字符类别
    for index in range(len(chars) - 1, 0, -1):
        swap = secrets.randbelow(index + 1)
        chars[index], chars[swap] = chars[swap], chars[index]
    return "".join(chars)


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


def login(
    session: Session,
    username: str,
    password: str,
    client_ip: str = "",
    user_agent: str = "",
) -> tuple[str, dict]:
    """校验账号密码并创建服务端会话，返回 (令牌本体, 用户信息)。"""
    user = session.scalar(select(User).where(User.username == username.strip()))
    if user is None or not user.active or not verify_password(password, user.password_hash):
        raise AuthError("账号或密码不正确")
    # 一次性临时密码过期后禁止登录，需管理员重新生成
    if (
        user.must_change_password
        and user.temp_password_expires_at is not None
        and user.temp_password_expires_at.replace(tzinfo=None) < utcnow()
    ):
        raise AuthError("临时密码已过期，请联系管理员重新生成")
    previous_login_at = user.last_login_at
    previous_login_ip = user.last_login_ip or ""
    # 记录最近登录信息（随 create_session 的 commit 一并持久化）
    user.last_login_at = utcnow()
    if client_ip:
        user.last_login_ip = client_ip[:64]
    payload = user_payload(user, session)
    payload["previous_login_at"] = (
        previous_login_at.isoformat() if previous_login_at else None
    )
    payload["previous_login_ip"] = previous_login_ip
    return (
        create_session(
            session, user, client_ip=client_ip, user_agent=user_agent
        ),
        payload,
    )


def create_session(
    session: Session, user: User, client_ip: str = "", user_agent: str = ""
) -> str:
    token = secrets.token_urlsafe(32)
    session.add(
        UserSession(
            user_id=user.id,
            token_hash=_token_hash(token),
            client_ip=(client_ip or "")[:64],
            user_agent=(user_agent or "")[:256],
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
    user.must_change_password = False
    user.temp_password_expires_at = None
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


def reset_password(session: Session, user: User) -> tuple[str, "datetime"]:
    """管理员发起重置：系统生成一次性临时密码并吊销全部会话。

    返回 (临时密码明文, 过期时间)；明文仅在本次响应中返回一次，服务端只存哈希。
    """
    temp_password = generate_temp_password()
    expires_at = utcnow() + timedelta(hours=TEMP_PASSWORD_HOURS)
    user.password_hash = hash_password(temp_password)
    user.must_change_password = True
    user.temp_password_expires_at = expires_at
    session.execute(delete(UserSession).where(UserSession.user_id == user.id))
    session.commit()
    return temp_password, expires_at


def list_user_sessions(
    session: Session, user: User, current_token: str | None = None
) -> list[dict]:
    """列出当前用户的全部会话（含设备信息与当前设备标记）。"""
    current_hash = _token_hash(current_token) if current_token else ""
    now = utcnow()
    rows = session.scalars(
        select(UserSession)
        .where(UserSession.user_id == user.id)
        .order_by(UserSession.created_at.desc(), UserSession.id.desc())
    ).all()
    return [
        {
            "id": row.id,
            "created_at": row.created_at.isoformat() if row.created_at else None,
            "expires_at": row.expires_at.isoformat() if row.expires_at else None,
            "client_ip": row.client_ip or "",
            "user_agent": row.user_agent or "",
            "current": row.token_hash == current_hash,
            "active": row.expires_at.replace(tzinfo=None) >= now,
        }
        for row in rows
    ]


def revoke_user_session(
    session: Session, user: User, session_id: int, current_token: str | None = None
) -> bool:
    """下线当前用户的指定设备；当前设备请走退出登录。"""
    row = session.get(UserSession, session_id)
    if row is None or row.user_id != user.id:
        return False
    if current_token and row.token_hash == _token_hash(current_token):
        raise AuthError("当前设备请在右上角选择退出登录")
    session.delete(row)
    session.commit()
    return True


def revoke_all_sessions(
    session: Session, user_id: int, exclude_token: str | None = None
) -> int:
    """吊销指定用户的全部会话，可选保留指定令牌（当前设备）对应的会话。"""
    stmt = delete(UserSession).where(UserSession.user_id == user_id)
    if exclude_token:
        stmt = stmt.where(UserSession.token_hash != _token_hash(exclude_token))
    result = session.execute(stmt)
    session.commit()
    return result.rowcount or 0


def count_active_sessions(session: Session, user_id: int) -> int:
    now = utcnow()
    return (
        session.scalar(
            select(func.count())
            .select_from(UserSession)
            .where(
                UserSession.user_id == user_id,
                UserSession.expires_at >= now,
            )
        )
        or 0
    )


def user_payload(user: User, session: Session) -> dict:
    """登录态用户信息，含生效功能权限（管理员固定为全部功能）。"""
    from app.services import permission_service

    info = permission_service.user_permission_payload(session, user)
    return {
        "id": user.id,
        "username": user.username,
        "display_name": user.display_name,
        "role": user.role,
        "is_admin": user.role == "admin",
        "permissions": info["effective"],
        "permission_mode": info["mode"],
        "must_change_password": bool(user.must_change_password),
        "last_login_at": user.last_login_at.isoformat() if user.last_login_at else None,
        "last_login_ip": user.last_login_ip or "",
        "dingtalk_bound": bool(user.dingtalk_union_id),
        "dingtalk_nick": user.dingtalk_nick or "",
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
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="该操作仅管理员可执行")
    return user


def require_admin_or_auditor(request: Request, session: Session) -> User:
    """人员管理与审计查询：管理员与只读审计员可读，写操作仍仅管理员。"""
    user = current_user(request, session)
    if user.role not in ("admin", "auditor"):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="该操作仅管理员或只读审计员可执行")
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
