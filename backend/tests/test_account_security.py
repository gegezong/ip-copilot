"""账号安全：最后管理员保护、停用吊销会话、强制改密与最近登录记录。"""

from fastapi.testclient import TestClient

from app.db.session import SessionLocal
from app.models.auth import User, UserSession
from app.services import auth_service
from sqlalchemy import func, select

ADMIN_TOKEN = "pytest-admin-token"


def _switch(client: TestClient, token: str) -> None:
    client.cookies.set(auth_service.COOKIE_NAME, token)


def _admin_member(client: TestClient) -> dict:
    team = client.get("/api/v1/team").json()
    return next(m for m in team["members"] if m["username"] == "pytest_admin")


def _member_payload(**overrides) -> dict:
    payload = {
        "name": "测试成员",
        "username": "member_x",
        "password": "InitPass123",
        "email": "member_x@example.com",
        "system_role": "viewer",
        "roles": [],
    }
    payload.update(overrides)
    return payload


def _update_payload(member: dict, **overrides) -> dict:
    payload = {
        "name": member["name"],
        "email": member["email"],
        "system_role": member["system_role"],
        "roles": member["roles"],
        "active": member["active"],
    }
    payload.update(overrides)
    return payload


def test_cannot_demote_disable_or_delete_self(client: TestClient) -> None:
    admin = _admin_member(client)
    resp = client.put(
        f"/api/v1/team/{admin['id']}",
        json=_update_payload(admin, system_role="viewer"),
    )
    assert resp.status_code == 400
    assert "当前登录账号" in resp.json()["detail"]

    resp = client.put(
        f"/api/v1/team/{admin['id']}",
        json=_update_payload(admin, active=False),
    )
    assert resp.status_code == 400
    assert "当前登录账号" in resp.json()["detail"]

    resp = client.delete(f"/api/v1/team/{admin['id']}")
    assert resp.status_code == 400
    assert "当前登录账号" in resp.json()["detail"]

    # 另一名管理员可以被正常降级（仍有当前登录管理员兜底）
    created = client.post(
        "/api/v1/team",
        json=_member_payload(
            name="第二管理员",
            username="admin_two",
            email="admin_two@example.com",
            system_role="admin",
        ),
    )
    assert created.status_code == 201, created.text
    second = created.json()
    assert second["must_change_password"] is True
    resp = client.put(
        f"/api/v1/team/{second['id']}",
        json=_update_payload(second, system_role="viewer"),
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["system_role"] == "viewer"


def test_deactivate_and_role_change_revoke_sessions(client: TestClient) -> None:
    created = client.post(
        "/api/v1/team",
        json=_member_payload(name="待停用成员", username="to_disable", email="to_disable@example.com"),
    )
    assert created.status_code == 201, created.text
    member = created.json()
    with SessionLocal() as db:
        user = db.get(User, member["id"])
        token = auth_service.create_session(db, user)

    # 停用后旧会话立即失效且会话记录被清理
    resp = client.put(
        f"/api/v1/team/{member['id']}",
        json=_update_payload(member, active=False),
    )
    assert resp.status_code == 200, resp.text
    with SessionLocal() as db:
        remaining = db.scalar(
            select(func.count())
            .select_from(UserSession)
            .where(UserSession.user_id == member["id"])
        )
        assert remaining == 0

    _switch(client, token)
    assert client.get("/api/v1/auth/me").status_code == 401

    # 恢复管理员身份继续后续测试
    _switch(client, ADMIN_TOKEN)


def test_must_change_password_and_last_login_record(client: TestClient) -> None:
    created = client.post(
        "/api/v1/team",
        json=_member_payload(
            name="新管理员",
            username="new_admin",
            email="new_admin@example.com",
            system_role="admin",
        ),
    )
    assert created.status_code == 201, created.text
    member = created.json()
    assert member["must_change_password"] is True
    assert member["last_login_at"] is None

    # 新成员登录：返回待改密标记
    client.cookies.clear()
    login_resp = client.post(
        "/api/v1/auth/login",
        json={"username": "new_admin", "password": "InitPass123"},
    )
    assert login_resp.status_code == 200, login_resp.text
    assert login_resp.json()["must_change_password"] is True
    new_token = client.cookies.get(auth_service.COOKIE_NAME)
    assert new_token

    me = client.get("/api/v1/auth/me").json()
    assert me["must_change_password"] is True
    # 未改密前禁止写操作
    resp = client.post(
        "/api/v1/team",
        json=_member_payload(name="临时成员", username="temp_member", email="temp_member@example.com"),
    )
    assert resp.status_code == 403
    assert "修改初始密码" in resp.json()["detail"]

    # 修改密码后解除限制
    resp = client.post(
        "/api/v1/auth/change-password",
        json={"old_password": "InitPass123", "new_password": "NewPass1234"},
    )
    assert resp.status_code == 200, resp.text
    assert client.get("/api/v1/auth/me").json()["must_change_password"] is False
    resp = client.post(
        "/api/v1/team",
        json=_member_payload(name="临时成员", username="temp_member", email="temp_member@example.com"),
    )
    assert resp.status_code == 201, resp.text

    # 管理员查看成员：已记录最近登录时间与 IP
    _switch(client, ADMIN_TOKEN)
    team = client.get("/api/v1/team").json()
    row = next(m for m in team["members"] if m["id"] == member["id"])
    assert row["last_login_at"] is not None
    assert row["last_login_ip"]

    # 管理员重置密码：需二次确认管理员密码；系统生成一次性临时密码并吊销成员全部会话
    resp = client.put(
        f"/api/v1/team/{member['id']}/password",
        json={"admin_password": "PytestAdmin#1", "reason": "成员遗忘密码"},
    )
    assert resp.status_code == 200, resp.text
    reset_body = resp.json()
    temp_password = reset_body["temp_password"]
    assert len(temp_password) >= 12
    assert reset_body["temp_password_expires_at"]
    team = client.get("/api/v1/team").json()
    row = next(m for m in team["members"] if m["id"] == member["id"])
    assert row["must_change_password"] is True

    _switch(client, new_token)
    assert client.get("/api/v1/auth/me").status_code == 401

    client.cookies.clear()
    relogin = client.post(
        "/api/v1/auth/login",
        json={"username": "new_admin", "password": "ResetPass123"},
    )
    assert relogin.status_code == 401
    relogin = client.post(
        "/api/v1/auth/login",
        json={"username": "new_admin", "password": temp_password},
    )
    assert relogin.status_code == 200, relogin.text
    assert relogin.json()["must_change_password"] is True
