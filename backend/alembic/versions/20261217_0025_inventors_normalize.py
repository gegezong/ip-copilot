"""normalize inventors separators to spaces

Revision ID: 0025_inventors_normalize
Revises: 0024_conversation_groups
Create Date: 2026-12-17

发明人分隔符统一为单个空格：顿号/逗号/分号等历史写法一次性规范，
与前端标签输入、列表「人名不断行」展示保持同一口径。
"""

import re

import sqlalchemy as sa
from alembic import op

revision = "0025_inventors_normalize"
down_revision = "0024_conversation_groups"
branch_labels = None
depends_on = None

_SEPARATORS = re.compile(r"[、,，;；/]+")


def _normalize(value: str | None) -> str:
    parts = []
    for chunk in _SEPARATORS.split((value or "").strip()):
        name = re.sub(r"\s+", " ", chunk).strip()
        if name:
            parts.append(name)
    return " ".join(parts)


def upgrade() -> None:
    bind = op.get_bind()
    rows = bind.execute(sa.text("SELECT id, inventors FROM ip_assets")).fetchall()
    for asset_id, inventors in rows:
        normalized = _normalize(inventors)
        if normalized != (inventors or ""):
            bind.execute(
                sa.text("UPDATE ip_assets SET inventors = :v WHERE id = :i"),
                {"v": normalized, "i": asset_id},
            )


def downgrade() -> None:
    # 分隔符规范化不可逆（丢失原始分隔符信息），不做还原
    pass
