"""生命周期事件账本与驳回 / 终止处置闭环。

覆盖用户提出的核心诉求：选「驳回」填日期之后能继续操作、每个时间点有记录、
后续操作既不覆盖时间也不让记录消失。
"""

from datetime import date

from app.db.session import SessionLocal
from app.models.ip import AssetLifecycleEvent, Deadline, FeeRecord, IpAsset


def _create(client, *, status="实质审查", stage="待答复", filed="2020-03-01", granted=None):
    payload = {
        "name": f"账本闭环-{status}-{filed}",
        "ip_type": "发明专利",
        "legal_status": status,
        "stage": stage,
        "filed_on": filed,
    }
    if granted:
        payload["granted_on"] = granted
    res = client.post("/api/v1/assets", json=payload)
    assert res.status_code == 201, res.text
    return res.json()["id"]


def _events(asset_id):
    with SessionLocal() as db:
        return [
            {
                "id": row.id,
                "type": row.event_type,
                "label": row.event_label,
                "date": row.occurred_on.isoformat() if row.occurred_on else None,
                "note": row.note,
                "source": row.source,
            }
            for row in db.query(AssetLifecycleEvent)
            .filter(AssetLifecycleEvent.asset_id == asset_id)
            .order_by(AssetLifecycleEvent.id)
            .all()
        ]


def _asset(asset_id):
    with SessionLocal() as db:
        row = db.get(IpAsset, asset_id)
        return {
            "status": row.legal_status,
            "stage": row.stage,
            "rejected_on": row.rejected_on,
            "terminated_on": row.terminated_on,
        }


def _mk_fee(asset_id, due="2026-11-20"):
    with SessionLocal() as db:
        deadline = Deadline(
            asset_id=asset_id, title="年费缴纳", kind="年费缴纳",
            due_on=date.fromisoformat(due), status="待处理", amount=900,
        )
        db.add(deadline)
        db.flush()
        db.add(
            FeeRecord(
                asset_id=asset_id, deadline_id=deadline.id, title="年费缴纳",
                fee_type="专利年费", fee_year=2026, annuity_year=5,
                due_on=date.fromisoformat(due), original_amount=900,
                status="待缴费",
            )
        )
        db.commit()
        return deadline.id


def test_rejection_has_event_record_and_next_actions(client):
    asset_id = _create(client)
    # 表单里选「驳回」并填日期
    res = client.patch(
        f"/api/v1/assets/{asset_id}",
        json={"legal_status": "驳回", "rejected_on": "2023-08-15"},
    )
    assert res.status_code == 200, res.text
    events = _events(asset_id)
    # 创建时登记申请日会自动补记 filed 基线事件，随后才是驳回
    assert [e["type"] for e in events] == ["filed", "rejection"]
    assert events[1]["date"] == "2023-08-15"
    assert events[1]["source"] == "form"

    payload = client.get(f"/api/v1/assets/{asset_id}/lifecycle-events").json()
    keys = [a["key"] for a in payload["actions"]]
    assert {"review_request", "review_restored", "review_upheld", "abandon"} <= set(keys)
    assert payload["summary"]["has_rejection"] is True
    assert payload["summary"]["is_rejected"] is True
    assert "永久留痕" in payload["summary"]["hint"]
    # 案件详情也带同一套账本，避免前端二次拼接
    detail = client.get(f"/api/v1/assets/{asset_id}").json()
    assert len(detail["lifecycle_events"]) == 2
    assert detail["lifecycle_actions"] == payload["actions"]


def test_full_closure_review_restore_keeps_rejection_history(client):
    asset_id = _create(client, filed="2020-03-01")
    _mk_fee(asset_id)
    assert client.patch(
        f"/api/v1/assets/{asset_id}",
        json={"legal_status": "驳回", "rejected_on": "2023-08-15"},
    ).status_code == 200
    # 驳回生效：年费提醒自动关闭并标记「已终止」
    with SessionLocal() as db:
        fee = db.query(FeeRecord).filter(FeeRecord.asset_id == asset_id).first()
        assert fee.status == "已终止"

    # 第一步：请求复审（可同时登记复审答复期限）
    res = client.post(
        f"/api/v1/assets/{asset_id}/lifecycle-events",
        json={
            "event_type": "review_request",
            "occurred_on": "2023-09-20",
            "due_on": "2023-12-20",
            "note": "已在法定期限内提交复审请求",
        },
    )
    assert res.status_code == 201, res.text
    with SessionLocal() as db:
        assert db.query(Deadline).filter(
            Deadline.asset_id == asset_id, Deadline.title == "复审答复 / 复审请求期限"
        ).first() is not None

    # 第二步：复审决定撤销驳回，恢复审查
    res = client.post(
        f"/api/v1/assets/{asset_id}/lifecycle-events",
        json={"event_type": "review_restored", "occurred_on": "2024-02-01"},
    )
    assert res.status_code == 201, res.text
    state = _asset(asset_id)
    assert state["status"] == "实质审查"
    assert state["stage"] == "待答复"
    # 驳回日期作为历史节点保留，不能被后续操作覆盖或清空
    assert state["rejected_on"] == date(2023, 8, 15)

    events = _events(asset_id)
    types = [e["type"] for e in events]
    assert types == ["filed", "rejection", "review_request", "review_restored"]
    assert events[1]["date"] == "2023-08-15"
    assert len(events) == 4
    # 恢复审查后年费提醒重新启用
    with SessionLocal() as db:
        fee = db.query(FeeRecord).filter(FeeRecord.asset_id == asset_id).first()
        assert fee.status == "待缴费"
    # 恢复后下一步动作回到审查态，而不是继续停留在驳回态
    payload = client.get(f"/api/v1/assets/{asset_id}/lifecycle-events").json()
    actions = payload["actions"]
    assert all(a["key"] != "review_restored" for a in actions)
    assert payload["summary"]["has_rejection"] is True
    assert "历史驳回节点已保留" in payload["summary"]["headline"]


