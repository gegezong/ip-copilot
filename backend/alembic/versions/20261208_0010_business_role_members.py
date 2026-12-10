"""independent business role members

Revision ID: 0010_business_role_members
Revises: 0009_comms_notify
Create Date: 2026-12-08

说明：
- business_role_members 表：业务角色下挂载的独立业务人员，与系统账号解耦。
- 角色成员现在从此表取，不再从 users.business_roles 逗号匹配；后者字段保留向后兼容。
- 负责人下拉以 "案件负责人" 角色下的姓名为主，历史案件 owner DISTINCT 兜底。
"""

import sqlalchemy as sa
from alembic import op

revision = "0010_business_role_members"
down_revision = "0009_comms_notify"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    existing = set(sa.inspect(bind).get_table_names())

    if "business_role_members" not in existing:
        op.create_table(
            "business_role_members",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("role_id", sa.Integer(), sa.ForeignKey("business_roles.id", ondelete="CASCADE"), nullable=False, index=True),
            sa.Column("name", sa.String(length=64), nullable=False, index=True),
            sa.Column("company", sa.String(length=64), server_default=""),
            sa.Column("department", sa.String(length=64), server_default=""),
            sa.Column("function", sa.String(length=64), server_default=""),
            sa.Column("created_at", sa.DateTime(), server_default=sa.func.now()),
        )


def downgrade() -> None:
    op.drop_table("business_role_members", checkfirst=True)
