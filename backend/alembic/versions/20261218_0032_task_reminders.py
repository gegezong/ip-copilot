"""task alarm reminders + member dingtalk mobile

Revision ID: 0032_task_reminders
Revises: 0031_account_enterprise
Create Date: 2026-12-18

说明：
- tasks.reminder_enabled / reminder_days_before / reminder_time：任务级到期闹钟，
  reminder_enabled 为 NULL 时跟随通知设置里的系统默认规则；
- users.dingtalk_mobile：成员钉钉手机号，推送提醒时用于在群里 @负责人。
"""

import sqlalchemy as sa
from alembic import op

revision = "0032_task_reminders"
down_revision = "0031_account_enterprise"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    task_columns = {col["name"] for col in sa.inspect(bind).get_columns("tasks")}
    with op.batch_alter_table("tasks") as batch:
        if "reminder_enabled" not in task_columns:
            batch.add_column(sa.Column("reminder_enabled", sa.Boolean(), nullable=True))
        if "reminder_days_before" not in task_columns:
            batch.add_column(sa.Column("reminder_days_before", sa.Integer(), nullable=True))
        if "reminder_time" not in task_columns:
            batch.add_column(
                sa.Column(
                    "reminder_time",
                    sa.String(length=5),
                    nullable=False,
                    server_default="",
                )
            )

    user_columns = {col["name"] for col in sa.inspect(bind).get_columns("users")}
    with op.batch_alter_table("users") as batch:
        if "dingtalk_mobile" not in user_columns:
            batch.add_column(
                sa.Column(
                    "dingtalk_mobile",
                    sa.String(length=32),
                    nullable=False,
                    server_default="",
                )
            )


def downgrade() -> None:
    bind = op.get_bind()
    user_columns = {col["name"] for col in sa.inspect(bind).get_columns("users")}
    with op.batch_alter_table("users") as batch:
        if "dingtalk_mobile" in user_columns:
            batch.drop_column("dingtalk_mobile")

    task_columns = {col["name"] for col in sa.inspect(bind).get_columns("tasks")}
    with op.batch_alter_table("tasks") as batch:
        for name in ("reminder_time", "reminder_days_before", "reminder_enabled"):
            if name in task_columns:
                batch.drop_column(name)
