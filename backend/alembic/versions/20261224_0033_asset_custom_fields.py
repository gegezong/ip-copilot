"""asset custom list fields

Revision ID: 0033_asset_custom_fields
Revises: 0032_task_reminders
Create Date: 2026-12-24

说明：
- ip_assets.custom_fields：以 JSON 文本保存自定义列表字段值（含 Excel 导入新增列），
  配合 system_configs.asset_columns 中的字段定义实现动态列。
"""

import sqlalchemy as sa
from alembic import op

revision = "0033_asset_custom_fields"
down_revision = "0032_task_reminders"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    columns = {col["name"] for col in sa.inspect(bind).get_columns("ip_assets")}
    if "custom_fields" not in columns:
        with op.batch_alter_table("ip_assets") as batch:
            batch.add_column(
                sa.Column(
                    "custom_fields",
                    sa.Text(),
                    nullable=False,
                    server_default="{}",
                )
            )


def downgrade() -> None:
    bind = op.get_bind()
    columns = {col["name"] for col in sa.inspect(bind).get_columns("ip_assets")}
    if "custom_fields" in columns:
        with op.batch_alter_table("ip_assets") as batch:
            batch.drop_column("custom_fields")
