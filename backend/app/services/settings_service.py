"""系统设置：字段字典、流程阶段与年费预警规则。"""

import json

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.ip import IpAsset
from app.models.system import DictOption, SystemConfig, WorkflowTemplate

DICT_GROUPS = ("ip_type", "legal_status", "stage", "agency", "company", "center")

# 字典组 -> IpAsset 字段（重命名时级联更新案件数据）
GROUP_COLUMN = {
    "ip_type": IpAsset.ip_type,
    "legal_status": IpAsset.legal_status,
    "stage": IpAsset.stage,
    "agency": IpAsset.agency,
    "company": IpAsset.company,
    "center": IpAsset.center,
}

# 归档阶段：不参与进行中流转，但保留在阶段字典中供展示与筛选
CLOSED_STAGES = ("已授权", "已驳回", "已失效")

DEFAULT_DICTS: dict[str, list[tuple[str, str, str]]] = {
    "ip_type": [
        ("发明专利", "#4a7796", ""),
        ("实用新型", "#3f8a63", ""),
        ("外观设计", "#bf7f5c", ""),
        ("软件著作权", "#8574a8", ""),
    ],
    "legal_status": [
        ("待核实", "#94a298", "状态需与官方核对"),
        ("申请中", "#c2a878", "申请文件递交中"),
        ("已受理", "#4a7796", "官方已受理待审"),
        ("有效", "#3f8a63", "授权且维持有效"),
        ("被驳回", "#b4544a", "审查未通过"),
        ("失效", "#c9cdc4", "未缴年费或主动放弃"),
    ],
    "stage": [
        ("草稿", "", "尚未正式提交，可继续补充"),
        ("撰写中", "", "完善申请文件与技术交底"),
        ("审核中", "", "等待复核与反馈"),
        ("待提交", "", "材料齐备，准备递交"),
        ("提交跟进", "", "等待受理与官方回执"),
        ("已受理", "", "官方已受理，进入审查程序"),
        ("已授权", "", "已完成授权"),
        ("已驳回", "", "审查未通过"),
        ("已失效", "", "不再维持"),
    ],
}

ANNUAL_FEE_KEY = "annual_fee_rule"
DEFAULT_ANNUAL_FEE = {
    "enabled": True,
    "warning_days": 30,
    "urgent_days": 7,
    "include_overdue": True,
    "notify_email": "",
}

WORKFLOW_POLICY_KEY = "workflow_policy"
# 流程阶段 -> 法律状态。法律状态完全由阶段推导，不再支持人工指定。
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
# 兼容旧配置键：原「归档阶段映射」并入新的阶段映射
LEGACY_CLOSE_MAP_KEY = "close_status_map"
DEFAULT_WORKFLOW_POLICY = {
    # 留空表示不限制（任何成员均可操作）；填写后仅名单内人员可变更状态与流程
    "admins": [],
    "current_operator": "",
    "allow_back": True,
    "require_note": False,
    "stage_status_map": dict(DEFAULT_STAGE_STATUS_MAP),
}

DEFAULT_TEMPLATES: list[tuple[str, str, list[str]]] = [
    (
        "标准发明专利流程",
        "适用于发明专利申请：从撰写到授权的默认阶段序列。",
        ["草稿", "撰写中", "审核中", "待提交", "提交跟进", "已授权"],
    ),
    (
        "实用新型快速流程",
        "实用新型与外观设计等周期较短的申请。",
        ["撰写中", "审核中", "待提交", "提交跟进", "已授权"],
    ),
    (
        "软件著作权登记流程",
        "软著登记材料准备与提交。",
        ["撰写中", "待提交", "提交跟进", "已授权"],
    ),
]


class SettingsError(Exception):
    """业务校验失败，消息直接展示给用户。"""


