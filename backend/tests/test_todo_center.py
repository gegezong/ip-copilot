"""待办中心验收：案件驱动生成、复核闭环、幂等、同步与权限。"""

from datetime import date, timedelta

from fastapi.testclient import TestClient

from app.db.session import SessionLocal
from app.models.ip import IpAsset, Task
from app.services import todo_service


def _create_asset(client: TestClient, name: str, stage: str = "撰写中", owner: str = "张三", **extra) -> int:
    payload = {
        "name": name,
        "ip_type": "发明专利",
        "stage": stage,
        "owner": owner,
        "due_on": (date.today() + timedelta(days=5)).isoformat(),
    }
    payload.update(extra)
    response = client.post("/api/v1/assets", json=payload)
    assert response.status_code == 201, response.text
    return response.json()["id"]


def _review_todos(client: TestClient, asset_id: int) -> list[dict]:
    data = client.get("/api/v1/todos", params={"view": "all", "asset_id": asset_id}).json()
    return [item for item in data["items"] if item["source_type"] == "review"]


def test_new_audit_asset_generates_single_review_todo(client: TestClient) -> None:
    asset_id = _create_asset(client, "审核中测试案", stage="审核中")
    reviews = _review_todos(client, asset_id)
    assert len(reviews) == 1
    assert reviews[0]["status"] == "待复核"
    assert reviews[0]["can_decide"] is True
    assert len(reviews[0]["checklist"]) >= 1


def test_pass_review_closes_old_and_opens_next_stage(client: TestClient) -> None:
    asset_id = _create_asset(client, "通过复核测试案", stage="审核中")
    review = _review_todos(client, asset_id)[0]
    response = client.post(
        f"/api/v1/todos/{review['id']}/decision",
        json={
            "decision": "通过复核",
            "note": "ok",
            "checklist_checked": [True] * len(review["checklist"]),
        },
    )
    assert response.status_code == 200, response.text
    assert response.json()["stage"] == "待提交"

    detail = client.get(f"/api/v1/assets/{asset_id}").json()
    assert detail["stage"] == "待提交"

    todos = client.get(
        "/api/v1/todos", params={"view": "all", "asset_id": asset_id}
    ).json()["items"]
    old = next(item for item in todos if item["id"] == review["id"])
    assert old["status"] == "已完成"
    # 下一阶段自动生成新的复核待办
    assert any(
        item["source_type"] == "review" and item["status"] == "待复核"
        for item in todos
        if item["id"] != review["id"]
    )


def test_return_review_creates_correction_task_and_rejects_duplicate(client: TestClient) -> None:
    asset_id = _create_asset(client, "退回复核测试案", stage="审核中", owner="李四")
    review = _review_todos(client, asset_id)[0]
    payload = {
        "decision": "退回修改",
        "note": "材料不全",
        "checklist_checked": [False] * len(review["checklist"]),
    }
    assert client.post(f"/api/v1/todos/{review['id']}/decision", json=payload).status_code == 200

    todos = client.get(
        "/api/v1/todos", params={"view": "all", "asset_id": asset_id}
    ).json()["items"]
    assert any(item["title"] == "按复核意见补正材料" for item in todos)

    # 重复决策返回 409
    again = client.post(f"/api/v1/todos/{review['id']}/decision", json=payload)
    assert again.status_code == 409


def test_require_all_checklist_blocks_pass(client: TestClient) -> None:
    asset_id = _create_asset(client, "要点校验测试案", stage="审核中")
    review = _review_todos(client, asset_id)[0]
    response = client.post(
        f"/api/v1/todos/{review['id']}/decision",
        json={
            "decision": "通过复核",
            "note": "",
            "checklist_checked": [False] * len(review["checklist"]),
        },
    )
    assert response.status_code == 422


def test_owner_change_syncs_assignee_but_preserves_manual(client: TestClient) -> None:
    asset_id = _create_asset(client, "负责人同步测试案", stage="审核中", owner="王五")
    review = _review_todos(client, asset_id)[0]
    assert review["assignee"] == "王五"

    # 手工覆盖负责人
    patched = client.patch(
        f"/api/v1/todos/{review['id']}", json={"assignee": "手工指定"}
    )
    assert patched.status_code == 200
    assert patched.json()["manual_override"] is True

    # 案件负责人变更：规则引擎跳过手工覆盖
    assert client.patch(f"/api/v1/assets/{asset_id}", json={"owner": "赵六"}).status_code == 200
    current = client.get(f"/api/v1/todos/{review['id']}").json()
    assert current["assignee"] == "手工指定"


