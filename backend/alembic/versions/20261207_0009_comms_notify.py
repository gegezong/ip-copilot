"""notify tables and communication logs

Revision ID: 0009_comms_notify
Revises: 0008_people_roles
Create Date: 2026-12-07

说明：
- notify_* 表此前由 `python -m app.db.init_notify` 手工创建，未进入迁移链；
  这里用 checkfirst 兼容已有库，保证全新环境执行 `alembic upgrade head` 后即可用。
- communication_logs 为沟通留痕（聊天记录 / 截图）新表。
"""

import sqlalchemy as sa
from alembic import op

revision = "0009_comms_notify"
down_revision = "0008_people_roles"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    existing = set(sa.inspect(bind).get_table_names())

    if "notify_channels" not in existing:
        op.create_table(
            "notify_channels",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("name", sa.String(length=64), nullable=False),
            sa.Column("kind", sa.String(length=24), nullable=False, server_default="wecom_bot"),
            sa.Column("webhook", sa.String(length=512), nullable=False),
            sa.Column("secret", sa.String(length=256), nullable=False, server_default=""),
            sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
            sa.Column("created_at", sa.DateTime(), server_default=sa.func.now()),
        )

    if "notify_deliveries" not in existing:
        op.create_table(
            "notify_deliveries",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column(
                "channel_id",
                sa.Integer(),
                sa.ForeignKey("notify_channels.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column("channel_name", sa.String(length=64), nullable=False, server_default=""),
            sa.Column("event", sa.String(length=32), nullable=False, server_default=""),
            sa.Column("ref_key", sa.String(length=128), nullable=False),
            sa.Column("title", sa.String(length=128), nullable=False, server_default=""),
            sa.Column("content", sa.Text(), nullable=False, server_default=""),
            sa.Column("status", sa.String(length=16), nullable=False, server_default="sent"),
            sa.Column("attempts", sa.Integer(), nullable=False, server_default="1"),
            sa.Column("error", sa.String(length=256), nullable=False, server_default=""),
            sa.Column("created_at", sa.DateTime(), server_default=sa.func.now()),
            sa.Column("sent_at", sa.DateTime(), nullable=True),
            sa.UniqueConstraint("channel_id", "ref_key", name="uq_notify_channel_ref"),
        )
        op.create_index("ix_notify_deliveries_channel_id", "notify_deliveries", ["channel_id"])
        op.create_index("ix_notify_deliveries_event", "notify_deliveries", ["event"])
        op.create_index("ix_notify_deliveries_ref_key", "notify_deliveries", ["ref_key"])
        op.create_index("ix_notify_deliveries_status", "notify_deliveries", ["status"])

    if "communication_logs" not in existing:
        op.create_table(
            "communication_logs",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column(
                "asset_id",
                sa.Integer(),
                sa.ForeignKey("ip_assets.id"),
                nullable=False,
            ),
            sa.Column("kind", sa.String(length=24), nullable=False, server_default="微信"),
            sa.Column("contact", sa.String(length=64), nullable=False, server_default=""),
            sa.Column("happened_on", sa.Date(), nullable=False),
            sa.Column("summary", sa.String(length=200), nullable=False, server_default=""),
            sa.Column("content", sa.Text(), nullable=False, server_default=""),
            sa.Column("file_name", sa.String(length=200), nullable=False, server_default=""),
            sa.Column("mime_type", sa.String(length=100), nullable=False, server_default=""),
            sa.Column("size_bytes", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("created_by", sa.String(length=64), nullable=False, server_default=""),
            sa.Column("created_at", sa.DateTime(), server_default=sa.func.now()),
        )
        op.create_index("ix_communication_logs_asset_id", "communication_logs", ["asset_id"])
        op.create_index("ix_communication_logs_kind", "communication_logs", ["kind"])
        op.create_index("ix_communication_logs_happened_on", "communication_logs", ["happened_on"])


def downgrade() -> None:
    # 只回滚本迁移新增的沟通留痕表；notify_* 可能承载历史数据，不自动删除
    bind = op.get_bind()
    if "communication_logs" in set(sa.inspect(bind).get_table_names()):
        op.drop_table("communication_logs")
