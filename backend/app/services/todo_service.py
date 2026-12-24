"""待办中心：案件驱动的待办生成/更新/关闭与统一查询。

核心入口 sync_case_todos() 由各业务写入点在 commit 前调用，按 system_configs 中的
todo_rules 规则在同一事务内增改关待办，保证幂等、不漏单。所有动作写 activities 留痕。
"""

from __future__ import annotations

import json
from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.time import utcnow
from app.models.ip import Activity, Deadline, IpAsset, ReviewItem, Task, TodoTag
from app.services import settings_service


ACTIVE_TASK_STATUSES = ("待处理", "处理中", "待复核", "稍后处理")
CLOSED_TASK_STATUSES = ("已完成", "已取消")
VIEW_OPEN_STATUSES = ("待处理", "处理中", "待复核", "稍后处理")
PRIORITY_ORDER = {"高": 0, "普通": 1, "低": 2}

SOURCE_LABELS = {
    "review": "复核",
    "deadline": "期限提醒",
    "material": "材料",
    "manual": "手动",
    "system": "系统",
}

# 缴费期限的类别（与 ip_service.FEE_DEADLINE_KINDS 保持一致，避免循环依赖）
FEE_DEADLINE_KINDS = frozenset({"年费缴纳", "官费缴纳"})

# 规则键（用于推导更精确的展示标签）
OVERDUE_RULE_KEY = "asset_overdue"
DEADLINE_RULE_KEY = "deadline_warning"
RESPONSE_RULE_KEY = "response_on_pending"

# 卡片/详情展示用的语义标签：直接说明待办因何产生，key 同时作为前端配色 class 后缀。
# 比 source_type 更精确：同为 deadline 的「期限提醒」与「案件逾期」在这里分开。
SOURCE_TAG_LABELS = {
    "overdue": "逾期",
    "deadline": "期限",
    "response": "答复",
    "review": "复核",
    "material": "材料",
    "manual": "手动",
    "system": "系统",
}
# source_type 兜底映射（没有更具体规则键时用）
_SOURCE_TYPE_FALLBACK_TAG = {
    "review": "review",
    "deadline": "deadline",
    "material": "material",
    "manual": "manual",
    "system": "system",
}
_RULE_TAGS = {
    OVERDUE_RULE_KEY: "overdue",
    DEADLINE_RULE_KEY: "deadline",
    RESPONSE_RULE_KEY: "response",
}


def source_tag_of(source_type: str, rule_key: str = "") -> str:
    """推导展示用语义标签键：优先按规则键识别更具体的业务语义。"""
    if rule_key in _RULE_TAGS:
        return _RULE_TAGS[rule_key]
    return _SOURCE_TYPE_FALLBACK_TAG.get(source_type, "system")


class TodoError(Exception):
    """业务异常，API 层据 code 映射 HTTP 状态码。"""

    def __init__(self, detail: str, code: int = 409):
        super().__init__(detail)
        self.detail = detail
        self.code = code


# ---------------------------------------------------------------------------
# 规则引擎
# ---------------------------------------------------------------------------


def _load_rules(session: Session) -> dict:
    return settings_service.get_todo_rules(session)


def _resolve_admins(session: Session) -> list[str]:
    policy = settings_service.get_workflow_policy(session)
    return [str(a) for a in (policy.get("admins") or []) if str(a).strip()]


def _resolve_person(value: str, asset: IpAsset | None, admins: list[str]) -> str:
    key = (value or "").strip()
    if key == "admin_role":
        return admins[0] if admins else ""
    if key == "asset_owner":
        return (asset.owner if asset else "") or ""
    if key.startswith("fixed:"):
        return key.split(":", 1)[1].strip()
    return ""


def _resolve_due(rule_due: dict, asset: IpAsset | None, *, source: Deadline | None = None,
                 transition_due: date | None = None) -> date | None:
    rule_due = rule_due or {}
    mode = rule_due.get("mode", "none")
    fallback_days = int(rule_due.get("fallback_days", 3) or 3)
    if mode == "asset_due":
        return (asset.due_on if asset else None) or date.today() + timedelta(days=fallback_days)
    if mode == "transition_due":
        return transition_due or (asset.due_on if asset else None) or date.today() + timedelta(days=fallback_days)
    if mode == "fixed_days":
        return date.today() + timedelta(days=int(rule_due.get("days", fallback_days)))
    if mode == "source_due" and source is not None:
        return source.due_on
    return None


def _format_dedupe(template: str, *, asset_id: int | None, rule_key: str,
                   source_id: int | None) -> str:
    if not template:
        return ""
    return (
        template.replace("{asset_id}", str(asset_id or 0))
        .replace("{rule_key}", rule_key)
        .replace("{source_id}", str(source_id or 0))
        .replace("{date}", date.today().isoformat())
    )


def _condition_match(conditions: dict, *, from_stage: str = "", to_stage: str = "",
                     asset: IpAsset | None = None) -> bool:
    if not conditions:
        return True
    if "to_stage" in conditions:
        allowed = [str(x) for x in (conditions.get("to_stage") or [])]
        if allowed and to_stage not in allowed:
            return False
    if "from_stage" in conditions:
        allowed = [str(x) for x in (conditions.get("from_stage") or [])]
        if allowed and from_stage not in allowed:
            return False
    if asset is not None:
        field_map = {
            "ip_type": asset.ip_type,
            "company": asset.company,
            "center": asset.center,
            "template_id": str(asset.template_id or ""),
            "legal_status": asset.legal_status,
        }
        for key, value in field_map.items():
            if key in conditions:
                allowed = [str(x) for x in (conditions.get(key) or [])]
                if allowed and value not in allowed:
                    return False
    return True


def _find_task_by_dedupe(session: Session, dedupe_key: str) -> Task | None:
    if not dedupe_key:
        return None
    return session.scalar(select(Task).where(Task.dedupe_key == dedupe_key))


def _add_activity(
    session: Session,
    asset_id: int | None,
    title: str,
    detail: str = "",
    operator: str = "",
) -> None:
    session.add(
        Activity(
            asset_id=asset_id,
            title=title,
            detail=detail[:256],
            operator=(operator or "")[:64],
        )
    )


