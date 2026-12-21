"""消息通知：规则计算、幂等投递与投递日志。

设计要点：
- 业务事件只在这里计算一次（collect_events），与渠道无关；
- 幂等键 = 事件类型 + 业务对象 ID + 日期，同一对象每天最多推一次；
- 失败不阻塞其它渠道，记录错误后可重试（同一 ref_key 只保留最新一次结果）。
"""

import json
from datetime import date, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.time import utcnow
from app.integrations.base import (
    CHANNEL_KINDS,
    CHANNEL_LABELS,
    ChannelError,
    OutboundMessage,
    build_provider,
)
from app.models.ip import Activity, IpAsset, Task
from app.models.notify import NotifyChannel, NotifyDelivery
from app.models.system import SystemConfig

NOTIFY_POLICY_KEY = "notify_policy"
DEFAULT_POLICY = {
    "enabled": True,
    "auto_dispatch": False,
    "interval_minutes": 30,
    "deadline_days": 7,
    "include_overdue": True,
    "review_enabled": True,
    # 到期闹钟提醒：按具体时刻精确推送，与常规的每日汇总提醒互不影响
    "alarm_enabled": True,
    "alarm_days_before": 0,
    "alarm_time": "09:00",
    "alarm_at_assignee": True,
}

EVENT_LABELS = {
    "deadline_due": "期限即将到期",
    "deadline_overdue": "期限已逾期",
    "review_pending": "待复核事项",
    "alarm": "到期提醒",
}


class NotifyError(Exception):
    """业务校验失败，消息直接展示给管理员。"""


# ---------- 策略 ----------


def get_policy(session: Session) -> dict:
    config = session.get(SystemConfig, NOTIFY_POLICY_KEY)
    policy = dict(DEFAULT_POLICY)
    if config is not None:
        try:
            stored = json.loads(config.value or "{}")
        except ValueError:
            stored = {}
        policy.update({key: stored[key] for key in DEFAULT_POLICY if key in stored})
    return policy


def update_policy(session: Session, payload: dict) -> dict:
    policy = get_policy(session)
    policy.update({key: payload[key] for key in DEFAULT_POLICY if key in payload})
    config = session.get(SystemConfig, NOTIFY_POLICY_KEY)
    value = json.dumps(policy, ensure_ascii=False)
    if config is None:
        session.add(SystemConfig(key=NOTIFY_POLICY_KEY, value=value))
    else:
        config.value = value
    session.commit()
    return policy


# ---------- 渠道 ----------


def _channel_dict(channel: NotifyChannel) -> dict:
    return {
        "id": channel.id,
        "name": channel.name,
        "kind": channel.kind,
        "kind_label": CHANNEL_LABELS.get(channel.kind, channel.kind),
        "webhook": channel.webhook,
        # 密钥不回传前端，只标记是否已配置
        "has_secret": bool(channel.secret),
        "enabled": channel.enabled,
        "created_at": channel.created_at,
    }


def list_channels(session: Session) -> list[dict]:
    rows = session.scalars(
        select(NotifyChannel).order_by(NotifyChannel.id.asc())
    ).all()
    return [_channel_dict(row) for row in rows]


def create_channel(session: Session, payload) -> dict:
    if payload.kind not in CHANNEL_KINDS:
        raise NotifyError(f"不支持的渠道类型：{payload.kind}")
    if not payload.webhook.strip().lower().startswith(("http://", "https://")):
        raise NotifyError("Webhook 必须以 http:// 或 https:// 开头")
    channel = NotifyChannel(
        name=payload.name.strip(),
        kind=payload.kind,
        webhook=payload.webhook.strip(),
        secret=payload.secret.strip(),
        enabled=payload.enabled,
    )
    session.add(channel)
    session.commit()
    return _channel_dict(channel)


def update_channel(session: Session, channel_id: int, payload) -> dict | None:
    channel = session.get(NotifyChannel, channel_id)
    if channel is None:
        return None
    if not payload.webhook.strip().lower().startswith(("http://", "https://")):
        raise NotifyError("Webhook 必须以 http:// 或 https:// 开头")
    channel.name = payload.name.strip()
    channel.kind = payload.kind
    channel.webhook = payload.webhook.strip()
    # 前端不回传密钥：留空表示保持原值
    if payload.secret.strip():
        channel.secret = payload.secret.strip()
    channel.enabled = payload.enabled
    session.commit()
    return _channel_dict(channel)


def delete_channel(session: Session, channel_id: int) -> bool:
    channel = session.get(NotifyChannel, channel_id)
    if channel is None:
        return False
    session.delete(channel)
    session.commit()
    return True


# ---------- 事件计算 ----------


