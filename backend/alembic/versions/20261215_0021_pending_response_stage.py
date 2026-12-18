"""add 待答复 stage across dict, policy, templates and todo rules

Revision ID: 0021_pending_response_stage
Revises: 0020_todo_contacts
Create Date: 2026-12-15

说明：
- 在阶段字典中新增「待答复」（收到审查意见/补正通知后答复），位于「已受理」之后。
- 法律状态映射：待答复 -> 已受理（答复期间官方仍处于审查程序）。
- 三个默认流程模板的推进序列插入该阶段。
- 待办规则新增「进入待答复派发审查意见答复任务」。
- 全部为幂等的数据补写，仅当老库缺少对应项时才写入，不覆盖用户自定义内容。
"""

import json

import sqlalchemy as sa
from alembic import op

revision = "0021_pending_response_stage"
down_revision = "0020_todo_contacts"
branch_labels = None
depends_on = None

STAGE_NAME = "待答复"
STAGE_HINT = "收到审查意见/补正通知，准备答复材料"
STATUS_MAP_KEY = "workflow_policy"
TODO_RULES_KEY = "todo_rules"

RESPONSE_RULE = {
    "key": "response_on_pending",
    "name": "进入待答复派发审查意见答复任务",
    "enabled": True,
    "event": "stage_changed",
    "conditions": {"to_stage": [STAGE_NAME]},
    "action": {
        "type": "create_task",
        "title": "答复审查意见/补正通知",
        "assignee": "asset_owner",
        "due": {"mode": "asset_due", "fallback_days": 15},
        "priority": "高",
        "kind": "审查答复",
    },
    "dedupe": "response:{asset_id}:待答复:{rule_key}",
}

# 模板名 -> 插入后的完整阶段序列（在「提交跟进」后、「已授权」前插入待答复）
_TEMPLATE_STAGES = {
    "标准发明专利流程": ["草稿", "撰写中", "审核中", "待提交", "提交跟进", "待答复", "已授权"],
    "实用新型快速流程": ["撰写中", "审核中", "待提交", "提交跟进", "待答复", "已授权"],
    "软件著作权登记流程": ["撰写中", "待提交", "提交跟进", "待答复", "已授权"],
}

_dict_options = sa.table(
    "dict_options",
    sa.column("id", sa.Integer),
    sa.column("group", sa.String),
    sa.column("name", sa.String),
    sa.column("color", sa.String),
    sa.column("hint", sa.String),
    sa.column("parent_name", sa.String),
    sa.column("sort_order", sa.Integer),
    sa.column("enabled", sa.Boolean),
)
_configs = sa.table(
    "system_configs",
    sa.column("key", sa.String),
    sa.column("value", sa.Text),
)
_templates = sa.table(
    "workflow_templates",
    sa.column("id", sa.Integer),
    sa.column("name", sa.String),
    sa.column("stages", sa.Text),
)


def _read_config(bind, key: str) -> dict | None:
    row = bind.execute(
        sa.select(_configs.c.value).where(_configs.c.key == key)
    ).first()
    if not row or not row[0]:
        return None
    try:
        value = json.loads(row[0])
    except json.JSONDecodeError:
        return None
    return value if isinstance(value, dict) else None


def _write_config(bind, key: str, value: dict) -> None:
    bind.execute(
        sa.update(_configs)
        .where(_configs.c.key == key)
        .values(value=json.dumps(value, ensure_ascii=False))
    )


