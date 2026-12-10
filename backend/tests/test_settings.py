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


def test_get_settings_defaults(client: TestClient) -> None:
    response = client.get("/api/v1/settings")
    assert response.status_code == 200
    body = response.json()
    assert [item["name"] for item in body["dicts"]["ip_type"]] == [
        "发明专利",
        "实用新型",
        "外观设计",
        "软件著作权",
    ]
    assert body["annual_fee"]["warning_days"] == 30
    assert body["annual_fee"]["enabled"] is True


def test_update_dict_add_and_rename(client: TestClient) -> None:
    body = client.get("/api/v1/settings").json()
    items = body["dicts"]["ip_type"]

    # 新增「商标权」并重命名「外观设计」
    items[2]["name"] = "外观设计（工业品）"
    items.append({"name": "商标权", "color": "#a8743f", "hint": "", "enabled": True})

    response = client.put("/api/v1/settings/dict/ip_type", json={"items": items})
    assert response.status_code == 200
    names = [item["name"] for item in response.json()["items"]]
    assert "商标权" in names
    assert "外观设计（工业品）" in names

    # 再次读取保持一致
    body = client.get("/api/v1/settings").json()
    assert [item["name"] for item in body["dicts"]["ip_type"]] == names


def test_disable_stage_in_use_rejected(client: TestClient) -> None:
    created = client.post(
        "/api/v1/assets",
        json={"name": "测试案件", "ip_type": "发明专利", "stage": "撰写中"},
    )
    assert created.status_code == 201

    body = client.get("/api/v1/settings").json()
    stages = body["dicts"]["stage"]
    for item in stages:
        if item["name"] == "撰写中":
            item["enabled"] = False
    response = client.put("/api/v1/settings/dict/stage", json={"items": stages})
    assert response.status_code == 409
    assert "引用" in response.json()["detail"]


def test_rename_closed_stage_rejected(client: TestClient) -> None:
    body = client.get("/api/v1/settings").json()
    stages = body["dicts"]["stage"]
    for item in stages:
        if item["name"] == "已授权":
            item["name"] = "授权完成"
    response = client.put("/api/v1/settings/dict/stage", json={"items": stages})
    assert response.status_code == 409


def test_update_annual_fee_rule(client: TestClient) -> None:
    invalid = {
        "enabled": True,
        "warning_days": 5,
        "urgent_days": 10,
        "include_overdue": True,
        "notify_email": "",
    }
    response = client.put("/api/v1/settings/annual-fee", json=invalid)
    assert response.status_code == 409

    valid = {
        "enabled": True,
        "warning_days": 60,
        "urgent_days": 15,
        "include_overdue": False,
        "notify_email": "ip@example.com",
    }
    response = client.put("/api/v1/settings/annual-fee", json=valid)
    assert response.status_code == 200
    body = response.json()
    assert body["warning_days"] == 60
    assert body["notify_email"] == "ip@example.com"


def test_templates_crud_and_default_seeded(client: TestClient) -> None:
    seeded = client.get("/api/v1/settings/templates").json()["items"]
    assert len(seeded) == 3
    assert seeded[0]["stages"][0] == "草稿"

    created = client.post(
        "/api/v1/settings/templates",
        json={"name": "PCT 流程", "description": "", "stages": ["撰写中", "审核中", "待提交"]},
    )
    assert created.status_code == 201
    template_id = created.json()["id"]

    updated = client.put(
        f"/api/v1/settings/templates/{template_id}",
        json={"name": "PCT 流程（更新）", "description": "desc", "stages": ["撰写中", "待提交"]},
    )
    assert updated.status_code == 200
    assert updated.json()["stages"] == ["撰写中", "待提交"]

    # 阶段不在字典中 → 409
    bad = client.post(
        "/api/v1/settings/templates",
        json={"name": "坏模板", "description": "", "stages": ["不存在阶段"]},
    )
    assert bad.status_code == 409

    deleted = client.delete(f"/api/v1/settings/templates/{template_id}")
    assert deleted.status_code == 204
    missing = client.delete(f"/api/v1/settings/templates/{template_id}")
    assert missing.status_code == 404


def test_asset_template_and_stage_flow(client: TestClient) -> None:
    templates = client.get("/api/v1/settings/templates").json()["items"]
    template_id = templates[0]["id"]

    created = client.post(
        "/api/v1/assets",
        json={"name": "模板案件", "ip_type": "发明专利", "template_id": template_id},
    )
    assert created.status_code == 201
    asset_id = created.json()["id"]

    detail = client.get(f"/api/v1/assets/{asset_id}").json()
    stage_names = [item["name"] for item in detail["stage_flow"]]
    assert stage_names == ["草稿", "撰写中", "审核中", "待提交", "提交跟进", "已授权"]
    current = [item for item in detail["stage_flow"] if item["state"] == "当前环节"]
    assert current[0]["name"] == "撰写中"


def test_create_deadline(client: TestClient) -> None:
    created = client.post(
        "/api/v1/assets",
        json={"name": "期限案件", "ip_type": "发明专利"},
    )
    asset_id = created.json()["id"]

    response = client.post(
        "/api/v1/deadlines",
        json={
            "asset_id": asset_id,
            "title": "官费缴纳",
            "kind": "官费缴纳",
            "due_on": "2027-01-15",
            "amount": 900,
        },
    )
    assert response.status_code == 201
    body = response.json()
    assert body["title"] == "官费缴纳"
    assert body["asset_id"] == asset_id

    detail = client.get(f"/api/v1/assets/{asset_id}").json()
    assert any(item["title"] == "官费缴纳" for item in detail["deadlines"])
    assert detail["due_on"] == "2027-01-15"

    missing = client.post(
        "/api/v1/deadlines",
        json={"asset_id": 99999, "title": "不存在", "due_on": "2027-01-15"},
    )
    assert missing.status_code == 404


def test_invite_member(client: TestClient) -> None:
    response = client.post(
        "/api/v1/team",
        json={"name": "新成员", "email": "new@example.com", "role": "流程专员"},
    )
    assert response.status_code == 201
    assert response.json()["role"] == "流程专员"

    duplicate = client.post(
        "/api/v1/team",
        json={"name": "新成员", "email": "another@example.com", "role": "流程专员"},
    )
    assert duplicate.status_code == 409

    team = client.get("/api/v1/team").json()
    assert any(member["name"] == "新成员" for member in team["members"])
