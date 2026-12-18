"""todo center: add external_owner for manual todos

Revision ID: 0020_todo_contacts
Revises: 0019_todo_time_fix
Create Date: 2026-12-14

说明：
- 新建待办把原来的「处理人」拆成「内部跟进人」「外部对接人」两个选填字段。
- 内部跟进人直接复用 ``tasks.assignee``（视图过滤、通知、统计都依赖它），
  因此这里只新增 ``external_owner`` 列，默认空串，不影响历史数据。
"""

import sqlalchemy as sa
from alembic import op

revision = "0020_todo_contacts"
down_revision = "0019_todo_time_fix"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "tasks",
        sa.Column("external_owner", sa.String(64), nullable=False, server_default=""),
    )


def downgrade() -> None:
    with op.batch_alter_table("tasks") as batch:
        batch.drop_column("external_owner")
