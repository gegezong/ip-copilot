"""企业级账号能力：一次性临时密码、二次确认重置、会话管理、审计员、离职交接与钉钉扫码登录。"""

from datetime import timedelta

from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import select

from app.core.config import settings
from app.core.time import utcnow
from app.db.session import SessionLocal
from app.models.auth import User
from app.services import auth_service, dingtalk_service

ADMIN_TOKEN = "pytest-admin-token"
ADMIN_PASSWORD = "PytestAdmin#1"


def _switch(client: TestClient, token: str) -> None:
    client.cookies.set(auth_service.COOKIE_NAME, token)


def _create_member(client: TestClient, **overrides) -> dict:
    username = overrides.get("username", "ent_member")
    payload = {
        "name": "企业成员",
        "username": username,
        "email": f"{username}@example.com",
        "system_role": "operator",
        "roles": [],
    }
    payload.update(overrides)
    resp = client.post("/api/v1/team", json=payload)
    assert resp.status_code == 201, resp.text
    return resp.json()


def test_temp_password_reset_stepup_expiry_and_last_login(client: TestClient) -> None:
    member = _create_member(client)
    temp_password = member["temp_password"]
    assert temp_password and len(temp_password) >= 12
    assert member["temp_password_expires_at"]
    assert member["must_change_password"] is True

    # 未提供初始密码：旧默认密码无效，使用一次性临时密码登录
    client.cookies.clear()
    wrong = client.post(
        "/api/v1/auth/login",
        json={"username": "ent_member", "password": "InitPass123"},
    )
    assert wrong.status_code == 401
    first = client.post(
        "/api/v1/auth/login",
        json={"username": "ent_member", "password": temp_password},
    )
    assert first.status_code == 200, first.text
    assert first.json()["must_change_password"] is True
    assert first.json()["previous_login_at"] is None

    # 弱密码（纯字母）被拒绝
    weak = client.post(
        "/api/v1/auth/change-password",
        json={"old_password": temp_password, "new_password": "abcdefgh"},
    )
    assert weak.status_code == 400
    assert "字母和数字" in weak.json()["detail"]

    changed = client.post(
        "/api/v1/auth/change-password",
        json={"old_password": temp_password, "new_password": "StrongPass123"},
    )
    assert changed.status_code == 200, changed.text

    # 再次登录：返回上次登录时间与来源 IP
    client.cookies.clear()
    second = client.post(
        "/api/v1/auth/login",
        json={"username": "ent_member", "password": "StrongPass123"},
    )
    assert second.status_code == 200, second.text
    body = second.json()
    assert body["previous_login_at"] is not None
    assert body["previous_login_ip"]
    assert body["must_change_password"] is False

    _switch(client, ADMIN_TOKEN)
    # 重置密码必须二次确认管理员密码
    wrong_admin = client.put(
        f"/api/v1/team/{member['id']}/password",
        json={"admin_password": "bad-password", "reason": "测试"},
    )
    assert wrong_admin.status_code == 400
    assert "管理员密码不正确" in wrong_admin.json()["detail"]

    reset = client.put(
        f"/api/v1/team/{member['id']}/password",
        json={"admin_password": ADMIN_PASSWORD, "reason": "成员遗忘密码"},
    )
    assert reset.status_code == 200, reset.text
    reset_body = reset.json()
    new_temp = reset_body["temp_password"]
    assert new_temp != temp_password
    assert reset_body["temp_password_expires_at"]

    # 审计记录包含重置原因
    logs = client.get(
        "/api/v1/audit", params={"limit": 50, "action": "account.member.reset_password"}
    ).json()["items"]
    assert any("成员遗忘密码" in log["summary"] for log in logs)

    # 临时密码过期后禁止登录
    with SessionLocal() as db:
        user = db.get(User, member["id"])
        user.temp_password_expires_at = utcnow() - timedelta(hours=1)
        db.commit()
    client.cookies.clear()
    expired = client.post(
        "/api/v1/auth/login",
        json={"username": "ent_member", "password": new_temp},
    )
    assert expired.status_code == 401
    assert "临时密码已过期" in expired.json()["detail"]


