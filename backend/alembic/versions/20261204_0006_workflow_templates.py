"""workflow templates and asset template reference

Revision ID: 0006_workflow_templates
Revises: 0005_system_settings
Create Date: 2026-12-04
"""

import sqlalchemy as sa
from alembic import op

revision = "0006_workflow_templates"
down_revision = "0005_system_settings"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "workflow_templates",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(length=64), nullable=False),
        sa.Column("description", sa.String(length=256), nullable=False, server_default=""),
        sa.Column("stages", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
    )
    with op.batch_alter_table("ip_assets") as batch_op:
        batch_op.add_column(sa.Column("template_id", sa.Integer(), nullable=True))
        batch_op.create_foreign_key(
            "fk_ip_assets_template", "workflow_templates", ["template_id"], ["id"]
        )


def downgrade() -> None:
    with op.batch_alter_table("ip_assets") as batch_op:
        batch_op.drop_constraint("fk_ip_assets_template", type_="foreignkey")
        batch_op.drop_column("template_id")
    op.drop_table("workflow_templates")
