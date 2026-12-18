"""AI 助手会话列表：重命名、置顶、分组与删除。"""

import time

from fastapi.testclient import TestClient


def _create(client: TestClient, title: str, group: str = "") -> dict:
    response = client.post(
        "/api/v1/ai/conversations", json={"title": title, "group": group}
    )
    assert response.status_code == 201, response.text
    return response.json()


def test_conversation_rename_group_and_pin(client: TestClient) -> None:
    conversation = _create(client, "原始标题")
    assert conversation["group"] == ""
    assert conversation["pinned"] is False

    updated = client.patch(
        f"/api/v1/ai/conversations/{conversation['id']}",
        json={"title": "整理环境配置", "group": "工作", "pinned": True},
    )
    assert updated.status_code == 200, updated.text
    data = updated.json()
    assert data["title"] == "整理环境配置"
    assert data["group"] == "工作"
    assert data["pinned"] is True

    listed = client.get("/api/v1/ai/conversations").json()
    assert "工作" in listed["groups"]
    item = next(item for item in listed["items"] if item["id"] == conversation["id"])
    assert item["title"] == "整理环境配置"
    assert item["group"] == "工作"
    assert item["pinned"] is True

    # 移到另一个分组 / 取消置顶
    moved = client.patch(
        f"/api/v1/ai/conversations/{conversation['id']}",
        json={"group": "学习", "pinned": False},
    )
    assert moved.status_code == 200
    assert moved.json()["group"] == "学习"
    assert moved.json()["pinned"] is False
    listed = client.get("/api/v1/ai/conversations").json()
    assert "工作" not in listed["groups"]
    assert "学习" in listed["groups"]


def test_pinned_conversations_sorted_first(client: TestClient) -> None:
    first = _create(client, "普通会话")
    second = _create(client, "置顶会话")
    time.sleep(0.01)
    pinned = client.patch(
        f"/api/v1/ai/conversations/{second['id']}", json={"pinned": True}
    )
    assert pinned.status_code == 200

    items = client.get("/api/v1/ai/conversations").json()["items"]
    ids = [item["id"] for item in items]
    assert ids.index(second["id"]) < ids.index(first["id"])


def test_conversation_update_validation(client: TestClient) -> None:
    conversation = _create(client, "校验测试")
    blank = client.patch(
        f"/api/v1/ai/conversations/{conversation['id']}", json={"title": "   "}
    )
    assert blank.status_code == 422
    missing = client.patch("/api/v1/ai/conversations/999999", json={"title": "x"})
    assert missing.status_code == 404