def test_session_management_and_force_logout(client: TestClient) -> None:
    member = _create_member(
        client, name="会话成员", username="session_member", password="MemberPass123"
    )
    client.cookies.clear()
    login = client.post(
        "/api/v1/auth/login",
        json={"username": "session_member", "password": "MemberPass123"},
        headers={"user-agent": "Device-A"},
    )
    assert login.status_code == 200
    # 新成员首次登录需改密，改密后仍保留当前会话
    changed = client.post(
        "/api/v1/auth/change-password",
        json={"old_password": "MemberPass123", "new_password": "MemberPass456"},
    )
    assert changed.status_code == 200, changed.text
    token_a = client.cookies.get(auth_service.COOKIE_NAME)
    second_login = client.post(
        "/api/v1/auth/login",
        json={"username": "session_member", "password": "MemberPass456"},
        headers={"user-agent": "Device-B"},
    )
    assert second_login.status_code == 200
    token_b = client.cookies.get(auth_service.COOKIE_NAME)
    assert token_a and token_b and token_a != token_b

    sessions = client.get("/api/v1/auth/sessions").json()["items"]
    assert len(sessions) == 2
    current = next(item for item in sessions if item["current"])
    other = next(item for item in sessions if not item["current"])
    assert current["user_agent"] == "Device-B"
    assert other["user_agent"] == "Device-A"
    assert current["client_ip"]

    # 当前设备不能通过会话接口下线
    resp = client.delete(f"/api/v1/auth/sessions/{current['id']}")
    assert resp.status_code == 400
    # 下线其他设备后，该令牌立即失效
    resp = client.delete(f"/api/v1/auth/sessions/{other['id']}")
    assert resp.status_code == 200
    _switch(client, token_a)
    assert client.get("/api/v1/auth/me").status_code == 401
    _switch(client, token_b)
    assert client.get("/api/v1/auth/me").status_code == 200

    # 管理员强制下线：成员所有会话失效
    _switch(client, ADMIN_TOKEN)
    resp = client.delete(f"/api/v1/team/{member['id']}/sessions")
    assert resp.status_code == 200, resp.text
    assert resp.json()["revoked"] >= 1
    _switch(client, token_b)
    assert client.get("/api/v1/auth/me").status_code == 401


def test_self_force_logout_keeps_current_session(client: TestClient) -> None:
    """管理员下线自己账号的设备时只清理其余设备，当前设备保持登录。"""
    client.cookies.clear()
    first = client.post(
        "/api/v1/auth/login",
        json={"username": "pytest_admin", "password": ADMIN_PASSWORD},
        headers={"user-agent": "Admin-Device-1"},
    )
    assert first.status_code == 200, first.text
    token_1 = client.cookies.get(auth_service.COOKIE_NAME)
    second = client.post(
        "/api/v1/auth/login",
        json={"username": "pytest_admin", "password": ADMIN_PASSWORD},
        headers={"user-agent": "Admin-Device-2"},
    )
    assert second.status_code == 200, second.text
    token_2 = client.cookies.get(auth_service.COOKIE_NAME)
    assert token_1 and token_2 and token_1 != token_2
    admin_id = client.get("/api/v1/auth/me").json()["id"]

    resp = client.delete(f"/api/v1/team/{admin_id}/sessions")
    assert resp.status_code == 200, resp.text
    assert resp.json()["revoked"] >= 1
    _switch(client, token_1)
    assert client.get("/api/v1/auth/me").status_code == 401
    _switch(client, token_2)
    assert client.get("/api/v1/auth/me").status_code == 200

    # 仅剩当前设备时不再允许强制下线
    again = client.delete(f"/api/v1/team/{admin_id}/sessions")
    assert again.status_code == 400
    assert "没有其他登录设备" in again.json()["detail"]


