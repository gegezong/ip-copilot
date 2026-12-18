"""delete ip_documents rows without a backing file on disk

Revision ID: 0026_drop_phantom_documents
Revises: 0025_inventors_normalize
Create Date: 2026-12-17

关联材料统一口径：只有磁盘上真实存在、可下载查看的文件才是有效材料。
早期初始化脚本曾为每个案件登记 3~4 条仅有元数据的"台账登记文件"
（无实际文件，下载必然 404），本迁移一次性清理这些幽灵条目；
此后列表与详情仅展示、统计可下载的有效文件。
"""

from pathlib import Path

import sqlalchemy as sa
from alembic import op

revision = "0026_drop_phantom_documents"
down_revision = "0025_inventors_normalize"
branch_labels = None
depends_on = None


def upgrade() -> None:
    from app.core.config import settings

    bind = op.get_bind()
    rows = bind.execute(
        sa.text("SELECT id, asset_id, name FROM ip_documents")
    ).fetchall()
    removed = 0
    for doc_id, asset_id, name in rows:
        stored = (Path(settings.upload_dir) / str(asset_id) / name).resolve()
        try:
            stored.relative_to(Path(settings.upload_dir).resolve())
        except ValueError:
            exists = False
        else:
            exists = stored.is_file()
        if not exists:
            bind.execute(sa.text("DELETE FROM ip_documents WHERE id = :i"), {"i": doc_id})
            removed += 1


def downgrade() -> None:
    # 幽灵条目本就不该存在，不做还原
    pass
