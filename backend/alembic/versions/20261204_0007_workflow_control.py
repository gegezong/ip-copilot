"""applicant field and auditable status transitions

Revision ID: 0007_workflow_control
Revises: 0006_workflow_templates
Create Date: 2026-12-04
"""

import sqlalchemy as sa
from alembic import op

revision = "0007_workflow_control"
down_revision = "0006_workflow_templates"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("ip_assets") as batch_op:
        batch_op.add_column(
            sa.Column("applicant", sa.String(length=256), nullable=False, server_default="")
        )

    op.create_table(
        "asset_transitions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("asset_id", sa.Integer(), sa.ForeignKey("ip_assets.id"), nullable=False),
        sa.Column("action", sa.String(length=24), nullable=False, server_default="set_stage"),
        sa.Column("from_stage", sa.String(length=32), nullable=False, server_default=""),
        sa.Column("to_stage", sa.String(length=32), nullable=False, server_default=""),
        sa.Column("from_status", sa.String(length=32), nullable=False, server_default=""),
        sa.Column("to_status", sa.String(length=32), nullable=False, server_default=""),
        sa.Column("operator", sa.String(length=64), nullable=False, server_default=""),
        sa.Column("note", sa.String(length=256), nullable=False, server_default=""),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_asset_transitions_asset_id", "asset_transitions", ["asset_id"])
    op.create_index("ix_asset_transitions_action", "asset_transitions", ["action"])


def downgrade() -> None:
    op.drop_index("ix_asset_transitions_action", table_name="asset_transitions")
    op.drop_index("ix_asset_transitions_asset_id", table_name="asset_transitions")
    op.drop_table("asset_transitions")
    with op.batch_alter_table("ip_assets") as batch_op:
        batch_op.drop_column("applicant")
