from datetime import datetime

from sqlalchemy import Boolean, DateTime, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class User(Base):
    """登录账号：role 为 admin（可写）或 viewer（只读）。"""

    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    username: Mapped[str] = mapped_column(String(64), nullable=False, unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(256), nullable=False)
    display_name: Mapped[str] = mapped_column(String(64), nullable=False)
    role: Mapped[str] = mapped_column(String(16), nullable=False, default="viewer", index=True)
    email: Mapped[str] = mapped_column(String(128), nullable=False, default="")
    job_title: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    business_roles: Mapped[str] = mapped_column(String(256), nullable=False, default="")
    # 操作员个性化功能权限（JSON 数组文本）；NULL 表示沿用操作员默认配置；管理员与只读用户不使用该字段
    permissions: Mapped[str | None] = mapped_column(Text, nullable=True, default=None)
    # 首次登录或管理员重置密码后需强制修改密码
    must_change_password: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="0"
    )
    # 一次性临时密码有效期；过期后必须由管理员重新生成
    temp_password_expires_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    # 钉钉企业账号绑定：unionId 与昵称，用于钉钉扫码登录
    dingtalk_union_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    dingtalk_nick: Mapped[str] = mapped_column(
        String(64), nullable=False, default="", server_default=""
    )
    # 钉钉手机号：群机器人推送提醒时用于 @负责人
    dingtalk_mobile: Mapped[str] = mapped_column(
        String(32), nullable=False, default="", server_default=""
    )
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    last_login_ip: Mapped[str] = mapped_column(
        String(64), nullable=False, default="", server_default=""
    )
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class UserSession(Base):
    """服务端会话：只存令牌哈希，令牌本体仅通过 httpOnly Cookie 下发。"""

    __tablename__ = "user_sessions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    token_hash: Mapped[str] = mapped_column(String(64), nullable=False, unique=True, index=True)
    client_ip: Mapped[str] = mapped_column(
        String(64), nullable=False, default="", server_default=""
    )
    user_agent: Mapped[str] = mapped_column(
        String(256), nullable=False, default="", server_default=""
    )
    expires_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