def test_archive_closes_all_open_todos(client: TestClient) -> None:
    asset_id = _create_asset(client, "归档测试案", stage="审核中")
    assert _review_todos(client, asset_id)
    response = client.post(
        f"/api/v1/assets/{asset_id}/transitions",
        json={"action": "set_stage", "target": "已授权", "operator": "管理员"},
    )
    assert response.status_code in (200, 201), response.text
    todos = client.get(
        "/api/v1/todos", params={"view": "all", "asset_id": asset_id}
    ).json()["items"]
    assert all(item["status"] in ("已完成", "已取消") for item in todos)


def test_manual_todo_crud_and_tags(client: TestClient) -> None:
    created = client.post(
        "/api/v1/todos",
        json={"title": "手动待办", "priority": "高", "tags": ["紧急"]},
    )
    assert created.status_code == 201, created.text
    todo_id = created.json()["id"]

    starred = client.patch(f"/api/v1/todos/{todo_id}", json={"starred": True})
    assert starred.status_code == 200
    assert starred.json()["starred"] is True

    tag = client.post("/api/v1/todo-tags", json={"name": "验收标签", "color": "blue"})
    assert tag.status_code == 201
    assert client.get("/api/v1/todo-tags").status_code == 200

    batch = client.post("/api/v1/todos/batch", json={"ids": [todo_id], "op": "complete"})
    assert batch.status_code == 200
    assert batch.json()["updated"] == 1


def test_view_filter_and_counts_consistent(client: TestClient) -> None:
    asset_id = _create_asset(client, "视图筛选测试案", stage="审核中")
    review = _review_todos(client, asset_id)[0]
    starred = client.patch(f"/api/v1/todos/{review['id']}", json={"starred": True})
    assert starred.status_code == 200

    all_data = client.get("/api/v1/todos", params={"view": "all"}).json()
    star_data = client.get("/api/v1/todos", params={"view": "starred"}).json()
    assert all_data["total"] >= star_data["total"]
    assert any(item["id"] == review["id"] for item in star_data["items"])
    assert all_data["counts"]["starred"] == star_data["total"]


def test_rules_config_get_and_update(client: TestClient) -> None:
    rules = client.get("/api/v1/settings/todo-rules").json()
    assert rules["enabled"] is True
    assert len(rules["rules"]) >= 8

    rules["default_due_days"] = 7
    updated = client.put("/api/v1/settings/todo-rules", json=rules)
    assert updated.status_code == 200
    assert updated.json()["default_due_days"] == 7


def test_deadline_todo_generation_and_scan_idempotent(client: TestClient) -> None:
    asset_id = _create_asset(client, "期限扫描测试案", stage="撰写中")
    # 新增期限时自动生成 deadline 来源待办
    response = client.post(
        "/api/v1/deadlines",
        json={
            "asset_id": asset_id,
            "title": "答复审查意见",
            "kind": "审查答复",
            "due_on": (date.today() + timedelta(days=3)).isoformat(),
        },
    )
    assert response.status_code == 201, response.text
    todos = client.get(
        "/api/v1/todos", params={"view": "all", "asset_id": asset_id}
    ).json()["items"]
    assert any(item["source_type"] == "deadline" for item in todos)

    # 每日兜底扫描幂等：已存在的期限不再重复生成
    with SessionLocal() as db:
        first = todo_service.scan_deadline_todos(db)
        second = todo_service.scan_deadline_todos(db)
    assert first["created"] == 0
    assert second["created"] == 0