def ensure_defaults(session: Session) -> None:
    """首次访问时写入默认字典与默认年费规则（幂等）。"""
    existing = session.scalar(select(func.count()).select_from(DictOption)) or 0
    if not existing:
        for group, rows in DEFAULT_DICTS.items():
            for order, (name, color, hint) in enumerate(rows):
                session.add(
                    DictOption(
                        group=group,
                        name=name,
                        color=color,
                        hint=hint,
                        sort_order=order,
                        enabled=True,
                    )
                )
    config = session.get(SystemConfig, ANNUAL_FEE_KEY)
    if config is None:
        session.add(
            SystemConfig(key=ANNUAL_FEE_KEY, value=json.dumps(DEFAULT_ANNUAL_FEE, ensure_ascii=False))
        )
    policy_config = session.get(SystemConfig, WORKFLOW_POLICY_KEY)
    if policy_config is None:
        session.add(
            SystemConfig(
                key=WORKFLOW_POLICY_KEY,
                value=json.dumps(DEFAULT_WORKFLOW_POLICY, ensure_ascii=False),
            )
        )
    template_count = session.scalar(select(func.count()).select_from(WorkflowTemplate)) or 0
    if not template_count:
        for name, description, stages in DEFAULT_TEMPLATES:
            session.add(
                WorkflowTemplate(
                    name=name,
                    description=description,
                    stages=json.dumps(stages, ensure_ascii=False),
                )
            )
    session.commit()


def _usage_counts(session: Session, group: str) -> dict[str, int]:
    column = GROUP_COLUMN[group]
    rows = session.execute(select(column, func.count()).group_by(column)).all()
    return {value or "": count for value, count in rows}


def _dict_payload(session: Session, group: str) -> list[dict]:
    usage = _usage_counts(session, group)
    rows = session.scalars(
        select(DictOption)
        .where(DictOption.group == group)
        .order_by(DictOption.sort_order.asc(), DictOption.id.asc())
    ).all()
    return [
        {
            "id": row.id,
            "name": row.name,
            "color": row.color,
            "hint": row.hint,
            "sort_order": index,
            "enabled": row.enabled,
            "usage_count": usage.get(row.name, 0),
        }
        for index, row in enumerate(rows)
    ]


def get_annual_fee_rule(session: Session) -> dict:
    ensure_defaults(session)
    config = session.get(SystemConfig, ANNUAL_FEE_KEY)
    if config is None:
        return dict(DEFAULT_ANNUAL_FEE)
    try:
        rule = json.loads(config.value)
    except json.JSONDecodeError:
        return dict(DEFAULT_ANNUAL_FEE)
    merged = dict(DEFAULT_ANNUAL_FEE)
    merged.update({key: rule[key] for key in DEFAULT_ANNUAL_FEE if key in rule})
    return merged


def update_annual_fee_rule(session: Session, rule: dict) -> dict:
    if rule["urgent_days"] >= rule["warning_days"]:
        raise SettingsError("紧急提醒天数必须小于提前预警天数")
    config = session.get(SystemConfig, ANNUAL_FEE_KEY)
    value = json.dumps(rule, ensure_ascii=False)
    if config is None:
        session.add(SystemConfig(key=ANNUAL_FEE_KEY, value=value))
    else:
        config.value = value
    session.commit()
    return get_annual_fee_rule(session)


def get_workflow_policy(session: Session) -> dict:
    """读取工作流与权限规则（缺失或损坏时回退默认值并补齐）。"""
    ensure_defaults(session)
    config = session.get(SystemConfig, WORKFLOW_POLICY_KEY)
    if config is None:
        return dict(DEFAULT_WORKFLOW_POLICY)
    try:
        stored = json.loads(config.value)
    except json.JSONDecodeError:
        return dict(DEFAULT_WORKFLOW_POLICY)
    policy = dict(DEFAULT_WORKFLOW_POLICY)
    policy.update({key: stored[key] for key in DEFAULT_WORKFLOW_POLICY if key in stored})
    merged_map = dict(DEFAULT_STAGE_STATUS_MAP)
    # 旧版仅配置了归档阶段映射，合并进新的全量阶段映射
    legacy_map = stored.get(LEGACY_CLOSE_MAP_KEY)
    if isinstance(legacy_map, dict):
        merged_map.update(legacy_map)
    if isinstance(policy.get("stage_status_map"), dict):
        merged_map.update(policy["stage_status_map"])
    policy["stage_status_map"] = merged_map
    if not isinstance(policy.get("admins"), list):
        policy["admins"] = []
    return policy