def _create_review_todo(session: Session, asset: IpAsset, rule: dict, cfg: dict,
                        admins: list[str], *, dedupe_key: str, operator: str) -> bool:
    """创建复核待办（ReviewItem + Task 关联）；命中幂等键则跳过。"""
    existing = _find_task_by_dedupe(session, dedupe_key)
    if existing is not None:
        # 幂等命中：补齐缺失的复核人，但不刷新时间戳（避免定时扫描反复改动 updated_at）
        if not existing.reviewer and not existing.manual_override:
            action = rule.get("action") or {}
            existing.reviewer = _resolve_person(action.get("reviewer", ""), asset, admins)
        return False

    action = rule.get("action") or {}
    checklist_key = str(action.get("checklist_key") or "")
    checklist = (cfg.get("checklists") or {}).get(checklist_key) or []
    title = str(action.get("title") or rule.get("name") or "待复核")
    reviewer = _resolve_person(action.get("reviewer", ""), asset, admins)
    due_on = _resolve_due(action.get("due") or {}, asset)

    review = ReviewItem(
        asset_id=asset.id,
        title=title,
        status="待复核",
        checklist=json.dumps(checklist, ensure_ascii=False),
        checklist_checked=json.dumps([False] * len(checklist)),
        due_on=due_on,
    )
    session.add(review)
    session.flush()

    task = Task(
        asset_id=asset.id,
        title=title,
        assignee=asset.owner or "",
        reviewer=reviewer,
        created_by=operator or "system",
        status="待复核",
        priority=str(action.get("priority") or "普通"),
        due_on=due_on,
        kind="复核",
        source_type="review",
        source_id=review.id,
        rule_key=str(rule.get("key") or ""),
        dedupe_key=dedupe_key,
        tags="[]",
        created_at=utcnow(),
        updated_at=utcnow(),
    )
    session.add(task)
    session.flush()
    review.todo_id = task.id
    _add_activity(session, asset.id, "派发复核待办",
                  f"规则「{rule.get('name', rule.get('key'))}」生成：{title}",
                  operator=operator)
    return True


def _create_general_todo(session: Session, asset: IpAsset, rule: dict, admins: list[str],
                         *, dedupe_key: str, operator: str, source_type: str = "system",
                         source_id: int | None = None, transition_due: date | None = None,
                         deadline: Deadline | None = None, due: date | None = None) -> bool:
    existing = _find_task_by_dedupe(session, dedupe_key)
    if existing is not None:
        # 幂等命中：不改动已存在待办，避免定时扫描反复刷新时间戳
        return False
    action = rule.get("action") or {}
    if deadline is not None:
        # 期限提醒走简单规则：标题直接带上期限名称与业务类型，优先级普通
        title = _deadline_reminder_title(deadline)
        assignee = _resolve_person(action.get("assignee", "asset_owner"), asset, admins)
        priority = "普通"
        kind = _deadline_reminder_kind(deadline)
    else:
        title = str(action.get("title") or rule.get("name") or "待处理")
        assignee = _resolve_person(action.get("assignee", "asset_owner"), asset, admins)
        priority = str(action.get("priority") or "普通")
        kind = str(action.get("kind") or source_type)
    if due is None:
        due = _resolve_due(action.get("due") or {}, asset, source=deadline, transition_due=transition_due)
    task = Task(
        asset_id=asset.id,
        title=title[:128],
        assignee=assignee,
        created_by=operator or "system",
        status="待处理",
        priority=priority,
        due_on=due,
        kind=kind,
        source_type=source_type,
        source_id=source_id,
        rule_key=str(rule.get("key") or ""),
        dedupe_key=dedupe_key,
        tags="[]",
        note=_deadline_reminder_note(deadline) if deadline is not None else "",
        created_at=utcnow(),
        updated_at=utcnow(),
    )
    session.add(task)
    _add_activity(session, asset.id, "生成待办",
                  f"规则「{rule.get('name', rule.get('key'))}」生成：{title}",
                  operator=operator)
    return True


def _close_todos(session: Session, asset_id: int, *, source_type: str = "",
                 source_id: int | None = None, operator: str = "", rule_key: str = "") -> int:
    stmt = select(Task).where(Task.asset_id == asset_id, Task.status.in_(ACTIVE_TASK_STATUSES))
    if source_type:
        stmt = stmt.where(Task.source_type == source_type)
    if source_id is not None:
        stmt = stmt.where(Task.source_id == source_id)
    closed = 0
    for task in session.scalars(stmt).all():
        task.status = "已完成"
        task.completed_by = operator or "system"
        task.completed_at = utcnow()
        if task.source_type == "review" and task.source_id:
            review = session.get(ReviewItem, task.source_id)
            if review and review.status == "待复核":
                review.status = "已取消"
                review.decided_at = utcnow()
                review.decided_by = operator or "system"
        closed += 1
    if closed:
        _add_activity(session, asset_id, "关闭待办",
                      f"规则「{rule_key or 'system'}」自动关闭 {closed} 条待办",
                      operator=operator)
    return closed


def _sync_owner(session: Session, asset_id: int, owner: str) -> int:
    count = 0
    for task in session.scalars(
        select(Task).where(
            Task.asset_id == asset_id,
            Task.status.in_(ACTIVE_TASK_STATUSES),
            Task.manual_override.is_(False),
        )
    ).all():
        task.assignee = owner
        task.updated_at = utcnow()
        count += 1
    return count


def _sync_due(session: Session, asset_id: int, due_on: date | None) -> int:
    count = 0
    for task in session.scalars(
        select(Task).where(
            Task.asset_id == asset_id,
            Task.status.in_(ACTIVE_TASK_STATUSES),
            Task.manual_override.is_(False),
        )
    ).all():
        task.due_on = due_on
        task.updated_at = utcnow()
        count += 1
    return count


def _apply_action(session: Session, asset: IpAsset, rule: dict, cfg: dict, admins: list[str],
                  *, event: str, operator: str, context: dict, dedupe_key: str) -> dict:
    action = rule.get("action") or {}
    kind = str(action.get("type") or "")
    stats = {"created": 0, "updated": 0, "closed": 0}

    if kind == "create_review":
        if _create_review_todo(session, asset, rule, cfg, admins,
                               dedupe_key=dedupe_key, operator=operator):
            stats["created"] += 1
    elif kind == "create_task":
        source_type = str(action.get("source_type") or "system")
        if _create_general_todo(
            session, asset, rule, admins, dedupe_key=dedupe_key, operator=operator,
            source_type=source_type, source_id=context.get("deadline_id"),
            transition_due=context.get("transition_due"), deadline=context.get("deadline"),
            due=context.get("due"),
        ):
            stats["created"] += 1
    elif kind == "close_todos":
        stats["closed"] += _close_todos(
            session, asset.id,
            source_type=str(action.get("source_type") or ""),
            source_id=context.get("review_id") or context.get("source_id"),
            operator=operator, rule_key=str(rule.get("key") or ""),
        )
    elif kind in ("close_all", "close_todos_all"):
        stats["closed"] += _close_todos(
            session, asset.id, operator=operator, rule_key=str(rule.get("key") or "")
        )
    elif kind == "sync_owner":
        stats["updated"] += _sync_owner(session, asset.id, asset.owner or "")
    elif kind == "sync_due":
        stats["updated"] += _sync_due(session, asset.id, asset.due_on)
    elif kind == "combo":
        for sub in action.get("steps") or []:
            if not isinstance(sub, dict):
                continue
            sub_rule = dict(rule)
            sub_rule["action"] = sub
            sub_stats = _apply_action(
                session, asset, sub_rule, cfg, admins, event=event,
                operator=operator, context=context, dedupe_key=dedupe_key,
            )
            for key in stats:
                stats[key] += sub_stats.get(key, 0)
    return stats


