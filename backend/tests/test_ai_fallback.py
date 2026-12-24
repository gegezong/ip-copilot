"""AI 主模型失败时自动切换备选模型，以及导出分析的本地兜底。"""

import asyncio

from fastapi import HTTPException

from app.services import ai_service, export_service


def test_complete_switches_to_next_available_model(monkeypatch) -> None:
    specs = [
        ai_service.ModelSpec(model="primary"),
        ai_service.ModelSpec(model="backup"),
    ]
    monkeypatch.setattr(ai_service, "_fallback_candidates", lambda model=None: specs)
    calls: list[str] = []

    async def fake_call_spec(messages, max_tokens, spec):
        calls.append(spec.model)
        if spec.model == "primary":
            raise HTTPException(status_code=502, detail="模型服务返回 429：余额不足")
        return "分析完成"

    monkeypatch.setattr(ai_service, "_call_spec", fake_call_spec)

    content, used = asyncio.run(
        ai_service.complete_with_fallback([{"role": "user", "content": "hi"}])
    )

    assert content == "分析完成"
    assert used.model == "backup"
    assert calls == ["primary", "backup"]


def test_complete_with_fallback_raises_when_all_models_fail(monkeypatch) -> None:
    specs = [ai_service.ModelSpec(model="a"), ai_service.ModelSpec(model="b")]
    monkeypatch.setattr(ai_service, "_fallback_candidates", lambda model=None: specs)

    async def fake_call_spec(messages, max_tokens, spec):
        raise HTTPException(status_code=502, detail=f"{spec.model} 失败")

    monkeypatch.setattr(ai_service, "_call_spec", fake_call_spec)

    try:
        asyncio.run(ai_service.complete([{"role": "user", "content": "hi"}]))
    except HTTPException as exc:
        assert exc.status_code == 502
        assert "全部 2 个 AI 模型均不可用" in exc.detail
    else:
        raise AssertionError("应抛出 HTTPException")


def test_generate_analysis_falls_back_to_local_rules(monkeypatch) -> None:
    stats = {
        "type": [("发明专利", 8), ("外观设计", 2)],
        "stage": [("撰写中", 5), ("已授权", 4), ("审核中", 1)],
        "company": [("达利", 9), ("其他", 1)],
        "year": [("2025", 5), ("2026", 5)],
    }
    monkeypatch.setattr(export_service, "_collect_rows", lambda session, payload: [{}] * 10)
    monkeypatch.setattr(export_service, "_build_stats", lambda rows: stats)

    async def fail(*args, **kwargs):
        raise HTTPException(status_code=502, detail="全部模型均不可用")

    monkeypatch.setattr(ai_service, "complete_with_fallback", fail)

    analysis = asyncio.run(
        export_service.generate_analysis(None, type("Payload", (), {"ai_prompt": ""})())
    )
    assert analysis is not None
    assert analysis["model"] == "本地规则"
    assert "10 件案件" in analysis["summary"]
    assert analysis["insights"]
    assert analysis["plan"]
    assert len(analysis["charts"]) == 2