def resolve_legal_status(
    session: Session, stage: str, fallback: str = ""
) -> str:
    """按「阶段 -> 法律状态」映射推导法律状态；未配置时沿用 fallback。"""
    policy = get_workflow_policy(session)
    mapped = (policy["stage_status_map"].get(stage) or "").strip()
    known = set(enabled_options(session, "legal_status"))
    if mapped and mapped in known:
        return mapped
    return fallback


def update_workflow_policy(session: Session, payload: dict) -> dict:
    admins = list(dict.fromkeys(item.strip() for item in payload.get("admins", []) if item.strip()))
    # 当前操作员只是默认操作身份，可以是任何成员；是否有权限由 admins 单独决定
    operator = (payload.get("current_operator") or "").strip()
    known_status = set(enabled_options(session, "legal_status"))
    status_map = payload.get("stage_status_map") or {}
    clean_map = {
        stage: str(status).strip()
        for stage, status in status_map.items()
        if str(stage).strip() and str(status).strip()
    }
    unknown = [status for status in clean_map.values() if status not in known_status]
    if unknown:
        raise SettingsError(f"法律状态「{'、'.join(unknown)}」不在法律状态字典中")
    policy = {
        "admins": admins,
        "current_operator": operator,
        "allow_back": bool(payload.get("allow_back", True)),
        "require_note": bool(payload.get("require_note", False)),
        "stage_status_map": clean_map,
    }
    config = session.get(SystemConfig, WORKFLOW_POLICY_KEY)
    value = json.dumps(policy, ensure_ascii=False)
    if config is None:
        session.add(SystemConfig(key=WORKFLOW_POLICY_KEY, value=value))
    else:
        config.value = value
    session.commit()
    return get_workflow_policy(session)


def is_admin(policy: dict, operator: str) -> bool:
    """管理员名单为空表示不限制；否则必须是名单内成员。"""
    admins = policy.get("admins") or []
    return not admins or operator.strip() in admins


def get_settings(session: Session) -> dict:
    ensure_defaults(session)
    return {
        "dicts": {group: _dict_payload(session, group) for group in DICT_GROUPS},
        "annual_fee": get_annual_fee_rule(session),
        "templates": list_templates(session),
        "workflow_policy": get_workflow_policy(session),
    }


def update_dict(session: Session, group: str, items: list[dict]) -> dict:
    if group not in DICT_GROUPS:
        raise SettingsError(f"未知的字典分组：{group}")

    names = [item["name"].strip() for item in items]
    if any(not name for name in names):
        raise SettingsError("选项名称不能为空")
    if len(set(names)) != len(names):
        raise SettingsError("同一分组内存在重复名称")

    usage = _usage_counts(session, group)
    existing_rows = session.scalars(
        select(DictOption).where(DictOption.group == group)
    ).all()
    by_id = {row.id: row for row in existing_rows}
    keep_ids: set[int] = set()

    for order, item in enumerate(items):
        row = by_id.get(item["id"]) if item.get("id") else None
        name = item["name"].strip()
        if row is None:
            session.add(
                DictOption(
                    group=group,
                    name=name,
                    color=item.get("color", "") or "",
                    hint=item.get("hint", "") or "",
                    sort_order=order,
                    enabled=item.get("enabled", True),
                )
            )
            continue
        keep_ids.add(row.id)
        old_name = row.name
        if old_name != name:
            if group == "stage" and old_name in CLOSED_STAGES:
                raise SettingsError(f"「{old_name}」为系统保留的归档阶段，不能重命名")
            # 重命名级联：同步更新案件数据，避免台账出现脏值
            session.query(IpAsset).filter(GROUP_COLUMN[group] == old_name).update(
                {GROUP_COLUMN[group].key: name}, synchronize_session=False
            )
            usage[name] = usage.pop(old_name, 0)
        row.name = name
        row.color = item.get("color", "") or ""
        row.hint = item.get("hint", "") or ""
        row.sort_order = order
        row.enabled = item.get("enabled", True)
        if not row.enabled and usage.get(name, 0) > 0:
            raise SettingsError(f"「{name}」仍被 {usage[name]} 件案件引用，无法停用")

    # 删除：仅允许删除未被案件引用的选项
    for row in existing_rows:
        if row.id in keep_ids:
            continue
        if usage.get(row.name, 0) > 0:
            raise SettingsError(f"「{row.name}」仍被 {usage[row.name]} 件案件引用，无法删除")
        session.delete(row)

    session.commit()
    return _dict_payload(session, group)


