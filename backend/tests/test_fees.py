"""费用管理：费用台账与缴费期限/待办/案件动态的双向闭环、年度计划与权限校验。"""

import hashlib
from datetime import date, timedelta

from fastapi.testclient import TestClient

from app.core.time import utcnow
from app.db.session import SessionLocal
from app.models.auth import User, UserSession
from app.services import auth_service


def _make_asset(
    client: TestClient,
    name: str = "费用闭环测试案",
    *,
    filed_on: date | None = None,
    center: str = "研发中心",
    owner: str = "张三",
) -> dict:
    payload: dict = {
        "name": name,
        "stage": "撰写中",
        "center": center,
        "owner": owner,
        "application_no": "CN202410000001",
    }
    if filed_on is not None:
        payload["filed_on"] = filed_on.isoformat()
    resp = client.post("/api/v1/assets", json=payload)
    assert resp.status_code == 201, resp.text
    return resp.json()


def _fee_list(client: TestClient, **params) -> dict:
    resp = client.get("/api/v1/fees", params=params)
    assert resp.status_code == 200, resp.text
    return resp.json()


def _find_fee(client: TestClient, fee_id: int) -> dict | None:
    for item in _fee_list(client)["items"]:
        if item["id"] == fee_id:
            return item
    return None


def _fee_deadlines(client: TestClient, asset_id: int) -> list[dict]:
    resp = client.get(
        "/api/v1/deadlines",
        params={"scope": "all", "category": "fee", "asset_id": asset_id},
    )
    assert resp.status_code == 200, resp.text
    data = resp.json()
    items = data["items"] if isinstance(data, dict) else data
    return [d for d in items if d["asset_id"] == asset_id]


def _deadline_todos(client: TestClient, asset_id: int) -> list[dict]:
    items = client.get(
        "/api/v1/todos", params={"view": "all", "asset_id": asset_id, "page_size": 50}
    ).json()["items"]
    return [
        t
        for t in items
        if t["source_type"] == "deadline" and t["rule_key"] == "deadline_warning"
    ]


def _activities(client: TestClient, asset_id: int) -> list[dict]:
    return client.get("/api/v1/activities", params={"asset_id": asset_id}).json()["items"]


def _make_member(username: str, role: str, display_name: str) -> str:
    token = f"pytest-fee-{username}"
    token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
    with SessionLocal() as db:
        user = User(
            username=username,
            password_hash="unused",
            display_name=display_name,
            role=role,
            active=True,
        )
        db.add(user)
        db.flush()
        db.add(
            UserSession(
                user_id=user.id,
                token_hash=token_hash,
                expires_at=utcnow() + timedelta(hours=1),
            )
        )
        db.commit()
    return token


def test_fee_create_builds_mirror_deadline_todo_and_activity(client: TestClient) -> None:
    asset = _make_asset(client, filed_on=date(2024, 1, 10))
    due_on = date.today() + timedelta(days=5)
    resp = client.post(
        "/api/v1/fees",
        json={
            "asset_id": asset["id"],
            "title": "2026 年度专利年费",
            "fee_type": "专利年费",
            "annuity_year": 3,
            "due_on": due_on.isoformat(),
            "original_amount": 2000,
            "saved_amount": 100,
            "remark": "客户已确认减免",
        },
    )
    assert resp.status_code == 201, resp.text
    fee = resp.json()
    assert fee["status"] == "待缴费"
    assert fee["payable"] == 1900
    assert fee["fee_year"] == due_on.year
    assert fee["department"] == "研发中心"
    assert fee["patent_no"] == "CN202410000001"
    assert fee["countdown_label"] == "距缴费 5 天"
    assert fee["deadline_id"] is not None

    # 镜像缴费期限：类型/金额/备注前缀/状态
    mirrors = _fee_deadlines(client, asset["id"])
    assert len(mirrors) == 1
    mirror = mirrors[0]
    assert mirror["id"] == fee["deadline_id"]
    assert mirror["kind"] == "年费缴纳"
    assert mirror["status"] == "待处理"
    assert mirror["amount"] == 1900
    assert mirror["due_on"] == due_on.isoformat()
    assert mirror["note"].startswith("费用管理：")
    assert "客户已确认减免" in mirror["note"]

    # 期限提醒待办自动生成
    todos = _deadline_todos(client, asset["id"])
    assert len(todos) == 1
    assert todos[0]["status"] == "待处理"
    assert todos[0]["due_on"] == due_on.isoformat()

    # 案件动态留痕
    titles = [a["title"] for a in _activities(client, asset["id"])]
    assert "登记费用" in titles

    page = _fee_list(client, year=due_on.year, fee_type="专利年费", status="待缴费", keyword="减免")
    assert page["total"] == 1
    assert "专利年费" in page["fee_types"]
    assert "研发中心" in page["departments"]
    assert due_on.year in page["years"]
    # 关键词不命中时为空
    assert _fee_list(client, keyword="不存在的关键词")["total"] == 0