def test_auditor_readonly_access_and_handover(client: TestClient) -> None:
    auditor = _create_member(
        client,
        name="审阅员",
        username="auditor_one",
        password="AuditorPass123",
        system_role="auditor",
    )
    assert auditor["system_role"] == "auditor"
    client.cookies.clear()
    # 首次登录需改密后再操作
    login = client.post(
        "/api/v1/auth/login",
        json={"username": "auditor_one", "password": "AuditorPass123"},
    )
    assert login.status_code == 200
    assert login.json()["must_change_password"] is True
    token = client.cookies.get(auth_service.COOKIE_NAME)

    # 审计员：可读人员管理与审计日志（改密前写限制仍生效，先改密）
    changed = client.post(
        "/api/v1/auth/change-password",
        json={"old_password": "AuditorPass123", "new_password": "AuditorPass456"},
    )
    assert changed.status_code == 200, changed.text
    assert client.get("/api/v1/auth/me").json()["role"] == "auditor"
    assert client.get("/api/v1/team").status_code == 200
    assert client.get("/api/v1/audit").status_code == 200
    # 审计员不能执行任何写操作
    for resp in (
        client.post("/api/v1/assets", json={"name": "审计员越权"}),
        client.post(
            "/api/v1/team",
            json={
                "name": "越权成员",
                "username": "bad_member",
                "system_role": "viewer",
                "roles": [],
            },
        ),
        client.put("/api/v1/team/permission-defaults", json={"features": []}),
    ):
        assert resp.status_code == 403

    # 运营操作员不能读取人员管理/审计
    _switch(client, ADMIN_TOKEN)
    owner_member = _create_member(
        client, name="交接成员", username="handover_member", password="HandoverPass123"
    )
    asset = client.post(
        "/api/v1/assets", json={"name": "交接案件", "owner": "交接成员"}
    )
    assert asset.status_code == 201, asset.text
    asset_id = asset.json()["id"]
    todo = client.post(
        "/api/v1/todos", json={"title": "交接待办", "assignee": "交接成员"}
    )
    assert todo.status_code in (200, 201), todo.text

    summary = client.get(f"/api/v1/team/{owner_member['id']}/handover").json()
    assert summary["asset_count"] == 1
    assert summary["task_count"] == 1
    admin_row = next(
        m for m in client.get("/api/v1/team").json()["members"] if m["username"] == "pytest_admin"
    )
    resp = client.post(
        f"/api/v1/team/{owner_member['id']}/handover",
        json={"to_member_id": admin_row["id"], "disable": True},
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["asset_count"] == 1
    assert body["task_count"] == 1
    assert body["disabled"] is True
    assert body["to_name"] == "测试管理员"

    detail = client.get(f"/api/v1/assets/{asset_id}").json()
    assert detail["owner"] == "测试管理员"
    with SessionLocal() as db:
        from app.models.ip import Task

        task = db.scalar(select(Task).where(Task.title == "交接待办"))
        assert task is not None and task.assignee == "测试管理员"
        user = db.get(User, owner_member["id"])
        assert user is not None and user.active is False

    logs = client.get(
        "/api/v1/audit", params={"limit": 50, "action": "account.member.handover"}
    ).json()["items"]
    assert any("交接成员" in log["summary"] for log in logs)


def test_dingtalk_sso_flow(client: TestClient, monkeypatch) -> None:
    monkeypatch.setattr(settings, "dingtalk_app_key", "dingtestkey")
    monkeypatch.setattr(settings, "dingtalk_app_secret", SecretStr("dingtestsecret"))
    monkeypatch.setattr(
        settings,
        "dingtalk_redirect_uri",
        "http://localhost:5173/api/v1/auth/dingtalk/callback",
    )

    # 未配置时对外接口应关闭；这里先验证登录页可见入口
    providers = client.get("/api/v1/auth/providers").json()
    assert providers["dingtalk"] is True
    url_resp = client.get(
        "/api/v1/auth/dingtalk/login-url", params={"redirect": "/assets"}
    ).json()
    assert "client_id=dingtestkey" in url_resp["url"]
    assert "login.dingtalk.com" in url_resp["url"]

    # 未绑定钉钉的成员：回调提示先绑定
    state = dingtalk_service.build_state("login", redirect="/assets")
    monkeypatch.setattr(dingtalk_service, "exchange_code", lambda code: "access-1")
    monkeypatch.setattr(
        dingtalk_service,
        "fetch_user",
        lambda token: {"union_id": "union-unknown", "open_id": "open-1", "nick": "陌生人"},
    )
    client.cookies.clear()
    resp = client.get(
        "/api/v1/auth/dingtalk/callback",
        params={"code": "auth-code", "state": state},
        follow_redirects=False,
    )
    assert resp.status_code == 302
    assert "/login?dingtalk=unbound" in resp.headers["location"]

    # 绑定后的成员：扫码直接建立会话并跳转原目标页
    _switch(client, ADMIN_TOKEN)
    user = _create_member(
        client, name="钉钉用户", username="ding_user", password="DingPass123"
    )
    with SessionLocal() as db:
        row = db.get(User, user["id"])
        row.dingtalk_union_id = "union-bound"
        row.dingtalk_nick = "钉钉昵称"
        db.commit()
    _switch(client, ADMIN_TOKEN)
    monkeypatch.setattr(
        dingtalk_service,
        "fetch_user",
        lambda token: {"union_id": "union-bound", "open_id": "open-2", "nick": "钉钉昵称"},
    )
    client.cookies.clear()
    resp = client.get(
        "/api/v1/auth/dingtalk/callback",
        params={"code": "auth-code", "state": state},
        follow_redirects=False,
    )
    assert resp.status_code == 302
    assert resp.headers["location"].endswith("/assets")
    me = client.get("/api/v1/auth/me").json()
    assert me["username"] == "ding_user"
    assert me["dingtalk_bound"] is True
    assert me["dingtalk_nick"] == "钉钉昵称"

    # 伪造的 state 被拒绝
    bad = client.get(
        "/api/v1/auth/dingtalk/callback",
        params={"code": "auth-code", "state": "forged.state"},
        follow_redirects=False,
    )
    assert bad.status_code == 302
    assert "/login?dingtalk=error" in bad.headers["location"]
