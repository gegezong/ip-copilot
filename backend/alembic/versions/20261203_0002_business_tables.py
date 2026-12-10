"""business tables for ip management

Revision ID: 0002_business_tables
Revises: 0001_baseline
Create Date: 2026-12-03
"""

import sqlalchemy as sa
from alembic import op

revision = "0002_business_tables"
down_revision = "0001_baseline"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "team_members",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(length=64), nullable=False),
        sa.Column("email", sa.String(length=128), nullable=False),
        sa.Column("role", sa.String(length=32), nullable=False),
        sa.Column("active", sa.Boolean(), nullable=False),
        sa.Column("last_active", sa.DateTime(), nullable=True),
    )
    op.create_index("ix_team_members_name", "team_members", ["name"])

    op.create_table(
        "ip_assets",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("case_no", sa.String(length=64), nullable=False),
        sa.Column("name", sa.String(length=256), nullable=False),
        sa.Column("ip_type", sa.String(length=32), nullable=False),
        sa.Column("company", sa.String(length=64), nullable=False),
        sa.Column("center", sa.String(length=64), nullable=False),
        sa.Column("agency", sa.String(length=128), nullable=False),
        sa.Column("first_inventor", sa.String(length=64), nullable=False),
        sa.Column("inventors", sa.String(length=256), nullable=False),
        sa.Column("application_no", sa.String(length=128), nullable=False),
        sa.Column("grant_no", sa.String(length=128), nullable=False),
        sa.Column("filed_on", sa.Date(), nullable=True),
        sa.Column("granted_on", sa.Date(), nullable=True),
        sa.Column("stage", sa.String(length=32), nullable=False),
        sa.Column("legal_status", sa.String(length=32), nullable=False),
        sa.Column("owner", sa.String(length=64), nullable=False),
        sa.Column("due_on", sa.Date(), nullable=True),
        sa.Column("rd_code", sa.String(length=64), nullable=False),
        sa.Column("pledge_status", sa.String(length=8), nullable=False),
        sa.Column("note", sa.Text(), nullable=False),
        sa.Column("source_sheet", sa.String(length=128), nullable=False),
        sa.Column("source_row", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("case_no", name="uq_ip_assets_case_no"),
    )
    op.create_index("ix_ip_assets_case_no", "ip_assets", ["case_no"])
    op.create_index("ix_ip_assets_name", "ip_assets", ["name"])
    op.create_index("ix_ip_assets_ip_type", "ip_assets", ["ip_type"])
    op.create_index("ix_ip_assets_company", "ip_assets", ["company"])
    op.create_index("ix_ip_assets_stage", "ip_assets", ["stage"])
    op.create_index("ix_ip_assets_legal_status", "ip_assets", ["legal_status"])
    op.create_index("ix_ip_assets_owner", "ip_assets", ["owner"])

    op.create_table(
        "deadlines",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("asset_id", sa.Integer(), sa.ForeignKey("ip_assets.id"), nullable=False),
        sa.Column("title", sa.String(length=128), nullable=False),
        sa.Column("kind", sa.String(length=32), nullable=False),
        sa.Column("due_on", sa.Date(), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("verified", sa.Boolean(), nullable=False),
        sa.Column("note", sa.String(length=256), nullable=False),
    )
    op.create_index("ix_deadlines_asset_id", "deadlines", ["asset_id"])
    op.create_index("ix_deadlines_due_on", "deadlines", ["due_on"])

    op.create_table(
        "tasks",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("asset_id", sa.Integer(), sa.ForeignKey("ip_assets.id"), nullable=True),
        sa.Column("title", sa.String(length=128), nullable=False),
        sa.Column("assignee", sa.String(length=64), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("priority", sa.String(length=8), nullable=False),
        sa.Column("due_on", sa.Date(), nullable=True),
        sa.Column("kind", sa.String(length=32), nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_tasks_status", "tasks", ["status"])

    op.create_table(
        "review_items",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("asset_id", sa.Integer(), sa.ForeignKey("ip_assets.id"), nullable=False),
        sa.Column("title", sa.String(length=128), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("checklist", sa.Text(), nullable=False),
        sa.Column("note", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.Column("decided_at", sa.DateTime(), nullable=True),
    )
    op.create_index("ix_review_items_asset_id", "review_items", ["asset_id"])
    op.create_index("ix_review_items_status", "review_items", ["status"])

    op.create_table(
        "activities",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("asset_id", sa.Integer(), sa.ForeignKey("ip_assets.id"), nullable=True),
        sa.Column("title", sa.String(length=128), nullable=False),
        sa.Column("detail", sa.String(length=256), nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
    )

    op.create_table(
        "ip_documents",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("asset_id", sa.Integer(), sa.ForeignKey("ip_assets.id"), nullable=False),
        sa.Column("name", sa.String(length=128), nullable=False),
        sa.Column("category", sa.String(length=32), nullable=False),
        sa.Column("version", sa.String(length=16), nullable=False),
        sa.Column("size_bytes", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_ip_documents_asset_id", "ip_documents", ["asset_id"])


def downgrade() -> None:
    op.drop_table("ip_documents")
    op.drop_table("activities")
    op.drop_table("review_items")
    op.drop_table("tasks")
    op.drop_table("deadlines")
    op.drop_table("ip_assets")
    op.drop_table("team_members")