def sync_case_todos(session: Session, asset_id: int | None, event: str, *,
                    operator: str = "", context: dict | None = None) -> dict:
    """案件事件统一入口，按规则引擎同步待办；不 commit，由调用方在同事务内提交。"""
    result = {"created": 0, "updated": 0, "closed": 0, "skipped": 0}
    if asset_id is None:
        return result
    cfg = _load_rules(session)
    if not cfg.get("enabled", True):
        result["skipped"] = 1
        return result
    asset = session.get(IpAsset, asset_id)
    if asset is None:
        return result
    context = context or {}
    admins = _resolve_admins(session)

    for rule in cfg.get("rules") or []:
        if not isinstance(rule, dict) or not rule.get("enabled", True):
            continue
        if rule.get("event") != event:
            continue
        conditions = dict(rule.get("conditions") or {})
        if event == "review_decided":
            decision = conditions.pop("decision", None)
            if decision and context.get("decision") not in [str(x) for x in decision]:
                continue
        changed_fields = conditions.pop("changed_fields", None)
        if changed_fields:
            touched = set(context.get("changed_fields") or [])
            if not touched.intersection([str(x) for x in changed_fields]):
                continue
        if not _condition_match(
            conditions,
            from_stage=str(context.get("from_stage") or ""),
            to_stage=str(context.get("to_stage") or asset.stage),
            asset=asset,
        ):
            continue

        dedupe_key = _format_dedupe(
            str(rule.get("dedupe") or ""),
            asset_id=asset.id,
            rule_key=str(rule.get("key") or ""),
            source_id=context.get("review_id") or context.get("deadline_id") or context.get("source_id"),
        )
        stats = _apply_action(
            session, asset, rule, cfg, admins, event=event, operator=operator,
            context=context, dedupe_key=dedupe_key,
        )
        for key in ("created", "updated", "closed"):
            result[key] += stats.get(key, 0)
    return result


def close_overdue_todos(session: Session, asset_id: int, *, operator: str = "") -> int:
    """关闭某案件下尚未完成的逾期提醒待办（标记已处理 / 转失效时调用）。"""
    closed = 0
    for task in session.scalars(
        select(Task).where(
            Task.asset_id == asset_id,
            Task.rule_key == OVERDUE_RULE_KEY,
            Task.status.in_(ACTIVE_TASK_STATUSES),
        )
    ).all():
        task.status = "已完成"
        task.completed_by = operator or "system"
        task.completed_at = utcnow()
        task.updated_at = utcnow()
        closed += 1
    return closed


def assign_overdue_followup(
    session: Session, asset: IpAsset, assignee: str, *, operator: str = "system", note: str = ""
) -> Task:
    """指派跟进：确保该案件有一条指派给新负责人的未完成逾期跟进待办。"""
    existing = session.scalar(
        select(Task)
        .where(
            Task.asset_id == asset.id,
            Task.rule_key == OVERDUE_RULE_KEY,
            Task.status.in_(ACTIVE_TASK_STATUSES),
        )
        .order_by(Task.id.desc())
    )
    if existing is not None:
        existing.assignee = assignee
        existing.updated_at = utcnow()
        if note and not existing.manual_override:
            existing.note = note[:256]
        return existing

    title = f"跟进逾期案件：{asset.name}"[:128]
    dedupe_key = f"overdue:{asset.id}:{asset.due_on.isoformat() if asset.due_on else ''}"
    previous = _find_task_by_dedupe(session, dedupe_key)
    if previous is not None:
        # 同一逾期周期曾生成过提醒待办（已关闭）：重新激活并指派给新负责人
        previous.title = title
        previous.assignee = assignee
        previous.status = "待处理"
        previous.completed_at = None
        previous.completed_by = ""
        previous.updated_at = utcnow()
        if note:
            previous.note = note[:256]
        return previous
    task = Task(
        asset_id=asset.id,
        title=title,
        assignee=assignee,
        created_by=operator or "system",
        status="待处理",
        priority="高",
        due_on=asset.due_on,
        kind="逾期处理",
        source_type="deadline",
        rule_key=OVERDUE_RULE_KEY,
        dedupe_key=dedupe_key,
        tags="[]",
        note=note[:256],
        created_at=utcnow(),
        updated_at=utcnow(),
    )
    session.add(task)
    _add_activity(
        session,
        asset.id,
        "生成待办",
        f"指派逾期跟进：{title}（负责人：{assignee}）",
        operator=operator,
    )
    return task


def ensure_overdue_asset_todos(session: Session, *, operator: str = "system") -> dict:
    """每日兜底扫描：为截止日已过且未处理、未归档的案件自动生成逾期提醒待办。

    幂等键按「案件 + 截止日」生成：同一逾期周期只生成一条；顺延后未完成待办
    会随期限同步更新，不会重复提醒。已标记「已处理」/已归档的案件跳过。
    """
    today = date.today()
    closed_stages = set(settings_service.CLOSED_STAGES)
    cleanup = settings_service.get_overdue_cleanup(session)
    cleanup_cutoff = (
        settings_service.overdue_cutoff(cleanup, today)
        if cleanup["enabled"] and cleanup["include_todos"]
        else None
    )
    assets = session.scalars(
        select(IpAsset).where(
            IpAsset.due_on.is_not(None),
            IpAsset.due_on < today,
        )
    ).all()
    result = {"created": 0, "skipped": 0}
    for asset in assets:
        if asset.stage in closed_stages or (asset.overdue_action or "") == "已处理":
            continue
        # 已超出自动清理窗口的案件不再重新生成逾期待办，避免「清了又建」
        if cleanup_cutoff is not None and asset.due_on <= cleanup_cutoff:
            continue
        dedupe_key = f"overdue:{asset.id}:{asset.due_on.isoformat()}"
        existing = _find_task_by_dedupe(session, dedupe_key)
        if existing is not None:
            result["skipped"] += 1
            continue
        # 同一案件已有其它截止日生成的未完成逾期待办（如改了截止日）：不再重复创建
        open_task = session.scalar(
            select(Task).where(
                Task.asset_id == asset.id,
                Task.rule_key == OVERDUE_RULE_KEY,
                Task.status.in_(ACTIVE_TASK_STATUSES),
            )
        )
        if open_task is not None:
            open_task.due_on = asset.due_on
            open_task.assignee = asset.owner or open_task.assignee
            open_task.updated_at = utcnow()
            result["skipped"] += 1
            continue
        overdue_days = (today - asset.due_on).days
        title = f"处理逾期案件：{asset.name}"[:128]
        task = Task(
            asset_id=asset.id,
            title=title,
            assignee=asset.owner or "",
            created_by=operator,
            status="待处理",
            priority="高",
            due_on=asset.due_on,
            kind="逾期处理",
            source_type="deadline",
            rule_key=OVERDUE_RULE_KEY,
            dedupe_key=dedupe_key,
            tags="[]",
            created_at=utcnow(),
            updated_at=utcnow(),
        )
        session.add(task)
        result["created"] += 1
        _add_activity(
            session,
            asset.id,
            "生成待办",
            f"案件已逾期 {overdue_days} 天，自动生成逾期提醒待办：{title}",
            operator=operator,
        )
    if result["created"]:
        session.commit()
    return result


