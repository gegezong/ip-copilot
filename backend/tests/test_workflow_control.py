"""专利管理员：完整案件字段、工作流规则与状态流转。"""

from fastapi.testclient import TestClient


def _create(client: TestClient, **kwargs) -> int:
    payload = {"name": "测试案件", "ip_type": "发明专利", "stage": "撰写中"}
    payload.update(kwargs)
    response = client.post("/api/v1/assets", json=payload)
    assert response.status_code == 201, response.text
    return response.json()["id"]


def test_inventors_separators_normalized_to_spaces(client: TestClient) -> None:
    # 创建时把顿号/逗号/多余空格统一规范为单空格分隔
    asset_id = _create(
        client, name="规范案件", inventors="钱学铭、魏璐瑶，陶尧定 ; 刘玉民  余乐"
    )
    detail = client.get(f"/api/v1/assets/{asset_id}").json()
    assert detail["inventors"] == "钱学铭 魏璐瑶 陶尧定 刘玉民 余乐"
    assert detail["first_inventor"] == "钱学铭"

    # 更新时同样规范化；第一发明人是独立字段，不随发明人串自动重算
    updated = client.patch(
        f"/api/v1/assets/{asset_id}", json={"inventors": "齐红勇,肖娜娜"}
    )
    assert updated.status_code == 200
    detail = client.get(f"/api/v1/assets/{asset_id}").json()
    assert detail["inventors"] == "齐红勇 肖娜娜"
    assert detail["first_inventor"] == "钱学铭"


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
        legal_status="未提交",
    )
    detail = client.get(f"/api/v1/assets/{asset_id}").json()
    assert detail["applicant"] == "某某科技有限公司"
    assert detail["first_inventor"] == "陈思远"
    # 发明人分隔符统一规范为空格
    assert detail["inventors"] == "陈思远 林悦"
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
    assert policy["require_note"] is False
    # 法律状态与阶段解耦：映射只是推进时的「建议值」
    assert policy["stage_status_map"]["已授权"] == "授权"

    # 映射到字典外的法律状态 → 409
    policy["stage_status_map"]["已授权"] = "不存在的状态"
    assert client.put("/api/v1/settings/workflow-policy", json=policy).status_code == 409

    policy = client.get("/api/v1/settings").json()["workflow_policy"]
    # 当前操作员只是默认身份，可以不在管理员名单内（权限由登录角色决定）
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
    policy["require_note"] = True
    assert client.put("/api/v1/settings/workflow-policy", json=policy).status_code == 200

    asset_id = _create(client, name="权限案件")

    # 权限由登录角色在中间件把关；operator 只是留痕字段，不参与鉴权
    missing_note = client.post(
        f"/api/v1/assets/{asset_id}/transitions",
        json={"action": "advance", "operator": "路人甲"},
    )
    assert missing_note.status_code == 409
    assert "说明" in missing_note.json()["detail"]

    allowed = client.post(
        f"/api/v1/assets/{asset_id}/transitions",
        json={"action": "advance", "operator": "路人甲", "note": "已复核"},
    )
    assert allowed.status_code == 201
    assert allowed.json()["stage"] == "审核中"
    assert allowed.json()["transitions"][0]["operator"] == "路人甲"


def test_close_reopen_and_status_sync(client: TestClient) -> None:
    asset_id = _create(client, name="归档案件")

    closed = client.post(
        f"/api/v1/assets/{asset_id}/transitions",
        json={"action": "close", "target": "已授权", "operator": "管理员"},
    )
    assert closed.status_code == 201, closed.text
    assert closed.json()["stage"] == "已授权"
    assert closed.json()["legal_status"] == "授权"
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
    assert reopened.json()["legal_status"] == "未提交"


def test_manual_legal_status_change_independent(client: TestClient) -> None:
    """法律状态与阶段解耦：set_status 可单独修改法律状态，阶段保持不变。"""
    asset_id = _create(client, name="人工指定法律状态")
    response = client.post(
        f"/api/v1/assets/{asset_id}/transitions",
        json={"action": "set_status", "legal_status": "公开", "operator": "管理员"},
    )
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["stage"] == "撰写中"  # 阶段未被改动
    assert body["legal_status"] == "公开"
    assert body["transitions"][0]["from_status"] == "未提交"
    assert body["transitions"][0]["to_status"] == "公开"

    # 非法法律状态被拒绝
    bad = client.post(
        f"/api/v1/assets/{asset_id}/transitions",
        json={"action": "set_status", "legal_status": "不存在的状态"},
    )
    assert bad.status_code == 409

    # 推进时可显式指定法律状态，覆盖阶段建议值
    moved = client.post(
        f"/api/v1/assets/{asset_id}/transitions",
        json={"action": "advance", "legal_status": "申请中", "operator": "管理员"},
    )
    assert moved.status_code == 201, moved.text
    assert moved.json()["stage"] == "审核中"
    assert moved.json()["legal_status"] == "申请中"


