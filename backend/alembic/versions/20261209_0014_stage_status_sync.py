"""stage driven legal status

Revision ID: 0014_stage_status_sync
Revises: 0011_cleanup_indexes
Create Date: 2026-12-09

说明：
- 法律状态改为由流程阶段推导：新增「已受理」阶段，串起「提交跟进 → 已受理 → 归档」。
- 原有模板若包含「提交跟进」但缺少「已受理」，自动补入到「已授权」之前。
- workflow_policy 旧字段 close_status_map / auto_sync_legal_status 合并为 stage_status_map。
- 按映射校准存量案件的法律状态，消除阶段与状态互相独立导致的脏数据。
"""

import json

import sqlalchemy as sa
from alembic import op

revision = "0014_stage_status_sync"
down_revision = "0011_cleanup_indexes"
branch_labels = None
depends_on = None

DEFAULT_STAGE_STATUS_MAP = {
    "草稿": "待核实",
    "撰写中": "待核实",
    "审核中": "待核实",
    "待提交": "待核实",
    "提交跟进": "申请中",
    "已受理": "已受理",
    "已授权": "有效",
    "已驳回": "被驳回",
    "已失效": "失效",
}


def _effective_map(bind: sa.Connection) -> dict[str, str]:
    mapping = dict(DEFAULT_STAGE_STATUS_MAP)
    row = bind.execute(
        sa.text("SELECT value FROM system_configs WHERE key = 'workflow_policy'")
    ).fetchone()
    if not row:
        return mapping
    try:
        stored = json.loads(row[0] or "{}")
    except (TypeError, json.JSONDecodeError):
        return mapping
    legacy = stored.get("close_status_map")
    if isinstance(legacy, dict):
        mapping.update({k: v for k, v in legacy.items() if isinstance(v, str)})
    current = stored.get("stage_status_map")
    if isinstance(current, dict):
        mapping.update({k: v for k, v in current.items() if isinstance(v, str)})
    return mapping


def _ensure_accept_stage(bind: sa.Connection) -> None:
    exists = bind.execute(
        sa.text("SELECT id FROM dict_options WHERE \"group\" = 'stage' AND name = '已受理'")
    ).fetchone()
    if exists:
        return
    anchor = bind.execute(
        sa.text("SELECT sort_order FROM dict_options WHERE \"group\" = 'stage' AND name = '提交跟进'")
    ).fetchone()
    if anchor is None:
        return
    order = int(anchor[0]) + 1
    bind.execute(
        sa.text(
            "UPDATE dict_options SET sort_order = sort_order + 1 "
            "WHERE \"group\" = 'stage' AND sort_order >= :order"
        ),
        {"order": order},
    )
    bind.execute(
        sa.text(
            "INSERT INTO dict_options (\"group\", name, color, hint, sort_order, enabled) "
            "VALUES ('stage', '已受理', '', '官方已受理，进入审查程序', :order, 1)"
        ),
        {"order": order},
    )


def _upgrade_templates(bind: sa.Connection) -> None:
    rows = bind.execute(sa.text("SELECT id, stages FROM workflow_templates")).fetchall()
    for row_id, raw in rows:
        try:
            stages = json.loads(raw or "[]")
        except json.JSONDecodeError:
            continue
        if not isinstance(stages, list) or "已受理" in stages:
            continue
        if "提交跟进" not in stages:
            continue
        if "已授权" in stages:
            stages.insert(stages.index("已授权"), "已受理")
        else:
            stages.append("已受理")
        bind.execute(
            sa.text("UPDATE workflow_templates SET stages = :stages WHERE id = :id"),
            {"stages": json.dumps(stages, ensure_ascii=False), "id": row_id},
        )


def _rewrite_policy(bind: sa.Connection, mapping: dict[str, str]) -> None:
    row = bind.execute(
        sa.text("SELECT value FROM system_configs WHERE key = 'workflow_policy'")
    ).fetchone()
    if not row:
        return
    try:
        stored = json.loads(row[0] or "{}")
    except (TypeError, json.JSONDecodeError):
        stored = {}
    policy = {
        "admins": stored.get("admins") or [],
        "current_operator": stored.get("current_operator") or "",
        "allow_back": bool(stored.get("allow_back", True)),
        "require_note": bool(stored.get("require_note", False)),
        "stage_status_map": mapping,
    }
    bind.execute(
        sa.text("UPDATE system_configs SET value = :value WHERE key = 'workflow_policy'"),
        {"value": json.dumps(policy, ensure_ascii=False)},
    )


def _backfill_assets(bind: sa.Connection, mapping: dict[str, str]) -> None:
    for stage, status in mapping.items():
        bind.execute(
            sa.text(
                "UPDATE ip_assets SET legal_status = :status "
                "WHERE stage = :stage AND legal_status <> :status"
            ),
            {"status": status, "stage": stage},
        )


def upgrade() -> None:
    bind = op.get_bind()
    mapping = _effective_map(bind)
    _ensure_accept_stage(bind)
    _upgrade_templates(bind)
    _rewrite_policy(bind, mapping)
    _backfill_assets(bind, mapping)


def downgrade() -> None:
    bind = op.get_bind()
    bind.execute(
        sa.text("UPDATE ip_assets SET stage = '提交跟进' WHERE stage = '已受理'")
    )
    bind.execute(sa.text("DELETE FROM dict_options WHERE \"group\" = 'stage' AND name = '已受理'"))
