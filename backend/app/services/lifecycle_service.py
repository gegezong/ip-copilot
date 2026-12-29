"""生命周期事件账本与驳回 / 终止处置闭环。

大局观：案件从「申请提交」到「授权 / 驳回 / 终止」是一条事件链，而不是几个
孤立日期字段。本模块负责：

1. 账本：事件只追加（append-only），不更新、不删除；历史驳回日期永久留痕；
2. 状态机：按当前法律状态推导「下一步能做什么」，避免用户填完日期后无从下手；
3. 联动：处置动作自动同步法律状态 / 阶段、事件日期快照、年费期限与费用台账、
   待办规则、案件动态与可审计的流转记录；
4. 兜底：表单、导入等外部入口改动事件日期时补记账，修订以「日期更正」事件
   追加，不静默覆盖原记录。
"""

from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.time import utcnow
from app.models.ip import (
    Activity,
    AssetLifecycleEvent,
    AssetTransition,
    Deadline,
    FeeRecord,
    IpAsset,
)
from app.schemas.ip import LifecycleEventCreate
from app.services import fee_service, ip_service, settings_service, todo_service

SOURCE_LABELS = {
    "form": "表单登记",
    "action": "事件处置",
    "import": "数据导入",
    "legacy": "历史数据回填",
    "correction": "日期更正",
}


class LifecycleEventError(Exception):
    """事件登记校验失败；status_code 供 API 层映射。"""

    def __init__(self, message: str, status_code: int = 409):
        super().__init__(message)
        self.status_code = status_code


def event_dict(row: AssetLifecycleEvent) -> dict:
    return {
        "id": row.id,
        "asset_id": row.asset_id,
        "event_type": row.event_type,
        "event_label": row.event_label,
        "occurred_on": row.occurred_on,
        "date_field": row.date_field,
        "from_status": row.from_status,
        "to_status": row.to_status,
        "from_stage": row.from_stage,
        "to_stage": row.to_stage,
        "operator": row.operator,
        "note": row.note,
        "source": row.source,
        "source_label": SOURCE_LABELS.get(row.source, row.source),
        "created_by": row.created_by,
        "created_at": row.created_at,
    }


def list_events(session: Session, asset_id: int, limit: int = 200) -> list[dict]:
    """按业务发生日倒序（同日按登记序倒序）返回账本，永不改写历史行。"""
    rows = session.scalars(
        select(AssetLifecycleEvent)
        .where(AssetLifecycleEvent.asset_id == asset_id)
        .order_by(
            AssetLifecycleEvent.occurred_on.desc(),
            AssetLifecycleEvent.id.desc(),
        )
        .limit(limit)
    ).all()
    return [event_dict(row) for row in rows]


def next_actions(session: Session, asset: IpAsset) -> list[dict]:
    """当前状态下可执行的处置动作，供详情页渲染「下一步做什么」。"""
    status = asset.legal_status or ""
    actions = []
    for spec in settings_service.LIFECYCLE_EVENT_TYPES:
        if not spec["applies"] or status not in spec["applies"]:
            continue
        actions.append(
            {
                "key": spec["key"],
                "label": spec["label"],
                "group": spec["group"],
                "date_label": spec["date_label"],
                "to_status": spec["to_status"],
                "tone": spec["tone"],
                "hint": spec["hint"],
                "requires_date": spec["requires_date"],
                "requires_note": spec["requires_note"],
                "recommended": spec["recommended"],
                "allow_due": spec["allow_due"],
                "follow_up_title": spec["follow_up_title"],
            }
        )
    return actions


def summary(session: Session, asset: IpAsset) -> dict:
    events = list_events(session, asset.id)
    types = {row["event_type"] for row in events}
    status = asset.legal_status or ""
    if status in settings_service.TERMINAL_LEGAL_STATUSES:
        headline = "案件已终止 / 失效，生命周期闭环完成"
        hint = "历史节点已全部留痕；如需继续办理请通过「状态与流程操作 → 重新激活」，但事件记录不会清除。"
    elif status == settings_service.REJECTED_LEGAL_STATUS:
        headline = "已收到驳回通知，等待复审或结案处置"
        hint = "驳回通知日期已永久留痕。可选择请求复审、复审恢复、维持驳回或直接结案，后续动作都以新事件追加。"
    elif status == "授权":
        headline = "专利权有效，按年维持"
        hint = "如需结案，可登记未缴年费终止、保护期届满或无效宣告等终态事件。"
    elif "review_restored" in types:
        headline = "复审已恢复审查，历史驳回节点已保留"
        hint = "驳回通知日期与复审决定均已留痕，后续仍可再次登记驳回或结案，原记录不会被覆盖。"
    else:
        headline = "案件审查流程进行中"
        hint = "收到驳回通知书时登记「驳回通知」，即可进入复审 / 恢复 / 结案闭环。"
    return {
        "total": len(events),
        "latest": events[0] if events else None,
        "has_rejection": "rejection" in types,
        "has_review": bool(types & {"review_request", "review_restored", "review_upheld"}),
        "is_terminal": status in settings_service.TERMINAL_LEGAL_STATUSES,
        "is_rejected": status == settings_service.REJECTED_LEGAL_STATUS,
        "headline": headline,
        "hint": hint,
    }


