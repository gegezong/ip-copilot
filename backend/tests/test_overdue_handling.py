"""逾期处理闭环：自动提醒待办 + 延期 / 已处理 / 转失效 / 指派跟进。"""

from datetime import date, timedelta

from fastapi.testclient import TestClient

from app.db.session import SessionLocal
from app.services import todo_service


def _create_asset(
    client: TestClient,
    name: str,
    due_on: date,
    *,
    stage: str = "撰写中",
    owner: str = "张三",
) -> dict:
    resp = client.post(
        "/api/v1/assets",
        json={
            "name": name,
            "stage": stage,
            "owner": owner,
            "due_on": due_on.isoformat(),
        },
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


def _asset_todos(client: TestClient, asset_id: int) -> list[dict]:
    return client.get(
        "/api/v1/todos",
        params={"view": "all", "asset_id": asset_id, "page_size": 50},
    ).json()["items"]


def test_overdue_asset_auto_creates_reminder_todo_idempotently(client: TestClient) -> None:
    asset = _create_asset(client, "逾期自动提醒案", date.today() - timedelta(days=5))
    assert asset["overdue"] is True
    assert asset["overdue_days"] == 5

    with SessionLocal() as s:
        first = todo_service.ensure_overdue_asset_todos(s)
        second = todo_service.ensure_overdue_asset_todos(s)
    assert first["created"] >= 1
    assert second["created"] == 0

    todos = [t for t in _asset_todos(client, asset["id"]) if t["rule_key"] == "asset_overdue"]
    assert len(todos) == 1
    reminder = todos[0]
    assert reminder["title"] == "处理逾期案件：逾期自动提醒案"
    assert reminder["source_type"] == "deadline"
    assert reminder["assignee"] == "张三"
    assert reminder["priority"] == "高"
    assert reminder["status"] == "待处理"


def test_postpone_overdue_requires_reason_and_future_date(client: TestClient) -> None:
    asset = _create_asset(client, "延期办理案", date.today() - timedelta(days=3))
    url = f"/api/v1/assets/{asset['id']}/overdue-handle"

    # 缺原因 / 新日期不是未来：均拒绝
    assert client.post(url, json={"action": "延期", "new_due_on": (date.today() + timedelta(days=7)).isoformat(), "note": ""}).status_code == 400
    assert client.post(url, json={"action": "延期", "new_due_on": date.today().isoformat(), "note": "补正"}).status_code == 400

    with SessionLocal() as s:
        todo_service.ensure_overdue_asset_todos(s)

    new_due = date.today() + timedelta(days=10)
    resp = client.post(
        url,
        json={"action": "延期", "new_due_on": new_due.isoformat(), "note": "等待官方补正材料"},
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["due_on"] == new_due.isoformat()
    assert body["overdue"] is False
    assert body["overdue_action"] == "延期"
    assert body["overdue_note"] == "等待官方补正材料"
    assert body["overdue_handled_by"] == "测试管理员"

    # 未完成待办的期限随新截止日同步
    todos = _asset_todos(client, asset["id"])
    reminder = next(t for t in todos if t["rule_key"] == "asset_overdue")
    assert reminder["due_on"] == new_due.isoformat()
    assert reminder["days_left"] > 0

    activities = client.get("/api/v1/activities", params={"asset_id": asset["id"]}).json()["items"]
    assert any(a["title"] == "逾期处理 · 延期" for a in activities)


def test_mark_overdue_handled_closes_reminder_todo(client: TestClient) -> None:
    asset = _create_asset(client, "标记已处理案", date.today() - timedelta(days=2))
    with SessionLocal() as s:
        todo_service.ensure_overdue_asset_todos(s)

    resp = client.post(
        f"/api/v1/assets/{asset['id']}/overdue-handle",
        json={"action": "已处理", "note": "已线下补交并确认"},
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["overdue"] is False
    assert body["overdue_action"] == "已处理"
    assert body["due_label"] == "逾期已处理"

    reminder = next(t for t in _asset_todos(client, asset["id"]) if t["rule_key"] == "asset_overdue")
    assert reminder["status"] == "已完成"

    # 已处理的不再算逾期，再次处理应被拒绝
    again = client.post(
        f"/api/v1/assets/{asset['id']}/overdue-handle",
        json={"action": "已处理"},
    )
    assert again.status_code == 400

    # 自动扫描也不会再为它生成提醒
    with SessionLocal() as s:
        todo_service.ensure_overdue_asset_todos(s)
    assert len([t for t in _asset_todos(client, asset["id"]) if t["rule_key"] == "asset_overdue"]) == 1


def test_invalidate_overdue_asset_closes_all_todos(client: TestClient) -> None:
    asset = _create_asset(client, "转失效测试案", date.today() - timedelta(days=4))
    with SessionLocal() as s:
        todo_service.ensure_overdue_asset_todos(s)

    resp = client.post(
        f"/api/v1/assets/{asset['id']}/overdue-handle",
        json={"action": "转失效", "note": "客户决定放弃"},
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["stage"] == "已失效"
    assert body["overdue"] is False
    assert body["overdue_action"] == "转失效"

    todos = _asset_todos(client, asset["id"])
    assert all(t["status"] in ("已完成", "已取消") for t in todos)


def test_assign_followup_reassigns_owner_and_reminder_todo(client: TestClient) -> None:
    asset = _create_asset(client, "指派跟进测试案", date.today() - timedelta(days=1), owner="张三")
    with SessionLocal() as s:
        todo_service.ensure_overdue_asset_todos(s)

    url = f"/api/v1/assets/{asset['id']}/overdue-handle"
    missing = client.post(url, json={"action": "指派跟进", "assignee": "", "note": "换人"})
    assert missing.status_code == 400

    resp = client.post(url, json={"action": "指派跟进", "assignee": "李四", "note": "请李四跟进"})
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["owner"] == "李四"
    assert body["overdue"] is True
    assert body["overdue_action"] == "指派跟进"

    reminder = next(t for t in _asset_todos(client, asset["id"]) if t["rule_key"] == "asset_overdue")
    assert reminder["assignee"] == "李四"
    assert reminder["status"] == "待处理"

    # 指派后仍可继续走延期 / 已处理
    done = client.post(url, json={"action": "已处理", "note": "李四已完成"})
    assert done.status_code == 200
    assert done.json()["overdue"] is False


def test_non_overdue_or_closed_asset_rejected(client: TestClient) -> None:
    future = _create_asset(client, "未逾期案", date.today() + timedelta(days=5))
    resp = client.post(
        f"/api/v1/assets/{future['id']}/overdue-handle",
        json={"action": "已处理"},
    )
    assert resp.status_code == 400
    assert "未逾期" in resp.json()["detail"]

    closed = _create_asset(
        client,
        "已归档案",
        date.today() - timedelta(days=5),
        stage="已授权",
    )
    assert closed["overdue"] is False
    resp = client.post(
        f"/api/v1/assets/{closed['id']}/overdue-handle",
        json={"action": "已处理"},
    )
    assert resp.status_code == 400
    assert "归档" in resp.json()["detail"]
