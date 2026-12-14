"""audit logs and login attempts

Revision ID: 0016_audit_and_login_guard
Revises: 0015_legal_status_order
Create Date: 2026-12-10

说明：
- audit_logs：写操作、导出、登录登出等敏感行为留痕，供内审与追责。
- login_attempts：登录成功/失败记录，用于窗口内失败次数限流与临时锁定。
- 两张表均为新增，用 checkfirst 兼容手工建库的环境。
"""

import sqlalchemy as sa
from alembic import op

revision = "0016_audit_and_login_guard"
down_revision = "0015_legal_status_order"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    existing = set(sa.inspect(bind).get_table_names())

    if "audit_logs" not in existing:
        op.create_table(
            "audit_logs",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("actor_id", sa.Integer(), nullable=True),
            sa.Column("actor_name", sa.String(length=64), nullable=False, server_default=""),
            sa.Column("action", sa.String(length=128), nullable=False, server_default=""),
            sa.Column("entity_type", sa.String(length=32), nullable=False, server_default=""),
            sa.Column("entity_id", sa.String(length=64), nullable=False, server_default=""),
            sa.Column("summary", sa.String(length=256), nullable=False, server_default=""),
            sa.Column("detail", sa.Text(), nullable=False, server_default=""),
            sa.Column("client_ip", sa.String(length=64), nullable=False, server_default=""),
            sa.Column("request_id", sa.String(length=64), nullable=False, server_default=""),
            sa.Column("created_at", sa.DateTime(), server_default=sa.func.now()),
        )
        op.create_index("ix_audit_logs_actor_id", "audit_logs", ["actor_id"])
        op.create_index("ix_audit_logs_actor_name", "audit_logs", ["actor_name"])
        op.create_index("ix_audit_logs_action", "audit_logs", ["action"])
        op.create_index("ix_audit_logs_created_at", "audit_logs", ["created_at"])

    if "login_attempts" not in existing:
        op.create_table(
            "login_attempts",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("username", sa.String(length=64), nullable=False, server_default=""),
            sa.Column("client_ip", sa.String(length=64), nullable=False, server_default=""),
            sa.Column("succeeded", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("created_at", sa.DateTime(), server_default=sa.func.now()),
        )
        op.create_index("ix_login_attempts_username", "login_attempts", ["username"])
        op.create_index("ix_login_attempts_created_at", "login_attempts", ["created_at"])


def downgrade() -> None:
    bind = op.get_bind()
    existing = set(sa.inspect(bind).get_table_names())
    if "login_attempts" in existing:
        op.drop_table("login_attempts")
    if "audit_logs" in existing:
        op.drop_table("audit_logs")