def test_fee_pay_and_revoke_keep_deadline_and_todo_in_sync(client: TestClient) -> None:
    asset = _make_asset(client)
    due_on = date.today() + timedelta(days=3)
    fee = client.post(
        "/api/v1/fees",
        json={
            "asset_id": asset["id"],
            "title": "年费缴纳",
            "fee_type": "专利年费",
            "due_on": due_on.isoformat(),
            "original_amount": 900,
        },
    ).json()
    mirror_id = fee["deadline_id"]

    # 确认缴费 → 期限已完成、待办关闭
    paid = client.post(f"/api/v1/fees/{fee['id']}/pay", json={"paid": True})
    assert paid.status_code == 200, paid.text
    body = paid.json()
    assert body["status"] == "已缴费"
    assert body["paid_on"] == date.today().isoformat()
    assert body["countdown_label"] == "已完成"

    deadline = client.get("/api/v1/deadlines", params={"scope": "all", "category": "fee"}).json()["items"]
    current = next(d for d in deadline if d["id"] == mirror_id)
    assert current["status"] == "已完成"
    assert _deadline_todos(client, asset["id"])[0]["status"] == "已完成"

    # 撤销缴费 → 期限回到待处理、待办重新激活
    revoked = client.post(f"/api/v1/fees/{fee['id']}/pay", json={"paid": False})
    assert revoked.status_code == 200, revoked.text
    assert revoked.json()["status"] == "待缴费"
    assert revoked.json()["paid_on"] is None
    current = next(
        d
        for d in client.get("/api/v1/deadlines", params={"scope": "all", "category": "fee"}).json()["items"]
        if d["id"] == mirror_id
    )
    assert current["status"] == "待处理"
    assert _deadline_todos(client, asset["id"])[0]["status"] == "待处理"

    # 到期未缴 → 读取时推导为已逾期，落库状态仍为待缴费
    overdue = client.post(
        "/api/v1/fees",
        json={
            "asset_id": asset["id"],
            "title": "已过期年费",
            "fee_type": "专利年费",
            "due_on": (date.today() - timedelta(days=4)).isoformat(),
            "original_amount": 900,
        },
    ).json()
    assert overdue["status"] == "已逾期"
    assert overdue["countdown_label"] == "已逾期 4 天"
    assert _fee_list(client, status="已逾期")["total"] == 1
    assert all(i["id"] != overdue["id"] for i in _fee_list(client, status="待缴费")["items"])

    titles = [a["title"] for a in _activities(client, asset["id"])]
    assert "确认费用已缴" in titles
    assert "撤销费用缴费" in titles


