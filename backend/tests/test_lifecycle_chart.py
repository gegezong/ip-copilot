"""生命周期分布图配置（分组口径 / 名称 / 颜色 / 显示开关）回归测试。"""

from fastapi.testclient import TestClient


def _new_asset(client: TestClient, name: str) -> int:
    resp = client.post(
        "/api/v1/assets",
        json={"name": name, "ip_type": "发明专利", "owner": "测试负责人"},
    )
    assert resp.status_code == 201, resp.text
    return resp.json()["id"]


def _advance(client: TestClient, asset_id: int, times: int) -> None:
    for _ in range(times):
        resp = client.post(f"/api/v1/assets/{asset_id}/transitions", json={"action": "advance"})
        assert resp.status_code in (200, 201), resp.text


def _config(client: TestClient) -> dict:
    resp = client.get("/api/v1/settings/lifecycle-chart")
    assert resp.status_code == 200
    return resp.json()


def test_lifecycle_chart_defaults(client: TestClient) -> None:
    """默认配置：三个进行中分组 + 三个归档终态，且随概览返回颜色与阶段说明。"""
    config = _config(client)
    groups = {g["name"]: g for g in config["groups"]}
    assert list(groups) == ["内部处理", "提交跟进", "官方审查"]
    assert groups["内部处理"]["stages"] == ["草稿", "撰写中", "审核中", "待提交", "待答复"]
    assert groups["提交跟进"]["stages"] == ["提交跟进"]
    assert groups["官方审查"]["stages"] == ["已受理"]
    assert [c["name"] for c in config["closed"]] == ["已授权", "已驳回", "已失效"]

    settings = client.get("/api/v1/settings").json()
    assert settings["lifecycle_chart"]["groups"][0]["color"] == "#c9a45c"

    _new_asset(client, "默认配置案件")
    dist = client.get("/api/v1/dashboard/overview").json()["status_distribution"]
    internal = next(item for item in dist if item["name"] == "内部处理")
    assert internal["color"] == "#c9a45c"
    assert internal["hint"] == "草稿、撰写中、审核中、待提交、待答复"


def test_update_grouping_moves_stage(client: TestClient) -> None:
    """把「待答复」从内部处理移到官方审查后，概览按新口径统计并展示新颜色。"""
    asset_id = _new_asset(client, "待答复案件")
    _advance(client, asset_id, 5)  # 撰写中→审核中→待提交→提交跟进→已受理→待答复

    config = _config(client)
    for group in config["groups"]:
        if group["name"] == "内部处理":
            group["stages"] = [s for s in group["stages"] if s != "待答复"]
            group["color"] = "#aa8844"
        elif group["name"] == "官方审查":
            group["stages"] = ["已受理", "待答复"]
            group["color"] = "#335577"
    resp = client.put("/api/v1/settings/lifecycle-chart", json=config)
    assert resp.status_code == 200, resp.text
    saved = resp.json()
    official = next(g for g in saved["groups"] if g["name"] == "官方审查")
    assert official["stages"] == ["已受理", "待答复"]
    assert official["color"] == "#335577"

    dist = client.get("/api/v1/dashboard/overview").json()["status_distribution"]
    values = {item["name"]: item for item in dist}
    assert "内部处理" not in values  # 已无案件，故不显示
    official_item = values["官方审查"]
    assert official_item["value"] == 1
    assert official_item["hint"] == "已受理、待答复"
    assert official_item["color"] == "#335577"


def test_rename_and_hide_blocks(client: TestClient) -> None:
    """重命名分组、隐藏分组与归档终态后，概览只返回仍显示的版块。"""
    _new_asset(client, "撰写中案件")  # 内部处理
    follow_id = _new_asset(client, "提交跟进案件")
    _advance(client, follow_id, 3)

    config = _config(client)
    for group in config["groups"]:
        if group["name"] == "内部处理":
            group["name"] = "团队内部"
        elif group["name"] == "提交跟进":
            group["visible"] = False
    for item in config["closed"]:
        if item["name"] == "已授权":
            item["visible"] = False
    resp = client.put("/api/v1/settings/lifecycle-chart", json=config)
    assert resp.status_code == 200, resp.text

    overview = client.get("/api/v1/dashboard/overview").json()
    dist = overview["status_distribution"]
    names = [item["name"] for item in dist]
    assert names == ["团队内部"]
    # 被隐藏的分组不再展示，但件数不会串到「其他进行中」
    assert "其他进行中" not in names
    assert dist[0]["value"] == 1
    assert dist[0]["hint"] == "草稿、撰写中、审核中、待提交、待答复"


def test_unassigned_stage_falls_back_to_other(client: TestClient) -> None:
    """把某阶段从所有分组里移除后，其案件进入「其他进行中」兜底块。"""
    _new_asset(client, "撰写中案件")  # 新建案件默认停在「撰写中」
    config = _config(client)
    for group in config["groups"]:
        group["stages"] = [s for s in group["stages"] if s != "撰写中"]
    assert client.put("/api/v1/settings/lifecycle-chart", json=config).status_code == 200

    dist = client.get("/api/v1/dashboard/overview").json()["status_distribution"]
    other = next(item for item in dist if item["name"] == "其他进行中")
    assert other["value"] == 1
    assert other["hint"] == "撰写中"


def test_lifecycle_chart_validation(client: TestClient) -> None:
    """非法配置返回 409：阶段重复归组、名称为空、颜色非法、全部隐藏。"""
    base = _config(client)

    duplicate = _config(client)
    for group in duplicate["groups"]:
        if group["name"] == "提交跟进":
            group["stages"] = ["撰写中"]
    resp = client.put("/api/v1/settings/lifecycle-chart", json=duplicate)
    assert resp.status_code == 409
    assert "同时归入" in resp.json()["detail"]

    blank = _config(client)
    blank["groups"][0]["name"] = "  "
    resp = client.put("/api/v1/settings/lifecycle-chart", json=blank)
    assert resp.status_code == 409

    bad_color = _config(client)
    bad_color["groups"][0]["color"] = "orange"
    resp = client.put("/api/v1/settings/lifecycle-chart", json=bad_color)
    assert resp.status_code == 409
    assert "颜色格式" in resp.json()["detail"]

    closed_stage = _config(client)
    closed_stage["groups"][0]["stages"] = ["已授权"]
    resp = client.put("/api/v1/settings/lifecycle-chart", json=closed_stage)
    assert resp.status_code == 409

    all_hidden = _config(client)
    for group in all_hidden["groups"]:
        group["visible"] = False
    for item in all_hidden["closed"]:
        item["visible"] = False
    resp = client.put("/api/v1/settings/lifecycle-chart", json=all_hidden)
    assert resp.status_code == 409

    # 非法操作均未落库，配置仍为默认值
    assert _config(client) == base
