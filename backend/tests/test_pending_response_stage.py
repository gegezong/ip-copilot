"""「待答复」阶段回归测试：字典、状态映射、流转、待办与生命周期展示。"""

from fastapi.testclient import TestClient


def test_pending_response_stage_config(client: TestClient) -> None:
    """阶段字典与工作状态里都包含「待答复」，建议法律状态为官方口径「实质审查」。"""
    settings = client.get("/api/v1/settings").json()
    names = [item["name"] for item in settings["dicts"]["stage"]]
    assert "待答复" in names
    assert names.index("待答复") == names.index("已受理") + 1
    assert settings["workflow_policy"]["stage_status_map"]["待答复"] == "实质审查"


def test_overview_lifecycle_phases(client: TestClient) -> None:
    """生命周期饼图把「进行中」按内部处理/提交跟进/官方审查细分，三段与归档加总为全部资产。"""
    def new_asset(name: str) -> int:
        resp = client.post(
            "/api/v1/assets",
            json={"name": name, "ip_type": "发明专利", "owner": "测试负责人"},
        )
        assert resp.status_code == 201
        return resp.json()["id"]

    def advance(asset_id: int, times: int) -> None:
        for _ in range(times):
            client.post(
                f"/api/v1/assets/{asset_id}/transitions",
                json={"action": "advance"},
            )

    internal = new_asset("内部处理案件")  # 停留在撰写中
    submitted = new_asset("提交跟进案件")
    advance(submitted, 3)  # 撰写中→审核中→待提交→提交跟进
    official = new_asset("官方审查案件")
    advance(official, 4)  # →已受理

    overview = client.get("/api/v1/dashboard/overview").json()
    dist = overview["status_distribution"]
    values = {item["name"]: item["value"] for item in dist}
    assert values.get("内部处理", 0) >= 1
    assert values.get("提交跟进", 0) >= 1
    assert values.get("官方审查", 0) >= 1
    assert "进行中" not in values  # 旧的单一聚合口径已被细分取代
    assert sum(item["value"] for item in dist) == overview["total_assets"]
    # 三段悬浮文案 = 所含阶段名列表，供前端展示
    hints = {item["name"]: item.get("hint", "") for item in dist}
    assert "待答复" in hints.get("内部处理", "")
    assert hints.get("提交跟进") == "提交跟进"
    assert hints.get("官方审查") == "已受理"
    for phase in ("内部处理", "提交跟进", "官方审查"):
        assert hints.get(phase), f"{phase} 缺少阶段列表说明"


def test_transition_to_pending_response(client: TestClient) -> None:
    created = client.post(
        "/api/v1/assets",
        json={"name": "答复验证案件", "ip_type": "发明专利", "owner": "测试负责人"},
    )
    assert created.status_code == 201
    asset_id = created.json()["id"]

    # 推进：撰写中 -> 审核中 -> 待提交 -> 提交跟进 -> 已受理 -> 待答复
    for _ in range(5):
        resp = client.post(
            f"/api/v1/assets/{asset_id}/transitions",
            json={"action": "advance"},
        )
        assert resp.status_code in (200, 201), resp.text

    detail = client.get(f"/api/v1/assets/{asset_id}").json()
    assert detail["stage"] == "待答复"
    assert detail["legal_status"] == "实质审查"

    todos = client.get("/api/v1/todos", params={"asset_id": asset_id}).json()
    items = todos.get("items", todos) if isinstance(todos, dict) else todos
    titles = [t.get("title", "") for t in items]
    assert any("答复" in t for t in titles), f"未生成答复待办: {titles}"

    # 详情生命周期：待答复应落在主链「审查与答复」节点，且条件节点被触发
    flow = detail.get("stage_flow") or []
    current = [n for n in flow if n.get("state") == "当前环节"]
    assert current and current[0].get("name") == "审查与答复", current
    cond = detail.get("flow_condition") or {}
    assert cond.get("state") == "当前环节" and "答复" in cond.get("note", ""), cond