def test_fee_update_and_deadline_side_changes_round_trip(client: TestClient) -> None:
    asset = _make_asset(client, filed_on=date(2024, 1, 10))
    due_on = date.today() + timedelta(days=12)
    fee = client.post(
        "/api/v1/fees",
        json={
            "asset_id": asset["id"],
            "title": "2026 年费",
            "fee_type": "专利年费",
            "annuity_year": 2,
            "due_on": due_on.isoformat(),
            "original_amount": 1200,
            "saved_amount": 200,
        },
    ).json()
    mirror_id = fee["deadline_id"]

    # 费用侧编辑：改标题、类型、日期、金额
    new_due = date.today() + timedelta(days=20)
    patched = client.patch(
        f"/api/v1/fees/{fee['id']}",
        json={
            "title": "著录项目变更官费",
            "fee_type": "专利授权费",
            "due_on": new_due.isoformat(),
            "original_amount": 500,
            "saved_amount": 0,
            "remark": "变更后金额",
        },
    )
    assert patched.status_code == 200, patched.text
    body = patched.json()
    assert body["payable"] == 500
    assert body["fee_year"] == new_due.year

    mirror = next(
        d
        for d in client.get("/api/v1/deadlines", params={"scope": "all", "category": "fee"}).json()["items"]
        if d["id"] == mirror_id
    )
    assert mirror["title"] == "著录项目变更官费"
    assert mirror["kind"] == "官费缴纳"
    assert mirror["amount"] == 500
    assert mirror["due_on"] == new_due.isoformat()
    assert mirror["note"] == "费用管理：变更后金额"
    assert any("更新费用" == a["title"] for a in _activities(client, asset["id"]))

    # 期限侧编辑：改期 + 改金额 → 费用记录反向同步
    later = date.today() + timedelta(days=30)
    resp = client.patch(
        f"/api/v1/deadlines/{mirror_id}",
        json={"due_on": later.isoformat(), "amount": 800},
    )
    assert resp.status_code == 200, resp.text
    fee_now = _find_fee(client, fee["id"])
    assert fee_now is not None
    assert fee_now["due_on"] == later.isoformat()
    assert fee_now["fee_year"] == later.year
    assert fee_now["status"] == "待缴费"
    assert fee_now["original_amount"] == 800
    assert fee_now["saved_amount"] == 0
    assert fee_now["payable"] == 800

    # 期限侧办理「延期」：日期与待办同步，费用记录跟随
    resp = client.post(
        f"/api/v1/deadlines/{mirror_id}/handle",
        json={"action": "延期", "new_due_on": (later + timedelta(days=3)).isoformat(), "note": "客户申请延期"},
    )
    assert resp.status_code == 200, resp.text
    fee_now = _find_fee(client, fee["id"])
    assert fee_now["due_on"] == (later + timedelta(days=3)).isoformat()
    assert fee_now["status"] == "待缴费"

    # 期限侧办理「办结」：费用记录进入已缴费
    resp = client.post(
        f"/api/v1/deadlines/{mirror_id}/handle",
        json={"action": "办结", "note": "已缴清"},
    )
    assert resp.status_code == 200, resp.text
    fee_now = _find_fee(client, fee["id"])
    assert fee_now["status"] == "已缴费"

    # 期限侧直接把状态改回待处理 → 费用记录回到待缴费
    resp = client.patch(f"/api/v1/deadlines/{mirror_id}", json={"status": "待处理"})
    assert resp.status_code == 200, resp.text
    assert _find_fee(client, fee["id"])["status"] == "待缴费"

    # 期限侧逾期处理（标记已处理）→ 费用记录再次进入已缴费
    resp = client.patch(
        f"/api/v1/deadlines/{mirror_id}",
        json={"due_on": (date.today() - timedelta(days=6)).isoformat()},
    )
    assert resp.status_code == 200, resp.text
    assert _find_fee(client, fee["id"])["status"] == "已逾期"
    resp = client.post(
        f"/api/v1/deadlines/{mirror_id}/overdue-handle",
        json={"action": "已处理", "note": "线下已缴"},
    )
    assert resp.status_code == 200, resp.text
    assert _find_fee(client, fee["id"])["status"] == "已缴费"


