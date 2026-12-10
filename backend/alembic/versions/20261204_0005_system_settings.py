"""system settings: dict options and kv configs

Revision ID: 0005_system_settings
Revises: 0004_deadline_amount
Create Date: 2026-12-04
"""

import sqlalchemy as sa
from alembic import op

revision = "0005_system_settings"
down_revision = "0004_deadline_amount"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "dict_options",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("group", sa.String(length=32), nullable=False),
        sa.Column("name", sa.String(length=64), nullable=False),
        sa.Column("color", sa.String(length=16), nullable=False, server_default=""),
        sa.Column("hint", sa.String(length=128), nullable=False, server_default=""),
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_dict_options_group", "dict_options", ["group"])
    op.create_table(
        "system_configs",
        sa.Column("key", sa.String(length=64), primary_key=True),
        sa.Column("value", sa.Text(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("system_configs")
    op.drop_index("ix_dict_options_group", table_name="dict_options")
    op.drop_table("dict_options")
