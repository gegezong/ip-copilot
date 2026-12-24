"""期限管理：编辑 / 删除 / 期限级逾期处理闭环。"""

import json
from datetime import date, timedelta

from fastapi.testclient import TestClient


def _create_asset(client: TestClient, name: str, *, owner: str = "张三", due_on: date | None = None) -> dict:
    payload: dict = {"name": name, "stage": "撰写中", "owner": owner}
    if due_on is not None:
        payload["due_on"] = due_on.isoformat()
    resp = client.post("/api/v1/assets", json=payload)
    assert resp.status_code == 201, resp.text
    return resp.json()


def _create_deadline(
    client: TestClient, asset_id: int, *, title: str = "年费缴纳", due_on: date, kind: str = "年费缴纳"
) -> dict:
    resp = client.post(
        "/api/v1/deadlines",
        json={
            "asset_id": asset_id,
            "title": title,
            "kind": kind,
            "due_on": due_on.isoformat(),
        },
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


def _deadline_todos(client: TestClient, asset_id: int) -> list[dict]:
    items = client.get(
        "/api/v1/todos", params={"view": "all", "asset_id": asset_id, "page_size": 50}
    ).json()["items"]
    return [t for t in items if t["source_type"] == "deadline" and t["rule_key"] == "deadline_warning"]


def test_update_deadline_syncs_asset_due_todo_and_activity(client: TestClient) -> None:
    asset = _create_asset(client, "期限编辑测试案")
    future = date.today() + timedelta(days=5)
    deadline = _create_deadline(client, asset["id"], due_on=future)
    assert client.get(f"/api/v1/assets/{asset['id']}").json()["due_on"] == future.isoformat()

    new_due = date.today() + timedelta(days=9)
    resp = client.patch(
        f"/api/v1/deadlines/{deadline['id']}",
        json={"title": "变更后年费", "due_on": new_due.isoformat(), "note": "客户确认后调整", "amount": 1200},
    )
    assert resp.status_code == 200, resp.text
    item = resp.json()
    assert item["title"] == "变更后年费"
    assert item["due_on"] == new_due.isoformat()
    assert item["note"] == "客户确认后调整"
    assert item["amount"] == 1200
    assert item["overdue"] is False
    assert item["owner"] == "张三"

    detail = client.get(f"/api/v1/assets/{asset['id']}").json()
    assert detail["due_on"] == new_due.isoformat()

    todo = _deadline_todos(client, asset["id"])[0]
    assert todo["due_on"] == new_due.isoformat()

    activities = client.get("/api/v1/activities", params={"asset_id": asset["id"]}).json()["items"]
    assert any(a["title"] == "更新期限" and "变更后年费" in a["detail"] for a in activities)

    # 标记完成：期限进入已完成，对应期限提醒待办关闭
    done = client.patch(f"/api/v1/deadlines/{deadline['id']}", json={"status": "已完成"})
    assert done.status_code == 200
    assert done.json()["status"] == "已完成"
    assert done.json()["due_label"] == "已完成"
    assert _deadline_todos(client, asset["id"])[0]["status"] == "已完成"

    # 空标题被 schema 拒绝
    assert client.patch(f"/api/v1/deadlines/{deadline['id']}", json={"title": ""}).status_code == 422
    assert client.patch("/api/v1/deadlines/999999", json={"title": "x"}).status_code == 404


def test_delete_deadline_closes_todo_and_recomputes_asset_due(client: TestClient) -> None:
    asset = _create_asset(client, "期限删除测试案")
    first = _create_deadline(client, asset["id"], title="先到期", due_on=date.today() + timedelta(days=3))
    second = _create_deadline(client, asset["id"], title="后到期", due_on=date.today() + timedelta(days=8))
    assert client.get(f"/api/v1/assets/{asset['id']}").json()["due_on"] == first["due_on"]

    resp = client.delete(f"/api/v1/deadlines/{first['id']}")
    assert resp.status_code == 200
    assert resp.json()["deleted"] == first["id"]
    # 案件截止日回落到剩余未完成期限中最早的一条
    assert client.get(f"/api/v1/assets/{asset['id']}").json()["due_on"] == second["due_on"]
    todos = _deadline_todos(client, asset["id"])
    first_todos = [t for t in todos if t["source_id"] == first["id"]]
    second_todos = [t for t in todos if t["source_id"] == second["id"]]
    assert first_todos and all(t["status"] in ("已完成", "已取消") for t in first_todos)
    assert second_todos and all(t["status"] == "待处理" for t in second_todos)

    resp = client.delete(f"/api/v1/deadlines/{second['id']}")
    assert resp.status_code == 200
    assert client.get(f"/api/v1/assets/{asset['id']}").json()["due_on"] is None
    assert client.get("/api/v1/deadlines").json()["items"] == [
        i for i in client.get("/api/v1/deadlines").json()["items"] if i["id"] not in (first["id"], second["id"])
    ]

    activities = client.get("/api/v1/activities", params={"asset_id": asset["id"]}).json()["items"]
    assert any(a["title"] == "删除期限" and "先到期" in a["detail"] for a in activities)
    assert client.delete("/api/v1/deadlines/999999").status_code == 404


def test_deadline_overdue_postpone_requires_reason_and_future_date(client: TestClient) -> None:
    asset = _create_asset(client, "期限逾期延期案")
    past = date.today() - timedelta(days=4)
    deadline = _create_deadline(client, asset["id"], due_on=past)
    assert deadline["overdue"] is True
    assert deadline["overdue_days"] == 4

    url = f"/api/v1/deadlines/{deadline['id']}/overdue-handle"
    new_due = date.today() + timedelta(days=7)
    assert client.post(url, json={"action": "延期", "new_due_on": new_due.isoformat(), "note": ""}).status_code == 400
    assert client.post(url, json={"action": "延期", "new_due_on": date.today().isoformat(), "note": "补正"}).status_code == 400
    assert client.post(url, json={"action": "转失效"}).status_code == 422

    resp = client.post(url, json={"action": "延期", "new_due_on": new_due.isoformat(), "note": "等待客户补充材料"})
    assert resp.status_code == 200, resp.text
    item = resp.json()
    assert item["due_on"] == new_due.isoformat()
    assert item["overdue"] is False
    assert item["status"] == "待处理"

    detail = client.get(f"/api/v1/assets/{asset['id']}").json()
    assert detail["due_on"] == new_due.isoformat()
    assert detail["overdue"] is False
    assert detail["overdue_action"] == "延期"
    assert detail["overdue_note"] == "等待客户补充材料"
    assert detail["overdue_handled_by"] == "测试管理员"

    todo = _deadline_todos(client, asset["id"])[0]
    assert todo["due_on"] == new_due.isoformat()

    activities = client.get("/api/v1/activities", params={"asset_id": asset["id"]}).json()["items"]
    assert any(a["title"] == "逾期处理 · 延期" for a in activities)

    # 已顺延后再次处理应被拒绝
    again = client.post(url, json={"action": "已处理"})
    assert again.status_code == 400
    assert "未逾期" in again.json()["detail"]


def test_deadline_overdue_mark_handled_completes_deadline(client: TestClient) -> None:
    asset = _create_asset(client, "期限逾期已处理案")
    deadline = _create_deadline(client, asset["id"], due_on=date.today() - timedelta(days=2))

    url = f"/api/v1/deadlines/{deadline['id']}/overdue-handle"
    resp = client.post(url, json={"action": "已处理", "note": "已线下完成缴纳"})
    assert resp.status_code == 200, resp.text
    item = resp.json()
    assert item["status"] == "已完成"
    assert item["overdue"] is False
    assert item["due_label"] == "已完成"

    # 该期限进入已完成清单；「全部期限」中不再消失，但排在未完成之后且状态为已完成
    all_items = client.get("/api/v1/deadlines").json()["items"]
    done_ids = [i["id"] for i in client.get("/api/v1/deadlines", params={"scope": "done"}).json()["items"]]
    target = next(i for i in all_items if i["id"] == deadline["id"])
    assert target["status"] == "已完成"
    assert all_items.index(target) == len(all_items) - 1  # 已完成的排在未完成之后
    assert deadline["id"] in done_ids

    detail = client.get(f"/api/v1/assets/{asset['id']}").json()
    assert detail["overdue"] is False
    assert detail["overdue_action"] == "已处理"
    assert all(t["status"] == "已完成" for t in _deadline_todos(client, asset["id"]))

    # 已完成的期限不能再做逾期处理
    assert client.post(url, json={"action": "已处理"}).status_code == 400


def test_deadline_overdue_assign_followup_reassigns_owner_and_todo(client: TestClient) -> None:
    asset = _create_asset(client, "期限逾期指派案", owner="张三")
    deadline = _create_deadline(client, asset["id"], due_on=date.today() - timedelta(days=1))
    url = f"/api/v1/deadlines/{deadline['id']}/overdue-handle"

    assert client.post(url, json={"action": "指派跟进", "assignee": ""}).status_code == 400

    resp = client.post(url, json={"action": "指派跟进", "assignee": "李四", "note": "请李四今天处理"})
    assert resp.status_code == 200, resp.text
    item = resp.json()
    assert item["owner"] == "李四"
    assert item["overdue"] is True

    detail = client.get(f"/api/v1/assets/{asset['id']}").json()
    assert detail["owner"] == "李四"
    assert detail["overdue_action"] == "指派跟进"

    todo = _deadline_todos(client, asset["id"])[0]
    assert todo["assignee"] == "李四"
    assert todo["status"] == "待处理"
    assert todo["title"] == "跟进逾期期限：年费缴纳"

    # 指派后仍可继续走已处理完成闭环
    done = client.post(url, json={"action": "已处理", "note": "李四已办结"})
    assert done.status_code == 200
    assert done.json()["status"] == "已完成"


def test_non_overdue_deadline_rejected(client: TestClient) -> None:
    asset = _create_asset(client, "期限未逾期案")
    deadline = _create_deadline(client, asset["id"], due_on=date.today() + timedelta(days=5))
    resp = client.post(
        f"/api/v1/deadlines/{deadline['id']}/overdue-handle",
        json={"action": "已处理"},
    )
    assert resp.status_code == 400
    assert "未逾期" in resp.json()["detail"]
    assert client.post("/api/v1/deadlines/999999/overdue-handle", json={"action": "已处理"}).status_code == 404


def test_asset_level_postpone_also_reschedules_matching_deadline(client: TestClient) -> None:
    past = date.today() - timedelta(days=3)
    asset = _create_asset(client, "案件延期同步期限案", due_on=past)
    deadline = _create_deadline(client, asset["id"], due_on=past)
    new_due = date.today() + timedelta(days=12)

    resp = client.post(
        f"/api/v1/assets/{asset['id']}/overdue-handle",
        json={"action": "延期", "new_due_on": new_due.isoformat(), "note": "官方补正"},
    )
    assert resp.status_code == 200, resp.text
    items = client.get("/api/v1/deadlines").json()["items"]
    current = next(i for i in items if i["id"] == deadline["id"])
    assert current["due_on"] == new_due.isoformat()
    assert current["overdue"] is False


def test_deadline_category_split_and_validation(client: TestClient) -> None:
    """案件流程 / 缴费期限两类业务独立筛选，且类别与费用类型强校验。"""
    asset = _create_asset(client, "类别解耦测试案")
    due = date.today() + timedelta(days=6)
    workflow = _create_deadline(
        client, asset["id"], title="答复审查意见", kind="审查意见答复", due_on=due
    )
    fee = client.post(
        "/api/v1/deadlines",
        json={
            "asset_id": asset["id"],
            "title": "第 3 年年费缴纳",
            "kind": "年费缴纳",
            "category": "fee",
            "amount": 900,
            "due_on": due.isoformat(),
        },
    )
    assert fee.status_code == 201, fee.text
    fee_item = fee.json()

    # 类别由类型决定，创建与列表一致
    assert workflow["category"] == "workflow"
    assert fee_item["category"] == "fee"

    workflow_page = client.get("/api/v1/deadlines", params={"category": "workflow"}).json()
    fee_page = client.get("/api/v1/deadlines", params={"category": "fee"}).json()
    assert workflow["id"] in {i["id"] for i in workflow_page["items"]}
    assert fee_item["id"] not in {i["id"] for i in workflow_page["items"]}
    assert fee_item["id"] in {i["id"] for i in fee_page["items"]}
    assert workflow["id"] not in {i["id"] for i in fee_page["items"]}
    assert workflow_page["category_counts"]["workflow"] >= 1
    assert fee_page["category_counts"]["fee"] >= 1

    # 类别与类型不匹配时拒绝
    bad = client.post(
        "/api/v1/deadlines",
        json={
            "asset_id": asset["id"],
            "title": "错配类别",
            "kind": "内部节点",
            "category": "fee",
            "due_on": due.isoformat(),
        },
    )
    assert bad.status_code == 422
    assert "缴费期限" in json.dumps(bad.json(), ensure_ascii=False)

    bad_update = client.patch(
        f"/api/v1/deadlines/{workflow['id']}",
        json={"kind": "年费缴纳", "category": "workflow"},
    )
    assert bad_update.status_code == 422
