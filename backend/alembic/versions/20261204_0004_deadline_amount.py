"""deadline fee amount

Revision ID: 0004_deadline_amount
Revises: 0003_ai_conversations
Create Date: 2026-12-04
"""

import sqlalchemy as sa
from alembic import op

revision = "0004_deadline_amount"
down_revision = "0003_ai_conversations"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("deadlines") as batch_op:
        batch_op.add_column(
            sa.Column("amount", sa.Float(), nullable=False, server_default="0")
        )


def downgrade() -> None:
    with op.batch_alter_table("deadlines") as batch_op:
        batch_op.drop_column("amount")
