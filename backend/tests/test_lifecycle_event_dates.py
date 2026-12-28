"""法律状态驱动的事件日期：驳回通知日期 / 终止失效日期与生效闭环。"""

from datetime import date

from fastapi.testclient import TestClient

from app.db.session import SessionLocal
from app.models.ip import Deadline, FeeRecord, IpAsset, Task
from app.services import (
    export_service,
    fee_service,
    permission_service,
    settings_service,
    todo_service,
)


def _mk_asset(
    name: str,
    *,
    legal_status: str = "授权",
    stage: str = "已授权",
    filed_on: date | None = date(2020, 3, 1),
    granted_on: date | None = date(2022, 5, 10),
    rejected_on: date | None = None,
    terminated_on: date | None = None,
) -> int:
    with SessionLocal() as session:
        asset = IpAsset(
            name=name,
            case_no=f"LC-{abs(hash(name)) % 100000:05d}",
            ip_type="发明专利",
            stage=stage,
            legal_status=legal_status,
            filed_on=filed_on,
            granted_on=granted_on,
            rejected_on=rejected_on,
            terminated_on=terminated_on,
        )
        session.add(asset)
        session.commit()
        return asset.id


def _mk_fee(asset_id: int, kind: str = "年费缴纳", status: str = "待处理") -> tuple[int, int]:
    # 保证落在当前年度内，便于下一年度计划候选断言
    due = min(date.today(), date(date.today().year, 12, 20))
    with SessionLocal() as session:
        deadline = Deadline(
            asset_id=asset_id,
            title=kind,
            kind=kind,
            due_on=due,
            status=status,
            amount=900,
        )
        session.add(deadline)
        session.flush()
        fee = FeeRecord(
            asset_id=asset_id,
            deadline_id=deadline.id,
            title=kind,
            fee_type="专利年费" if kind == "年费缴纳" else "专利授权费",
            patent_no="CN2020",
            department="AT",
            fee_year=due.year,
            annuity_year=1,
            due_on=due,
            original_amount=900,
            saved_amount=0,
            status="待缴费" if status == "待处理" else "已缴费",
        )
        session.add(fee)
        session.commit()
        return deadline.id, fee.id


def test_create_with_event_dates_and_order_validation(client: TestClient) -> None:
    ok = client.post(
        "/api/v1/assets",
        json={
            "name": "驳回案件创建",
            "filed_on": "2024-01-10",
            "legal_status": "驳回",
            "rejected_on": "2025-06-18",
        },
    )
    assert ok.status_code == 201, ok.text
    body = ok.json()
    assert body["rejected_on"] == "2025-06-18"
    assert body["terminated_on"] is None

    bad = client.post(
        "/api/v1/assets",
        json={
            "name": "驳回日期早于申请日",
            "filed_on": "2024-01-10",
            "legal_status": "驳回",
            "rejected_on": "2023-05-01",
        },
    )
    assert bad.status_code == 400
    assert "驳回通知日期" in bad.json()["detail"]

    bad_terminal = client.post(
        "/api/v1/assets",
        json={
            "name": "失效日期早于授权日",
            "filed_on": "2020-01-01",
            "granted_on": "2023-08-01",
            "legal_status": "放弃",
            "terminated_on": "2022-01-01",
        },
    )
    assert bad_terminal.status_code == 400
    assert "授权日期" in bad_terminal.json()["detail"]