def _validate_event_date(asset: IpAsset, spec: dict, occurred_on: date | None) -> None:
    label = spec["date_label"]
    if spec["requires_date"] and occurred_on is None:
        raise LifecycleEventError(f"请选择{label}", 400)
    if occurred_on is None:
        return
    if asset.filed_on and occurred_on < asset.filed_on:
        raise LifecycleEventError(f"{label}不能早于申请日", 400)
    if spec["date_field"] == "terminated_on" and asset.granted_on and occurred_on < asset.granted_on:
        raise LifecycleEventError(f"{label}不能早于授权日期", 400)
    # 驳回之后发生的处置（复审、恢复、维持、撤回、放弃）不得早于驳回通知日
    if (
        spec["group"] in ("驳回处置", "终止结案")
        and spec["key"] != "rejection"
        and asset.rejected_on
        and occurred_on < asset.rejected_on
    ):
        raise LifecycleEventError(f"{label}不能早于驳回通知日期", 400)


def _restore_fee_reminders(session: Session, asset: IpAsset) -> int:
    """复审恢复：把此前被驳回自动关闭的年费提醒恢复到待缴费，不伪造缴费记录。"""
    rows = session.scalars(
        select(Deadline).where(
            Deadline.asset_id == asset.id,
            Deadline.kind == "年费缴纳",
            Deadline.status == "已完成",
        )
    ).all()
    restored = 0
    for item in rows:
        if settings_service.LIFECYCLE_CLOSE_NOTE not in (item.note or ""):
            continue
        item.status = "待处理"
        item.note = "复审恢复，重新启用年费提醒"
        fee = session.scalar(
            select(FeeRecord).where(FeeRecord.deadline_id == item.id)
        )
        if fee is not None and fee.status == "已终止":
            fee.status = "待缴费"
            fee.paid_on = None
        fee_service.sync_fee_from_deadline(session, item)
        restored += 1
    return restored


def _apply_event_effects(
    session: Session,
    asset: IpAsset,
    spec: dict,
    payload: LifecycleEventCreate,
    operator: str,
) -> None:
    """事件生效后的横向联动：年费提醒、复审期限、期限与待办关闭。"""
    if spec["key"] == "review_restored":
        _restore_fee_reminders(session, asset)
    if spec["allow_due"] and payload.due_on:
        # 复审请求登记时顺带建立一条跟进期限，让「之后该做什么」落到期限页
        title = spec["follow_up_title"] or "复审请求期限"
        exists = session.scalar(
            select(Deadline.id).where(
                Deadline.asset_id == asset.id,
                Deadline.title == title,
                Deadline.status != "已完成",
            )
        )
        if exists is None:
            session.add(
                Deadline(
                    asset_id=asset.id,
                    title=title,
                    kind="答复 / 复审",
                    due_on=payload.due_on,
                    status="待处理",
                    note="生命周期事件「请求复审」自动登记",
                )
            )
            session.flush()
    # 驳回态只停年费，终态关闭全部缴费类期限与逾期待办；恢复态不触发关闭
    ip_service._apply_lifecycle_effect(session, asset, operator=operator)


