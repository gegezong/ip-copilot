"""add operator column to activities

Revision ID: 0022_activity_operator
Revises: 0021_pending_response_stage
Create Date: 2026-12-15

说明：
- 「最近动态」需要展示并筛选操作人，为 activities 表补 operator 字段。
- 历史数据无法回填（旧记录的操作人只写在 detail 文本中），默认空字符串。
"""

import sqlalchemy as sa
from alembic import op

revision = "0022_activity_operator"
down_revision = "0021_pending_response_stage"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    columns = {col["name"] for col in sa.inspect(bind).get_columns("activities")}
    if "operator" not in columns:
        op.add_column(
            "activities",
            sa.Column("operator", sa.String(length=64), nullable=False, server_default=""),
        )


def downgrade() -> None:
    bind = op.get_bind()
    columns = {col["name"] for col in sa.inspect(bind).get_columns("activities")}
    if "operator" in columns:
        op.drop_column("activities", "operator")
