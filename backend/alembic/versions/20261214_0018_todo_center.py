"""todo center: unify tasks, link review_items, add tags and backfill

Revision ID: 0018_todo_center
Revises: 0017_company_agency_dict
Create Date: 2026-12-14

说明：
- tasks 扩展为统一待办主表：新增来源/负责人/复核人/幂等键/星标/标签/时间等字段。
- review_items 增加 todo_id 关联、决策人、勾选结果与期限快照。
- 新增 todo_tags 标签字典表。
- 幂等回填存量数据：每条复核生成一条 review 来源待办；存量任务标记来源与幂等键。
"""

import json

import sqlalchemy as sa
from alembic import op

revision = "0018_todo_center"
down_revision = "0017_company_agency_dict"
branch_labels = None
depends_on = None


_TASK_NEW_COLUMNS = [
    ("reviewer", sa.String(64), ""),
    ("created_by", sa.String(64), "system"),
    ("completed_by", sa.String(64), ""),
    ("source_type", sa.String(24), "manual"),
    ("source_id", sa.Integer, None),
    ("rule_key", sa.String(64), ""),
    ("dedupe_key", sa.String(128), None),
    ("starred", sa.Boolean, 0),
    ("tags", sa.Text, "[]"),
    ("note", sa.Text, ""),
    ("manual_override", sa.Boolean, 0),
    # SQLite 的 ALTER TABLE ADD COLUMN 不接受非常量默认值，先用常量；回填时统一覆盖为 CURRENT_TIMESTAMP
    ("updated_at", sa.DateTime, "2000-01-01 00:00:00"),
    ("completed_at", sa.DateTime, None),
]

_REVIEW_NEW_COLUMNS = [
    ("todo_id", sa.Integer, None),
    ("decided_by", sa.String(64), ""),
    ("checklist_checked", sa.Text, "[]"),
    ("due_on", sa.Date, None),
]


def _server_default(value):
    if value is None:
        return None
    if callable(value) or hasattr(value, "compile"):
        return value
    return sa.text("'" + str(value).replace("'", "''") + "'")


def _add_columns(table: str, columns) -> None:
    for name, typ, default in columns:
        op.add_column(
            table,
            sa.Column(name, typ, nullable=True, server_default=_server_default(default)),
        )


def _drop_columns(table: str, columns) -> None:
    for name, _typ, _default in reversed(columns):
        op.drop_column(table, name)


def _read_first_admin(bind) -> str:
    row = bind.execute(
        sa.text("SELECT value FROM system_configs WHERE key = 'workflow_policy'")
    ).fetchone()
    if not row:
        return ""
    try:
        policy = json.loads(row[0])
        admins = policy.get("admins") or []
        if not admins:
            return ""
        first = admins[0]
        if isinstance(first, str):
            return first
        if isinstance(first, dict):
            return str(first.get("name", ""))
    except (ValueError, TypeError, AttributeError):
        pass
    return ""


def upgrade() -> None:
    # 1. tasks 扩展
    _add_columns("tasks", _TASK_NEW_COLUMNS)
    op.create_index("ix_tasks_assignee", "tasks", ["assignee"])
    op.create_index("ix_tasks_reviewer", "tasks", ["reviewer"])
    op.create_index("ix_tasks_due_on", "tasks", ["due_on"])
    op.create_index("ix_tasks_source", "tasks", ["source_type", "source_id"])
    op.create_index("uq_tasks_dedupe_key", "tasks", ["dedupe_key"], unique=True)

    # 2. review_items 扩展
    _add_columns("review_items", _REVIEW_NEW_COLUMNS)
    op.create_index("ix_review_items_todo_id", "review_items", ["todo_id"])

    # 3. todo_tags 表
    op.create_table(
        "todo_tags",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("name", sa.String(32), nullable=False, unique=True, index=True),
        sa.Column("color", sa.String(16), nullable=False, server_default=""),
        sa.Column("sort_order", sa.Integer, nullable=False, server_default="0"),
        sa.Column("enabled", sa.Boolean, nullable=False, server_default=sa.text("1")),
        sa.Column("created_at", sa.DateTime, nullable=False, server_default=sa.func.now()),
    )

    # 4. 数据回填（幂等）
    bind = op.get_bind()
    admin = _read_first_admin(bind)

    # 4a. 存量复核 -> review 来源待办
    rows = bind.execute(
        sa.text(
            "SELECT r.id, r.title, r.status, r.asset_id, r.checklist, r.decided_at, a.owner "
            "FROM review_items r LEFT JOIN ip_assets a ON a.id = r.asset_id ORDER BY r.id"
        )
    ).fetchall()
    status_map = {"待复核": "待复核", "通过复核": "已完成", "退回修改": "已完成"}
    for rid, title, rstatus, asset_id, checklist, decided_at, owner in rows:
        # 已存在 todo_id 的跳过（重复执行迁移时幂等）
        linked = bind.execute(
            sa.text("SELECT todo_id FROM review_items WHERE id = :rid"), {"rid": rid}
        ).scalar()
        if linked:
            continue
        task_status = status_map.get(rstatus, "待复核")
        checklist_checked = "[]"
        if checklist:
            try:
                checklist_checked = json.dumps(
                    [True] * len(json.loads(checklist)), ensure_ascii=False
                )
            except (ValueError, TypeError):
                pass
        result = bind.execute(
            sa.text(
                "INSERT INTO tasks "
                "(asset_id, title, assignee, status, priority, kind, reviewer, created_by, "
                " completed_by, source_type, source_id, rule_key, dedupe_key, starred, tags, "
                " note, manual_override, created_at, updated_at, completed_at) "
                "VALUES "
                "(:asset_id, :title, :assignee, :status, '高', '复核', :reviewer, 'system', "
                " :completed_by, 'review', :source_id, 'legacy', :dedupe_key, 0, '[]', "
                " '', 0, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP, :completed_at)"
            ),
            {
                "asset_id": asset_id,
                "title": title,
                "assignee": owner or "",
                "status": task_status,
                "reviewer": admin,
                "completed_by": "" if rstatus == "待复核" else admin,
                "source_id": rid,
                "dedupe_key": f"legacy:review:{rid}",
                "completed_at": decided_at if task_status == "已完成" else None,
            },
        )
        task_id = result.lastrowid
        bind.execute(
            sa.text(
                "UPDATE review_items SET todo_id = :tid, checklist_checked = :checked "
                "WHERE id = :rid"
            ),
            {"tid": task_id, "checked": checklist_checked, "rid": rid},
        )

    # 4b. 存量任务标记来源与幂等键
    bind.execute(
        sa.text(
            "UPDATE tasks SET "
            "source_type = CASE WHEN kind IN ('材料准备', '进度跟进') THEN 'material' ELSE 'manual' END, "
            "dedupe_key = 'legacy:task:' || id, "
            "updated_at = CURRENT_TIMESTAMP "
            "WHERE dedupe_key IS NULL"
        )
    )


def downgrade() -> None:
    op.drop_table("todo_tags")
    op.drop_index("ix_review_items_todo_id", table_name="review_items")
    _drop_columns("review_items", _REVIEW_NEW_COLUMNS)
    op.drop_index("uq_tasks_dedupe_key", table_name="tasks")
    op.drop_index("ix_tasks_source", table_name="tasks")
    op.drop_index("ix_tasks_due_on", table_name="tasks")
    op.drop_index("ix_tasks_reviewer", table_name="tasks")
    op.drop_index("ix_tasks_assignee", table_name="tasks")
    _drop_columns("tasks", _TASK_NEW_COLUMNS)
