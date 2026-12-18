"""add account security fields to users

Revision ID: 0030_account_guard
Revises: 0029_user_permissions
Create Date: 2026-12-18

说明：
- must_change_password：首次登录或管理员重置密码后强制修改密码；
- last_login_at / last_login_ip：记录最近一次成功登录的时间与来源 IP，便于成员管理页展示。
"""

import sqlalchemy as sa
from alembic import op

revision = "0030_account_guard"
down_revision = "0029_user_permissions"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    columns = {col["name"] for col in sa.inspect(bind).get_columns("users")}
    with op.batch_alter_table("users") as batch:
        if "must_change_password" not in columns:
            batch.add_column(
                sa.Column(
                    "must_change_password",
                    sa.Boolean(),
                    nullable=False,
                    server_default="0",
                )
            )
        if "last_login_at" not in columns:
            batch.add_column(sa.Column("last_login_at", sa.DateTime(), nullable=True))
        if "last_login_ip" not in columns:
            batch.add_column(
                sa.Column(
                    "last_login_ip",
                    sa.String(length=64),
                    nullable=False,
                    server_default="",
                )
            )


def downgrade() -> None:
    bind = op.get_bind()
    columns = {col["name"] for col in sa.inspect(bind).get_columns("users")}
    with op.batch_alter_table("users") as batch:
        for name in ("last_login_ip", "last_login_at", "must_change_password"):
            if name in columns:
                batch.drop_column(name)
