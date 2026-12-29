"""生命周期事件账本：只追加的时间线与处置闭环

Revision ID: 0042_lifecycle_event_ledger
Revises: 0041_lifecycle_event_dates
Create Date: 2026-12-28

说明：
- 新增 asset_lifecycle_events（append-only），保存每个有法律意义的时间点；
- 按现有 filed_on / granted_on / rejected_on / terminated_on 与法律状态回填历史节点，
  让老案件一升级就拥有完整时间线，原主表字段保持不变（作为当前生效快照）。
"""

import sqlalchemy as sa
from alembic import op

revision = "0042_lifecycle_event_ledger"
down_revision = "0041_lifecycle_event_dates"
branch_labels = None
depends_on = None

TERMINATION_EVENT_BY_STATUS = {
    "视为撤回": "withdraw",
    "主动撤回": "withdraw",
    "放弃": "abandon",
    "未缴年费终止": "terminate_unpaid",
    "期限届满终止": "expire",
    "无效": "invalidate",
}
EVENT_LABELS = {
    "filed": "申请提交",
    "granted": "授权登记",
    "rejection": "驳回通知",
    "withdraw": "主动撤回",
    "abandon": "主动放弃",
    "terminate_unpaid": "未缴年费终止",
    "expire": "保护期届满",
    "invalidate": "无效宣告",
}


def upgrade() -> None:
    op.create_table(
        "asset_lifecycle_events",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "asset_id",
            sa.Integer(),
            sa.ForeignKey("ip_assets.id"),
            nullable=False,
            index=True,
        ),
        sa.Column("event_type", sa.String(32), nullable=False, index=True),
        sa.Column("event_label", sa.String(64), nullable=False, server_default=""),
        sa.Column("occurred_on", sa.Date(), nullable=True, index=True),
        sa.Column("date_field", sa.String(32), nullable=False, server_default=""),
        sa.Column("from_status", sa.String(32), nullable=False, server_default=""),
        sa.Column("to_status", sa.String(32), nullable=False, server_default=""),
        sa.Column("from_stage", sa.String(32), nullable=False, server_default=""),
        sa.Column("to_stage", sa.String(32), nullable=False, server_default=""),
        sa.Column("operator", sa.String(64), nullable=False, server_default=""),
        sa.Column("note", sa.String(256), nullable=False, server_default=""),
        sa.Column("source", sa.String(24), nullable=False, server_default="legacy", index=True),
        sa.Column("created_by", sa.String(64), nullable=False, server_default=""),
        sa.Column(
            "created_at",
            sa.DateTime(),
            nullable=False,
            server_default=sa.text("CURRENT_TIMESTAMP"),
        ),
    )
    op.create_index(
        "ix_lifecycle_events_asset_date",
        "asset_lifecycle_events",
        ["asset_id", "occurred_on"],
    )

    bind = op.get_bind()
    rows = bind.execute(
        sa.text(
            "SELECT id, filed_on, granted_on, rejected_on, terminated_on, "
            "legal_status, stage FROM ip_assets"
        )
    ).fetchall()
    insert = sa.text(
        "INSERT INTO asset_lifecycle_events "
        "(asset_id, event_type, event_label, occurred_on, date_field, from_status, "
        "to_status, from_stage, to_stage, operator, note, source, created_by, created_at) "
        "VALUES (:asset_id, :event_type, :event_label, :occurred_on, :date_field, "
        ":from_status, :to_status, :from_stage, '', '', :note, 'legacy', 'system', "
        "CURRENT_TIMESTAMP)"
    )
    for asset_id, filed, granted, rejected, terminated, status, stage in rows:
        status = status or ""
        stage = stage or ""
        payload = []
        if filed:
            payload.append(("filed", filed, "", status))
        if granted:
            payload.append(("granted", granted, "", "授权"))
        if rejected:
            payload.append(("rejection", rejected, "rejected_on", "驳回"))
        if terminated:
            key = TERMINATION_EVENT_BY_STATUS.get(status, "abandon")
            payload.append((key, terminated, "terminated_on", status))
        # 按业务发生日升序写入，保证同日顺序稳定
        for key, occurred, date_field, to_status in sorted(payload, key=lambda p: p[1]):
            bind.execute(
                insert,
                {
                    "asset_id": asset_id,
                    "event_type": key,
                    "event_label": EVENT_LABELS.get(key, key),
                    "occurred_on": occurred,
                    "date_field": date_field,
                    "from_status": status,
                    "to_status": to_status,
                    "from_stage": stage,
                    "note": "系统升级时按已有日期回填，原始记录保留",
                },
            )


def downgrade() -> None:
    op.drop_index("ix_lifecycle_events_asset_date", table_name="asset_lifecycle_events")
    op.drop_table("asset_lifecycle_events")