def stage_names(session: Session, enabled_only: bool = True) -> list[str]:
    ensure_defaults(session)
    stmt = select(DictOption).where(DictOption.group == "stage")
    if enabled_only:
        stmt = stmt.where(DictOption.enabled.is_(True))
    rows = session.scalars(stmt.order_by(DictOption.sort_order.asc(), DictOption.id.asc())).all()
    return [row.name for row in rows]


def stage_hints(session: Session) -> dict[str, str]:
    ensure_defaults(session)
    rows = session.scalars(select(DictOption).where(DictOption.group == "stage")).all()
    return {row.name: row.hint for row in rows if row.hint}


def active_stages(session: Session) -> list[str]:
    """进行中阶段（排除归档阶段与草稿），驱动流程看板列。"""
    return [
        name
        for name in stage_names(session)
        if name not in CLOSED_STAGES and name != "草稿"
    ]


def closed_stages(session: Session) -> list[str]:
    """归档阶段（含停用阶段，不含草稿），用于流程汇总与生命周期统计。"""
    names = stage_names(session, enabled_only=False)
    active = set(active_stages(session))
    return [name for name in names if name not in active and name != "草稿"]


def flow_stages(session: Session) -> list[str]:
    """概览页案件流程漏斗：进行中阶段 + 已授权。"""
    names = stage_names(session)
    return [name for name in names if name not in ("草稿", "已驳回", "已失效")]


def upsert_dict_names(session: Session, group: str, names: list[str]) -> int:
    """把 names 里不在字典 group 中的值幂等补进去，enabled=True。返回本次新增条数。"""
    if group not in DICT_GROUPS:
        return 0
    clean = {n.strip() for n in names if n and str(n).strip()}
    if not clean:
        return 0
    existing = {
        row
        for row in session.scalars(
            select(DictOption.name).where(DictOption.group == group)
        ).all()
    }
    added = 0
    for name in clean - existing:
        session.add(
            DictOption(
                group=group,
                name=name,
                enabled=True,
                sort_order=len(existing) + added,
            )
        )
        added += 1
    if added:
        session.commit()
    return added


def sync_dicts_from_assets(session: Session, groups: tuple[str, ...]) -> dict[str, int]:
    """从 ip_assets 表 DISTINCT 读取各字段值，补进对应字典组。

    返回 {group: 本次新增条数} 字典。groups 中不是受控字典的会被跳过。
    """
    stats: dict[str, int] = {}
    for group in groups:
        column = GROUP_COLUMN.get(group)
        if column is None:
            continue
        names = [
            row.strip()
            for (row,) in session.execute(
                select(column).distinct().where(column.isnot(None), column != "")
            ).all()
            if row and str(row).strip()
        ]
        stats[group] = upsert_dict_names(session, group, names)
    return stats


def enabled_options(session: Session, group: str) -> list[str]:
    ensure_defaults(session)
    rows = session.scalars(
        select(DictOption)
        .where(DictOption.group == group, DictOption.enabled.is_(True))
        .order_by(DictOption.sort_order.asc(), DictOption.id.asc())
    ).all()
    return [row.name for row in rows]