def _asset_info(session: Session) -> dict[int, tuple[str, str, str]]:
    return {
        asset_id: (name, case_no, owner)
        for asset_id, name, case_no, owner in session.execute(
            select(IpAsset.id, IpAsset.name, IpAsset.case_no, IpAsset.owner)
        ).all()
    }


def collect_events(session: Session, policy: dict | None = None, today: date | None = None) -> list[dict]:
    """把待办中心未完成事项折算成推送事件，与渠道无关。

    事件源统一为 tasks 表：review / deadline 来源分别映射为待复核与期限提醒，
    链接指向待办详情。ref_key 带事项 ID + 日期，保证同一待办每天最多推一次。
    """
    policy = policy or get_policy(session)
    today = today or date.today()
    asset_info = _asset_info(session)
    events: list[dict] = []

    open_statuses = ("待处理", "处理中", "待复核", "稍后处理")
    rows = session.scalars(
        select(Task)
        .where(Task.source_type.in_(["review", "deadline"]), Task.status.in_(open_statuses))
        .order_by(Task.due_on.asc())
    ).all()

    for task in rows:
        name, case_no, owner = asset_info.get(task.asset_id, ("", "", ""))
        if task.source_type == "review":
            if not policy.get("review_enabled", True):
                continue
            event = "review_pending"
            title = f"待复核：{task.title}"
            due_text = f"\n- 截止：{task.due_label}" if task.due_on else ""
            body = (
                f"- 事项：{task.title}\n"
                f"- 案件：{name or '未关联'}（{case_no or '无案号'}）\n"
                f"- 负责人：{task.assignee or owner or '待分配'}{due_text}"
            )
        else:
            # deadline 来源：按任务级截止日判断预警窗口
            if task.due_on is None:
                continue
            horizon = today + timedelta(days=int(policy.get("deadline_days", 7)))
            if task.due_on < today:
                if not policy.get("include_overdue", True):
                    continue
                event = "deadline_overdue"
                days_text = f"已逾期 {(today - task.due_on).days} 天"
            elif task.due_on <= horizon:
                event = "deadline_due"
                days_text = (
                    "今天到期"
                    if task.due_on == today
                    else f"{task.due_on.isoformat()}（{(task.due_on - today).days} 天后）"
                )
            else:
                continue
            title = f"{EVENT_LABELS[event]}：{task.title}"
            body = (
                f"- 事项：{task.title}\n"
                f"- 案件：{name or '未关联'}（{case_no or '无案号'}）\n"
                f"- 负责人：{task.assignee or owner or '待分配'}\n"
                f"- 截止：{days_text}"
            )
        events.append(
            {
                "event": event,
                "event_label": EVENT_LABELS[event],
                "ref_key": f"{event}:{task.id}:{today.isoformat()}",
                "title": title,
                "body": body,
                "asset_id": task.asset_id,
                "link_path": f"/todos?id={task.id}",
            }
        )

    return events


def _link_url(path: str = "/todos") -> str:
    base = (settings.public_base_url or "").strip().rstrip("/")
    return f"{base}{path}" if base else ""


# ---------- 到期闹钟提醒 ----------


def _parse_alarm_time(value: str | None) -> tuple[int, int]:
    """把 HH:MM 解析成 (hour, minute)；非法值回退 09:00。"""
    value = (value or "").strip()
    try:
        hour_s, minute_s = value.split(":", 1)
        hour, minute = int(hour_s), int(minute_s)
        if 0 <= hour <= 23 and 0 <= minute <= 59:
            return hour, minute
    except (ValueError, AttributeError):
        pass
    return 9, 0


def _effective_alarm_rule(task: Task, policy: dict) -> tuple[int, str] | None:
    """合并系统默认与任务级配置，返回 (days_before, time)；返回 None 表示不提醒。

    任务级 reminder_enabled 优先：True/False 直接生效，None 跟随系统默认。
    """
    if task.reminder_enabled is False:
        return None
    if task.reminder_enabled is True:
        days = task.reminder_days_before if task.reminder_days_before is not None else 0
        return days, task.reminder_time or "09:00"
    if not policy.get("alarm_enabled", True):
        return None
    return int(policy.get("alarm_days_before", 0) or 0), str(policy.get("alarm_time") or "09:00")


def _assignee_mobiles(session: Session, task: Task, asset_owner: str) -> list[str]:
    """提醒对象（跟进人，缺省用案件负责人）的钉钉手机号列表。"""
    from app.models.auth import User

    target = (task.assignee or asset_owner or "").strip()
    if not target:
        return []
    user = session.scalar(select(User).where(User.display_name == target).limit(1))
    mobile = (getattr(user, "dingtalk_mobile", "") or "").strip() if user else ""
    return [mobile] if mobile else []


