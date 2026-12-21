"""自然语言转筛选条件：agnes 模型解析、白名单净化与本地规则兜底。"""

from fastapi.testclient import TestClient

from app.services import ai_service, view_filter_ai

FIELDS = [
    {"value": "name", "label": "案件名称", "kind": "text"},
    {"value": "ip_type", "label": "申请类型", "kind": "text", "options": ["发明专利", "实用新型", "外观设计"]},
    {"value": "stage", "label": "案件阶段", "kind": "text", "options": ["撰写中", "审核中"]},
    {"value": "filed_on", "label": "申请日期", "kind": "date"},
]
OPTIONS = {"ip_type": ["发明专利", "实用新型", "外观设计"]}


def test_local_parse_conditions() -> None:
    res = view_filter_ai.local_parse("申请类型是发明专利 并且 案件名称包含 面料", FIELDS, OPTIONS)
    assert res["logic"] == "and"
    assert {"field": "ip_type", "op": "eq", "value": "发明专利"} in res["conditions"]
    assert {"field": "name", "op": "contains", "value": "面料"} in res["conditions"]

    res = view_filter_ai.local_parse("过去30天内", FIELDS, OPTIONS)
    assert res["conditions"] == [{"field": "filed_on", "op": "eq", "value": "preset:last_30_days"}]

    res = view_filter_ai.local_parse("申请类型是发明专利或实用新型", FIELDS, OPTIONS)
    assert res["logic"] == "or"

    # 今天/明天/昨天与具体日期语义重复，不再生成日期预设
    res = view_filter_ai.local_parse("今天申请的发明专利", FIELDS, OPTIONS)
    assert "filed_on" not in [c["field"] for c in res["conditions"]]
    assert "preset:today" not in view_filter_ai.DATE_PRESET_KEYS


def test_local_parse_fee_fields_and_multi_options() -> None:
    fee_fields = [
        {"value": "date", "label": "缴费日期", "kind": "date"},
        {"value": "name", "label": "费用项目", "kind": "text", "options": ["专利年费", "软著登记费"]},
        {"value": "department", "label": "归属部门", "kind": "text", "options": ["产品部", "研发部"]},
        {"value": "status", "label": "状态", "kind": "text", "options": ["待缴费", "已缴费", "已逾期"]},
    ]
    fee_options = {
        "name": ["专利年费", "软著登记费"],
        "department": ["产品部", "研发部"],
        "status": ["待缴费", "已缴费", "已逾期"],
    }
    res = view_filter_ai.local_parse("产品部待缴费的专利年费", fee_fields, fee_options)
    assert {"field": "department", "op": "eq", "value": "产品部"} in res["conditions"]
    assert {"field": "status", "op": "eq", "value": "待缴费"} in res["conditions"]
    assert {"field": "name", "op": "eq", "value": "专利年费"} in res["conditions"]

    res = view_filter_ai.local_parse("上个月缴费的费用", fee_fields, fee_options)
    assert {"field": "date", "op": "eq", "value": "preset:last_month"} in res["conditions"]

    # 口语简称「阶段」也能匹配「案件阶段」
    wf_fields = [
        {"value": "__wf_stage", "label": "案件阶段", "kind": "text", "options": ["撰写中", "待答复"]},
        {"value": "ip_type", "label": "申请类型", "kind": "text", "options": ["发明专利", "实用新型"]},
    ]
    res = view_filter_ai.local_parse("阶段是待答复的发明专利", wf_fields, {})
    assert {"field": "__wf_stage", "op": "eq", "value": "待答复"} in res["conditions"]
    assert {"field": "ip_type", "op": "eq", "value": "发明专利"} in res["conditions"]


def test_parse_filter_uses_agnes_model(client: TestClient, monkeypatch) -> None:
    called: dict = {}

    async def fake_complete(messages, max_tokens=8000, model=None):
        called["model"] = model
        return (
            '```json\n{"logic":"and","conditions":['
            '{"field":"ip_type","op":"eq","value":"发明专利"},'
            '{"field":"filed_on","op":"eq","value":"preset:last_30_days"},'
            '{"field":"password","op":"eq","value":"bad"}]}\n```'
        )

    monkeypatch.setattr(ai_service, "complete", fake_complete)
    resp = client.post(
        "/api/v1/ai/parse-filter",
        json={"text": "发明专利，过去30天内", "fields": FIELDS, "value_options": OPTIONS},
    )
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert called["model"] == "agnes-3.0-flash"
    assert data["mode"] == "大模型"
    assert data["model"] == "agnes-3.0-flash"
    assert data["conditions"] == [
        {"field": "ip_type", "op": "eq", "value": "发明专利"},
        {"field": "filed_on", "op": "eq", "value": "preset:last_30_days"},
    ]


def test_parse_filter_falls_back_to_local_rules(client: TestClient, monkeypatch) -> None:
    async def broken_complete(*args, **kwargs):
        raise RuntimeError("模型不可用")

    monkeypatch.setattr(ai_service, "complete", broken_complete)
    resp = client.post(
        "/api/v1/ai/parse-filter",
        json={"text": "案件阶段是撰写中", "fields": FIELDS, "value_options": OPTIONS},
    )
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["mode"] == "本地规则"
    assert {"field": "stage", "op": "eq", "value": "撰写中"} in data["conditions"]
