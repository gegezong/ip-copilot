"""add progress_events table for free-form progress map

Revision ID: 0028_progress_events
Revises: 0027_official_legal_status
Create Date: 2026-12-17

进展地图：脱离固定阶段模板的自主跟进事件表。
- 事件类型 / 来源支持预设 + 自定义文本；
- occurred_at 为用户填写的事件发生时间（UTC  naive 存储）；
- stage_from/stage_to 记录该事件带来的阶段变化（均可空）；
- materials 为 JSON 字符串数组（源材料名称，可引用已归档文件或手写名称）。
"""

import sqlalchemy as sa
from alembic import op

revision = "0028_progress_events"
down_revision = "0027_official_legal_status"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "progress_events",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "asset_id",
            sa.Integer(),
            sa.ForeignKey("ip_assets.id"),
            nullable=False,
        ),
        sa.Column("event_type", sa.String(length=48), nullable=False),
        sa.Column("occurred_at", sa.DateTime(), nullable=False),
        sa.Column("source", sa.String(length=24), nullable=False, server_default="内部记录"),
        sa.Column("source_detail", sa.String(length=128), nullable=False, server_default=""),
        sa.Column("handler", sa.String(length=64), nullable=False, server_default=""),
        sa.Column("stage_from", sa.String(length=32), nullable=False, server_default=""),
        sa.Column("stage_to", sa.String(length=32), nullable=False, server_default=""),
        sa.Column("content", sa.Text(), nullable=False, server_default=""),
        sa.Column("materials", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("created_by", sa.String(length=64), nullable=False, server_default=""),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=True),
    )
    op.create_index("ix_progress_events_asset_id", "progress_events", ["asset_id"])
    op.create_index("ix_progress_events_event_type", "progress_events", ["event_type"])
    op.create_index("ix_progress_events_occurred_at", "progress_events", ["occurred_at"])


def downgrade() -> None:
    op.drop_index("ix_progress_events_occurred_at", table_name="progress_events")
    op.drop_index("ix_progress_events_event_type", table_name="progress_events")
    op.drop_index("ix_progress_events_asset_id", table_name="progress_events")
    op.drop_table("progress_events")
