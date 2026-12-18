"""add enterprise account fields: temp password expiry, dingtalk binding, session device info

Revision ID: 0031_account_enterprise
Revises: 0030_account_guard
Create Date: 2026-12-18

说明：
- users.temp_password_expires_at：一次性临时密码有效期，过期后登录被拒绝；
- users.dingtalk_union_id / dingtalk_nick：钉钉企业账号绑定信息（扫码登录）；
- user_sessions.client_ip / user_agent：登录设备信息，用于会话列表展示与强制下线。
"""

import sqlalchemy as sa
from alembic import op

revision = "0031_account_enterprise"
down_revision = "0030_account_guard"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    user_columns = {col["name"] for col in sa.inspect(bind).get_columns("users")}
    with op.batch_alter_table("users") as batch:
        if "temp_password_expires_at" not in user_columns:
            batch.add_column(
                sa.Column("temp_password_expires_at", sa.DateTime(), nullable=True)
            )
        if "dingtalk_union_id" not in user_columns:
            batch.add_column(
                sa.Column("dingtalk_union_id", sa.String(length=64), nullable=True)
            )
            batch.create_index(
                "ix_users_dingtalk_union_id", ["dingtalk_union_id"], unique=False
            )
        if "dingtalk_nick" not in user_columns:
            batch.add_column(
                sa.Column(
                    "dingtalk_nick",
                    sa.String(length=64),
                    nullable=False,
                    server_default="",
                )
            )

    session_columns = {
        col["name"] for col in sa.inspect(bind).get_columns("user_sessions")
    }
    with op.batch_alter_table("user_sessions") as batch:
        if "client_ip" not in session_columns:
            batch.add_column(
                sa.Column(
                    "client_ip",
                    sa.String(length=64),
                    nullable=False,
                    server_default="",
                )
            )
        if "user_agent" not in session_columns:
            batch.add_column(
                sa.Column(
                    "user_agent",
                    sa.String(length=256),
                    nullable=False,
                    server_default="",
                )
            )


def downgrade() -> None:
    bind = op.get_bind()
    session_columns = {
        col["name"] for col in sa.inspect(bind).get_columns("user_sessions")
    }
    with op.batch_alter_table("user_sessions") as batch:
        for name in ("user_agent", "client_ip"):
            if name in session_columns:
                batch.drop_column(name)

    user_columns = {col["name"] for col in sa.inspect(bind).get_columns("users")}
    with op.batch_alter_table("users") as batch:
        if "dingtalk_union_id" in user_columns:
            batch.drop_index("ix_users_dingtalk_union_id")
            batch.drop_column("dingtalk_union_id")
        for name in ("dingtalk_nick", "temp_password_expires_at"):
            if name in user_columns:
                batch.drop_column(name)
