"""进展地图：自主进展事件 CRUD、阶段联动与动态留痕。"""

from fastapi.testclient import TestClient


def _create_asset(client: TestClient, name: str, *, stage: str = "已受理") -> dict:
    resp = client.post("/api/v1/assets", json={"name": name, "stage": stage})
    assert resp.status_code == 201, resp.text
    return resp.json()


def _payload(**overrides) -> dict:
    base = {
        "event_type": "第一次审查意见",
        "occurred_at": "2026-12-10T09:30:00",
        "source": "官方",
        "source_detail": "国家知识产权局",
        "handler": "代理机构 · 王律师",
        "stage_to": "待答复",
        "content": "收到第一次审查意见通知书，权项 1-3 被质疑创造性，需一周内给出答复思路。",
        "materials": ["第一次审查意见通知书.pdf", "对比文件1.pdf"],
    }
    base.update(overrides)
    return base


def test_create_event_persists_all_fields_and_syncs_stage(client: TestClient) -> None:
    asset = _create_asset(client, "进展地图测试案 A")
    resp = client.post(
        f"/api/v1/assets/{asset['id']}/progress-events", json=_payload()
    )
    assert resp.status_code == 201, resp.text
    event = resp.json()
    assert event["event_type"] == "第一次审查意见"
    assert event["source"] == "官方"
    assert event["source_detail"] == "国家知识产权局"
    assert event["handler"] == "代理机构 · 王律师"
    assert event["stage_from"] == "已受理"
    assert event["stage_to"] == "待答复"
    assert event["materials"] == ["第一次审查意见通知书.pdf", "对比文件1.pdf"]
    assert event["occurred_at"].startswith("2026-12-10T09:30:00")

    # 目标阶段同步到案件主阶段
    detail = client.get(f"/api/v1/assets/{asset['id']}").json()
    assert detail["stage"] == "待答复"

    # 同步写入动态流（最近进展卡片可见）
    titles = [a["title"] for a in detail["activities"]]
    assert "进展登记 · 第一次审查意见" in titles
    assert any(t == "进展地图 · 阶段变更" for t in titles)


def test_list_events_ordered_by_occurred_at_desc(client: TestClient) -> None:
    asset = _create_asset(client, "进展地图测试案 B")
    for when, etype in (
        ("2026-12-01T10:00:00", "受理通知"),
        ("2026-12-15T10:00:00", "第二次审查意见"),
        ("2026-12-10T10:00:00", "第一次审查意见"),
    ):
        resp = client.post(
            f"/api/v1/assets/{asset['id']}/progress-events",
            json=_payload(event_type=etype, occurred_at=when, stage_to=""),
        )
        assert resp.status_code == 201, resp.text

    items = client.get(
        f"/api/v1/assets/{asset['id']}/progress-events"
    ).json()["items"]
    assert [i["event_type"] for i in items] == [
        "第二次审查意见",
        "第一次审查意见",
        "受理通知",
    ]


def test_custom_event_type_and_source_accepted(client: TestClient) -> None:
    asset = _create_asset(client, "进展地图测试案 C")
    resp = client.post(
        f"/api/v1/assets/{asset['id']}/progress-events",
        json=_payload(
            event_type="客户电话沟通（自定义）",
            source="客户",
            source_detail="申请人李总",
            stage_to="",
        ),
    )
    assert resp.status_code == 201, resp.text
    assert resp.json()["event_type"] == "客户电话沟通（自定义）"
    assert resp.json()["source"] == "客户"


def test_update_event_fields(client: TestClient) -> None:
    asset = _create_asset(client, "进展地图测试案 D")
    event = client.post(
        f"/api/v1/assets/{asset['id']}/progress-events", json=_payload(stage_to="")
    ).json()

    resp = client.patch(
        f"/api/v1/assets/{asset['id']}/progress-events/{event['id']}",
        json={"handler": "内部 · 陈思远", "content": "已电话联系代理机构补充检索。"},
    )
    assert resp.status_code == 200, resp.text
    updated = resp.json()
    assert updated["handler"] == "内部 · 陈思远"
    assert updated["content"] == "已电话联系代理机构补充检索。"
    # 未提交字段保持不变
    assert updated["event_type"] == "第一次审查意见"
    assert updated["materials"] == ["第一次审查意见通知书.pdf", "对比文件1.pdf"]


def test_delete_event_and_cross_asset_404(client: TestClient) -> None:
    asset_a = _create_asset(client, "进展地图测试案 E1")
    asset_b = _create_asset(client, "进展地图测试案 E2")
    event = client.post(
        f"/api/v1/assets/{asset_a['id']}/progress-events", json=_payload(stage_to="")
    ).json()

    # 不能通过 B 案件路径操作 A 的事件
    assert (
        client.delete(
            f"/api/v1/assets/{asset_b['id']}/progress-events/{event['id']}"
        ).status_code
        == 404
    )
    assert (
        client.patch(
            f"/api/v1/assets/{asset_b['id']}/progress-events/{event['id']}",
            json={"handler": "x"},
        ).status_code
        == 404
    )

    resp = client.delete(
        f"/api/v1/assets/{asset_a['id']}/progress-events/{event['id']}"
    )
    assert resp.status_code == 204
    items = client.get(
        f"/api/v1/assets/{asset_a['id']}/progress-events"
    ).json()["items"]
    assert items == []


def test_create_event_validation_errors(client: TestClient) -> None:
    asset = _create_asset(client, "进展地图测试案 F")
    # 缺少事件类型
    bad_type = _payload()
    bad_type.pop("event_type")
    assert (
        client.post(
            f"/api/v1/assets/{asset['id']}/progress-events", json=bad_type
        ).status_code
        == 422
    )
    # 时间格式非法
    bad_time = _payload(occurred_at="not-a-date")
    assert (
        client.post(
            f"/api/v1/assets/{asset['id']}/progress-events", json=bad_time
        ).status_code
        == 422
    )
    # 案件不存在
    assert (
        client.post("/api/v1/assets/999999/progress-events", json=_payload()).status_code
        == 404
    )
