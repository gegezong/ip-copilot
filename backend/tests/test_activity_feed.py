"""最近动态 / 全部动态页接口回归测试。"""

from fastapi.testclient import TestClient


def _new_asset(client: TestClient, name: str) -> int:
    resp = client.post(
        "/api/v1/assets",
        json={"name": name, "ip_type": "发明专利", "owner": "测试负责人"},
    )
    assert resp.status_code == 201, resp.text
    return resp.json()["id"]


def _advance(client: TestClient, asset_id: int, times: int = 1) -> None:
    for _ in range(times):
        resp = client.post(
            f"/api/v1/assets/{asset_id}/transitions",
            json={"action": "advance", "operator": "流转操作人"},
        )
        assert resp.status_code in (200, 201), resp.text


def test_overview_recent_activities_are_normalized(client: TestClient) -> None:
    """概览最近动态：最多 5 条，带 asset_id / 分类 / 操作人，并提供动态总数。"""
    asset_id = _new_asset(client, "动态字段案件")
    _advance(client, asset_id, 2)

    data = client.get("/api/v1/dashboard/overview").json()
    items = data["recent_activities"]
    assert len(items) == 5
    assert data["activity_total"] >= len(items)

    latest = items[0]
    assert latest["category"] in ("流程", "待办")
    flow = next(item for item in items if item["title"].startswith("状态流转"))
    assert flow["asset_id"] == asset_id
    assert flow["asset_name"] == "动态字段案件"
    assert flow["category"] == "流程"
    assert flow["operator"] == "流转操作人"
    assert flow["source"] == "案件"

    created = next(item for item in items if item["title"] == "创建案件")
    assert created["category"] == "案件"


def test_activity_feed_pagination_and_filters(client: TestClient) -> None:
    """全部动态：分页、分类统计、关键词与按案件过滤。"""
    first = _new_asset(client, "动态甲")
    second = _new_asset(client, "动态乙")
    _advance(client, first, 1)

    page1 = client.get("/api/v1/activities", params={"page": 1, "page_size": 2}).json()
    assert page1["total"] >= 3
    assert len(page1["items"]) == 2
    counts = {item["name"]: item["count"] for item in page1["categories"]}
    assert counts["案件"] == 2
    assert counts["流程"] >= 1
    assert counts["系统"] == 0

    page2 = client.get("/api/v1/activities", params={"page": 2, "page_size": 2}).json()
    assert {item["id"] for item in page1["items"]}.isdisjoint(
        {item["id"] for item in page2["items"]}
    )

    flows = client.get("/api/v1/activities", params={"category": "流程"}).json()
    assert flows["total"] >= 1
    assert all(item["category"] == "流程" for item in flows["items"])
    # 分类筛选不改变各分类的数量统计
    assert {i["name"]: i["count"] for i in flows["categories"]} == counts

    by_asset = client.get("/api/v1/activities", params={"asset_id": second}).json()
    assert by_asset["total"] == 1
    assert by_asset["items"][0]["title"] == "创建案件"
    assert by_asset["items"][0]["asset_id"] == second

    by_keyword = client.get("/api/v1/activities", params={"keyword": "流转操作人"}).json()
    assert by_keyword["total"] >= 1
    assert all("流转操作人" in item["operator"] for item in by_keyword["items"])


def test_activity_feed_date_range(client: TestClient) -> None:
    """日期筛选：未来区间查不到今天的数据。"""
    _new_asset(client, "日期筛选案件")
    assert client.get("/api/v1/activities", params={"date_from": "2099-01-01"}).json()[
        "total"
    ] == 0
    assert client.get("/api/v1/activities", params={"date_to": "2000-01-01"}).json()[
        "total"
    ] == 0
    today = client.get("/api/v1/activities").json()["items"][0]["created_at"][:10]
    same_day = client.get(
        "/api/v1/activities", params={"date_from": today, "date_to": today}
    ).json()
    assert same_day["total"] >= 1


def test_upload_document_records_activity(client: TestClient) -> None:
    """上传文档会写入一条「案件」分类动态，并带操作人。"""
    asset_id = _new_asset(client, "上传文档案件")
    resp = client.post(
        f"/api/v1/assets/{asset_id}/documents",
        data={"category": "技术交底书"},
        files={"file": ("交底书.txt", b"demo content", "text/plain")},
    )
    assert resp.status_code == 201, resp.text
    items = client.get("/api/v1/activities", params={"asset_id": asset_id}).json()["items"]
    upload = next(item for item in items if item["title"] == "上传文档")
    assert upload["category"] == "案件"
    assert "技术交底书" in upload["detail"]
    assert upload["operator"] == "pytest_admin"
