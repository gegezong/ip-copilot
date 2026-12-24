"""手动模式期限提醒闭环：用户设置的期限 → 一条简单提醒待办 → 办理/删除同步。

覆盖：
- 默认规则收敛为仅保留「期限提醒」一条；
- 案件流程 / 缴费期限两类提醒标题、类型、优先级、截止日与编辑同步；
- 期限提醒勾选完成 = 同时办结期限（缴费期限同步费用台账），批量操作被拦截；
- 删除期限连带删除提醒；关闭「期限提醒」开关后不再自动生成；
- 单条期限接口与列表不再被 60 条截断；待办详情带出关联期限；手动待办校验关联案件。
"""

import json
from copy import deepcopy
from datetime import date, timedelta

from fastapi.testclient import TestClient
from sqlalchemy import select

from app.db.session import SessionLocal
from app.models.ip import Deadline
from app.services import settings_service


def _create_asset(client: TestClient, name: str, *, owner: str = "张三") -> dict:
    resp = client.post(
        "/api/v1/assets", json={"name": name, "stage": "撰写中", "owner": owner}
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


def _create_deadline(
    client: TestClient, asset_id: int, *, title: str, kind: str, due_on: date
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


def _asset_todos(client: TestClient, asset_id: int) -> list[dict]:
    return client.get(
        "/api/v1/todos", params={"view": "all", "asset_id": asset_id, "page_size": 100}
    ).json()["items"]


def _set_deadline_rule(client: TestClient, enabled: bool) -> None:
    rules = client.get("/api/v1/settings/todo-rules").json()
    for rule in rules["rules"]:
        if rule["key"] == "deadline_warning":
            rule["enabled"] = enabled
    resp = client.put("/api/v1/settings/todo-rules", json=rules)
    assert resp.status_code == 200, resp.text


def test_default_rules_only_keep_deadline_reminder() -> None:
    enabled = {
        rule["key"]
        for rule in settings_service.DEFAULT_TODO_RULES["rules"]
        if rule.get("enabled")
    }
    assert enabled == {"deadline_warning"}


def test_reminder_titles_follow_business_category_and_sync(client: TestClient) -> None:
    asset = _create_asset(client, "提醒同步测试案", owner="林悦")
    due = date.today() + timedelta(days=6)
    workflow = _create_deadline(
        client, asset["id"], title="第一次审查意见答复", kind="审查意见答复", due_on=due
    )
    fee = _create_deadline(
        client, asset["id"], title="第 3 年年费缴纳", kind="年费缴纳", due_on=due
    )
    todos = {t["source_id"]: t for t in _asset_todos(client, asset["id"])}
    assert len(todos) == 2

    wf = todos[workflow["id"]]
    assert wf["title"] == "流程提醒：第一次审查意见答复"
    assert wf["kind"] == "流程提醒"
    assert wf["priority"] == "普通"
    assert wf["due_on"] == due.isoformat()
    assert wf["assignee"] == "林悦"
    assert wf["source_label"] == "流程期限"
    assert wf["deadline_category"] == "workflow"
    assert wf["is_deadline_reminder"] is True
    assert wf["note"] == f"案件流程 · 审查意见答复 · 截止 {due.isoformat()}"

    fee_todo = todos[fee["id"]]
    assert fee_todo["title"] == "缴费提醒：第 3 年年费缴纳"
    assert fee_todo["kind"] == "缴费提醒"
    assert fee_todo["source_label"] == "缴费期限"
    assert fee_todo["deadline_category"] == "fee"

    # 编辑期限标题与截止日：提醒待办同步刷新
    new_due = due + timedelta(days=4)
    resp = client.patch(
        f"/api/v1/deadlines/{workflow['id']}",
        json={"title": "第二次审查意见答复", "due_on": new_due.isoformat()},
    )
    assert resp.status_code == 200, resp.text
    synced = next(t for t in _asset_todos(client, asset["id"]) if t["source_id"] == workflow["id"])
    assert synced["title"] == "流程提醒：第二次审查意见答复"
    assert synced["due_on"] == new_due.isoformat()


def test_complete_reminder_finishes_deadline_and_fee_record(client: TestClient) -> None:
    asset = _create_asset(client, "提醒办结测试案")
    due = date.today() + timedelta(days=2)
    deadline = _create_deadline(
        client, asset["id"], title="第 2 年年费缴纳", kind="年费缴纳", due_on=due
    )
    todo = next(t for t in _asset_todos(client, asset["id"]) if t["source_id"] == deadline["id"])

    # 待办详情带出关联期限，供右侧面板直接办理
    detail = client.get(f"/api/v1/todos/{todo['id']}").json()
    assert detail["deadline"]["id"] == deadline["id"]
    assert detail["deadline"]["title"] == "第 2 年年费缴纳"
    assert detail["deadline"]["category"] == "fee"
    assert detail["deadline"]["status"] == "待处理"

    resp = client.patch(f"/api/v1/todos/{todo['id']}", json={"status": "已完成"})
    assert resp.status_code == 200, resp.text
    assert resp.json()["status"] == "已完成"

    deadline_now = client.get(f"/api/v1/deadlines/{deadline['id']}").json()
    assert deadline_now["status"] == "已完成"
    fees = client.get("/api/v1/fees", params={"keyword": "第 2 年年费缴纳"}).json()["items"]
    record = next(f for f in fees if f["deadline_id"] == deadline["id"])
    assert record["status"] == "已缴费"

    # 已办结期限的提醒不能直接重新打开，需先在期限管理重新打开期限
    reopened = client.patch(f"/api/v1/todos/{todo['id']}", json={"status": "待处理"})
    assert reopened.status_code == 409
    assert "已办结" in reopened.json()["detail"]


def test_delete_deadline_removes_reminder_and_batch_guard(client: TestClient) -> None:
    asset = _create_asset(client, "提醒删除测试案")
    due = date.today() + timedelta(days=5)
    first = _create_deadline(client, asset["id"], title="流程节点 A", kind="内部节点", due_on=due)
    second = _create_deadline(client, asset["id"], title="流程节点 B", kind="内部节点", due_on=due)
    todos = {t["source_id"]: t for t in _asset_todos(client, asset["id"])}

    # 批量完成/取消包含期限提醒时被拦截，提示逐条办理
    batch = client.post(
        "/api/v1/todos/batch", json={"ids": [todos[first["id"]]["id"]], "op": "complete"}
    )
    assert batch.status_code == 409
    assert "办理期限" in batch.json()["detail"]
    batch_cancel = client.post(
        "/api/v1/todos/batch", json={"ids": [todos[first["id"]]["id"]], "op": "cancel"}
    )
    assert batch_cancel.status_code == 409

    # 删除期限：其提醒待办一并移除，另一条期限的提醒保留
    assert client.delete(f"/api/v1/deadlines/{first['id']}").status_code == 200
    remaining = _asset_todos(client, asset["id"])
    assert [t["source_id"] for t in remaining] == [second["id"]]
    assert remaining[0]["status"] == "待处理"


def test_deadline_reminder_switch_controls_creation(client: TestClient) -> None:
    asset = _create_asset(client, "提醒开关测试案")
    _set_deadline_rule(client, False)
    try:
        _create_deadline(
            client,
            asset["id"],
            title="开关关闭后不生成提醒",
            kind="内部节点",
            due_on=date.today() + timedelta(days=3),
        )
        assert _asset_todos(client, asset["id"]) == []
    finally:
        _set_deadline_rule(client, True)
    _create_deadline(
        client,
        asset["id"],
        title="重新开启后生成提醒",
        kind="内部节点",
        due_on=date.today() + timedelta(days=3),
    )
    assert len(_asset_todos(client, asset["id"])) == 1


def test_deadline_list_not_truncated_and_single_lookup(client: TestClient) -> None:
    asset = _create_asset(client, "期限列表截断测试案")
    with SessionLocal() as db:
        base = date.today() + timedelta(days=10)
        for index in range(64):
            db.add(
                Deadline(
                    asset_id=asset["id"],
                    title=f"批量流程节点 {index + 1}",
                    kind="内部节点",
                    due_on=base + timedelta(days=index),
                    status="待处理",
                    amount=0,
                    verified=True,
                    note="",
                )
            )
        db.commit()
        ids = list(
            db.scalars(select(Deadline.id).where(Deadline.asset_id == asset["id"])).all()
        )

    page = client.get("/api/v1/deadlines", params={"scope": "all", "category": "workflow"}).json()
    assert len([i for i in page["items"] if i["asset_id"] == asset["id"]]) == 64
    last_id = ids[-1]
    one = client.get(f"/api/v1/deadlines/{last_id}")
    assert one.status_code == 200
    assert one.json()["title"].startswith("批量流程节点")
    assert client.get("/api/v1/deadlines/999999").status_code == 404


def test_manual_todo_asset_validation_and_default_assignee(client: TestClient) -> None:
    missing = client.post(
        "/api/v1/todos", json={"title": "关联不存在案件", "asset_id": 999999}
    )
    assert missing.status_code == 404

    created_asset = _create_asset(client, "手动待办默认负责人案", owner="周宁")
    resp = client.post(
        "/api/v1/todos",
        json={"title": "与客户确认年费", "asset_id": created_asset["id"]},
    )
    assert resp.status_code == 201, resp.text
    item = resp.json()
    assert item["assignee"] == "周宁"
    assert item["source_type"] == "manual"

    # 空标题补丁被拒绝
    bad = client.patch(f"/api/v1/todos/{item['id']}", json={"title": "   "})
    assert bad.status_code == 422


def test_todo_rules_payload_roundtrip_keeps_checklist(client: TestClient) -> None:
    rules = client.get("/api/v1/settings/todo-rules").json()
    payload = deepcopy(rules)
    payload["require_all_checklist"] = False
    resp = client.put("/api/v1/settings/todo-rules", json=payload)
    assert resp.status_code == 200
    assert resp.json()["require_all_checklist"] is False
    stored = json.loads(json.dumps(resp.json()))
    assert any(r["key"] == "deadline_warning" for r in stored["rules"])


def test_deadline_reminder_fields_follow_deadline_and_reopen(client: TestClient) -> None:
    asset = _create_asset(client, "提醒字段保护测试案", owner="林悦")
    due = date.today() + timedelta(days=10)
    deadline = _create_deadline(
        client, asset["id"], title="第 4 年年费缴纳", kind="年费缴纳", due_on=due
    )
    todo = next(t for t in _asset_todos(client, asset["id"]) if t["source_id"] == deadline["id"])
    assert todo["title"] == "缴费提醒：第 4 年年费缴纳"

    # 标题 / 截止日 / 优先级随期限同步，不能在待办里单独改
    assert client.patch(f"/api/v1/todos/{todo['id']}", json={"title": "随便改个名"}).status_code == 409
    assert (
        client.patch(f"/api/v1/todos/{todo['id']}", json={"due_on": (due + timedelta(days=5)).isoformat()}).status_code
        == 409
    )
    assert client.patch(f"/api/v1/todos/{todo['id']}", json={"priority": "高"}).status_code == 409
    # 跟进人、备注可以单独调整
    ok = client.patch(f"/api/v1/todos/{todo['id']}", json={"assignee": "周宁", "note": "先核对金额"})
    assert ok.status_code == 200
    assert ok.json()["assignee"] == "周宁"

    # 指派跟进后仍保持统一的简单提醒标题与普通优先级
    handled = client.post(
        f"/api/v1/deadlines/{deadline['id']}/handle",
        json={"action": "指派跟进", "assignee": "许知行", "note": "转许知行跟进"},
    )
    assert handled.status_code == 200, handled.text
    after = next(t for t in _asset_todos(client, asset["id"]) if t["source_id"] == deadline["id"])
    assert after["title"] == "缴费提醒：第 4 年年费缴纳"
    assert after["priority"] == "普通"
    assert after["assignee"] == "许知行"

    # 期限办结后提醒关闭；把期限改回待处理，提醒重新打开
    assert client.post(f"/api/v1/deadlines/{deadline['id']}/handle", json={"action": "办结"}).status_code == 200
    closed = next(t for t in _asset_todos(client, asset["id"]) if t["source_id"] == deadline["id"])
    assert closed["status"] == "已完成"
    assert (
        client.patch(f"/api/v1/todos/{closed['id']}", json={"status": "待处理"}).status_code == 409
    )
    reopened = client.patch(
        f"/api/v1/deadlines/{deadline['id']}", json={"status": "待处理"}
    )
    assert reopened.status_code == 200, reopened.text
    again = next(t for t in _asset_todos(client, asset["id"]) if t["source_id"] == deadline["id"])
    assert again["status"] == "待处理"
