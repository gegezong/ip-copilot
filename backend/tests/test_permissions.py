"""细粒度权限：三种账户类型 + 页面 / 功能 / 案件字段三维策略与读写鉴权。"""

import hashlib
from datetime import timedelta

from fastapi.testclient import TestClient

from app.core.time import utcnow
from app.db.session import SessionLocal
from app.models.auth import User, UserSession
from app.services import auth_service, permission_service


def _make_member(username: str = "operator1", role: str = "operator", display_name: str = "操作员甲"):
    """直接建账号并签发已知会话令牌，返回 (成员 ID, 令牌)。"""
    token = f"pytest-token-{username}"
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
        return user.id, token


def _switch_to(client: TestClient, token: str) -> None:
    client.cookies.set(auth_service.COOKIE_NAME, token)


def test_operator_defaults_and_global_default_permissions(client: TestClient) -> None:
    operator_id, token = _make_member()
    _switch_to(client, token)
    me = client.get("/api/v1/auth/me").json()
    assert me["is_admin"] is False
    assert me["role"] == "operator"
    assert me["permission_mode"] == "default"
    assert me["permissions"] == permission_service.DEFAULT_OPERATOR_PERMISSIONS

    # 操作员默认开放新建与编辑，但不开放删除
    resp = client.post("/api/v1/assets", json={"name": "操作员建案"})
    assert resp.status_code == 201, resp.text
    asset_id = resp.json()["id"]
    assert client.patch(f"/api/v1/assets/{asset_id}", json={"name": "操作员改名"}).status_code == 200
    resp = client.delete(f"/api/v1/assets/{asset_id}")
    assert resp.status_code == 403
    assert "删除案件" in resp.json()["detail"]

    # 管理员修改操作员默认开放功能：仅保留新建与导出
    _switch_to(client, "pytest-admin-token")
    resp = client.put(
        "/api/v1/team/permission-defaults",
        json={"features": ["asset_create", "asset_export"]},
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["features"] == ["asset_create", "asset_export"]

    _switch_to(client, token)
    me = client.get("/api/v1/auth/me").json()
    assert me["permission_mode"] == "default"
    assert set(me["permissions"]) == {"asset_create", "asset_export"}

    # 编辑案件已不再开放
    resp = client.patch(f"/api/v1/assets/{asset_id}", json={"name": "无权改名"})
    assert resp.status_code == 403
    assert "编辑案件" in resp.json()["detail"]

    # 团队成员接口返回功能目录、默认配置与操作员权限态
    _switch_to(client, "pytest-admin-token")
    team = client.get("/api/v1/team").json()
    assert any(item["key"] == "asset_create" for item in team["permission_feature_catalog"])
    assert team["permission_defaults"] == ["asset_create", "asset_export"]
    operator = next(m for m in team["members"] if m["id"] == operator_id)
    assert operator["system_role"] == "operator"
    assert operator["permission_mode"] == "default"
    assert operator["permissions_custom"] is None
    assert set(operator["permissions_effective"]) == {"asset_create", "asset_export"}


def test_custom_permissions_override_and_reset(client: TestClient) -> None:
    operator_id, token = _make_member("operator2", display_name="操作员乙")
    _switch_to(client, "pytest-admin-token")
    asset_resp = client.post("/api/v1/assets", json={"name": "自定义权限案件"})
    assert asset_resp.status_code == 201
    asset_id = asset_resp.json()["id"]

    # 针对指定操作员开放编辑 + 待办处理
    resp = client.put(
        f"/api/v1/team/{operator_id}/permissions",
        json={"mode": "custom", "features": ["asset_edit", "todo_manage"]},
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["mode"] == "custom"
    assert body["custom"]["features"] == ["asset_edit", "todo_manage"]
    assert body["effective"] == ["asset_edit", "todo_manage"]

    _switch_to(client, token)
    me = client.get("/api/v1/auth/me").json()
    assert me["permission_mode"] == "custom"
    assert me["permissions"] == ["asset_edit", "todo_manage"]

    # 自定义后默认开放的功能不再生效
    assert client.patch(f"/api/v1/assets/{asset_id}", json={"note": "改备注"}).status_code == 200
    assert "新建案件" in client.post("/api/v1/assets", json={"name": "x"}).json()["detail"]
    resp = client.post("/api/v1/todos", json={"title": "操作员建的待办"})
    assert resp.status_code == 201, resp.text
    resp = client.post("/api/v1/deadlines", json={})
    assert resp.status_code == 403
    assert "期限办理" in resp.json()["detail"]

    # 切回沿用默认配置
    _switch_to(client, "pytest-admin-token")
    resp = client.put(
        f"/api/v1/team/{operator_id}/permissions",
        json={"mode": "default", "features": []},
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["mode"] == "default"
    _switch_to(client, token)
    me = client.get("/api/v1/auth/me").json()
    assert me["permission_mode"] == "default"
    assert me["permissions"] == permission_service.DEFAULT_OPERATOR_PERMISSIONS

    # 非法功能项被拒绝
    _switch_to(client, "pytest-admin-token")
    resp = client.put(
        "/api/v1/team/permission-defaults", json={"features": ["not_exists"]}
    )
    assert resp.status_code == 400
    resp = client.put(
        f"/api/v1/team/{operator_id}/permissions",
        json={"mode": "custom", "features": ["hack_all"]},
    )
    assert resp.status_code == 400


def test_viewer_is_strictly_read_only(client: TestClient) -> None:
    _switch_to(client, "pytest-admin-token")
    asset_resp = client.post("/api/v1/assets", json={"name": "只读测试案件"})
    assert asset_resp.status_code == 201
    asset_id = asset_resp.json()["id"]

    viewer_id, token = _make_member("viewer_ro", role="viewer", display_name="只读用户甲")
    _switch_to(client, token)
    me = client.get("/api/v1/auth/me").json()
    assert me["is_admin"] is False
    assert me["role"] == "viewer"
    assert me["permission_mode"] == "viewer"
    assert me["permissions"] == permission_service.VIEWER_PERMISSIONS

    # 只读用户不能新增、编辑、删除案件，也不能处理待办
    for resp in (
        client.post("/api/v1/assets", json={"name": "只读越权"}),
        client.patch(f"/api/v1/assets/{asset_id}", json={"name": "只读越权"}),
        client.delete(f"/api/v1/assets/{asset_id}"),
        client.post("/api/v1/todos", json={"title": "只读越权"}),
    ):
        assert resp.status_code == 403
        assert "只读用户" in resp.json()["detail"]

    # 数据导出属于只读能力：权限映射与生效列表均包含导出
    assert "asset_export" in me["permissions"]
    assert (
        permission_service.required_feature("POST", "/api/v1/assets/export")
        == "asset_export"
    )

    # 管理员可以给只读用户单独指定页面与字段限制，但写功能仍被账户类型封顶
    _switch_to(client, "pytest-admin-token")
    resp = client.put(
        f"/api/v1/team/{viewer_id}/permissions",
        json={
            "mode": "custom",
            "policy": {
                "features": ["asset_create"],
                "pages": ["dashboard", "assets"],
                "case_fields": ["name", "case_no"],
                "case_masked_fields": ["case_no"],
                "case_list_limit": 10,
            },
        },
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["policy"]["features"] == permission_service.VIEWER_PERMISSIONS
    assert resp.json()["policy"]["pages"] == ["dashboard", "assets"]
    _switch_to(client, token)
    assert client.get("/api/v1/auth/me").json()["pages"] == ["dashboard", "assets"]
    assert client.get("/api/v1/fees").status_code == 403
    assert client.post("/api/v1/assets", json={"name": "只读越权"}).status_code == 403

    # 调整为操作员后自动继承操作员默认配置并可执行业务写操作
    _switch_to(client, "pytest-admin-token")
    resp = client.put(
        f"/api/v1/team/{viewer_id}",
        json={
            "name": "只读用户甲",
            "email": "",
            "system_role": "operator",
            "active": True,
        },
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["system_role"] == "operator"

    # 角色变更会吊销旧会话，需重新登录获取新角色
    _switch_to(client, token)
    assert client.get("/api/v1/auth/me").status_code == 401
    with SessionLocal() as db:
        new_token = auth_service.create_session(db, db.get(User, viewer_id))
    _switch_to(client, new_token)
    me = client.get("/api/v1/auth/me").json()
    assert me["role"] == "operator"
    assert me["permission_mode"] == "default"
    assert me["permissions"] == permission_service.DEFAULT_OPERATOR_PERMISSIONS
    assert client.post("/api/v1/assets", json={"name": "操作员建案"}).status_code == 201


def test_admin_only_endpoints_and_admin_member_immutable(client: TestClient) -> None:
    operator_id, token = _make_member("operator3", display_name="操作员丙")
    admin_member_id, _ = _make_member("admin2", role="admin", display_name="第二管理员")

    # 操作员不能写任何管理类接口（即使功能全部授予）
    _switch_to(client, "pytest-admin-token")
    all_keys = [item["key"] for item in permission_service.FEATURES]
    client.put(
        f"/api/v1/team/{operator_id}/permissions",
        json={"mode": "custom", "features": all_keys},
    )
    _switch_to(client, token)
    resp = client.put("/api/v1/team/permission-defaults", json={"features": []})
    assert resp.status_code == 403
    assert "仅管理员" in resp.json()["detail"]
    resp = client.put(
        f"/api/v1/team/{operator_id}/permissions",
        json={"mode": "custom", "features": []},
    )
    assert resp.status_code == 403
    assert "仅管理员" in resp.json()["detail"]
    resp = client.put("/api/v1/settings/workflow-policy", json={})
    assert resp.status_code == 403
    assert "仅管理员" in resp.json()["detail"]

    # 管理员账号固定拥有全部功能，不能被单独配置
    _switch_to(client, "pytest-admin-token")
    resp = client.put(
        f"/api/v1/team/{admin_member_id}/permissions",
        json={"mode": "custom", "features": []},
    )
    assert resp.status_code == 400
    assert "管理员固定拥有全部权限" in resp.json()["detail"]
    me = client.get("/api/v1/auth/me").json()
    assert me["is_admin"] is True
    assert me["permission_mode"] == "admin"
    assert set(me["permissions"]) == set(all_keys)
    team = client.get("/api/v1/team").json()
    admin_row = next(m for m in team["members"] if m["id"] == admin_member_id)
    assert admin_row["permission_mode"] == "admin"
    assert set(admin_row["permissions_effective"]) == set(all_keys)


def test_required_feature_mapping() -> None:
    assert permission_service.required_feature("GET", "/api/v1/assets") is None
    assert permission_service.required_feature("POST", "/api/v1/ai/chat") is None
    assert permission_service.required_feature("POST", "/api/v1/auth/logout") is None
    assert permission_service.required_feature("POST", "/api/v1/auth/change-password") is None
    assert permission_service.required_feature("POST", "/api/v1/assets") == "asset_create"
    assert permission_service.required_feature("PATCH", "/api/v1/assets/12") == "asset_edit"
    assert permission_service.required_feature("DELETE", "/api/v1/assets/12") == "asset_delete"
    assert permission_service.required_feature("POST", "/api/v1/assets/12/documents") == "asset_edit"
    assert permission_service.required_feature("POST", "/api/v1/assets/import/preview") == "asset_import"
    assert permission_service.required_feature("POST", "/api/v1/assets/export") == "asset_export"
    assert permission_service.required_feature("POST", "/api/v1/assets/export-selection") == "asset_export"
    assert permission_service.required_feature("POST", "/api/v1/assets/12/transitions") == "workflow_ops"
    assert permission_service.required_feature("POST", "/api/v1/assets/batch-transition") == "workflow_ops"
    assert permission_service.required_feature("POST", "/api/v1/assets/12/overdue-handle") == "workflow_ops"
    assert permission_service.required_feature("POST", "/api/v1/assets/12/progress-events") == "progress_map"
    assert permission_service.required_feature("DELETE", "/api/v1/assets/12/progress-events/3") == "progress_map"
    assert permission_service.required_feature("POST", "/api/v1/deadlines") == "deadline_manage"
    assert permission_service.required_feature("POST", "/api/v1/todos/3/decision") == "todo_manage"
    assert permission_service.required_feature("PUT", "/api/v1/team/2/permissions") == permission_service.ADMIN_ONLY
    assert permission_service.required_feature("PUT", "/api/v1/settings/workflow-policy") == permission_service.ADMIN_ONLY
    assert permission_service.required_feature("POST", "/api/v1/backup") == permission_service.ADMIN_ONLY
    assert permission_service.denied_message("asset_edit", "operator") == "当前账号未开放「编辑案件」功能，请联系管理员配置"
    assert permission_service.denied_message("asset_edit", "viewer") == "只读用户仅可查看和导出数据，不能执行该操作"
    assert permission_service.denied_message(permission_service.ADMIN_ONLY, "operator") == "该操作仅管理员可执行"


def test_three_account_types_catalog(client: TestClient) -> None:
    team = client.get("/api/v1/team").json()
    assert [item["key"] for item in team["permission_account_types"]] == [
        "admin", "operator", "viewer"
    ]
    assert "roles" not in team
    assert all("roles" not in m for m in team["members"])
    assert len(team["permission_page_catalog"]) >= 10
    assert len(team["permission_case_field_catalog"]) >= 20
    assert team["permission_viewer_default_policy"]["features"] == ["asset_export"]
    assert "team" not in team["permission_viewer_default_policy"]["pages"]

    # 不允许把可访问页面清空为 0，避免成员登录后无可用入口
    resp = client.put(
        "/api/v1/team/permission-defaults",
        json={"pages": []},
    )
    assert resp.status_code == 400
    assert "至少保留一个可访问页面" in resp.json()["detail"]


def test_granular_page_feature_and_case_field_policy(client: TestClient) -> None:
    """管理员可为指定成员分别指定页面、功能、案件字段可见性、脱敏与列表条数。"""
    _switch_to(client, "pytest-admin-token")
    created = client.post(
        "/api/v1/assets",
        json={
            "name": "细粒度权限测试案件",
            "case_no": "DL-2026-0001",
            "owner": "陈思远",
            "note": "内部机密备注",
            "application_no": "202610123456.7",
        },
    )
    assert created.status_code == 201
    asset_id = created.json()["id"]

    operator_id, token = _make_member("operator_granular", display_name="细粒度操作员")
    resp = client.put(
        f"/api/v1/team/{operator_id}/permissions",
        json={
            "mode": "custom",
            "policy": {
                "pages": ["dashboard", "assets", "deadlines"],
                "features": ["asset_export", "deadline_manage"],
                "case_fields": ["name", "case_no", "owner", "fee_amount", "application_no"],
                "case_masked_fields": ["owner", "fee_amount", "application_no"],
                "case_list_limit": 10,
            },
        },
    )
    assert resp.status_code == 200, resp.text
    policy = resp.json()["policy"]
    assert policy["pages"] == ["dashboard", "assets", "deadlines"]
    assert policy["case_list_limit"] == 10

    _switch_to(client, token)
    me = client.get("/api/v1/auth/me").json()
    assert me["pages"] == ["dashboard", "assets", "deadlines"]
    assert me["case_fields"] == ["name", "case_no", "owner", "fee_amount", "application_no"]
    assert me["case_list_limit"] == 10

    # 页面级拦截：未开放的页面 GET 返回 403 并给出页面名称
    resp = client.get("/api/v1/fees")
    assert resp.status_code == 403
    assert "费用管理" in resp.json()["detail"]
    assert client.get("/api/v1/todos").status_code == 403
    assert client.get("/api/v1/activities").status_code == 403
    assert client.get("/api/v1/assets").status_code == 200
    assert client.get("/api/v1/deadlines").status_code == 200

    # 功能级拦截：未开放编辑案件
    assert client.patch(f"/api/v1/assets/{asset_id}", json={"name": "无权修改"}).status_code == 403

    # 字段级可见性与内容脱敏
    listed = client.get("/api/v1/assets").json()
    assert listed["case_list_limit"] == 10
    assert listed["total"] <= 10
    item = next(i for i in listed["items"] if i["id"] == asset_id)
    assert item["name"] == "细粒度权限测试案件"
    assert "note" not in item
    assert "agency" not in item
    assert item["owner"] == "陈**"
    assert item["application_no"].startswith("20") and "****" in item["application_no"]

    detail = client.get(f"/api/v1/assets/{asset_id}").json()
    assert "note" not in detail
    assert detail["owner"] == "陈**"
    # 导出字段同样受可见字段限制
    export_resp = client.post(
        "/api/v1/assets/export-selection",
        json={"ids": [asset_id], "fields": ["name", "note", "owner", "case_no"]},
    )
    assert export_resp.status_code == 200
    import io
    from openpyxl import load_workbook
    wb = load_workbook(io.BytesIO(export_resp.content))
    headers = [cell.value for cell in wb.active[1]]
    assert "备注" not in headers
    assert "专利名称" in headers


def test_required_page_mapping_and_masking() -> None:
    assert permission_service.required_page("GET", "/api/v1/assets") == "assets"
    assert permission_service.required_page("GET", "/api/v1/assets/12/transitions") == "asset_flow"
    assert permission_service.required_page("GET", "/api/v1/todos") == "todos"
    assert permission_service.required_page("GET", "/api/v1/notify/channels") == "settings"
    assert permission_service.required_page("GET", "/api/v1/notify/policy") == "settings"
    assert permission_service.required_page("GET", "/api/v1/auth/me") is None
    assert permission_service.required_page("POST", "/api/v1/assets") is None
    assert permission_service.mask_case_value("fee_amount", 1200) == "***"
    assert permission_service.mask_case_value("owner", "陈思远") == "陈**"
    assert permission_service.mask_case_value("case_no", "DL-2026-0001") == "DL****01"
    assert permission_service.denied_message(page="fees") == "当前账号未开放「费用管理」页面访问权限，请联系管理员配置"
