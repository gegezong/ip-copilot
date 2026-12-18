"""todo center: fix sentinel updated_at on backfilled tasks

Revision ID: 0019_todo_time_fix
Revises: 0018_todo_center
Create Date: 2026-12-14

说明：
- 0018 在 SQLite 上无法使用非常量默认值，新增 updated_at 列时用了固定哨兵值
  ``2000-01-01``。之后经 ORM 新建的待办会显式写入时间，但 0018 之后、本次修复前
  由服务生成的待办仍带着哨兵值，导致列表里出现 2000 年时间。
- 本迁移把这些哨兵值回填为 created_at；纯数据修正，不改表结构。
"""

import sqlalchemy as sa
from alembic import op

revision = "0019_todo_time_fix"
down_revision = "0018_todo_center"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        sa.text(
            "UPDATE tasks SET updated_at = created_at "
            "WHERE updated_at IS NULL OR updated_at < '2001-01-01 00:00:00'"
        )
    )


def downgrade() -> None:
    # 数据修正无需回滚：哨兵值本身是错误的默认值。
    pass