def collect_alarm_events(
    session: Session, policy: dict | None = None, now: datetime | None = None
) -> list[dict]:
    """计算已到触发时刻、尚未推送的到期闹钟事件。

    与 collect_events 的每日汇总不同：闹钟按具体时刻精确触发，
    ref_key 带触发时刻（不含日期），同一条提醒终身只推一次；
    待办修改提醒规则后会生成新的 ref_key，按新规则重新提醒。
    """
    policy = policy or get_policy(session)
    now = now or datetime.now()
    asset_info = _asset_info(session)
    open_statuses = ("待处理", "处理中", "待复核", "稍后处理")
    rows = session.scalars(
        select(Task)
        .where(Task.due_on.is_not(None), Task.status.in_(open_statuses))
        .order_by(Task.due_on.asc())
    ).all()

    events: list[dict] = []
    for task in rows:
        if task.source_type == "review":
            # 复核事项走每日汇总推送，避免同一事项重复打扰
            continue
        rule = _effective_alarm_rule(task, policy)
        if rule is None:
            continue
        days_before, alarm_time = rule
        hour, minute = _parse_alarm_time(alarm_time)
        remind_date = task.due_on - timedelta(days=days_before)
        remind_at = datetime.combine(remind_date, datetime.min.time()).replace(
            hour=hour, minute=minute
        )
        if remind_at > now:
            continue
        name, case_no, owner = asset_info.get(task.asset_id, ("", "", ""))
        days_text = (
            "今天到期"
            if task.due_on == remind_at.date()
            else f"{task.due_on.isoformat()}（{(task.due_on - remind_at.date()).days} 天后）"
        )
        body = (
            f"- 事项：{task.title}\n"
            f"- 案件：{name or '未关联'}（{case_no or '无案号'}）\n"
            f"- 负责人：{task.assignee or owner or '待分配'}\n"
            f"- 截止：{days_text}"
        )
        events.append(
            {
                "event": "alarm",
                "event_label": EVENT_LABELS["alarm"],
                "ref_key": f"alarm:{task.id}:{remind_at.strftime('%Y-%m-%d %H:%M')}",
                "title": f"到期提醒：{task.title}",
                "body": body,
                "asset_id": task.asset_id,
                "link_path": f"/todos?id={task.id}",
                "at_mobiles": (
                    _assignee_mobiles(session, task, owner)
                    if policy.get("alarm_at_assignee", True)
                    else []
                ),
            }
        )
    return events


def dispatch_alarm_reminders(session: Session, now: datetime | None = None) -> dict:
    """只投递到期闹钟事件；由后台循环每分钟调用，与常规 dispatch 解耦。"""
    policy = get_policy(session)
    empty = {"events": 0, "sent": 0, "failed": 0, "skipped": 0, "items": []}
    if not policy.get("enabled", True) or not policy.get("alarm_enabled", True):
        return {**empty, "enabled": False}

    channels = [
        row
        for row in session.scalars(select(NotifyChannel).order_by(NotifyChannel.id.asc())).all()
        if row.enabled
    ]
    events = collect_alarm_events(session, policy, now)
    if not channels or not events:
        return {**empty, "enabled": True, "events": len(events), "channels": len(channels)}

    summary = {"sent": 0, "failed": 0, "skipped": 0}
    details: list[dict] = []
    for channel in channels:
        channel_error = ""
        for event in events:
            if channel_error:
                summary["skipped"] += 1
                continue
            status, error = _deliver(session, channel, event)
            summary[status] += 1
            if status == "failed":
                channel_error = error
            if status != "skipped":
                details.append(
                    {
                        "channel": channel.name,
                        "event": event["event_label"],
                        "title": event["title"],
                        "status": status,
                        "error": error,
                    }
                )
    session.commit()
    return {
        "enabled": True,
        "events": len(events),
        "channels": len(channels),
        **summary,
        "items": details[:50],
    }


# ---------- 投递 ----------


def _deliver(session: Session, channel: NotifyChannel, event: dict) -> tuple[str, str]:
    """返回 (status, error)。同一渠道同一 ref_key 只保留一条记录。"""
    existing = session.scalar(
        select(NotifyDelivery).where(
            NotifyDelivery.channel_id == channel.id,
            NotifyDelivery.ref_key == event["ref_key"],
        )
    )
    if existing is not None and existing.status == "sent":
        return "skipped", ""

    message = OutboundMessage(
        title=event["title"], body=event["body"],
        link_url=_link_url(event.get("link_path", "/todos")),
        at_mobiles=event.get("at_mobiles") or [],
    )
    attempts = (existing.attempts if existing else 0) + 1
    try:
        receipt = build_provider(channel.kind, channel.webhook, channel.secret).send(message)
        status, error = ("sent", "") if receipt.ok else ("failed", receipt.error)
    except ChannelError as exc:
        status, error = "failed", str(exc)

    now = utcnow()
    if existing is None:
        session.add(
            NotifyDelivery(
                channel_id=channel.id,
                channel_name=channel.name,
                event=event["event"],
                ref_key=event["ref_key"],
                title=event["title"],
                content=event["body"],
                status=status,
                attempts=attempts,
                error=error,
                sent_at=now if status == "sent" else None,
            )
        )
    else:
        existing.status = status
        existing.attempts = attempts
        existing.error = error
        existing.title = event["title"]
        existing.content = event["body"]
        existing.sent_at = now if status == "sent" else None
    return status, error