def test_terminal_event_closes_fees_and_is_final(client):
    asset_id = _create(client, status="授权", stage="已授权", granted="2022-05-10")
    deadline_id = _mk_fee(asset_id)
    res = client.post(
        f"/api/v1/assets/{asset_id}/lifecycle-events",
        json={"event_type": "expire", "occurred_on": "2025-05-10", "note": "保护期届满"},
    )
    assert res.status_code == 201, res.text
    state = _asset(asset_id)
    assert state["status"] == "期限届满终止"
    assert state["stage"] == "已失效"
    assert state["terminated_on"] == date(2025, 5, 10)
    with SessionLocal() as db:
        assert db.get(Deadline, deadline_id).status == "已完成"
        assert db.query(FeeRecord).filter(FeeRecord.asset_id == asset_id).first().status == "已终止"
    payload = client.get(f"/api/v1/assets/{asset_id}/lifecycle-events").json()
    assert payload["actions"] == []
    assert payload["summary"]["is_terminal"] is True
    assert payload["summary"]["total"] == 3
    # 创建时自动补记 filed / granted 基线事件，随后是终止事件
    assert [e["type"] for e in _events(asset_id)] == ["filed", "granted", "expire"]


def test_correction_appends_without_overwriting(client):
    asset_id = _create(client)
    client.patch(
        f"/api/v1/assets/{asset_id}",
        json={"legal_status": "驳回", "rejected_on": "2023-08-15"},
    )
    res = client.patch(
        f"/api/v1/assets/{asset_id}",
        json={"rejected_on": "2023-08-18"},
    )
    assert res.status_code == 200, res.text
    events = _events(asset_id)
    assert [e["type"] for e in events] == ["filed", "rejection", "correction"]
    assert events[1]["date"] == "2023-08-15"  # 原记录日期不变
    assert "2023-08-15 → 2023-08-18" in events[2]["note"]
    assert _asset(asset_id)["rejected_on"] == date(2023, 8, 18)

    # 清空也只追加更正事件，原记录仍在
    client.patch(f"/api/v1/assets/{asset_id}", json={"rejected_on": None})
    events = _events(asset_id)
    assert len(events) == 4
    assert events[1]["date"] == "2023-08-15"
    assert "已清空" in events[3]["note"]


def test_invalid_actions_and_date_order(client):
    asset_id = _create(client, filed="2020-03-01")
    client.patch(
        f"/api/v1/assets/{asset_id}",
        json={"legal_status": "驳回", "rejected_on": "2023-08-15"},
    )
    # 复审请求不能早于驳回通知日
    res = client.post(
        f"/api/v1/assets/{asset_id}/lifecycle-events",
        json={"event_type": "review_request", "occurred_on": "2023-01-01"},
    )
    assert res.status_code == 400
    assert "不能早于驳回通知日期" in res.json()["detail"]
    # 必填日期
    assert client.post(
        f"/api/v1/assets/{asset_id}/lifecycle-events",
        json={"event_type": "review_restored"},
    ).status_code == 400
    # 终止类动作不能在审查态直接执行
    assert client.post(
        f"/api/v1/assets/{asset_id}/lifecycle-events",
        json={"event_type": "expire", "occurred_on": "2024-01-01"},
    ).status_code == 409
    # 驳回日期不能早于申请日
    other = _create(client, filed="2020-03-01", status="申请中", stage="提交跟进")
    assert client.patch(
        f"/api/v1/assets/{other}",
        json={"legal_status": "驳回", "rejected_on": "2019-01-01"},
    ).status_code == 400


def test_ledger_is_append_only(client):
    asset_id = _create(client)
    client.patch(
        f"/api/v1/assets/{asset_id}",
        json={"legal_status": "驳回", "rejected_on": "2023-08-15"},
    )
    event_id = _events(asset_id)[0]["id"]
    # 不提供任何编辑 / 删除事件的接口
    assert client.patch(
        f"/api/v1/assets/{asset_id}/lifecycle-events/{event_id}",
        json={"note": "篡改"},
    ).status_code in (404, 405)
    assert client.delete(
        f"/api/v1/assets/{asset_id}/lifecycle-events/{event_id}"
    ).status_code in (404, 405)
    assert _events(asset_id)[0]["note"] != "篡改"