def upgrade() -> None:
    bind = op.get_bind()

    # 1) 阶段字典：插入「待答复」，排在「已受理」之后
    stage_rows = bind.execute(
        sa.select(
            _dict_options.c.name,
            _dict_options.c.sort_order,
            _dict_options.c.id,
        ).where(_dict_options.c.group == "stage")
    ).fetchall()
    names = {row[0] for row in stage_rows}
    if STAGE_NAME not in names:
        accepted = next((row for row in stage_rows if row[0] == "已受理"), None)
        # 让新增项落在「已受理」之后：把排序更大的项整体后移一位
        insert_order = (accepted[1] + 1) if accepted else (
            max((row[1] or 0) for row in stage_rows) + 1 if stage_rows else 0
        )
        bind.execute(
            sa.update(_dict_options)
            .where(
                (_dict_options.c.group == "stage")
                & (_dict_options.c.sort_order >= insert_order)
            )
            .values(sort_order=_dict_options.c.sort_order + 1)
        )
        bind.execute(
            _dict_options.insert().values(
                group="stage",
                name=STAGE_NAME,
                color="",
                hint=STAGE_HINT,
                parent_name="",
                sort_order=insert_order,
                enabled=True,
            )
        )

    # 2) 法律状态映射：待答复 -> 已受理
    policy = _read_config(bind, STATUS_MAP_KEY)
    if policy is not None:
        status_map = policy.get("stage_status_map")
        if isinstance(status_map, dict) and STAGE_NAME not in status_map:
            status_map[STAGE_NAME] = "已受理"
            _write_config(bind, STATUS_MAP_KEY, policy)

    # 3) 流程模板：在提交跟进与已授权之间插入待答复
    template_rows = bind.execute(
        sa.select(_templates.c.id, _templates.c.name, _templates.c.stages)
    ).fetchall()
    for tid, name, stages_json in template_rows:
        target = _TEMPLATE_STAGES.get(name)
        if not target:
            continue
        try:
            stages = json.loads(stages_json)
        except (json.JSONDecodeError, TypeError):
            stages = []
        if not isinstance(stages, list) or STAGE_NAME in stages:
            continue
        bind.execute(
            sa.update(_templates)
            .where(_templates.c.id == tid)
            .values(stages=json.dumps(target, ensure_ascii=False))
        )

    # 4) 待办规则：新增答复任务规则
    rules_cfg = _read_config(bind, TODO_RULES_KEY)
    if rules_cfg is not None:
        rules = rules_cfg.get("rules")
        if isinstance(rules, list) and not any(
            isinstance(r, dict) and r.get("key") == RESPONSE_RULE["key"] for r in rules
        ):
            # 放在 close_on_archive 之前，保持规则顺序语义
            insert_at = len(rules)
            for index, rule in enumerate(rules):
                if isinstance(rule, dict) and rule.get("key") == "close_on_archive":
                    insert_at = index
                    break
            rules.insert(insert_at, RESPONSE_RULE)
            _write_config(bind, TODO_RULES_KEY, rules_cfg)


def downgrade() -> None:
    bind = op.get_bind()

    # 1) 字典项
    bind.execute(
        sa.delete(_dict_options)
        .where((_dict_options.c.group == "stage") & (_dict_options.c.name == STAGE_NAME))
    )

    # 2) 状态映射
    policy = _read_config(bind, STATUS_MAP_KEY)
    if policy is not None:
        status_map = policy.get("stage_status_map")
        if isinstance(status_map, dict) and STAGE_NAME in status_map:
            status_map.pop(STAGE_NAME, None)
            _write_config(bind, STATUS_MAP_KEY, policy)

    # 3) 模板序列
    for name, target in _TEMPLATE_STAGES.items():
        rows = bind.execute(
            sa.select(_templates.c.id, _templates.c.stages).where(_templates.c.name == name)
        ).fetchall()
        for tid, stages_json in rows:
            try:
                stages = json.loads(stages_json)
            except (json.JSONDecodeError, TypeError):
                continue
            if isinstance(stages, list) and STAGE_NAME in stages:
                stages = [s for s in stages if s != STAGE_NAME]
                bind.execute(
                    sa.update(_templates)
                    .where(_templates.c.id == tid)
                    .values(stages=json.dumps(stages, ensure_ascii=False))
                )

    # 4) 待办规则
    rules_cfg = _read_config(bind, TODO_RULES_KEY)
    if rules_cfg is not None:
        rules = rules_cfg.get("rules")
        if isinstance(rules, list):
            rules_cfg["rules"] = [
                r for r in rules
                if not (isinstance(r, dict) and r.get("key") == RESPONSE_RULE["key"])
            ]
            _write_config(bind, TODO_RULES_KEY, rules_cfg)
