"""专利管理员：完整案件字段、工作流规则与状态流转。"""

import pytest
from fastapi.testclient import TestClient

from app.db.base import Base
from app.db.session import engine
from app.main import app


@pytest.fixture()
def client():
    Base.metadata.create_all(bind=engine)
    with TestClient(app) as test_client:
        yield test_client
    Base.metadata.drop_all(bind=engine)


def _create(client: TestClient, **kwargs) -> int:
    payload = {"name": "测试案件", "ip_type": "发明专利", "stage": "撰写中"}
    payload.update(kwargs)
    response = client.post("/api/v1/assets", json=payload)
    assert response.status_code == 201, response.text
    return response.json()["id"]


def test_create_asset_persists_full_form_fields(client: TestClient) -> None:
    asset_id = _create(
        client,
        name="全字段案件",
        applicant="某某科技有限公司",
        inventors="陈思远、林悦",
        application_no="CN202610000000.0",
        filed_on="2026-01-10",
        fee_due="2027-01-10",
        fee_amount=900,
        fee_status="待处理",
        legal_status="待核实",
    )
    detail = client.get(f"/api/v1/assets/{asset_id}").json()
    assert detail["applicant"] == "某某科技有限公司"
    assert detail["first_inventor"] == "陈思远"
    assert detail["inventors"] == "陈思远、林悦"
    assert detail["application_no"] == "CN202610000000.0"
    assert detail["filed_on"] == "2026-01-10"
    assert detail["fee_due"] == "2027-01-10"
    assert detail["fee_amount"] == 900
    assert detail["fee_status"] == "待处理"
    assert detail["workflow"]["current_stage"] == "撰写中"
    assert detail["workflow"]["next_stage"] == "审核中"
    assert detail["transitions"] == []


def test_workflow_policy_defaults_and_validation(client: TestClient) -> None:
    policy = client.get("/api/v1/settings").json()["workflow_policy"]
    assert policy["admins"] == []
    assert policy["allow_back"] is True
    assert policy["close_status_map"]["已授权"] == "有效"

    policy["close_status_map"]["已授权"] = "不存在的状态"
    assert client.put("/api/v1/settings/workflow-policy", json=policy).status_code == 409

    policy = client.get("/api/v1/settings").json()["workflow_policy"]
    # 当前操作员只是默认身份，可以不在管理员名单内（权限由 admins 单独决定）
    policy["admins"] = ["张管理", "张管理", ""]
    policy["current_operator"] = "路人甲"
    policy["require_note"] = True
    saved = client.put("/api/v1/settings/workflow-policy", json=policy)
    assert saved.status_code == 200
    assert saved.json()["admins"] == ["张管理"]
    assert saved.json()["current_operator"] == "路人甲"
    assert saved.json()["require_note"] is True


def test_advance_back_and_transition_history(client: TestClient) -> None:
    asset_id = _create(client, name="流转案件")

    advanced = client.post(
        f"/api/v1/assets/{asset_id}/transitions",
        json={"action": "advance", "operator": "管理员A", "note": "材料齐备"},
    )
    assert advanced.status_code == 201, advanced.text
    body = advanced.json()
    assert body["stage"] == "审核中"
    assert len(body["transitions"]) == 1
    transition = body["transitions"][0]
    assert transition["from_stage"] == "撰写中"
    assert transition["to_stage"] == "审核中"
    assert transition["operator"] == "管理员A"
    assert transition["note"] == "材料齐备"
    assert any(item["title"].startswith("状态流转") for item in body["activities"])

    back = client.post(
        f"/api/v1/assets/{asset_id}/transitions",
        json={"action": "advance", "operator": "管理员A"},
    )
    assert back.status_code == 201
    assert back.json()["stage"] == "待提交"

    rollback = client.post(
        f"/api/v1/assets/{asset_id}/transitions",
        json={"action": "back", "operator": "管理员A"},
    )
    assert rollback.status_code == 201
    assert rollback.json()["stage"] == "审核中"

    unknown = client.post(
        f"/api/v1/assets/{asset_id}/transitions",
        json={"action": "set_stage", "target": "不存在阶段", "operator": "管理员A"},
    )
    assert unknown.status_code == 409

    history = client.get(f"/api/v1/assets/{asset_id}/transitions")
    assert history.status_code == 200
    assert len(history.json()["items"]) == 3
    assert history.json()["items"][0]["action"] == "back"


