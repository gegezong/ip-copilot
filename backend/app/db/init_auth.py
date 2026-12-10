"""建登录相关表并初始化真实人员账号（可重复执行）。

人员管理页与登录账号共用本表，避免两套脱节的数据。
用法：python -m app.db.init_auth

密码安全约定：
- 密码一律不硬编码。首次创建账号时按优先级取值：
  1) 环境变量（IPC_ADMIN_PASSWORD / IPC_VIEWER_PASSWORD_<用户名>）；
  2) 随机生成强密码并打印到控制台（仅创建时打印一次）。
- 已存在的账号不会回写密码；修改密码请使用系统内的修改密码功能。
"""

import os
import secrets

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.base import Base
from app.db.session import SessionLocal, engine
from app.models.auth import User, UserSession
from app.services.auth_service import hash_password

# 真实人员账号：1 名管理员 + 若干只读用户。
# 业务角色取自案件负责人真实数据；密码全部来自环境变量或随机生成。
ACCOUNTS = [
    {
        "username": "admin",
        "display_name": "管理员",
        "role": "admin",
        "email": "admin@ip-copilot.local",
        "job_title": "工作台管理员",
        "business_roles": "工作台管理员",
    },
    {
        "username": "chensiyuan",
        "display_name": "陈思远",
        "role": "viewer",
        "email": "siyuan.chen@example.com",
        "job_title": "专利代理师",
        "business_roles": "专利代理师",
    },
    {
        "username": "linyue",
        "display_name": "林悦",
        "role": "viewer",
        "email": "yue.lin@example.com",
        "job_title": "专利代理师",
        "business_roles": "专利代理师",
    },
    {
        "username": "zhouning",
        "display_name": "周宁",
        "role": "viewer",
        "email": "ning.zhou@example.com",
        "job_title": "审核专员",
        "business_roles": "审核专员",
    },
    {
        "username": "xuzhixing",
        "display_name": "许知行",
        "role": "viewer",
        "email": "zhixing.xu@example.com",
        "job_title": "流程专员",
        "business_roles": "流程专员",
    },
    {
        "username": "shenjia",
        "display_name": "沈嘉",
        "role": "viewer",
        "email": "jia.shen@example.com",
        "job_title": "文档专员",
        "business_roles": "文档专员",
    },
]


def _resolve_initial_password(username: str) -> str:
    """密码来源：环境变量优先，否则随机生成（由调用方打印留痕）。"""
    upper = username.upper()
    for key in (f"IPC_PASSWORD_{upper}", f"IPC_DEMO_{upper}_PASSWORD"):
        value = os.environ.get(key, "").strip()
        if value:
            return value
    return secrets.token_urlsafe(12)


def init(session: Session) -> list[tuple[str, str]]:
    """初始化账号，返回本次新创建的 (用户名, 初始密码) 列表。"""
    created: list[tuple[str, str]] = []
    for account in ACCOUNTS:
        username = account["username"]
        existing = session.scalar(select(User).where(User.username == username))
        if existing:
            existing.display_name = account["display_name"]
            existing.role = account["role"]
            existing.email = account["email"]
            existing.job_title = account["job_title"]
            existing.business_roles = account["business_roles"]
            existing.active = True
            continue
        password = _resolve_initial_password(username)
        session.add(
            User(
                username=username,
                display_name=account["display_name"],
                role=account["role"],
                email=account["email"],
                job_title=account["job_title"],
                business_roles=account["business_roles"],
                password_hash=hash_password(password),
                active=True,
            )
        )
        created.append((username, password))
    session.commit()
    return created


def main() -> None:
    Base.metadata.create_all(bind=engine, tables=[User.__table__, UserSession.__table__])
    # 兼容已有库：补齐后加的列
    with engine.begin() as conn:
        cols = {row[1] for row in conn.exec_driver_sql("PRAGMA table_info(users)").fetchall()}
        for name, ddl in (
            ("email", "TEXT NOT NULL DEFAULT ''"),
            ("job_title", "TEXT NOT NULL DEFAULT ''"),
            ("business_roles", "TEXT NOT NULL DEFAULT ''"),
        ):
            if name not in cols:
                conn.exec_driver_sql(f"ALTER TABLE users ADD COLUMN {name} {ddl}")
    with SessionLocal() as session:
        created = init(session)
    print("登录账号已初始化：" + " / ".join(a["username"] for a in ACCOUNTS))
    if created:
        print("以下账号为首次创建，初始密码仅显示一次，请立即登录修改：")
        for username, password in created:
            print(f"  {username}: {password}")


if __name__ == "__main__":
    main()