DEADLINE_RULE_KEY = "deadline_warning"


def _deadline_reminder_title(deadline: Deadline) -> str:
    prefix = "缴费提醒" if deadline.kind in FEE_DEADLINE_KINDS else "流程提醒"
    return f"{prefix}：{deadline.title}"[:128]


def _deadline_reminder_kind(deadline: Deadline) -> str:
    return "缴费提醒" if deadline.kind in FEE_DEADLINE_KINDS else "流程提醒"


def _deadline_reminder_note(deadline: Deadline) -> str:
    category = "缴费期限" if deadline.kind in FEE_DEADLINE_KINDS else "案件流程"
    return f"{category} · {deadline.kind} · 截止 {deadline.due_on.isoformat()}"[:256]


def _deadline_reminder_enabled(session: Session) -> bool:
    """是否开启「设置期限后生成一条提醒待办」（待办规则面板的唯一开关）。"""
    cfg = _load_rules(session)
    if not cfg.get("enabled", True):
        return False
    for rule in cfg.get("rules") or []:
        if isinstance(rule, dict) and rule.get("key") == DEADLINE_RULE_KEY:
            return bool(rule.get("enabled", False))
    return False


def _deadline_tasks(session: Session, deadline_id: int) -> list[Task]:
    """某条期限对应的提醒待办（自动生成或指派跟进时生成，均挂在 deadline 上）。"""
    return list(
        session.scalars(
            select(Task).where(
                Task.source_type == "deadline",
                Task.source_id == deadline_id,
                Task.rule_key == DEADLINE_RULE_KEY,
            )
        ).all()
    )


def close_deadline_todos(session: Session, deadline_id: int, *, operator: str = "") -> int:
    """期限已完成：关闭挂在它上面的未完成提醒待办。"""
    closed = 0
    now = utcnow()
    for task in _deadline_tasks(session, deadline_id):
        if task.status in ACTIVE_TASK_STATUSES:
            task.status = "已完成"
            task.completed_by = operator or "system"
            task.completed_at = now
            task.updated_at = now
            closed += 1
    return closed


def delete_deadline_todos(session: Session, deadline_id: int) -> int:
    """期限被删除：连带删除它的提醒待办，不在已完成列表里留下无主提醒。"""
    deleted = 0
    for task in _deadline_tasks(session, deadline_id):
        session.delete(task)
        deleted += 1
    return deleted


def sync_deadline_warning(
    session: Session, deadline: Deadline, *, asset: IpAsset | None = None,
    operator: str = "",
) -> dict:
    """期限新增/编辑/延期后的提醒待办同步（简单模式，不依赖规则引擎）。

    - 期限已完成：关闭其未完成提醒待办；
    - 期限待处理：已有待办则同步标题、类型、截止日与备注；曾关闭过的重新激活；
      没有任何待办且「期限提醒」开关开启时补建一条简单提醒待办。
    """
    stats = {"created": 0, "updated": 0, "closed": 0}
    if deadline.status == "已完成":
        stats["closed"] = close_deadline_todos(session, deadline.id, operator=operator)
        return stats
    if asset is None and deadline.asset_id:
        asset = session.get(IpAsset, deadline.asset_id)
    tasks = sorted(_deadline_tasks(session, deadline.id), key=lambda t: t.id)
    active = [t for t in tasks if t.status in ACTIVE_TASK_STATUSES]
    now = utcnow()
    title = _deadline_reminder_title(deadline)
    kind = _deadline_reminder_kind(deadline)
    note = _deadline_reminder_note(deadline)
    if active:
        for task in active:
            task.title = title
            task.kind = kind
            task.due_on = deadline.due_on
            task.note = note
            if asset is not None and not task.assignee:
                task.assignee = asset.owner or ""
            task.updated_at = now
            stats["updated"] += 1
        return stats
    if not _deadline_reminder_enabled(session):
        return stats
    if tasks:
        # 曾关闭过的提醒待办随期限重新打开
        task = tasks[-1]
        task.title = title
        task.kind = kind
        task.due_on = deadline.due_on
        task.note = note
        task.status = "待处理"
        task.completed_at = None
        task.completed_by = ""
        if asset is not None:
            task.assignee = asset.owner or task.assignee
        task.updated_at = now
        stats["updated"] += 1
        return stats
    session.add(
        Task(
            asset_id=deadline.asset_id,
            title=title,
            assignee=(asset.owner if asset else "") or "",
            created_by=operator or "system",
            status="待处理",
            priority="普通",
            due_on=deadline.due_on,
            kind=kind,
            source_type="deadline",
            source_id=deadline.id,
            rule_key=DEADLINE_RULE_KEY,
            dedupe_key=f"deadline:{deadline.id}:{DEADLINE_RULE_KEY}",
            tags="[]",
            note=note,
            created_at=now,
            updated_at=now,
        )
    )
    stats["created"] += 1
    return stats


def assign_deadline_followup(
    session: Session, deadline: Deadline, asset: IpAsset, assignee: str, *,
    operator: str = "system", note: str = "",
) -> Task:
    """指派跟进期限：确保有一条指派给新负责人的未完成期限提醒待办。"""
    now = utcnow()
    title = _deadline_reminder_title(deadline)
    kind = _deadline_reminder_kind(deadline)
    reminder_note = _deadline_reminder_note(deadline)
    if note:
        reminder_note = f"{reminder_note} · 指派说明：{note}"[:256]
    tasks = sorted(_deadline_tasks(session, deadline.id), key=lambda t: t.id)
    active = [t for t in tasks if t.status in ACTIVE_TASK_STATUSES]
    target = active[-1] if active else (tasks[-1] if tasks else None)
    if target is not None:
        target.title = title
        target.kind = kind
        target.assignee = assignee
        target.due_on = deadline.due_on
        target.status = "待处理"
        target.completed_at = None
        target.completed_by = ""
        target.priority = "普通"
        target.note = reminder_note
        target.updated_at = now
        return target
    task = Task(
        asset_id=asset.id,
        title=title,
        assignee=assignee,
        created_by=operator or "system",
        status="待处理",
        priority="普通",
        due_on=deadline.due_on,
        kind=kind,
        source_type="deadline",
        source_id=deadline.id,
        rule_key=DEADLINE_RULE_KEY,
        dedupe_key=f"deadline:{deadline.id}:{DEADLINE_RULE_KEY}",
        tags="[]",
        note=reminder_note,
        created_at=now,
        updated_at=now,
    )
    session.add(task)
    return task


