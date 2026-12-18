from fastapi.testclient import TestClient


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

    # 自定义阶段会自动登记进阶段字典，模板可直接创建
    custom = client.post(
        "/api/v1/settings/templates",
        json={"name": "自定义流程", "description": "", "stages": ["不存在阶段"]},
    )
    assert custom.status_code == 201
    stage_names = [
        item["name"] for item in client.get("/api/v1/settings").json()["dicts"]["stage"]
    ]
    assert "不存在阶段" in stage_names

    # 模板内阶段重复仍然拒绝
    duplicated = client.post(
        "/api/v1/settings/templates",
        json={"name": "重复阶段", "description": "", "stages": ["撰写中", "撰写中"]},
    )
    assert duplicated.status_code == 409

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
    assert stage_names == ["草稿", "撰写中", "审核中", "待提交", "提交跟进", "待答复", "已授权"]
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
    payload = {
        "name": "新成员",
        "username": "new_member",
        "password": "Member#2026",
        "email": "new@example.com",
        "system_role": "viewer",
    }
    response = client.post("/api/v1/team", json=payload)
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["name"] == "新成员"
    assert body["username"] == "new_member"
    assert body["system_role"] == "viewer"

    # 同名或同账号重复 → 409
    duplicate = client.post(
        "/api/v1/team",
        json={**payload, "username": "another", "email": "another@example.com"},
    )
    assert duplicate.status_code == 409

    # 初始密码不足 8 位 → 422
    weak = client.post(
        "/api/v1/team",
        json={**payload, "name": "弱密码成员", "username": "weak_member", "password": "123"},
    )
    assert weak.status_code == 422

    team = client.get("/api/v1/team").json()
    assert any(member["name"] == "新成员" for member in team["members"])


def test_company_center_agency_defaults(client: TestClient) -> None:
    body = client.get("/api/v1/settings").json()
    assert [item["name"] for item in body["dicts"]["company"]] == ["达利", "达峪", "誉依"]
    assert [item["name"] for item in body["dicts"]["agency"]] == [
        "知见", "九洲", "杭诚", "华进知识产权", "中科专利商标",
    ]
    centers = body["dicts"]["center"]
    assert {item["name"]: item["parent_name"] for item in centers} == {
        "AT": "达利", "GB": "达利", "KN": "达利",
    }


def test_center_requires_valid_parent(client: TestClient) -> None:
    body = client.get("/api/v1/settings").json()
    centers = body["dicts"]["center"]
    centers[0]["parent_name"] = ""
    invalid = client.put("/api/v1/settings/dict/center", json={"items": centers})
    assert invalid.status_code == 409
    assert "一级公司" in invalid.json()["detail"]

    centers[0]["parent_name"] = "不存在的公司"
    invalid = client.put("/api/v1/settings/dict/center", json={"items": centers})
    assert invalid.status_code == 409

    centers[0]["parent_name"] = "达利"
    assert client.put("/api/v1/settings/dict/center", json={"items": centers}).status_code == 200


def test_rename_company_syncs_children(client: TestClient) -> None:
    body = client.get("/api/v1/settings").json()
    companies = body["dicts"]["company"]
    companies[0]["name"] = "达利集团"
    assert client.put("/api/v1/settings/dict/company", json={"items": companies}).status_code == 200

    centers = client.get("/api/v1/settings").json()["dicts"]["center"]
    assert all(item["parent_name"] == "达利集团" for item in centers)


def test_delete_company_with_children_rejected(client: TestClient) -> None:
    body = client.get("/api/v1/settings").json()
    companies = body["dicts"]["company"][1:]  # 删除「达利」
    response = client.put("/api/v1/settings/dict/company", json={"items": companies})
    assert response.status_code == 409
    assert "二级公司" in response.json()["detail"]


def test_asset_filter_options_follow_dict(client: TestClient) -> None:
    body = client.get("/api/v1/settings").json()
    companies = body["dicts"]["company"]
    companies.append({"name": "新设分公司", "enabled": True})
    assert client.put("/api/v1/settings/dict/company", json={"items": companies}).status_code == 200

    agencies = client.get("/api/v1/settings").json()["dicts"]["agency"]
    agencies.pop(0)
    assert client.put("/api/v1/settings/dict/agency", json={"items": agencies}).status_code == 200

    filters = client.get("/api/v1/assets").json()["filters"]
    assert "新设分公司" in filters["companies"]
    assert "知见" not in filters["agencies"]
    assert filters["agencies"] == [
        item["name"]
        for item in client.get("/api/v1/settings").json()["dicts"]["agency"]
        if item["enabled"]
    ]


def test_useful_links_defaults_and_update(client: TestClient) -> None:
    groups = client.get("/api/v1/settings").json()["useful_links"]
    assert [group["title"] for group in groups] == [
        "官方办理与查询", "专利检索与分析", "海外专利检索", "企业与辅助工具",
    ]
    assert groups[0]["links"][0]["name"] == "国家知识产权局"

    custom = [
        {
            "title": "我的工具",
            "subtitle": "自定义分组",
            "icon": "search",
            "tone": "blue",
            "links": [
                {"name": "示例站点", "desc": "悬浮说明", "url": "https://example.com/ip"},
                {"name": "内部系统", "desc": "", "url": "http://intranet.local"},
            ],
        }
    ]
    response = client.put("/api/v1/settings/useful-links", json={"groups": custom})
    assert response.status_code == 200
    stored = client.get("/api/v1/settings").json()["useful_links"]
    assert len(stored) == 1
    assert stored[0]["key"] == "group-1"
    assert stored[0]["links"] == custom[0]["links"]


def test_useful_links_validation(client: TestClient) -> None:
    base = {
        "title": "工具",
        "links": [{"name": "站点", "url": "javascript:alert(1)"}],
    }
    response = client.put("/api/v1/settings/useful-links", json={"groups": [base]})
    assert response.status_code == 409
    assert "网址无效" in response.json()["detail"]

    base["links"][0]["url"] = "https://example.com"
    base["links"].append({"name": "站点", "url": "https://example.org"})
    response = client.put("/api/v1/settings/useful-links", json={"groups": [base]})
    assert response.status_code == 409
    assert "重复" in response.json()["detail"]

    # 全部删除：清空分组是合法操作
    assert client.put("/api/v1/settings/useful-links", json={"groups": []}).status_code == 200
    assert client.get("/api/v1/settings").json()["useful_links"] == []


def test_useful_links_accepts_custom_hex_tone(client: TestClient) -> None:
    """色盘「更多颜色」保存的 #rrggbb 配色需被接受并规范为小写。"""
    group = {
        "title": "更多颜色",
        "tone": "#2C7488",
        "links": [{"name": "示例", "url": "https://example.com"}],
    }
    response = client.put("/api/v1/settings/useful-links", json={"groups": [group]})
    assert response.status_code == 200, response.text
    stored = client.get("/api/v1/settings").json()["useful_links"]
    assert stored[0]["tone"] == "#2c7488"

    group["tone"] = "not-a-color"
    response = client.put("/api/v1/settings/useful-links", json={"groups": [group]})
    assert response.status_code == 409
    assert "配色无效" in response.json()["detail"]
