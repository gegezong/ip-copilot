"""add overdue handling columns to ip_assets

Revision ID: 0023_overdue_handling
Revises: 0022_activity_operator
Create Date: 2026-12-15

说明：
- 逾期处理闭环：记录最近一次「逾期处理」的动作、原因、处理人与时间。
- 历史案件默认空值（视为未处理，按原截止日判断是否逾期）。
"""

import sqlalchemy as sa
from alembic import op

revision = "0023_overdue_handling"
down_revision = "0022_activity_operator"
branch_labels = None
depends_on = None


def _columns() -> set[str]:
    bind = op.get_bind()
    return {col["name"] for col in sa.inspect(bind).get_columns("ip_assets")}


def upgrade() -> None:
    columns = _columns()
    if "overdue_action" not in columns:
        op.add_column(
            "ip_assets",
            sa.Column("overdue_action", sa.String(length=16), nullable=False, server_default=""),
        )
    if "overdue_note" not in columns:
        op.add_column(
            "ip_assets",
            sa.Column("overdue_note", sa.String(length=256), nullable=False, server_default=""),
        )
    if "overdue_handled_at" not in columns:
        op.add_column(
            "ip_assets",
            sa.Column("overdue_handled_at", sa.DateTime(), nullable=True),
        )
    if "overdue_handled_by" not in columns:
        op.add_column(
            "ip_assets",
            sa.Column("overdue_handled_by", sa.String(length=64), nullable=False, server_default=""),
        )


def downgrade() -> None:
    columns = _columns()
    for name in ("overdue_handled_by", "overdue_handled_at", "overdue_note", "overdue_action"):
        if name in columns:
            op.drop_column("ip_assets", name)
