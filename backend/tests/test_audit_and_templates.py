"""权限模板管理与账号操作语义化审计。"""

import json

from fastapi.testclient import TestClient


def test_permission_templates_crud_and_audit(client: TestClient) -> None:
    team = client.get("/api/v1/team").json()
    names = [item["name"] for item in team["permission_templates"]]
    assert "案件专员" in names
    assert "数据维护" in names

    resp = client.post(
        "/api/v1/team/permission-templates",
        json={
            "name": "审阅专员",
            "desc": "只读审阅与待办处理",
            "features": ["asset_export", "todo_manage"],
        },
    )
    assert resp.status_code == 201, resp.text
    tpl = resp.json()
    assert tpl["id"].startswith("tpl_")
    assert tpl["features"] == ["asset_export", "todo_manage"]

    # 重名、未知功能、空功能均拒绝
    resp = client.post(
        "/api/v1/team/permission-templates",
        json={"name": "审阅专员", "desc": "", "features": ["asset_export"]},
    )
    assert resp.status_code == 400
    assert "同名" in resp.json()["detail"]

    resp = client.post(
        "/api/v1/team/permission-templates",
        json={"name": "无效模板", "desc": "", "features": ["bad_key"]},
    )
    assert resp.status_code == 400
    assert "未知的功能项" in resp.json()["detail"]

    resp = client.post(
        "/api/v1/team/permission-templates",
        json={"name": "空模板", "desc": "", "features": []},
    )
    assert resp.status_code == 400
    assert "至少需要选择一项功能" in resp.json()["detail"]

    # 更新与不存在处理
    resp = client.put(
        f"/api/v1/team/permission-templates/{tpl['id']}",
        json={"name": "审阅专员", "desc": "仅保留导出", "features": ["asset_export"]},
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["features"] == ["asset_export"]

    resp = client.put(
        "/api/v1/team/permission-templates/tpl_missing",
        json={"name": "不存在", "desc": "", "features": ["asset_export"]},
    )
    assert resp.status_code == 404

    team = client.get("/api/v1/team").json()
    found = next(item for item in team["permission_templates"] if item["id"] == tpl["id"])
    assert found["desc"] == "仅保留导出"

    resp = client.delete(f"/api/v1/team/permission-templates/{tpl['id']}")
    assert resp.status_code == 200
    assert resp.json() == {"deleted": "审阅专员"}
    assert client.delete(f"/api/v1/team/permission-templates/{tpl['id']}").status_code == 404

    # 审计：模板增删改均记录语义化动作、操作人与摘要
    logs = client.get(
        "/api/v1/audit", params={"limit": 100, "action": "account.template."}
    ).json()["items"]
    actions = {log["action"] for log in logs}
    assert {
        "account.template.create",
        "account.template.update",
        "account.template.delete",
    } <= actions
    assert any("审阅专员" in log["summary"] for log in logs)
    assert all(log["actor_name"] == "测试管理员" for log in logs)


def test_account_member_and_permission_audit(client: TestClient) -> None:
    created = client.post(
        "/api/v1/team",
        json={
            "name": "审计成员",
            "username": "audit_member",
            "password": "InitPass123",
            "email": "audit_member@example.com",
            "system_role": "operator",
            "roles": [],
        },
    )
    assert created.status_code == 201, created.text
    member = created.json()

    resp = client.put(
        f"/api/v1/team/{member['id']}/permissions",
        json={"mode": "custom", "features": ["asset_export", "todo_manage"]},
    )
    assert resp.status_code == 200, resp.text

    resp = client.put(
        "/api/v1/team/permission-defaults", json={"features": ["asset_export"]}
    )
    assert resp.status_code == 200, resp.text

    resp = client.put(
        f"/api/v1/team/{member['id']}",
        json={
            "name": member["name"],
            "email": member["email"],
            "system_role": "operator",
            "roles": [],
            "active": False,
        },
    )
    assert resp.status_code == 200, resp.text

    resp = client.put(
        f"/api/v1/team/{member['id']}/password",
        json={"admin_password": "PytestAdmin#1", "reason": "测试重置"},
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["temp_password"]

    resp = client.delete(f"/api/v1/team/{member['id']}")
    assert resp.status_code == 200, resp.text

    logs = client.get(
        "/api/v1/audit", params={"limit": 100, "action": "account."}
    ).json()["items"]
    by_action = {log["action"]: log for log in logs}

    assert "account.member.create" in by_action
    assert "新增成员「审计成员」" in by_action["account.member.create"]["summary"]

    perm_log = by_action["account.permission.update"]
    assert "自定义开放 2 项" in perm_log["summary"]
    perm_detail = json.loads(perm_log["detail"])
    assert perm_detail["mode"] == "custom"
    assert perm_detail["effective"] == ["asset_export", "todo_manage"]
    assert perm_detail["before_mode"] == "default"

    defaults_detail = json.loads(by_action["account.permission.defaults"]["detail"])
    assert defaults_detail["after"] == ["asset_export"]

    disable_log = by_action["account.member.disable"]
    assert "停用成员「审计成员」" in disable_log["summary"]
    assert "账号 audit_member" not in disable_log["summary"]
    disable_detail = json.loads(disable_log["detail"])
    assert any("状态：" in change for change in disable_detail["changes"])

    assert "重置成员「审计成员」的登录密码" in by_action["account.member.reset_password"]["summary"]
    assert "删除成员「审计成员」（账号 audit_member）" in by_action["account.member.delete"]["summary"]
