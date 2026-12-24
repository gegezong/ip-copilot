"""simplify manual deadlines and todos

Revision ID: 0035_simple_deadline_todos
Revises: 0034_fee_records
Create Date: 2026-12-24

说明：
- 业务收敛为「案件流程控制」与「缴费期限提醒」两条手动业务线：所有期限与待办均由用户设置；
- 待办规则只保留「设置期限后生成一条提醒待办」（deadline_warning），关闭待答复自动派发、
  归档自动关闭等其余自动规则；
- 清理历史自动生成的「答复审查意见/补正通知」待办，统一历史期限提醒待办的标题、类型、
  优先级与截止日，并删除已失去期限的孤儿提醒；
- 期限已完成则关闭提醒，期限仍待办但提醒被误关的重新激活。
"""

import json
from datetime import datetime, timezone

import sqlalchemy as sa
from alembic import op

revision = "0035_simple_deadline_todos"
down_revision = "0034_fee_records"
branch_labels = None
depends_on = None

FEE_KINDS = {"年费缴纳", "官费缴纳"}
ACTIVE_STATUSES = {"待处理", "处理中", "待复核", "稍后处理"}
CLOSED_STATUSES = {"已完成", "已取消"}


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


def _simplify_rules(bind) -> None:
    row = bind.execute(
        sa.text("SELECT value FROM system_configs WHERE key = 'todo_rules'")
    ).fetchone()
    if row is None:
        return
    try:
        cfg = json.loads(row[0])
    except (TypeError, ValueError):
        return
    if not isinstance(cfg, dict):
        return
    cfg["enabled"] = True
    rules = cfg.get("rules")
    if not isinstance(rules, list):
        return
    for rule in rules:
        if not isinstance(rule, dict):
            continue
        if rule.get("key") == "deadline_warning":
            rule["enabled"] = True
            rule["name"] = "设置期限后生成一条提醒待办"
            action = rule.get("action")
            if isinstance(action, dict):
                action["title"] = "期限提醒"
                action["priority"] = "普通"
                action["kind"] = "期限提醒"
        else:
            rule["enabled"] = False
    bind.execute(
        sa.text("UPDATE system_configs SET value = :value WHERE key = 'todo_rules'"),
        {"value": json.dumps(cfg, ensure_ascii=False)},
    )


def _cleanup_tasks(bind) -> None:
    tables = set(sa.inspect(bind).get_table_names())
    if "tasks" not in tables or "deadlines" not in tables:
        return
    # 1) 历史自动派发的答复任务：全部移除（业务已改为手动设置）
    bind.execute(
        sa.text(
            "DELETE FROM tasks WHERE source_type = 'system' "
            "AND rule_key = 'response_on_pending'"
        )
    )
    # 2) 历史期限提醒：统一标题/类型/优先级/备注/截止日，处理孤儿与状态不一致
    deadlines = {
        row[0]: row
        for row in bind.execute(
            sa.text(
                "SELECT id, kind, title, due_on, status FROM deadlines"
            )
        ).fetchall()
    }
    tasks = bind.execute(
        sa.text(
            "SELECT id, source_id, status, completed_at, completed_by FROM tasks "
            "WHERE source_type = 'deadline' AND rule_key = 'deadline_warning' "
            "ORDER BY id ASC"
        )
    ).fetchall()
    now = _now()
    kept: set[int] = set()
    for task_id, source_id, status, completed_at, completed_by in tasks:
        deadline = deadlines.get(source_id)
        if deadline is None:
            # 期限已删除：提醒一并移除
            bind.execute(sa.text("DELETE FROM tasks WHERE id = :id"), {"id": task_id})
            continue
        if source_id in kept:
            # 同一期限重复提醒：仅保留最早一条
            bind.execute(sa.text("DELETE FROM tasks WHERE id = :id"), {"id": task_id})
            continue
        kept.add(source_id)
        _did, kind, title, due_on, d_status = deadline
        is_fee = kind in FEE_KINDS
        prefix = "缴费提醒" if is_fee else "流程提醒"
        category = "缴费期限" if is_fee else "案件流程"
        new_title = f"{prefix}：{title}"[:128]
        note = f"{category} · {kind} · 截止 {due_on}"[:256]
        if d_status == "已完成":
            new_status = "已完成" if status in ACTIVE_STATUSES else status
        else:
            new_status = "待处理" if status in CLOSED_STATUSES else status
        if new_status == "已完成" and status in ACTIVE_STATUSES:
            final_completed_at, final_completed_by = now, "system"
        elif new_status in ACTIVE_STATUSES:
            final_completed_at, final_completed_by = None, ""
        else:
            final_completed_at, final_completed_by = completed_at, completed_by
        bind.execute(
            sa.text(
                "UPDATE tasks SET title = :title, kind = :kind, priority = '普通', "
                "due_on = :due_on, note = :note, status = :status, "
                "completed_at = :completed_at, completed_by = :completed_by "
                "WHERE id = :id"
            ),
            {
                "title": new_title,
                "kind": prefix,
                "due_on": due_on,
                "note": note,
                "status": new_status,
                "completed_at": final_completed_at,
                "completed_by": final_completed_by,
                "id": task_id,
            },
        )


def upgrade() -> None:
    bind = op.get_bind()
    _simplify_rules(bind)
    _cleanup_tasks(bind)


def downgrade() -> None:
    # 数据清理不可逆：仅恢复规则开关（已删除的自动待办不会重建）
    bind = op.get_bind()
    row = bind.execute(
        sa.text("SELECT value FROM system_configs WHERE key = 'todo_rules'")
    ).fetchone()
    if row is None:
        return
    try:
        cfg = json.loads(row[0])
    except (TypeError, ValueError):
        return
    for rule in cfg.get("rules") or []:
        if isinstance(rule, dict) and rule.get("key") in (
            "response_on_pending",
            "close_on_archive",
        ):
            rule["enabled"] = True
    bind.execute(
        sa.text("UPDATE system_configs SET value = :value WHERE key = 'todo_rules'"),
        {"value": json.dumps(cfg, ensure_ascii=False)},
    )