def scan_deadline_todos(session: Session, *, operator: str = "system") -> dict:
    """每日兜底扫描：为未完成且已核验的期限补建期限待办（幂等，不重复）。

    正常新增期限时已由 create_deadline 触发 deadline_changed；本扫描用于补齐
    历史数据或漏触发的记录。命中幂等键的规则引擎会自动跳过。
    """
    result = {"created": 0, "updated": 0, "closed": 0, "skipped": 0}
    deadlines = session.scalars(
        select(Deadline).where(Deadline.status != "已完成")
    ).all()
    for deadline in deadlines:
        if deadline.asset_id is None:
            continue
        asset = session.get(IpAsset, deadline.asset_id)
        stats = sync_deadline_warning(session, deadline, asset=asset, operator=operator)
        for key in ("created", "updated", "closed"):
            result[key] += stats.get(key, 0)
    if result["created"] or result["updated"] or result["closed"]:
        session.commit()
    return result


# ---------------------------------------------------------------------------
# 决策闭环
# ---------------------------------------------------------------------------


def _review_pending(session: Session, task: Task) -> bool:
    """该任务是否为「尚需复核决策」的复核任务。

    不能只看 task.status == "待复核"：历史数据里存在复核记录已决策、
    任务状态却仍为「待处理」的脏数据；反之，任务状态被误改也不应绕过复核决策。
    一律以关联的 ReviewItem 为准。
    """
    if task.source_type != "review" or not task.source_id:
        return False
    if task.status == "待复核":
        return True
    review = session.get(ReviewItem, task.source_id)
    return review is not None and review.status == "待复核"


def reconcile_review_todos(session: Session, *, operator: str = "system") -> dict:
    """修正遗留复核待办：复核记录已决策但任务仍活跃时，关闭任务并留痕。

    避免「待办复核」里挂着永远无法复核、也永远不会被规则关闭的僵尸任务。
    """
    closed = 0
    now = utcnow()
    tasks = session.scalars(
        select(Task).where(
            Task.source_type == "review",
            Task.status.in_(ACTIVE_TASK_STATUSES),
        )
    ).all()
    for task in tasks:
        if not task.source_id:
            continue
        review = session.get(ReviewItem, task.source_id)
        if review is None or review.status == "待复核":
            continue
        task.status = "已完成"
        task.completed_by = operator
        task.completed_at = now
        task.updated_at = now
        _add_activity(
            session, task.asset_id, "复核待办归档",
            f"{task.title}（复核结果：{review.status}）", operator=operator,
        )
        closed += 1
    if closed:
        session.commit()
    return {"closed": closed}


def decide_review(session: Session, todo_id: int, decision: str, note: str,
                  *, checklist_checked: list[bool] | None = None, operator: str = "") -> dict | None:
    """复核决策：校验要点与状态，回写复核与待办，驱动阶段流转与后续规则。"""
    task = session.get(Task, todo_id)
    if task is None:
        return None
    if task.source_type != "review" or not task.source_id:
        raise TodoError("该事项不是复核任务", 409)
    if task.status != "待复核":
        raise TodoError("该事项已处理，不能重复操作", 409)
    if decision not in ("通过复核", "退回修改"):
        raise TodoError("决策只能是「通过复核」或「退回修改」", 422)

    review = session.get(ReviewItem, task.source_id)
    if review is None:
        raise TodoError("复核详情不存在", 404)
    checklist = _parse_list(review.checklist)
    cfg = _load_rules(session)
    checked = checklist_checked if checklist_checked is not None else [False] * len(checklist)
    if len(checked) != len(checklist):
        checked = (checked + [False] * len(checklist))[:len(checklist)]

    if decision == "通过复核" and cfg.get("require_all_checklist", True) and checklist:
        if not all(checked):
            raise TodoError("请先完成全部复核要点", 422)

    review.status = decision
    review.note = note or ""
    review.decided_by = operator or ""
    review.decided_at = utcnow()
    review.checklist_checked = json.dumps(checked)
    task.status = "已完成"
    task.completed_by = operator or "system"
    task.completed_at = utcnow()
    task.updated_at = utcnow()

    asset = session.get(IpAsset, task.asset_id) if task.asset_id else None
    from_stage = asset.stage if asset else ""
    to_stage = from_stage
    if asset and decision == "通过复核" and from_stage in ("审核中", "待提交"):
        to_stage = "待提交" if from_stage == "审核中" else "提交跟进"
        asset.stage = to_stage
        asset.updated_at = utcnow()
    elif asset and decision == "退回修改" and cfg.get("auto_back_stage_on_return", False):
        to_stage = "撰写中"
        asset.stage = to_stage
        asset.updated_at = utcnow()

    _add_activity(session, task.asset_id, f"复核{decision}",
                  note or f"{task.title} {decision}", operator=operator)

    # 复核决策规则：关闭旧待办、退回时生成补正任务
    sync_case_todos(
        session, task.asset_id, "review_decided", operator=operator,
        context={"decision": decision, "review_id": review.id,
                 "source_id": review.id, "asset_id": task.asset_id, "to_stage": to_stage},
    )
    # 阶段流转规则：通过后按新阶段生成下一阶段复核/任务
    if to_stage != from_stage:
        sync_case_todos(
            session, task.asset_id, "stage_changed", operator=operator,
            context={"from_stage": from_stage, "to_stage": to_stage},
        )
    session.commit()
    return {
        "todo_id": task.id,
        "status": task.status,
        "review_status": review.status,
        "stage": to_stage,
    }


# ---------------------------------------------------------------------------
# 待办 CRUD
# ---------------------------------------------------------------------------


def _parse_list(value: str | None) -> list:
    try:
        parsed = json.loads(value or "[]")
        return parsed if isinstance(parsed, list) else []
    except (ValueError, TypeError):
        return []


def create_manual_todo(session: Session, payload: dict, *, operator: str = "") -> dict:
    asset_id = payload.get("asset_id") or None
    asset = session.get(IpAsset, asset_id) if asset_id else None
    if asset_id and asset is None:
        raise TodoError("关联案件不存在", 404)
    assignee = str(payload.get("assignee") or "").strip()
    if not assignee and asset is not None:
        assignee = asset.owner or ""
    task = Task(
        asset_id=asset_id,
        title=str(payload.get("title") or "").strip(),
        assignee=assignee,
        external_owner=str(payload.get("external_owner") or "").strip(),
        created_by=operator or "manual",
        status="待处理",
        priority=str(payload.get("priority") or "普通"),
        due_on=payload.get("due_on"),
        kind="手动待办",
        source_type="manual",
        tags=json.dumps(payload.get("tags") or [], ensure_ascii=False),
        note=str(payload.get("note") or "").strip(),
        reminder_enabled=payload.get("reminder_enabled"),
        reminder_days_before=payload.get("reminder_days_before"),
        reminder_time=str(payload.get("reminder_time") or ""),
        created_at=utcnow(),
        updated_at=utcnow(),
    )
    if not task.title:
        raise TodoError("标题不能为空", 422)
    session.add(task)
    session.commit()
    return _todo_item(session, task)


