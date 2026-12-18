"""add group and pinned to ai conversations

Revision ID: 0024_conversation_groups
Revises: 0023_overdue_handling
Create Date: 2026-12-16

AI 助手会话列表：支持分组展示与置顶，历史会话默认未分组、不置顶。
"""

import sqlalchemy as sa
from alembic import op

revision = "0024_conversation_groups"
down_revision = "0023_overdue_handling"
branch_labels = None
depends_on = None


def _columns() -> set[str]:
    bind = op.get_bind()
    return {col["name"] for col in sa.inspect(bind).get_columns("ai_conversations")}


def upgrade() -> None:
    columns = _columns()
    if "group" not in columns:
        op.add_column(
            "ai_conversations",
            sa.Column("group", sa.String(length=64), nullable=False, server_default=""),
        )
    if "pinned" not in columns:
        op.add_column(
            "ai_conversations",
            sa.Column(
                "pinned", sa.Boolean(), nullable=False, server_default=sa.false()
            ),
        )


def downgrade() -> None:
    with op.batch_alter_table("ai_conversations") as batch_op:
        batch_op.drop_column("pinned")
        batch_op.drop_column("group")
