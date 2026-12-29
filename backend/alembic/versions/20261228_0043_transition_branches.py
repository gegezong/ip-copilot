"""asset_transitions add branch/extra/materials for branch-aware advancement

Revision ID: 0043_transition_branches
Revises: 0042_lifecycle_event_ledger
Create Date: 2026-12-28

说明：
- branch：本次推进走的分支定义 key（与系统设置「流程分支」对应）；
- extra：分支表单字段值 JSON；
- materials：分支材料清单勾选/上传结果 JSON。
"""

import sqlalchemy as sa
from alembic import op

revision = "0043_transition_branches"
down_revision = "0042_lifecycle_event_ledger"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    columns = {
        col["name"] for col in sa.inspect(bind).get_columns("asset_transitions")
    }
    with op.batch_alter_table("asset_transitions") as batch:
        if "branch" not in columns:
            batch.add_column(
                sa.Column("branch", sa.String(length=64), nullable=False, server_default="")
            )
        if "extra" not in columns:
            batch.add_column(
                sa.Column("extra", sa.Text(), nullable=False, server_default="")
            )
        if "materials" not in columns:
            batch.add_column(
                sa.Column("materials", sa.Text(), nullable=False, server_default="")
            )


def downgrade() -> None:
    bind = op.get_bind()
    columns = {
        col["name"] for col in sa.inspect(bind).get_columns("asset_transitions")
    }
    with op.batch_alter_table("asset_transitions") as batch:
        for name in ("materials", "extra", "branch"):
            if name in columns:
                batch.drop_column(name)