def patch_todo(session: Session, todo_id: int, payload: dict, *, operator: str = "") -> dict:
    task = session.get(Task, todo_id)
    if task is None:
        raise TodoError("待办事项不存在", 404)
    status = payload.get("status")
    if status is not None:
        if _review_pending(session, task):
            raise TodoError("复核任务请通过「通过复核 / 退回修改」处理，不能直接修改状态", 409)
        if status not in ACTIVE_TASK_STATUSES + CLOSED_TASK_STATUSES:
            raise TodoError("无效的待办状态", 422)
        if task.rule_key == DEADLINE_RULE_KEY and task.source_id:
            deadline = session.get(Deadline, task.source_id)
            if status == "已完成" and deadline is not None and deadline.status != "已完成":
                # 期限提醒勾选完成 = 同步办结对应期限（缴费期限会继续同步费用台账）
                from app.schemas.ip import DeadlineHandle
                from app.services import ip_service

                try:
                    ip_service.handle_deadline(
                        session,
                        deadline.id,
                        DeadlineHandle(
                            action="办结",
                            note="由待办标记完成同步办结",
                            operator=operator or "",
                        ),
                    )
                except Exception as exc:  # OverdueError 等业务异常
                    raise TodoError(str(exc), 409) from exc
                refreshed = session.get(Task, todo_id)
                return _todo_item(session, refreshed or task)
            if (
                status not in CLOSED_TASK_STATUSES
                and deadline is not None
                and deadline.status == "已完成"
            ):
                raise TodoError(
                    "对应期限已办结，如需重新办理请先在期限管理中重新打开期限", 409
                )
        if status in CLOSED_TASK_STATUSES:
            task.completed_by = operator or "manual"
            task.completed_at = utcnow()
        else:
            task.completed_by = ""
            task.completed_at = None
        task.status = status
    if "starred" in payload:
        task.starred = bool(payload["starred"])
    is_reminder = (
        task.rule_key == DEADLINE_RULE_KEY
        and bool(task.source_id)
        and session.get(Deadline, task.source_id) is not None
    )
    if is_reminder:
        if "title" in payload and str(payload["title"] or "").strip() != (task.title or ""):
            raise TodoError("期限提醒的标题随期限同步，请在「期限管理」中修改对应期限", 409)
        if "due_on" in payload and payload["due_on"] != task.due_on:
            raise TodoError("期限提醒的截止日随期限同步，请在「期限管理」中修改截止日期", 409)
        if "priority" in payload and str(payload["priority"]) != task.priority:
            raise TodoError("期限提醒固定为普通优先级，无需单独调整", 409)
    if "priority" in payload:
        task.priority = str(payload["priority"])
    if "due_on" in payload:
        task.due_on = payload["due_on"]
        task.manual_override = True
    if "assignee" in payload:
        task.assignee = str(payload["assignee"] or "").strip()
        task.manual_override = True
    if "external_owner" in payload:
        task.external_owner = str(payload["external_owner"] or "").strip()
        task.manual_override = True
    if "title" in payload:
        title = str(payload["title"] or "").strip()
        if not title:
            raise TodoError("待办标题不能为空", 422)
        task.title = title
        task.manual_override = True
    if "note" in payload:
        task.note = str(payload["note"] or "").strip()
    if "tags" in payload:
        task.tags = json.dumps(payload["tags"] or [], ensure_ascii=False)
    if "reminder_enabled" in payload:
        # None 表示清除任务级覆盖、回到系统默认
        task.reminder_enabled = payload["reminder_enabled"]
    if "reminder_days_before" in payload:
        task.reminder_days_before = payload["reminder_days_before"]
    if "reminder_time" in payload:
        task.reminder_time = str(payload["reminder_time"] or "")
    task.updated_at = utcnow()
    session.commit()
    return _todo_item(session, task)


def delete_todo(session: Session, todo_id: int, *, operator: str = "") -> bool:
    """删除待办；若为尚未决策的复核任务，同时移除关联的待复核记录。"""
    task = session.get(Task, todo_id)
    if task is None:
        return False
    if task.source_type == "review" and task.source_id:
        review = session.get(ReviewItem, task.source_id)
        if review is not None and review.todo_id == task.id and review.status == "待复核":
            session.delete(review)
    _add_activity(
        session, task.asset_id, "删除待办", f"{task.title}（{task.source_type}）",
        operator=operator,
    )
    session.delete(task)
    session.commit()
    return True


def batch_todos(session: Session, ids: list[int], op: str, value: str = "", *, operator: str = "") -> int:
    if not ids or op not in ("complete", "star", "unstar", "later", "tag", "untag", "cancel", "assign", "todo"):
        raise TodoError("批量操作参数无效", 422)
    tasks = session.scalars(select(Task).where(Task.id.in_(ids))).all()
    if op in ("complete", "todo", "cancel") and any(
        _review_pending(session, task) for task in tasks
    ):
        raise TodoError("选中的事项包含复核任务，请在右侧完成「通过复核 / 退回修改」", 409)
    if op in ("complete", "cancel") and any(
        task.rule_key == DEADLINE_RULE_KEY and task.source_id for task in tasks
    ):
        raise TodoError(
            "选中的事项包含期限提醒，请在卡片上点击「办理期限」完成对应期限", 409
        )
    count = 0
    for task in tasks:
        if op in ("complete", "todo"):
            task.status = "已完成" if op == "complete" else "待处理"
            task.completed_by = operator if op == "complete" else ""
            task.completed_at = utcnow() if op == "complete" else None
        elif op == "cancel":
            task.status = "已取消"
            task.completed_by = operator
            task.completed_at = utcnow()
        elif op == "star":
            task.starred = True
        elif op == "unstar":
            task.starred = False
        elif op == "later":
            task.status = "稍后处理"
        elif op in ("tag", "untag"):
            tags = _parse_list_str(task.tags)
            if op == "tag" and value and value not in tags:
                tags.append(value)
            elif op == "untag" and value in tags:
                tags.remove(value)
            task.tags = json.dumps(tags, ensure_ascii=False)
        elif op == "assign":
            task.assignee = value
            task.manual_override = True
        task.updated_at = utcnow()
        count += 1
    session.commit()
    return count


def _parse_list_str(value: str | None) -> list[str]:
    parsed = _parse_list(value)
    return [str(x) for x in parsed]


# ---------------------------------------------------------------------------
# 查询与序列化
# ---------------------------------------------------------------------------