def test_review_todo_cannot_be_completed_directly(client: TestClient) -> None:
    """复核任务只能通过复核决策处理，直接勾选完成会被拒绝且不改变状态。"""
    asset_id = _create_asset(client, "复核直勾测试案", stage="审核中")
    review = _review_todos(client, asset_id)[0]

    patched = client.patch(f"/api/v1/todos/{review['id']}", json={"status": "已完成"})
    assert patched.status_code == 409
    assert "复核" in patched.json()["detail"]

    batch = client.post(
        "/api/v1/todos/batch", json={"ids": [review["id"]], "op": "complete"}
    )
    assert batch.status_code == 409

    current = client.get(f"/api/v1/todos/{review['id']}").json()
    assert current["status"] == "待复核"
    assert current["can_decide"] is True
    assert client.get(f"/api/v1/assets/{asset_id}").json()["stage"] == "审核中"

    # 仍可通过正常复核决策推进
    decided = client.post(
        f"/api/v1/todos/{review['id']}/decision",
        json={
            "decision": "通过复核",
            "note": "ok",
            "checklist_checked": [True] * len(review["checklist"]),
        },
    )
    assert decided.status_code == 200


def test_created_view_only_lists_manual_todos(client: TestClient) -> None:
    """「我创建的」只包含自己手动新建的待办，不含规则自动生成的任务。"""
    _create_asset(client, "自动生成过滤测试案", stage="待答复")
    auto = client.get("/api/v1/todos", params={"view": "all"}).json()["items"]
    assert any(item["title"] == "答复审查意见/补正通知" for item in auto)

    created = client.post("/api/v1/todos", json={"title": "我手动建的待办"}).json()

    mine = client.get("/api/v1/todos", params={"view": "created"}).json()
    titles = [item["title"] for item in mine["items"]]
    assert "我手动建的待办" in titles
    assert "答复审查意见/补正通知" not in titles
    assert all(item["source_type"] == "manual" for item in mine["items"])
    assert mine["counts"]["created"] == mine["total"]
    assert mine["counts"]["created"] < client.get("/api/v1/todos", params={"view": "all"}).json()["total"]


def test_todo_can_be_edited_and_deleted(client: TestClient) -> None:
    """手动待办支持编辑标题/负责人/优先级/期限/备注，并可删除；删除后详情 404。"""
    created = client.post("/api/v1/todos", json={"title": "待编辑事项"}).json()
    todo_id = created["id"]

    patched = client.patch(
        f"/api/v1/todos/{todo_id}",
        json={
            "title": "已修改的事项",
            "assignee": "新负责人",
            "priority": "高",
            "due_on": (date.today() + timedelta(days=2)).isoformat(),
            "note": "补充说明",
            "tags": ["加急"],
        },
    )
    assert patched.status_code == 200, patched.text
    body = patched.json()
    assert body["title"] == "已修改的事项"
    assert body["assignee"] == "新负责人"
    assert body["priority"] == "高"
    assert body["note"] == "补充说明"
    assert body["tags"] == ["加急"]

    deleted = client.delete(f"/api/v1/todos/{todo_id}")
    assert deleted.status_code == 204
    assert client.get(f"/api/v1/todos/{todo_id}").status_code == 404
    assert client.delete(f"/api/v1/todos/{todo_id}").status_code == 404


def test_delete_pending_review_todo_removes_review_item(client: TestClient) -> None:
    """删除待复核的复核任务时，关联的待复核记录一并移除，不留下悬挂数据。"""
    asset_id = _create_asset(client, "删除复核待办案", stage="审核中")
    review = _review_todos(client, asset_id)[0]
    assert review["status"] == "待复核"

    # 仍可编辑复核任务的标题等非状态字段
    edited = client.patch(
        f"/api/v1/todos/{review['id']}", json={"title": "改名后的复核"}
    )
    assert edited.status_code == 200
    assert edited.json()["title"] == "改名后的复核"

    assert client.delete(f"/api/v1/todos/{review['id']}").status_code == 204
    remaining = _review_todos(client, asset_id)
    assert all(item["id"] != review["id"] for item in remaining)


def test_pending_review_task_cannot_be_closed_by_patch_or_batch(client: TestClient) -> None:
    asset_id = _create_asset(client, "复核绕过防护测试案", stage="审核中")
    review = _review_todos(client, asset_id)[0]
    assert review["status"] == "待复核"

    patch = client.patch(f"/api/v1/todos/{review['id']}", json={"status": "已完成"})
    assert patch.status_code == 409
    assert "通过复核" in patch.json()["detail"]

    batch = client.post("/api/v1/todos/batch", json={"ids": [review["id"]], "op": "complete"})
    assert batch.status_code == 409

    detail = client.get(f"/api/v1/todos/{review['id']}").json()
    assert detail["status"] == "待复核"
    assert detail["can_decide"] is True
