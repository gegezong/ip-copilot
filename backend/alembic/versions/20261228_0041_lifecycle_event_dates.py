"""法律状态驱动的事件日期：驳回通知日期与终止/失效日期

Revision ID: 0041_lifecycle_event_dates
Revises: 0040_granular_permissions
Create Date: 2026-12-28

说明：
- ip_assets 新增 rejected_on（驳回通知日期）与 terminated_on（终止/失效日期）；
- 历史 custom_fields 中的「驳回通知时间 / 驳回日期 / 失效日期」按可解析日期回填；
- 列表列配置中 rejected_time 映射为 rejected_on、移除无模型支撑的 review 占位列；
- 默认案件字段权限与权限模板补齐两个新字段。
"""

import json
import re

import sqlalchemy as sa
from alembic import op

revision = "0041_lifecycle_event_dates"
down_revision = "0040_granular_permissions"
branch_labels = None
depends_on = None

REJECTED_KEYS = ("rejected_on", "rejected_time", "驳回通知时间", "驳回通知日期", "驳回日期")
TERMINATED_KEYS = ("terminated_on", "terminated_date", "终止日期", "终止 / 失效日期", "失效日期")


def _parse_date(value: object) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    if not text or any(ch in text for ch in ("前", "~", "NaT")) or "nan" in text.lower():
        return None
    match = re.search(r"(\d{4})\s*[-/.年]\s*(\d{1,2})\s*[-/.月]\s*(\d{1,2})", text)
    if not match:
        return None
    year, month, day = (int(part) for part in match.groups())
    if not (1900 <= year <= 2100 and 1 <= month <= 12 and 1 <= day <= 31):
        return None
    return f"{year:04d}-{month:02d}-{day:02d}"


def _config_map(bind) -> dict[str, str]:
    rows = bind.execute(sa.text("SELECT key, value FROM system_configs")).fetchall()
    return {key: value for key, value in rows}


def _save_config(bind, key: str, value: str) -> None:
    bind.execute(
        sa.text(
            "UPDATE system_configs SET value = :value WHERE key = :key"
        ),
        {"key": key, "value": value},
    )


def upgrade() -> None:
    bind = op.get_bind()
    op.add_column("ip_assets", sa.Column("rejected_on", sa.Date(), nullable=True))
    op.add_column("ip_assets", sa.Column("terminated_on", sa.Date(), nullable=True))

    # 历史数据：仅回填可明确解析的日期，不替用户猜测状态或日期
    rows = bind.execute(
        sa.text("SELECT id, custom_fields FROM ip_assets WHERE custom_fields IS NOT NULL")
    ).fetchall()
    for asset_id, raw in rows:
        try:
            custom = json.loads(raw or "{}")
        except (TypeError, ValueError):
            continue
        if not isinstance(custom, dict):
            continue
        rejected = next(
            (_parse_date(custom[k]) for k in REJECTED_KEYS if k in custom and _parse_date(custom[k])),
            None,
        )
        terminated = next(
            (_parse_date(custom[k]) for k in TERMINATED_KEYS if k in custom and _parse_date(custom[k])),
            None,
        )
        if rejected or terminated:
            bind.execute(
                sa.text(
                    "UPDATE ip_assets SET rejected_on = COALESCE(:rejected, rejected_on), "
                    "terminated_on = COALESCE(:terminated, terminated_on) WHERE id = :id"
                ),
                {"id": asset_id, "rejected": rejected, "terminated": terminated},
            )

    configs = _config_map(bind)

    # 列表列配置迁移
    raw_columns = configs.get("asset_columns")
    if raw_columns:
        try:
            payload = json.loads(raw_columns)
            columns = payload.get("columns") if isinstance(payload, dict) else None
            if isinstance(columns, list):
                merged: list[dict] = []
                seen: set[str] = set()
                for col in columns:
                    if not isinstance(col, dict):
                        continue
                    key = str(col.get("key") or "")
                    if key == "review":
                        continue
                    if key in ("rejected_time", "rejected_on"):
                        if "rejected_on" in seen:
                            continue
                        seen.add("rejected_on")
                        merged.append(
                            {
                                **col,
                                "key": "rejected_on",
                                "label": "驳回通知日期",
                                "visible": bool(col.get("visible", False))
                                or any(
                                    str(c.get("key")) == "rejected_time" and c.get("visible")
                                    for c in columns
                                ),
                            }
                        )
                        continue
                    seen.add(key)
                    merged.append(col)
                for key, label in (
                    ("rejected_on", "驳回通知日期"),
                    ("terminated_on", "终止 / 失效日期"),
                ):
                    if key not in seen:
                        merged.append(
                            {
                                "key": key,
                                "label": label,
                                "visible": False,
                                "fixed": False,
                                "builtin": True,
                            }
                        )
                _save_config(bind, "asset_columns", json.dumps({"columns": merged}, ensure_ascii=False))
        except (TypeError, ValueError):
            pass

    # 默认案件字段权限补齐
    raw_fields = configs.get("case_field_permissions_default")
    if raw_fields:
        try:
            fields = json.loads(raw_fields)
            if isinstance(fields, list):
                for key in ("rejected_on", "terminated_on"):
                    if key not in fields:
                        idx = fields.index("granted_on") + 1 if "granted_on" in fields else len(fields)
                        fields.insert(idx, key)
                _save_config(bind, "case_field_permissions_default", json.dumps(fields, ensure_ascii=False))
        except (TypeError, ValueError):
            pass

    # 权限模板补齐全字段维度
    raw_templates = configs.get("permission_templates")
    if raw_templates:
        try:
            templates = json.loads(raw_templates)
            if isinstance(templates, list):
                for tpl in templates:
                    if not isinstance(tpl, dict):
                        continue
                    fields = tpl.get("case_fields")
                    if isinstance(fields, list) and "granted_on" in fields:
                        for key in ("rejected_on", "terminated_on"):
                            if key not in fields:
                                fields.insert(fields.index("granted_on") + 1, key)
                _save_config(bind, "permission_templates", json.dumps(templates, ensure_ascii=False))
        except (TypeError, ValueError):
            pass


def downgrade() -> None:
    op.drop_column("ip_assets", "terminated_on")
    op.drop_column("ip_assets", "rejected_on")