def _due_meta(due_on: date | None) -> tuple[int | None, str]:
    if not due_on:
        return None, "待定"
    days = (due_on - date.today()).days
    if days < 0:
        return days, "已逾期"
    if days == 0:
        return days, "今天到期"
    return days, f"{days} 天后到期"


def _todo_item(session: Session, task: Task, asset: IpAsset | None = None) -> dict:
    if asset is None and task.asset_id:
        asset = session.get(IpAsset, task.asset_id)
    due_days, due_label = _due_meta(task.due_on)
    checklist: list[str] = []
    checked: list[bool] = []
    review_status = ""
    deadline_category = ""
    source_tag = source_tag_of(task.source_type, task.rule_key)
    source_label = SOURCE_TAG_LABELS[source_tag]
    deadline = None
    if task.rule_key == DEADLINE_RULE_KEY and task.source_id:
        deadline = session.get(Deadline, task.source_id)
        if deadline is not None:
            deadline_category = (
                "fee" if deadline.kind in FEE_DEADLINE_KINDS else "workflow"
            )
            source_label = "缴费期限" if deadline_category == "fee" else "流程期限"
        else:
            source_label = "期限提醒"
    if task.source_type == "review" and task.source_id:
        review = session.get(ReviewItem, task.source_id)
        if review is not None:
            checklist = _parse_list_str(review.checklist)
            checked = [bool(x) for x in _parse_list(review.checklist_checked)]
            review_status = review.status
    actions = []
    if task.status in ACTIVE_TASK_STATUSES:
        actions.append("complete")
        actions.append("star")
        actions.append("later")
        if task.source_type == "review" and task.status == "待复核":
            actions.append("review")
    if task.asset_id:
        actions.append("open_asset")
    return {
        "id": task.id,
        "title": task.title,
        "source_type": task.source_type,
        "source_tag": source_tag,
        "source_label": source_label,
        "kind": task.kind,
        "deadline_category": deadline_category,
        "is_deadline_reminder": bool(deadline is not None),
        "source_id": task.source_id,
        "rule_key": task.rule_key,
        "asset_id": task.asset_id,
        "asset_name": asset.name if asset else "",
        "case_no": asset.case_no if asset else "",
        "stage": asset.stage if asset else "",
        "owner": asset.owner if asset else "",
        "assignee": task.assignee,
        "external_owner": task.external_owner,
        "reviewer": task.reviewer,
        "created_by": task.created_by,
        "status": task.status,
        "review_status": review_status,
        "priority": task.priority,
        "due_on": task.due_on.isoformat() if task.due_on else None,
        "due_label": due_label,
        "days_left": due_days,
        "starred": bool(task.starred),
        "tags": _parse_list_str(task.tags),
        "note": task.note,
        "reminder_enabled": task.reminder_enabled,
        "reminder_days_before": task.reminder_days_before,
        "reminder_time": task.reminder_time or "",
        "checklist": checklist,
        "checklist_checked": checked,
        "manual_override": bool(task.manual_override),
        "can_decide": task.source_type == "review" and task.status == "待复核",
        "created_at": task.created_at.isoformat() if task.created_at else None,
        "updated_at": task.updated_at.isoformat() if task.updated_at else None,
        "completed_at": task.completed_at.isoformat() if task.completed_at else None,
        "actions": actions,
    }


def _matches_view(task: Task, view: str, operator: str) -> bool:
    me = (operator or "").strip()
    open_status = task.status in VIEW_OPEN_STATUSES
    if view == "assigned":
        # 待我处理：我负责的，或需要我复核的事项
        return open_status and bool(me) and (task.assignee == me or task.reviewer == me)
    if view == "priority":
        return open_status and (task.priority == "高" or (task.due_on and task.due_on < date.today()))
    if view == "starred":
        return bool(task.starred)
    if view == "done":
        return task.status in CLOSED_TASK_STATUSES
    if view == "created":
        # 仅统计自己手动新建的待办；规则自动生成的任务不算「我创建的」
        return bool(me) and task.source_type == "manual" and task.created_by == me
    if view == "participated":
        return bool(me) and (task.assignee == me or task.reviewer == me)
    if view == "later":
        return task.status == "稍后处理"
    return True


def _base_query(session: Session, *, operator: str, view: str, status: str = "",
                source_type: str = "", asset_id: int | None = None, tag: str = "",
                keyword: str = "", due_range: str = ""):
    stmt = select(Task)
    if view != "all":
        # 视图过滤在 Python 侧按 operator 判断，这里先做可下推的条件
        pass
    if status:
        stmt = stmt.where(Task.status.in_([s.strip() for s in status.split(",") if s.strip()]))
    if source_type:
        stmt = stmt.where(Task.source_type == source_type)
    if asset_id:
        stmt = stmt.where(Task.asset_id == asset_id)
    rows = list(session.scalars(stmt).all())

    asset_ids = {t.asset_id for t in rows if t.asset_id}
    assets = {
        aid: session.get(IpAsset, aid) for aid in asset_ids
    }

    filtered: list[Task] = []
    for task in rows:
        asset = assets.get(task.asset_id)
        if not _matches_view(task, view, operator):
            continue
        if tag and tag not in _parse_list_str(task.tags):
            continue
        if keyword:
            kw = keyword.strip().lower()
            haystack = " ".join([
                task.title, task.assignee, task.external_owner, task.reviewer,
                (asset.name if asset else ""), (asset.case_no if asset else ""),
            ]).lower()
            if kw not in haystack:
                continue
        if due_range:
            days, _ = _due_meta(task.due_on)
            if due_range == "overdue" and not (days is not None and days < 0):
                continue
            if due_range == "not_overdue" and (days is not None and days < 0):
                continue
            if due_range == "today" and days != 0:
                continue
            if due_range == "3days" and not (days is not None and 0 <= days <= 3):
                continue
            if due_range == "week" and not (days is not None and 0 <= days <= 7):
                continue
            if due_range == "none" and days is not None:
                continue
        filtered.append(task)
    return filtered, assets


def _sort_tasks(tasks: list[Task], sort: str) -> list[Task]:
    closed_rank = lambda t: 1 if t.status in CLOSED_TASK_STATUSES else 0
    if sort == "due_asc":
        return sorted(tasks, key=lambda t: (
            closed_rank(t),
            t.due_on.isoformat() if t.due_on else "9999-12-31",
            PRIORITY_ORDER.get(t.priority, 1),
            -(t.id),
        ))
    if sort == "created_desc":
        return sorted(tasks, key=lambda t: (closed_rank(t), -(t.id)))
    # priority: 高优先级 -> 逾期 -> 今天 -> 3天内 -> 其他
    def priority_key(t: Task):
        days, _ = _due_meta(t.due_on)
        if days is None:
            due_bucket = 4
        elif days < 0:
            due_bucket = 0
        elif days == 0:
            due_bucket = 1
        elif days <= 3:
            due_bucket = 2
        else:
            due_bucket = 3
        prio = PRIORITY_ORDER.get(t.priority, 1)
        return (closed_rank(t), prio, due_bucket, -(t.id))
    return sorted(tasks, key=priority_key)


