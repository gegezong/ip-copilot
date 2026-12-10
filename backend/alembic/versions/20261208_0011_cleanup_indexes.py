"""cleanup indexes and normalize legal status

Revision ID: 0011_cleanup_indexes
Revises: 0010_business_role_members
Create Date: 2026-12-08

说明：
- 补齐高频查询/排序索引：申请日排序、代理公司与申请中心筛选、会话过期清理、通知日志排序。
- dict_options 增加 (group, name) 唯一索引，避免字典项重复。
- 归档流转记录补齐 due_on / follow_up / contact 三列（幂等，已存在则跳过）。
- 修正历史数据：legal_status 中的「驳回」统一为字典值「被驳回」。
"""

import sqlalchemy as sa
from alembic import op

revision = "0011_cleanup_indexes"
down_revision = "0010_business_role_members"
branch_labels = None
depends_on = None


def _has_index(inspector: sa.Inspector, table: str, name: str) -> bool:
    return name in {item["name"] for item in inspector.get_indexes(table)}


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    transition_cols = {item["name"] for item in inspector.get_columns("asset_transitions")}
    if "due_on" not in transition_cols:
        op.add_column("asset_transitions", sa.Column("due_on", sa.Date(), nullable=True))
    if "follow_up" not in transition_cols:
        op.add_column(
            "asset_transitions",
            sa.Column("follow_up", sa.String(length=64), nullable=False, server_default=""),
        )
    if "contact" not in transition_cols:
        op.add_column(
            "asset_transitions",
            sa.Column("contact", sa.String(length=64), nullable=False, server_default=""),
        )

    index_specs = [
        ("ip_assets", "ix_ip_assets_filed_on", ["filed_on"], False),
        ("ip_assets", "ix_ip_assets_agency", ["agency"], False),
        ("ip_assets", "ix_ip_assets_center", ["center"], False),
        ("user_sessions", "ix_user_sessions_expires_at", ["expires_at"], False),
        ("notify_deliveries", "ix_notify_deliveries_created_at", ["created_at"], False),
        ("dict_options", "ux_dict_options_group_name", ["group", "name"], True),
    ]
    for table, name, columns, unique in index_specs:
        if not _has_index(inspector, table, name):
            op.create_index(name, table, columns, unique=unique)

    op.execute("UPDATE ip_assets SET legal_status = '被驳回' WHERE legal_status = '驳回'")


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    for table, name in (
        ("ip_assets", "ix_ip_assets_filed_on"),
        ("ip_assets", "ix_ip_assets_agency"),
        ("ip_assets", "ix_ip_assets_center"),
        ("user_sessions", "ix_user_sessions_expires_at"),
        ("notify_deliveries", "ix_notify_deliveries_created_at"),
        ("dict_options", "ux_dict_options_group_name"),
    ):
        if _has_index(inspector, table, name):
            op.drop_index(name, table_name=table)
