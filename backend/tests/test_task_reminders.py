"""到期闹钟提醒：策略默认、任务级覆盖、幂等去重与钉钉 @手机号。"""

from datetime import date, datetime

from fastapi.testclient import TestClient

from app.db.session import SessionLocal
from app.models.ip import IpAsset, Task
from app.models.notify import NotifyChannel, NotifyDelivery
from app.services import notify_service


def _mk_asset(session: SessionLocal, name: str = "提醒测试案件") -> IpAsset:
    asset = IpAsset(
        name=name,
        case_no=f"TEST-{name}",
        ip_type="发明专利",
        stage="撰写中",
        owner="张三",
    )
    session.add(asset)
    session.commit()
    return asset


def _mk_task(session: SessionLocal, asset_id: int, due_on: date, **kw) -> Task:
    task = Task(
        asset_id=asset_id,
        title=kw.pop("title", "答复审查意见"),
        assignee=kw.pop("assignee", "张三"),
        status="待处理",
        due_on=due_on,
        source_type=kw.pop("source_type", "deadline"),
        **kw,
    )
    session.add(task)
    session.commit()
    return task


def _mk_channel(session: SessionLocal) -> NotifyChannel:
    channel = NotifyChannel(
        name="测试钉钉群",
        kind="dingtalk_bot",
        webhook="https://oapi.dingtalk.com/robot/send?access_token=test",
        secret="",
        enabled=True,
    )
    session.add(channel)
    session.commit()
    return channel


def test_alarm_rule_override_and_dedupe(
    client: TestClient, monkeypatch
) -> None:
    """任务级覆盖生效；同一 ref_key 同一渠道只推一次。"""
    from app.integrations.base import DeliveryReceipt

    class FakeProvider:
        def send(self, message):
            assert message.at_mobiles == []  # 未填手机号时不圈人
            return DeliveryReceipt(ok=True)

    monkeypatch.setattr(notify_service, "build_provider", lambda *a, **k: FakeProvider())
    now = datetime(2026, 12, 18, 9, 5)
    with SessionLocal() as session:
        asset = _mk_asset(session)
        # 截止日明天，默认当天 09:00 触发 → 明天 09:00 尚未到，不产生事件
        future_task = _mk_task(session, asset.id, date(2026, 12, 19))
        # 已过触发时刻：默认规则应在今早 09:00 触发
        due_task = _mk_task(session, asset.id, date(2026, 12, 18))
        # 任务级关闭
        off_task = _mk_task(
            session, asset.id, date(2026, 12, 18), reminder_enabled=False
        )
        # 任务级自定义：提前 3 天
        custom_task = _mk_task(
            session, asset.id, date(2026, 12, 21),
            reminder_enabled=True, reminder_days_before=3, reminder_time="08:00",
        )
        _mk_channel(session)

        events = notify_service.collect_alarm_events(session, now=now)
        keys = {event["ref_key"] for event in events}
        assert f"alarm:{future_task.id}:2026-12-19 09:00" not in keys
        assert f"alarm:{due_task.id}:2026-12-18 09:00" in keys
        assert f"alarm:{off_task.id}:" not in keys
        assert f"alarm:{custom_task.id}:2026-12-18 08:00" in keys

        summary = notify_service.dispatch_alarm_reminders(session, now=now)
        assert summary["sent"] == 2
        deliveries = session.query(NotifyDelivery).all()
        assert len(deliveries) == 2

        # 再次扫描：ref_key 已投递成功，全部跳过，不重发
        again = notify_service.dispatch_alarm_reminders(session, now=now)
        assert again["sent"] == 0
        assert again["skipped"] == 2
        session.close()


def test_policy_alarm_disabled_blocks_default(client: TestClient) -> None:
    """关闭系统默认闹钟后，未单独配置的任务不再产生事件。"""
    with SessionLocal() as session:
        asset = _mk_asset(session, "策略关闭案件")
        task = _mk_task(session, asset.id, date.today())
        _mk_channel(session)
        policy = notify_service.update_policy(session, {"alarm_enabled": False})

        events = notify_service.collect_alarm_events(
            session, policy, now=datetime.now()
        )
        assert events == []
        # 任务级强制开启不受系统默认开关影响
        task.reminder_enabled = True
        session.commit()
        events = notify_service.collect_alarm_events(
            session, policy, now=datetime.now()
        )
        assert len(events) == 1
        session.close()


def test_task_reminder_patch_roundtrip(client: TestClient) -> None:
    """任务级提醒配置经 PATCH 写入并在详情中回读。"""
    from app.db.session import SessionLocal as SL

    with SL() as session:
        asset = _mk_asset(session, "配置回读案件")
        task = _mk_task(session, asset.id, date.today())
        todo_id = task.id
        session.close()

    resp = client.patch(
        f"/api/v1/todos/{todo_id}",
        json={
            "reminder_enabled": True,
            "reminder_days_before": 1,
            "reminder_time": "10:30",
        },
    )
    assert resp.status_code == 200, resp.text
    item = resp.json()
    assert item["reminder_enabled"] is True
    assert item["reminder_days_before"] == 1
    assert item["reminder_time"] == "10:30"

    # 关闭并清除自定义时刻
    resp = client.patch(
        f"/api/v1/todos/{todo_id}",
        json={"reminder_enabled": False, "reminder_time": ""},
    )
    assert resp.status_code == 200
    item = resp.json()
    assert item["reminder_enabled"] is False
    assert item["reminder_time"] == ""