def todo_page(session: Session, *, operator: str = "", view: str = "priority", status: str = "",
              source_type: str = "", asset_id: int | None = None, tag: str = "", keyword: str = "",
              due_range: str = "", sort: str = "priority", page: int = 1, page_size: int = 20) -> dict:
    tasks, assets = _base_query(
        session, operator=operator, view=view, status=status, source_type=source_type,
        asset_id=asset_id, tag=tag, keyword=keyword, due_range=due_range,
    )
    tasks = _sort_tasks(tasks, sort)
    total = len(tasks)
    page = max(1, page)
    page_size = min(100, max(1, page_size))
    start = (page - 1) * page_size
    items = [_todo_item(session, t, assets.get(t.asset_id)) for t in tasks[start:start + page_size]]
    return {
        "items": items,
        "total": total,
        "page": page,
        "page_size": page_size,
        "counts": _counts(session, operator=operator),
        "facets": _facets(session, tasks),
    }


def _counts(session: Session, *, operator: str = "") -> dict:
    me = (operator or "").strip()
    all_tasks = list(session.scalars(select(Task)).all())
    counts = {
        "assigned": 0, "priority": 0, "starred": 0, "done": 0,
        "created": 0, "participated": 0, "later": 0, "overdue": 0,
    }
    for task in all_tasks:
        for view in counts:
            if view == "overdue":
                days, _ = _due_meta(task.due_on)
                if task.status in VIEW_OPEN_STATUSES and days is not None and days < 0:
                    counts[view] += 1
            elif _matches_view(task, view, me):
                counts[view] += 1
    return counts


def _facets(session: Session, tasks: list[Task]) -> dict:
    source_counts: dict[str, int] = {}
    tag_counts: dict[str, int] = {}
    assignee_counts: dict[str, int] = {}
    for task in tasks:
        source_counts[task.source_type] = source_counts.get(task.source_type, 0) + 1
        for tag in _parse_list_str(task.tags):
            tag_counts[tag] = tag_counts.get(tag, 0) + 1
        if task.assignee:
            assignee_counts[task.assignee] = assignee_counts.get(task.assignee, 0) + 1
    return {
        "source_types": [
            {"value": key, "label": SOURCE_LABELS.get(key, key), "count": count}
            for key, count in sorted(source_counts.items(), key=lambda x: -x[1])
        ],
        "tags": [{"value": k, "count": v} for k, v in sorted(tag_counts.items(), key=lambda x: -x[1])],
        "assignees": [{"value": k, "count": v} for k, v in sorted(assignee_counts.items(), key=lambda x: -x[1])],
    }


def todo_summary(session: Session, *, operator: str = "") -> dict:
    return _counts(session, operator=operator)


def todo_detail(session: Session, todo_id: int, *, operator: str = "") -> dict | None:
    task = session.get(Task, todo_id)
    if task is None:
        return None
    item = _todo_item(session, task)
    review = None
    deadline_summary = None
    if task.source_type == "review" and task.source_id:
        r = session.get(ReviewItem, task.source_id)
        if r is not None:
            review = {
                "status": r.status,
                "note": r.note,
                "decided_by": r.decided_by,
                "decided_at": r.decided_at.isoformat() if r.decided_at else None,
            }
    if task.rule_key == DEADLINE_RULE_KEY and task.source_id:
        d = session.get(Deadline, task.source_id)
        if d is not None:
            d_days, d_label = _due_meta(d.due_on)
            if d.status == "已完成":
                d_label = "已完成"
            d_overdue = d.status != "已完成" and d_days is not None and d_days < 0
            deadline_summary = {
                "id": d.id,
                "title": d.title,
                "kind": d.kind,
                "category": "fee" if d.kind in FEE_DEADLINE_KINDS else "workflow",
                "due_on": d.due_on.isoformat(),
                "status": d.status,
                "amount": d.amount,
                "note": d.note or "",
                "days_left": d_days,
                "due_label": d_label,
                "overdue": d_overdue,
                "overdue_days": abs(d_days) if d_overdue and d_days is not None else 0,
            }
    history = []
    if task.asset_id:
        rows = session.scalars(
            select(Activity).where(Activity.asset_id == task.asset_id)
            .order_by(Activity.created_at.desc()).limit(20)
        ).all()
        history = [
            {
                "title": a.title,
                "detail": a.detail,
                "created_at": a.created_at.isoformat() if a.created_at else None,
            }
            for a in rows
        ]
    asset_summary = None
    if task.asset_id:
        asset = session.get(IpAsset, task.asset_id)
        if asset is not None:
            asset_summary = {
                "id": asset.id,
                "case_no": asset.case_no,
                "name": asset.name,
                "stage": asset.stage,
                "ip_type": asset.ip_type,
                "owner": asset.owner,
                "due_on": asset.due_on.isoformat() if asset.due_on else None,
            }
    return {
        **item,
        "review": review,
        "deadline": deadline_summary,
        "history": history,
        "asset_summary": asset_summary,
    }


# ---------------------------------------------------------------------------
# 标签管理
# ---------------------------------------------------------------------------


def list_tags(session: Session, *, include_disabled: bool = False) -> list[dict]:
    stmt = select(TodoTag)
    if not include_disabled:
        stmt = stmt.where(TodoTag.enabled.is_(True))
    rows = session.scalars(stmt.order_by(TodoTag.sort_order.asc(), TodoTag.id.asc())).all()
    return [
        {"id": r.id, "name": r.name, "color": r.color, "sort_order": r.sort_order, "enabled": r.enabled}
        for r in rows
    ]


def save_tag(session: Session, payload: dict, *, tag_id: int | None = None) -> dict | None:
    name = str(payload.get("name") or "").strip()
    if not name:
        raise TodoError("标签名不能为空", 422)
    tag = session.get(TodoTag, tag_id) if tag_id else None
    if tag_id and tag is None:
        return None
    if tag is None:
        dup = session.scalar(select(TodoTag).where(TodoTag.name == name))
        if dup:
            raise TodoError("标签名已存在", 409)
        tag = TodoTag(name=name)
        session.add(tag)
    else:
        tag.name = name
    tag.color = str(payload.get("color") or "")
    tag.sort_order = int(payload.get("sort_order") or 0)
    tag.enabled = bool(payload.get("enabled", True))
    session.commit()
    return {
        "id": tag.id, "name": tag.name, "color": tag.color,
        "sort_order": tag.sort_order, "enabled": tag.enabled,
    }


def delete_tag(session: Session, tag_id: int) -> bool:
    tag = session.get(TodoTag, tag_id)
    if tag is None:
        return False
    tag.enabled = False  # 逻辑禁用，不物理删除
    session.commit()
    return True
