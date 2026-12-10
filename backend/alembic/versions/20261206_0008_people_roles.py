"""people and roles: system role, multi business roles, role dictionary

Revision ID: 0008_people_roles
Revises: 0007_workflow_control
Create Date: 2026-12-06
"""

import sqlalchemy as sa
from alembic import op

revision = "0008_people_roles"
down_revision = "0007_workflow_control"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("team_members") as batch_op:
        batch_op.add_column(
            sa.Column("system_role", sa.String(length=16), nullable=False, server_default="operator")
        )
        batch_op.add_column(
            sa.Column("roles", sa.String(length=256), nullable=False, server_default="")
        )

    op.create_table(
        "business_roles",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(length=32), nullable=False, unique=True),
        sa.Column("desc", sa.String(length=128), nullable=False, server_default=""),
        sa.Column("kind", sa.String(length=16), nullable=False, server_default="internal"),
        sa.Column("active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("builtin", sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    op.create_index("ix_business_roles_name", "business_roles", ["name"], unique=True)

    op.execute(
        "UPDATE team_members SET system_role = CASE "
        "WHEN role = '工作台管理员' THEN 'admin' "
        "WHEN role = '文档专员' THEN 'viewer' "
        "ELSE 'operator' END"
    )
    op.execute("UPDATE team_members SET roles = role WHERE COALESCE(roles, '') = ''")

    for name, desc, kind in (
        ("专利代理师", "撰写申请材料，跟进案件进度", "internal"),
        ("审核专员", "复核文件质量，记录审核意见", "internal"),
        ("流程专员", "推进流程节点与官方递交", "internal"),
        ("文档专员", "维护材料与归档记录", "internal"),
        ("发明人", "提供技术方案，配合交底确认", "external"),
        ("代理工作人员", "代理机构对接与手续办理", "external"),
    ):
        op.execute(
            sa.text(
                "INSERT OR IGNORE INTO business_roles (name, desc, kind, active, builtin) "
                "VALUES (:name, :desc, :kind, 1, 1)"
            ).bindparams(name=name, desc=desc, kind=kind)
        )


def downgrade() -> None:
    op.drop_index("ix_business_roles_name", table_name="business_roles")
    op.drop_table("business_roles")
    with op.batch_alter_table("team_members") as batch_op:
        batch_op.drop_column("roles")
        batch_op.drop_column("system_role")
