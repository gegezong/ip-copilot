"""company / agency dict groups and two-level company support

Revision ID: 0017_company_agency_dict
Revises: 0016_audit_and_login_guard
Create Date: 2026-12-14

说明：
- dict_options 增加 parent_name，用于把 center（申请中心 / 二级公司）挂到 company 下。
- 新增 company / center / agency 三组默认字典，取值沿用此前前端硬编码名单。
- 仅当对应分组尚无任何数据时才写入，避免覆盖用户自定义内容。
"""

import sqlalchemy as sa
from alembic import op

revision = "0017_company_agency_dict"
down_revision = "0016_audit_and_login_guard"
branch_labels = None
depends_on = None

# (group, name, color, hint, sort_order, parent_name)
SEED_ROWS = [
    ("company", "达利", "", "", 0, ""),
    ("company", "达峪", "", "", 1, ""),
    ("company", "誉依", "", "", 2, ""),
    ("center", "AT", "", "", 0, "达利"),
    ("center", "GB", "", "", 1, "达利"),
    ("center", "KN", "", "", 2, "达利"),
    ("agency", "知见", "", "", 0, ""),
    ("agency", "九洲", "", "", 1, ""),
    ("agency", "杭诚", "", "", 2, ""),
    ("agency", "华进知识产权", "", "", 3, ""),
    ("agency", "中科专利商标", "", "", 4, ""),
]

SEED_GROUPS = sorted({row[0] for row in SEED_ROWS})

_DICT_TABLE = sa.table(
    "dict_options",
    sa.column("group", sa.String),
    sa.column("name", sa.String),
    sa.column("color", sa.String),
    sa.column("hint", sa.String),
    sa.column("parent_name", sa.String),
    sa.column("sort_order", sa.Integer),
    sa.column("enabled", sa.Boolean),
)


def upgrade() -> None:
    op.add_column(
        "dict_options",
        sa.Column("parent_name", sa.String(length=64), nullable=False, server_default=""),
    )
    bind = op.get_bind()
    existing = {
        row[0]
        for row in bind.execute(
            sa.text('SELECT DISTINCT "group" FROM dict_options')
        ).fetchall()
    }
    rows = [
        {
            "group": group,
            "name": name,
            "color": color,
            "hint": hint,
            "parent_name": parent,
            "sort_order": order,
            "enabled": True,
        }
        for group, name, color, hint, order, parent in SEED_ROWS
        if group not in existing
    ]
    if rows:
        op.bulk_insert(_DICT_TABLE, rows)


def downgrade() -> None:
    bind = op.get_bind()
    bind.execute(
        sa.text('DELETE FROM dict_options WHERE "group" IN :groups').bindparams(
            sa.bindparam("groups", expanding=True)
        ),
        {"groups": SEED_GROUPS},
    )
    op.drop_column("dict_options", "parent_name")
