"""reorder legal status dict by patent lifecycle

Revision ID: 0015_legal_status_order
Revises: 0014_stage_status_sync
Create Date: 2026-12-09

说明：
- 法律状态字典按下拉展示顺序重排，改为专利生命周期从开始到结束：
  待核实 → 申请中 → 已受理 → 有效 → 被驳回 → 失效。
- 只调整 sort_order，不改动颜色、提示与启用状态；自定义状态保持原有相对顺序，排在最后。
"""

import sqlalchemy as sa
from alembic import op

revision = "0015_legal_status_order"
down_revision = "0014_stage_status_sync"
branch_labels = None
depends_on = None

LIFECYCLE_ORDER = ["待核实", "申请中", "已受理", "有效", "被驳回", "失效"]
LEGACY_ORDER = ["有效", "已受理", "申请中", "待核实", "被驳回", "失效"]


def _apply_order(bind: sa.Connection, names: list[str]) -> None:
    for index, name in enumerate(names):
        bind.execute(
            sa.text(
                'UPDATE dict_options SET sort_order = :order '
                "WHERE \"group\" = 'legal_status' AND name = :name"
            ),
            {"order": index, "name": name},
        )
    # 自定义状态（不在预设名单内）统一排到末尾，保持相对顺序不变
    bind.execute(
        sa.text(
            'UPDATE dict_options SET sort_order = 100 + id '
            "WHERE \"group\" = 'legal_status' AND name NOT IN :names"
        ).bindparams(sa.bindparam("names", expanding=True)),
        {"names": names},
    )


def upgrade() -> None:
    _apply_order(op.get_bind(), LIFECYCLE_ORDER)


def downgrade() -> None:
    _apply_order(op.get_bind(), LEGACY_ORDER)
