"""期限办理闭环：今天到期 / 临近到期也能办结、延期、指派跟进，并修正详情页引导。"""

from datetime import date, timedelta

from fastapi.testclient import TestClient


def _create_asset(client: TestClient, name: str, *, owner: str = "张三") -> dict:
    resp = client.post("/api/v1/assets", json={"name": name, "stage": "已授权", "owner": owner})
    assert resp.status_code == 201, resp.text
    return resp.json()


def _create_deadline(client: TestClient, asset_id: int, *, title: str, due_on: date) -> dict:
    resp = client.post(
        "/api/v1/deadlines",
        json={"asset_id": asset_id, "title": title, "kind": "年费缴纳", "due_on": due_on.isoformat()},
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


def _deadline_todos(client: TestClient, asset_id: int) -> list[dict]:
    items = client.get(
        "/api/v1/todos", params={"view": "all", "asset_id": asset_id, "page_size": 50}
    ).json()["items"]
    return [t for t in items if t["source_type"] == "deadline" and t["rule_key"] == "deadline_warning"]


def test_detail_shows_urgent_deadline_and_next_action(client: TestClient) -> None:
    """今天到期的期限应在详情里带紧急度，且「下一办理事项」指向它而非阶段提示。"""
    asset = _create_asset(client, "详情引导测试案")
    d = _create_deadline(client, asset["id"], title="2026 年度年费缴纳", due_on=date.today())
    # 模拟真实场景：自动提醒待办已被勾掉，但期限本身还没办结
    for todo in _deadline_todos(client, asset["id"]):
        assert client.patch(f"/api/v1/todos/{todo['id']}", json={"status": "已完成"}).status_code == 200
    detail = client.get(f"/api/v1/assets/{asset['id']}").json()

    item = next(x for x in detail["deadlines"] if x["id"] == d["id"])
    assert item["days_left"] == 0
    assert item["due_label"] == "今天到期"
    assert item["overdue"] is False
    assert detail["next_action"]["title"] == "年费缴纳：2026 年度年费缴纳"
    assert detail["next_action"]["due_on"] == date.today().isoformat()


def test_handle_complete_today_deadline(client: TestClient) -> None:
    """办结今天到期的期限：期限已完成、提醒待办关闭、写动态、下一事项回落到阶段提示。"""
    asset = _create_asset(client, "今天到期办结案")
    d = _create_deadline(client, asset["id"], title="2026 年度年费缴纳", due_on=date.today())
    before = _deadline_todos(client, asset["id"])
    assert before

    resp = client.post(
        f"/api/v1/deadlines/{d['id']}/handle",
        json={"action": "办结", "note": "已缴纳年费"},
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["status"] == "已完成"
    assert resp.json()["due_label"] == "已完成"

    todos = _deadline_todos(client, asset["id"])
    assert all(t["status"] == "已完成" for t in todos)
    detail = client.get(f"/api/v1/assets/{asset['id']}").json()
    assert any(a["title"] == "期限办理 · 办结" and "已缴纳年费" in (a["detail"] or "") for a in detail["activities"])
    assert detail["next_action"]["title"] != "年费缴纳：2026 年度年费缴纳"


def test_handle_postpone_requires_reason_and_syncs_todo(client: TestClient) -> None:
    asset = _create_asset(client, "临近到期延期案")
    soon = date.today() + timedelta(days=2)
    d = _create_deadline(client, asset["id"], title="年费缴纳", due_on=soon)
    url = f"/api/v1/deadlines/{d['id']}/handle"

    assert client.post(url, json={"action": "延期", "new_due_on": (date.today() + timedelta(days=8)).isoformat()}).status_code == 400
    assert client.post(url, json={"action": "延期", "new_due_on": date.today().isoformat(), "note": "补正"}).status_code == 400

    new_due = date.today() + timedelta(days=10)
    resp = client.post(url, json={"action": "延期", "new_due_on": new_due.isoformat(), "note": "等待客户付款"})
    assert resp.status_code == 200, resp.text
    assert resp.json()["due_on"] == new_due.isoformat()
    assert client.get(f"/api/v1/assets/{asset['id']}").json()["due_on"] == new_due.isoformat()
    todos = _deadline_todos(client, asset["id"])
    assert todos and all(t["due_on"] == new_due.isoformat() for t in todos)
    detail = client.get(f"/api/v1/assets/{asset['id']}").json()
    assert any(a["title"] == "期限办理 · 延期" and "等待客户付款" in (a["detail"] or "") for a in detail["activities"])


def test_handle_assign_followup(client: TestClient) -> None:
    asset = _create_asset(client, "指派跟进案")
    d = _create_deadline(client, asset["id"], title="年费缴纳", due_on=date.today() + timedelta(days=3))
    assert client.post(f"/api/v1/deadlines/{d['id']}/handle", json={"action": "指派跟进"}).status_code == 400

    resp = client.post(
        f"/api/v1/deadlines/{d['id']}/handle",
        json={"action": "指派跟进", "assignee": "李四", "note": "转李四跟进"},
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["owner"] == "李四"
    assert client.get(f"/api/v1/assets/{asset['id']}").json()["owner"] == "李四"
    todos = _deadline_todos(client, asset["id"])
    assert todos and all(t["assignee"] == "李四" for t in todos if t["status"] != "已完成")


def test_handle_rejects_completed_and_missing(client: TestClient) -> None:
    asset = _create_asset(client, "重复办理案")
    d = _create_deadline(client, asset["id"], title="年费缴纳", due_on=date.today())
    url = f"/api/v1/deadlines/{d['id']}/handle"
    assert client.post(url, json={"action": "办结"}).status_code == 200
    again = client.post(url, json={"action": "办结"})
    assert again.status_code == 400 and "已办结" in again.json()["detail"]
    assert client.post("/api/v1/deadlines/999999/handle", json={"action": "办结"}).status_code == 404