def dispatch(
    session: Session,
    *,
    channel_ids: list[int] | None = None,
    today: date | None = None,
) -> dict:
    """扫描事件并投递到所有启用渠道。返回本次投递摘要。"""
    policy = get_policy(session)
    if not policy.get("enabled", True):
        return {
            "enabled": False,
            "message": "消息通知总开关已关闭",
            "events": 0,
            "sent": 0,
            "failed": 0,
            "skipped": 0,
            "items": [],
        }

    channels = [
        row
        for row in session.scalars(select(NotifyChannel).order_by(NotifyChannel.id.asc())).all()
        if row.enabled and (channel_ids is None or row.id in channel_ids)
    ]
    events = collect_events(session, policy, today)
    if not channels:
        return {
            "enabled": True,
            "message": "没有启用中的渠道",
            "events": len(events),
            "sent": 0,
            "failed": 0,
            "skipped": 0,
            "items": [],
        }

    summary = {"sent": 0, "failed": 0, "skipped": 0}
    details: list[dict] = []
    broken: list[str] = []
    for channel in channels:
        # 渠道熔断：一旦投递失败，本轮不再向该渠道继续发送，避免无效地址拖慢整次推送
        channel_error = ""
        for event in events:
            if channel_error:
                summary["skipped"] += 1
                continue
            status, error = _deliver(session, channel, event)
            summary[status] += 1
            if status == "failed":
                channel_error = error
                broken.append(f"{channel.name}：{error}")
            if status != "skipped":
                details.append(
                    {
                        "channel": channel.name,
                        "event": event["event_label"],
                        "title": event["title"],
                        "status": status,
                        "error": error,
                    }
                )
    session.commit()

    if summary["sent"]:
        session.add(
            Activity(
                asset_id=None,
                title=f"推送提醒 {summary['sent']} 条",
                detail=f"渠道 {len(channels)} 个，失败 {summary['failed']} 条",
            )
        )
        session.commit()

    return {
        "enabled": True,
        "message": "；".join(broken),
        "events": len(events),
        "channels": len(channels),
        **summary,
        "items": details[:50],
    }


def send_test(session: Session, channel_id: int) -> dict:
    """向单个渠道发一条测试消息，用于验证 Webhook 是否可用。"""
    channel = session.get(NotifyChannel, channel_id)
    if channel is None:
        raise NotifyError("渠道不存在")
    message = OutboundMessage(
        title="IP Copilot 通知测试",
        body=(
            f"- 渠道：{channel.name}\n"
            f"- 类型：{CHANNEL_LABELS.get(channel.kind, channel.kind)}\n"
            f"- 时间：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n"
            "收到这条消息说明配置正确。"
        ),
        link_url=_link_url(),
    )
    try:
        receipt = build_provider(channel.kind, channel.webhook, channel.secret).send(message)
    except ChannelError as exc:
        return {"ok": False, "error": str(exc)}
    return {"ok": receipt.ok, "error": "" if receipt.ok else receipt.error}


def delete_delivery(session: Session, delivery_id: int) -> bool:
    """删除一条投递日志；不影响已发送到群里的消息。"""
    row = session.get(NotifyDelivery, delivery_id)
    if row is None:
        return False
    session.delete(row)
    session.commit()
    return True


def delete_all_deliveries(session: Session) -> int:
    """清空全部投递日志，返回删除条数。"""
    rows = session.scalars(select(NotifyDelivery)).all()
    count = len(rows)
    for row in rows:
        session.delete(row)
    session.commit()
    return count


def list_deliveries(session: Session, limit: int = 50) -> list[dict]:
    rows = session.scalars(
        select(NotifyDelivery).order_by(NotifyDelivery.id.desc()).limit(limit)
    ).all()
    return [
        {
            "id": row.id,
            "channel_name": row.channel_name,
            "event": row.event,
            "event_label": EVENT_LABELS.get(row.event, row.event),
            "title": row.title,
            "status": row.status,
            "attempts": row.attempts,
            "error": row.error,
            "created_at": row.created_at,
            "sent_at": row.sent_at,
        }
        for row in rows
    ]