def test_deadline_and_fee_delete_stay_consistent(client: TestClient) -> None:
    asset = _make_asset(client)

    # 期限侧新增缴费期限 → 自动登记费用
    created = client.post(
        "/api/v1/deadlines",
        json={
            "asset_id": asset["id"],
            "title": "授权登记费",
            "kind": "官费缴纳",
            "category": "fee",
            "due_on": (date.today() + timedelta(days=8)).isoformat(),
            "amount": 300,
            "note": "来自期限管理",
        },
    )
    assert created.status_code == 201, created.text
    deadlines = _fee_deadlines(client, asset["id"])
    assert len(deadlines) == 1
    linked = next(f for f in _fee_list(client)["items"] if f["deadline_id"] == deadlines[0]["id"])
    assert linked["fee_type"] == "专利授权费"
    assert linked["original_amount"] == 300
    assert linked["remark"] == "来自期限管理"

    # 期限侧删除 → 费用记录同步移除
    assert client.delete(f"/api/v1/deadlines/{deadlines[0]['id']}").status_code == 200
    assert _find_fee(client, linked["id"]) is None
    assert _fee_deadlines(client, asset["id"]) == []

    # 费用侧删除 → 镜像期限同步移除
    fee = client.post(
        "/api/v1/fees",
        json={
            "asset_id": asset["id"],
            "title": "商标注册费",
            "fee_type": "商标注册费",
            "due_on": (date.today() + timedelta(days=15)).isoformat(),
            "original_amount": 350,
        },
    ).json()
    mirror_id = fee["deadline_id"]
    deleted = client.delete(f"/api/v1/fees/{fee['id']}")
    assert deleted.status_code == 200, deleted.text
    assert _find_fee(client, fee["id"]) is None
    remaining = client.get("/api/v1/deadlines", params={"scope": "all", "category": "fee"}).json()["items"]
    assert all(d["id"] != mirror_id for d in remaining)


def test_fee_generate_next_year_plan(client: TestClient) -> None:
    asset = _make_asset(client, filed_on=date(2023, 3, 1))
    source_due = date(date.today().year + 1, 6, 12)
    fee = client.post(
        "/api/v1/fees",
        json={
            "asset_id": asset["id"],
            "title": "年度年费",
            "fee_type": "专利年费",
            "annuity_year": 3,
            "due_on": source_due.isoformat(),
            "original_amount": 1200,
            "saved_amount": 100,
        },
    ).json()
    source_year = fee["fee_year"]
    target_year = source_year + 1

    preview = client.get(
        "/api/v1/fees/plan-candidates",
        params={"source_year": source_year, "target_year": target_year},
    )
    assert preview.status_code == 200, preview.text
    data = preview.json()
    assert data["existing_count"] == 0
    candidate = next(c for c in data["candidates"] if c["id"] == fee["id"])
    assert candidate["next_annuity_year"] == 4
    assert candidate["next_due_on"] == date(target_year, 6, 12).isoformat()

    generated = client.post(
        "/api/v1/fees/generate-plan",
        json={
            "source_year": source_year,
            "target_year": target_year,
            "ids": [fee["id"]],
            "growth_percent": 10,
        },
    )
    assert generated.status_code == 200, generated.text
    result = generated.json()
    assert len(result["created"]) == 1
    assert result["skipped"] == []
    new_fee = result["created"][0]
    assert new_fee["fee_year"] == target_year
    assert new_fee["annuity_year"] == 4
    assert new_fee["due_on"] == date(target_year, 6, 12).isoformat()
    assert new_fee["original_amount"] == 1320
    assert new_fee["saved_amount"] == 110
    assert new_fee["payable"] == 1210
    assert new_fee["status"] == "待缴费"
    assert new_fee["remark"] == f"由 {source_year} 年计划生成"
    assert new_fee["deadline_id"] is not None

    # 下一年度期限也进入期限管理，形成闭环
    mirrors = [d for d in _fee_deadlines(client, asset["id"]) if d["title"] == "年度年费"]
    assert len(mirrors) == 2
    assert any(d["amount"] == 1210 and d["due_on"] == date(target_year, 6, 12).isoformat() for d in mirrors)

    # 再次预览时已生成的不再重复作为候选
    again = client.get(
        "/api/v1/fees/plan-candidates",
        params={"source_year": source_year, "target_year": target_year},
    ).json()
    assert all(c["id"] != fee["id"] for c in again["candidates"])
    assert again["existing_count"] == 1

    # 无来源记录的年度没有候选时返回空集合
    empty = client.post(
        "/api/v1/fees/generate-plan",
        json={"source_year": 2099, "target_year": 2100},
    )
    assert empty.status_code == 200
    assert empty.json()["created"] == []


