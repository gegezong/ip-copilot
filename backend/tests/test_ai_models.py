"""AI 助手可切换模型：配置解析、切换传参与非法模型拦截。"""

from pydantic import SecretStr

from app.core.config import settings
from app.services import ai_service


def _set_models(monkeypatch, raw: str, default: str = "model-a") -> None:
    monkeypatch.setattr(settings, "ai_models", SecretStr(raw))
    monkeypatch.setattr(settings, "ai_model", default)
    monkeypatch.setattr(settings, "ai_base_url", "https://example.test/v1")
    monkeypatch.setattr(settings, "ai_api_key", SecretStr("test-key"))
    monkeypatch.setattr(settings, "ai_thinking", "low")


def test_model_options_support_comma_and_json(monkeypatch) -> None:
    _set_models(monkeypatch, "model-a, model-b")
    options = ai_service.model_options()
    assert [item.model for item in options] == ["model-a", "model-b"]
    assert options[1].resolved_base_url == "https://example.test/v1"
    assert options[1].resolved_thinking == "low"

    _set_models(
        monkeypatch,
        '[{"model":"model-a","label":"模型 A"},'
        '{"model":"model-b","label":"模型 B","thinking":"disabled",'
        '"base_url":"https://b.test/v1","api_key":"own-key"}]',
    )
    options = ai_service.model_options()
    assert [item.resolved_label for item in options] == ["模型 A", "模型 B"]
    assert options[1].resolved_base_url == "https://b.test/v1"
    assert options[1].resolved_thinking == "disabled"
    assert options[1].resolved_api_key == "own-key"

    # AI_MODEL 未列在 AI_MODELS 中时自动补到最前，保证默认模型始终可选
    _set_models(monkeypatch, "model-b,model-b", default="model-a")
    assert [item.model for item in ai_service.model_options()] == ["model-a", "model-b"]


def test_explicit_empty_thinking_disables_thinking_param(monkeypatch) -> None:
    _set_models(
        monkeypatch,
        '[{"model":"model-a","thinking":""},{"model":"model-b"}]',
    )
    options = ai_service.model_options()
    assert options[0].resolved_thinking == ""
    assert options[1].resolved_thinking == "low"


def test_ai_config_lists_switchable_models_without_secrets(client, monkeypatch) -> None:
    _set_models(
        monkeypatch,
        '[{"model":"model-a","label":"模型 A"},'
        '{"model":"model-b","label":"模型 B","api_key":"secret-b"}]',
    )
    monkeypatch.setattr(settings, "ai_api_key", SecretStr(""))
    response = client.get("/api/v1/ai/config")
    assert response.status_code == 200
    data = response.json()
    assert data["model"] == "model-a"
    assert data["configured"] is True
    assert data["models"] == [
        {"id": "model-a", "label": "模型 A", "configured": False},
        {"id": "model-b", "label": "模型 B", "configured": True},
    ]
    assert "secret-b" not in response.text
    assert "test-key" not in response.text


def test_send_message_uses_selected_model(client, monkeypatch) -> None:
    _set_models(
        monkeypatch,
        '[{"model":"model-a","label":"模型 A"},'
        '{"model":"model-b","label":"模型 B","thinking":"disabled",'
        '"base_url":"https://other.test/v1","api_key":"other-key"}]',
    )
    captured: dict = {}

    class FakeResponse:
        status_code = 200
        text = ""

        def json(self):
            return {"choices": [{"message": {"content": "收到，这是测试回答"}}]}

    class FakeClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

        async def post(self, url, headers=None, json=None):
            captured["url"] = url
            captured["headers"] = headers
            captured["payload"] = json
            return FakeResponse()

    monkeypatch.setattr(ai_service.httpx, "AsyncClient", FakeClient)
    conversation = client.post("/api/v1/ai/conversations", json={}).json()
    response = client.post(
        f"/api/v1/ai/conversations/{conversation['id']}/messages",
        json={"content": "你好", "model": "model-b"},
    )
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["mode"] == "大模型"
    assert data["model"] == "model-b"
    assert captured["payload"]["model"] == "model-b"
    assert captured["payload"]["thinking"] == {"type": "disabled"}
    assert captured["url"] == "https://other.test/v1/chat/completions"
    assert captured["headers"]["Authorization"] == "Bearer other-key"


def test_send_message_rejects_unconfigured_model(client, monkeypatch) -> None:
    _set_models(monkeypatch, "model-a,model-b")
    conversation = client.post("/api/v1/ai/conversations", json={}).json()
    response = client.post(
        f"/api/v1/ai/conversations/{conversation['id']}/messages",
        json={"content": "你好", "model": "not-configured"},
    )
    assert response.status_code == 400
    assert "AI_MODELS" in response.json()["detail"]