def test_permission_and_required_note(client: TestClient) -> None:
    policy = client.get("/api/v1/settings").json()["workflow_policy"]
    policy["admins"] = ["张管理"]
    policy["current_operator"] = "张管理"
    policy["require_note"] = True
    assert client.put("/api/v1/settings/workflow-policy", json=policy).status_code == 200

    asset_id = _create(client, name="权限案件")
    forbidden = client.post(
        f"/api/v1/assets/{asset_id}/transitions",
        json={"action": "advance", "operator": "路人甲", "note": "说明"},
    )
    assert forbidden.status_code == 403

    missing_note = client.post(
        f"/api/v1/assets/{asset_id}/transitions",
        json={"action": "advance", "operator": "张管理"},
    )
    assert missing_note.status_code == 409
    assert "说明" in missing_note.json()["detail"]

    allowed = client.post(
        f"/api/v1/assets/{asset_id}/transitions",
        json={"action": "advance", "operator": "张管理", "note": "已复核"},
    )
    assert allowed.status_code == 201
    assert allowed.json()["stage"] == "审核中"


def test_close_reopen_and_status_sync(client: TestClient) -> None:
    asset_id = _create(client, name="归档案件")

    closed = client.post(
        f"/api/v1/assets/{asset_id}/transitions",
        json={"action": "close", "target": "已授权", "operator": "管理员"},
    )
    assert closed.status_code == 201, closed.text
    assert closed.json()["stage"] == "已授权"
    assert closed.json()["legal_status"] == "有效"
    assert closed.json()["workflow"]["is_closed"] is True

    advanced = client.post(
        f"/api/v1/assets/{asset_id}/transitions",
        json={"action": "advance", "operator": "管理员"},
    )
    assert advanced.status_code == 409

    reopened = client.post(
        f"/api/v1/assets/{asset_id}/transitions",
        json={"action": "reopen", "operator": "管理员", "note": "授权有误需复核"},
    )
    assert reopened.status_code == 201, reopened.text
    assert reopened.json()["stage"] == "撰写中"
    assert reopened.json()["legal_status"] == "待核实"


def test_set_status_and_batch_transition(client: TestClient) -> None:
    first = _create(client, name="批量案件一")
    second = _create(client, name="批量案件二")

    status = client.post(
        f"/api/v1/assets/{first}/transitions",
        json={"action": "set_status", "legal_status": "申请中", "operator": "管理员"},
    )
    assert status.status_code == 201
    assert status.json()["legal_status"] == "申请中"
    assert status.json()["stage"] == "撰写中"

    result = client.post(
        "/api/v1/assets/batch-transition",
        json={
            "asset_ids": [first, second, 999999],
            "action": "set_stage",
            "target": "审核中",
            "operator": "管理员",
            "note": "统一推进",
        },
    )
    assert result.status_code == 200
    body = result.json()
    assert len(body["updated"]) == 2
    assert len(body["failed"]) == 1
    assert client.get(f"/api/v1/assets/{second}").json()["stage"] == "审核中"

    repeated = client.post(
        "/api/v1/assets/batch-transition",
        json={
            "asset_ids": [first, second],
            "action": "set_stage",
            "target": "审核中",
            "operator": "管理员",
        },
    )
    assert repeated.status_code == 200
    assert len(repeated.json()["skipped"]) == 2


def test_edit_form_cannot_bypass_transition_control(client: TestClient) -> None:
    asset_id = _create(client, name="编辑案件")
    updated = client.patch(
        f"/api/v1/assets/{asset_id}",
        json={"name": "改名后", "stage": "已授权", "legal_status": "有效"},
    )
    assert updated.status_code == 200
    assert updated.json()["name"] == "改名后"
    # 阶段与法律状态不再由通用编辑接口修改，必须走流转控制台
    assert updated.json()["stage"] == "撰写中"
    assert updated.json()["legal_status"] == "待核实"
    assert client.get(f"/api/v1/assets/{asset_id}").json()["transitions"] == []


def test_transition_missing_asset(client: TestClient) -> None:
    response = client.post(
        "/api/v1/assets/999999/transitions",
        json={"action": "advance", "operator": "管理员"},
    )
    assert response.status_code == 404