def test_stage_drives_legal_status_and_batch_transition(client: TestClient) -> None:
    first = _create(client, name="批量案件一")
    second = _create(client, name="批量案件二")

    # 法律状态不再人工指定：推进到「提交跟进」即自动推导为「申请中」
    moved = client.post(
        f"/api/v1/assets/{first}/transitions",
        json={"action": "set_stage", "target": "提交跟进", "operator": "管理员"},
    )
    assert moved.status_code == 201, moved.text
    assert moved.json()["stage"] == "提交跟进"
    assert moved.json()["legal_status"] == "申请中"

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
        json={"name": "改名后", "stage": "已授权", "legal_status": "公开"},
    )
    assert updated.status_code == 200
    assert updated.json()["name"] == "改名后"
    # 阶段仍不可由通用编辑接口修改，必须走流转控制台
    assert updated.json()["stage"] == "撰写中"
    # 法律状态已与阶段解耦：编辑表单可直接修改（需为合法字典值），服务层留痕
    assert updated.json()["legal_status"] == "公开"
    activities = client.get(
        "/api/v1/activities", params={"asset_id": asset_id}
    ).json()["items"]
    assert any("法律状态" in (a.get("detail") or "") for a in activities)

    # 非法法律状态在编辑接口同样被拒绝
    bad = client.patch(
        f"/api/v1/assets/{asset_id}", json={"legal_status": "不存在的状态"}
    )
    assert bad.status_code == 400


def test_transition_missing_asset(client: TestClient) -> None:
    response = client.post(
        "/api/v1/assets/999999/transitions",
        json={"action": "advance", "operator": "管理员"},
    )
    assert response.status_code == 404


def _pending_reviews(client: TestClient) -> list[dict]:
    response = client.get("/api/v1/reviews", params={"status": "待复核"})
    assert response.status_code == 200
    return response.json()["items"]


def test_review_dispatched_when_entering_review_stage(client: TestClient) -> None:
    asset_id = _create(client, name="派发案件")
    assert _pending_reviews(client) == []

    advanced = client.post(
        f"/api/v1/assets/{asset_id}/transitions",
        json={"action": "advance", "operator": "管理员"},
    )
    assert advanced.status_code == 201
    assert advanced.json()["stage"] == "审核中"

    pending = _pending_reviews(client)
    assert len(pending) == 1
    assert pending[0]["asset_id"] == asset_id
    assert pending[0]["stage"] == "审核中"
    assert pending[0]["checklist"]

    # 再次进入审核阶段不重复派发同一阶段的复核。
    # 新规则引擎下不同阶段各有复核模板：advance 到「待提交」会新增一条提交材料复核，
    # 但 back 回「审核中」时按幂等键不会重复生成说明书复核。
    client.post(
        f"/api/v1/assets/{asset_id}/transitions",
        json={"action": "advance", "operator": "管理员"},
    )
    client.post(
        f"/api/v1/assets/{asset_id}/transitions",
        json={"action": "back", "operator": "管理员"},
    )
    final_pending = _pending_reviews(client)
    audit_reviews = [item for item in final_pending if "说明书与权利要求" in item["title"]]
    assert len(audit_reviews) == 1


def test_review_dispatched_on_create_and_after_decision(client: TestClient) -> None:
    # 直接以「待提交」建案：同样自动派发
    asset_id = _create(client, name="待提交案件", stage="待提交")
    pending = _pending_reviews(client)
    assert len(pending) == 1
    assert pending[0]["stage"] == "待提交"

    decided = client.post(
        f"/api/v1/reviews/{pending[0]['id']}/decision",
        json={"decision": "退回修改", "note": "材料不齐"},
    )
    assert decided.status_code == 200
    assert _pending_reviews(client) == []

    # 事项处理完毕后重新进入待复核阶段：派发新的事项
    client.post(
        f"/api/v1/assets/{asset_id}/transitions",
        json={"action": "back", "operator": "管理员"},
    )
    client.post(
        f"/api/v1/assets/{asset_id}/transitions",
        json={"action": "advance", "operator": "管理员"},
    )
    assert len(_pending_reviews(client)) == 1
