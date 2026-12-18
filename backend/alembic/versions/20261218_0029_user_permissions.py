"""add permissions column to users for per-user feature permissions

Revision ID: 0029_user_permissions
Revises: 0028_progress_events
Create Date: 2026-12-18

说明：
- permissions 存普通用户个性化功能权限（JSON 数组文本）；
- NULL 表示未单独配置，沿用系统默认的普通用户开放功能。
"""

import sqlalchemy as sa
from alembic import op

revision = "0029_user_permissions"
down_revision = "0028_progress_events"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    columns = {col["name"] for col in sa.inspect(bind).get_columns("users")}
    if "permissions" not in columns:
        with op.batch_alter_table("users") as batch:
            batch.add_column(sa.Column("permissions", sa.Text(), nullable=True))


def downgrade() -> None:
    bind = op.get_bind()
    columns = {col["name"] for col in sa.inspect(bind).get_columns("users")}
    if "permissions" in columns:
        with op.batch_alter_table("users") as batch:
            batch.drop_column("permissions")