def test_rejected_date_and_resume_review_keeps_history(client: TestClient) -> None:
    asset_id = _mk_asset("复审恢复案件")
    deadline_id, _ = _mk_fee(asset_id, "年费缴纳")
    review_deadline_id, _ = _mk_fee(asset_id, "复审答复")

    # 切换到驳回：停止年费自动提醒，但答复 / 复审类期限仍有效
    resp = client.patch(
        f"/api/v1/assets/{asset_id}",
        json={"legal_status": "驳回", "rejected_on": "2026-03-12"},
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["rejected_on"] == "2026-03-12"
    with SessionLocal() as session:
        fee_deadline = session.get(Deadline, deadline_id)
        review_deadline = session.get(Deadline, review_deadline_id)
        assert fee_deadline.status == "已完成"
        assert settings_service.LIFECYCLE_CLOSE_NOTE in fee_deadline.note
        assert review_deadline.status == "待处理"

    # 驳回态不允许同时写终止 / 失效日期
    bad = client.patch(
        f"/api/v1/assets/{asset_id}",
        json={"terminated_on": "2026-04-01"},
    )
    assert bad.status_code == 400
    assert "驳回" in bad.json()["detail"]

    # 复审恢复：保留驳回通知日期作为历史节点
    resumed = client.patch(
        f"/api/v1/assets/{asset_id}",
        json={"legal_status": "授权", "terminated_on": None},
    )
    assert resumed.status_code == 200, resumed.text
    assert resumed.json()["rejected_on"] == "2026-03-12"
    assert resumed.json()["terminated_on"] is None


def test_terminal_date_closes_fee_and_todos_and_stops_plan(client: TestClient) -> None:
    asset_id = _mk_asset("届满失效案件")
    deadline_id, fee_id = _mk_fee(asset_id, "年费缴纳")
    with SessionLocal() as session:
        session.add(
            Task(
                asset_id=asset_id,
                title="年费提醒待办",
                source_type="deadline",
                source_id=deadline_id,
                rule_key=todo_service.DEADLINE_RULE_KEY,
                status="待处理",
            )
        )
        session.commit()

    resp = client.patch(
        f"/api/v1/assets/{asset_id}",
        json={"legal_status": "期限届满终止", "terminated_on": "2026-09-01"},
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["terminated_on"] == "2026-09-01"

    with SessionLocal() as session:
        deadline = session.get(Deadline, deadline_id)
        fee = session.get(FeeRecord, fee_id)
        assert deadline.status == "已完成"
        assert settings_service.LIFECYCLE_CLOSE_NOTE in deadline.note
        assert fee.status == "已终止"
        assert fee.paid_on is None
        assert all(t.status == "已完成" for t in session.query(Task).filter_by(asset_id=asset_id))

    fees = client.get("/api/v1/fees")
    assert fees.status_code == 200
    assert next(item for item in fees.json()["items"] if item["id"] == fee_id)["status"] == "已终止"

    # 下一年度年费计划不再包含终态案件
    preview = fee_service.plan_candidates(
        SessionLocal(), date.today().year, date.today().year + 1
    )
    assert asset_id not in [item["asset_id"] for item in preview["candidates"]]


def test_plan_candidates_excludes_rejected_and_archived(client: TestClient) -> None:
    rejected = _mk_asset("驳回计划排除", legal_status="驳回", stage="已驳回")
    terminal = _mk_asset("终止计划排除", legal_status="放弃", stage="已失效")
    active = _mk_asset("在办计划保留", legal_status="授权", stage="已授权")
    for asset_id in (rejected, terminal, active):
        _mk_fee(asset_id)

    preview = fee_service.plan_candidates(
        SessionLocal(), date.today().year, date.today().year + 1
    )
    ids = [item["asset_id"] for item in preview["candidates"]]
    assert active in ids
    assert rejected not in ids
    assert terminal not in ids


def test_catalog_settings_export_and_field_policy(client: TestClient) -> None:
    assert "rejected_on" in permission_service.CASE_FIELD_KEYS
    assert "terminated_on" in permission_service.CASE_FIELD_KEYS
    assert permission_service.CASE_FIELD_MASK["rejected_on"] == "date"
    assert permission_service.CASE_FIELD_MASK["terminated_on"] == "date"
    assert "rejected_on" in export_service.FIELD_CATALOG
    assert "terminated_on" in export_service.FIELD_CATALOG

    settings = client.get("/api/v1/settings").json()
    assert settings["lifecycle_date_rules"]["rejected_on"] == ["驳回"]
    assert "放弃" in settings["lifecycle_date_rules"]["terminated_on"]
    keys = [col["key"] for col in settings["asset_columns"]["columns"]]
    assert "rejected_on" in keys and "terminated_on" in keys
    assert "rejected_time" not in keys and "review" not in keys

    # 终态案件列表自动返回事件日期，可按新日期筛选
    asset_id = _mk_asset("终态日期筛选", legal_status="放弃", stage="已失效", terminated_on=date(2026, 7, 15))
    listed = client.get("/api/v1/assets", params={"search": "终态日期筛选"})
    assert listed.status_code == 200
    item = next(it for it in listed.json()["items"] if it["id"] == asset_id)
    assert item["terminated_on"] == "2026-07-15"
    filtered = client.get(
        "/api/v1/assets",
        params={"date_field": "terminated_on", "date_from": "2026-07-01", "date_to": "2026-07-31"},
    )
    assert filtered.status_code == 200
    assert asset_id in [it["id"] for it in filtered.json()["items"]]


def test_legacy_columns_migrate_to_new_date_keys() -> None:
    stored = {
        "columns": [
            {"key": "name", "label": "知识产权名称", "visible": True},
            {"key": "rejected_time", "label": "驳回通知时间", "visible": True},
            {"key": "review", "label": "是否复审", "visible": True},
        ]
    }
    columns = settings_service._normalize_asset_columns(stored)["columns"]
    keys = [col["key"] for col in columns]
    assert "rejected_time" not in keys
    assert "review" not in keys
    assert keys.count("rejected_on") == 1
    assert columns[keys.index("rejected_on")]["label"] == "驳回通知日期"
    assert columns[keys.index("rejected_on")]["visible"] is True