def option_colors(session: Session, group: str) -> dict[str, str]:
    ensure_defaults(session)
    rows = session.scalars(select(DictOption).where(DictOption.group == group)).all()
    return {row.name: row.color for row in rows if row.color}


# ---------------------------------------------------------------------------
# 流程模板
# ---------------------------------------------------------------------------


def _template_usage(session: Session) -> dict[int, int]:
    rows = session.execute(
        select(IpAsset.template_id, func.count())
        .where(IpAsset.template_id.is_not(None))
        .group_by(IpAsset.template_id)
    ).all()
    return {template_id or 0: count for template_id, count in rows}


def _template_payload(session: Session, row: WorkflowTemplate, usage: dict[int, int]) -> dict:
    try:
        stages = json.loads(row.stages)
    except json.JSONDecodeError:
        stages = []
    return {
        "id": row.id,
        "name": row.name,
        "description": row.description,
        "stages": stages,
        "usage_count": usage.get(row.id, 0),
    }


def list_templates(session: Session) -> list[dict]:
    ensure_defaults(session)
    usage = _template_usage(session)
    rows = session.scalars(
        select(WorkflowTemplate).order_by(WorkflowTemplate.id.asc())
    ).all()
    return [_template_payload(session, row, usage) for row in rows]


def _validate_template(session: Session, stages: list[str]) -> None:
    known = set(stage_names(session, enabled_only=False))
    unknown = [stage for stage in stages if stage not in known]
    if unknown:
        raise SettingsError(f"阶段「{'、'.join(unknown)}」不在阶段字典中，请先在流程阶段中添加")
    if len(set(stages)) != len(stages):
        raise SettingsError("模板中的阶段不能重复")


def create_template(session: Session, name: str, description: str, stages: list[str]) -> dict:
    upsert_dict_names(session, "stage", stages)
    _validate_template(session, stages)
    row = WorkflowTemplate(
        name=name.strip(),
        description=description.strip(),
        stages=json.dumps(stages, ensure_ascii=False),
    )
    session.add(row)
    session.commit()
    return _template_payload(session, row, _template_usage(session))


def update_template(
    session: Session, template_id: int, name: str, description: str, stages: list[str]
) -> dict | None:
    row = session.get(WorkflowTemplate, template_id)
    if row is None:
        return None
    upsert_dict_names(session, "stage", stages)
    _validate_template(session, stages)
    row.name = name.strip()
    row.description = description.strip()
    row.stages = json.dumps(stages, ensure_ascii=False)
    session.commit()
    usage = _template_usage(session)
    return _template_payload(session, row, usage)


def delete_template(session: Session, template_id: int) -> bool:
    row = session.get(WorkflowTemplate, template_id)
    if row is None:
        return False
    usage = _template_usage(session)
    if usage.get(template_id, 0) > 0:
        raise SettingsError(f"模板「{row.name}」仍被 {usage[template_id]} 件案件使用，无法删除")
    session.delete(row)
    session.commit()
    return True


def template_stage_flow(session: Session, template_id: int | None, stage: str) -> list[dict] | None:
    """按模板生成详情页流程节点；无模板或模板为空时返回 None 走默认流程。"""
    if template_id is None:
        return None
    row = session.get(WorkflowTemplate, template_id)
    if row is None:
        return None
    try:
        stages = json.loads(row.stages)
    except json.JSONDecodeError:
        return None
    if not stages:
        return None
    hints = stage_hints(session)
    closed = all_done = stage in CLOSED_STAGES
    current = stages.index(stage) if stage in stages else None
    flow = []
    for index, name in enumerate(stages):
        if all_done:
            state = "已完成"
        elif current is None:
            state = "未开始"
        elif index < current:
            state = "已完成"
        elif index == current:
            state = "当前环节"
        else:
            state = "未开始"
        flow.append(
            {
                "index": f"{index + 1:02d}",
                "name": name,
                "hint": hints.get(name, ""),
                "state": state,
            }
        )
    if closed:
        for item in flow:
            item["state"] = "已完成"
    return flow