def test_fee_validation_errors(client: TestClient) -> None:
    asset = _make_asset(client)
    base = {
        "asset_id": asset["id"],
        "title": "校验测试",
        "fee_type": "专利年费",
        "due_on": (date.today() + timedelta(days=5)).isoformat(),
        "original_amount": 1000,
    }
    # 节约费用大于原价
    resp = client.post("/api/v1/fees", json={**base, "saved_amount": 1200})
    assert resp.status_code == 422
    # 非法费用类型
    assert client.post("/api/v1/fees", json={**base, "fee_type": "乱写类型"}).status_code == 422
    # 非法状态（已逾期只能由日期推导，不能直接落库）
    assert client.post("/api/v1/fees", json={**base, "status": "已逾期"}).status_code == 422
    # 负数金额 / 空标题
    assert client.post("/api/v1/fees", json={**base, "original_amount": -1}).status_code == 422
    assert client.post("/api/v1/fees", json={**base, "title": ""}).status_code == 422
    # 关联案件不存在
    assert client.post("/api/v1/fees", json={**base, "asset_id": 999999}).status_code == 404

    fee = client.post("/api/v1/fees", json=base).json()
    # 编辑后节约费用大于原价
    resp = client.patch(f"/api/v1/fees/{fee['id']}", json={"saved_amount": 5000})
    assert resp.status_code == 400
    assert "节约费用不能大于原价" in resp.json()["detail"]
    # 记录不存在
    assert client.patch("/api/v1/fees/999999", json={"title": "x"}).status_code == 404
    assert client.post("/api/v1/fees/999999/pay", json={"paid": True}).status_code == 404
    assert client.delete("/api/v1/fees/999999").status_code == 404
    # 年度计划参数校验
    assert (
        client.get(
            "/api/v1/fees/plan-candidates",
            params={"source_year": 2026, "target_year": 2026},
        ).status_code
        == 400
    )
    assert (
        client.post(
            "/api/v1/fees/generate-plan",
            json={"source_year": 2026, "target_year": 2025},
        ).status_code
        == 422
    )


def test_fee_permissions_for_readonly_viewer(client: TestClient) -> None:
    asset = _make_asset(client)
    fee = client.post(
        "/api/v1/fees",
        json={
            "asset_id": asset["id"],
            "title": "权限测试费用",
            "fee_type": "专利年费",
            "due_on": (date.today() + timedelta(days=4)).isoformat(),
            "original_amount": 900,
        },
    ).json()

    token = _make_member("fee_viewer", "viewer", "只读用户")
    client.cookies.set(auth_service.COOKIE_NAME, token)

    # 只读用户可查看费用列表与计划预览
    assert client.get("/api/v1/fees").status_code == 200
    assert (
        client.get(
            "/api/v1/fees/plan-candidates",
            params={"source_year": fee["fee_year"], "target_year": fee["fee_year"] + 1},
        ).status_code
        == 200
    )
    # 所有写操作均被拒绝
    assert (
        client.post(
            "/api/v1/fees",
            json={
                "asset_id": asset["id"],
                "title": "越权新增",
                "due_on": date.today().isoformat(),
                "original_amount": 100,
            },
        ).status_code
        == 403
    )
    assert client.patch(f"/api/v1/fees/{fee['id']}", json={"title": "越权改名"}).status_code == 403
    assert client.post(f"/api/v1/fees/{fee['id']}/pay", json={"paid": True}).status_code == 403
    assert client.delete(f"/api/v1/fees/{fee['id']}").status_code == 403
    assert (
        client.post(
            "/api/v1/fees/generate-plan",
            json={"source_year": fee["fee_year"], "target_year": fee["fee_year"] + 1},
        ).status_code
        == 403
    )