def record_event(
    session: Session,
    asset_id: int,
    payload: LifecycleEventCreate,
    operator: str = "",
) -> dict:
    """登记一条处置事件：追加账本 → 变更状态 → 横向联动 → 留痕。"""
    asset = session.get(IpAsset, asset_id)
    if asset is None:
        raise LifecycleEventError("案件不存在", 404)
    spec = settings_service.LIFECYCLE_EVENT_TYPE_MAP.get(payload.event_type)
    if spec is None or not spec["applies"]:
        raise LifecycleEventError("未知的生命周期事件类型", 400)
    status = asset.legal_status or ""
    if status not in spec["applies"]:
        raise LifecycleEventError(
            f"当前法律状态「{status or '未设置'}」不能执行「{spec['label']}」", 409
        )
    occurred_on = payload.occurred_on
    _validate_event_date(asset, spec, occurred_on)
    note = (payload.note or "").strip()
    if spec["requires_note"] and not note:
        raise LifecycleEventError("请填写事件说明", 400)

    known_status = set(settings_service.enabled_options(session, "legal_status"))
    to_status = spec["to_status"] or status
    if to_status and to_status not in known_status:
        raise LifecycleEventError(f"目标法律状态「{to_status}」不在字典中", 400)
    known_stages = set(settings_service.stage_names(session, enabled_only=False))
    to_stage = spec["to_stage"] if spec["to_stage"] in known_stages else ""
    if to_stage == asset.stage:
        to_stage = ""
    from_status, from_stage = asset.legal_status, asset.stage

    # 主表快照只反映"当前生效"的日期；历史值已由账本行永久保存
    if spec["date_field"] and occurred_on:
        setattr(asset, spec["date_field"], occurred_on)
    if to_status != from_status:
        asset.legal_status = to_status
    if to_stage:
        asset.stage = to_stage
    asset.updated_at = utcnow()

    row = AssetLifecycleEvent(
        asset_id=asset.id,
        event_type=spec["key"],
        event_label=spec["label"],
        occurred_on=occurred_on,
        date_field=spec["date_field"],
        from_status=from_status,
        to_status=to_status,
        from_stage=from_stage,
        to_stage=to_stage,
        operator=operator[:64],
        note=note[:256],
        source="action",
        created_by=operator[:64],
    )
    session.add(row)

    if to_status != from_status or to_stage:
        session.add(
            AssetTransition(
                asset_id=asset.id,
                action="lifecycle",
                from_stage=from_stage,
                to_stage=to_stage or from_stage,
                from_status=from_status,
                to_status=to_status,
                operator=operator[:64],
                note=f"生命周期事件 · {spec['label']}" + (f"：{note}" if note else ""),
                due_on=payload.due_on,
            )
        )
    parts = [f"{spec['label']} · {occurred_on.isoformat() if occurred_on else '未指定日期'}"]
    if to_status != from_status:
        parts.append(f"法律状态 {from_status} → {to_status}")
    if to_stage:
        parts.append(f"阶段 {from_stage} → {to_stage}")
    if note:
        parts.append(f"说明：{note}")
    parts.append(f"操作人：{operator or '未记录'}")
    session.add(
        Activity(
            asset_id=asset.id,
            title=f"生命周期事件 · {spec['label']}",
            detail="；".join(parts)[:240],
            operator=operator[:64],
        )
    )

    _apply_event_effects(session, asset, spec, payload, operator)
    if to_stage:
        todo_service.sync_case_todos(
            session,
            asset.id,
            "stage_changed",
            operator=operator,
            context={"from_stage": from_stage, "to_stage": to_stage},
        )
    session.commit()
    return event_dict(row)


def record_snapshot_change(
    session: Session,
    asset: IpAsset,
    *,
    date_field: str,
    old_value: date | None,
    new_value: date | None,
    source: str = "form",
    operator: str = "",
    note: str = "",
) -> AssetLifecycleEvent | None:
    """表单 / 导入改动事件日期时补记账（不提交事务，由调用方 commit）。

    - 首次填写：追加对应的正式事件（驳回通知 / 终止事件）；
    - 修改或清空：追加「日期更正」事件，note 记录 旧值 → 新值，原事件行不动。
    """
    if old_value == new_value or date_field not in (
        "filed_on",
        "granted_on",
        "rejected_on",
        "terminated_on",
    ):
        return None
    labels = {
        "filed_on": "申请日",
        "granted_on": "授权日",
        "rejected_on": "驳回通知日期",
        "terminated_on": "终止 / 失效日期",
    }
    label = labels[date_field]
    source_label = SOURCE_LABELS.get(source, source)
    if old_value is None and new_value is not None:
        baseline = {"filed_on": "filed", "granted_on": "granted", "rejected_on": "rejection"}
        key = baseline.get(date_field) or settings_service.TERMINATION_EVENT_BY_STATUS.get(
            asset.legal_status, "abandon"
        )
        spec = settings_service.LIFECYCLE_EVENT_TYPE_MAP[key]
        event_label = spec["label"]
        text = note or f"登记{label}：{new_value.isoformat()}（{source_label}）"
    else:
        key = "correction"
        event_label = "日期更正"
        old_text = old_value.isoformat() if old_value else "空"
        new_text = new_value.isoformat() if new_value else "空（已清空）"
        text = f"{label}：{old_text} → {new_text}；原记录保留"
        if note:
            text += f"；{note}"
    row = AssetLifecycleEvent(
        asset_id=asset.id,
        event_type=key,
        event_label=event_label,
        occurred_on=new_value or old_value,
        date_field=date_field,
        from_status=asset.legal_status,
        to_status=asset.legal_status,
        from_stage=asset.stage,
        to_stage="",
        operator=operator[:64],
        note=text[:256],
        source=source,
        created_by=operator[:64],
    )
    session.add(row)
    session.add(
        Activity(
            asset_id=asset.id,
            title=f"生命周期事件 · {event_label}",
            detail=f"{text}；来源：{source_label}"[:240],
            operator=operator[:64],
        )
    )
    return row
