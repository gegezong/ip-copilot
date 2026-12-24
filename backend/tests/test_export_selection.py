"""局部导出：仅导出勾选案件的纯 Excel 表格（无图表与 AI 分析）。"""

from io import BytesIO
from urllib.parse import unquote

from fastapi.testclient import TestClient
from openpyxl import load_workbook


def _create(client: TestClient, name: str) -> int:
    response = client.post(
        "/api/v1/assets",
        json={"name": name, "ip_type": "发明专利", "stage": "撰写中"},
    )
    assert response.status_code == 201, response.text
    return response.json()["id"]


def test_export_selection_returns_plain_xlsx(client: TestClient) -> None:
    first = _create(client, "局部导出甲")
    second = _create(client, "局部导出乙")
    _create(client, "不在导出范围内")

    response = client.post(
        "/api/v1/assets/export-selection",
        json={"ids": [first, second], "fields": ["name", "ip_type", "stage"]},
    )
    assert response.status_code == 200, response.text
    assert response.headers["content-type"].startswith(
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
    disposition = response.headers["content-disposition"]
    assert "局部导出" in unquote(disposition)

    wb = load_workbook(BytesIO(response.content))
    # 纯表格：只有数据表一个 sheet，不含可视化图表页
    assert wb.sheetnames == ["案件数据"]
    ws = wb["案件数据"]
    assert [cell.value for cell in ws[1]] == ["专利名称", "申请类型", "案件阶段"]
    names = {ws.cell(row=r, column=1).value for r in (2, 3)}
    assert names == {"局部导出甲", "局部导出乙"}
    assert ws.max_row == 3


def test_export_selection_defaults_to_all_fields_and_rejects_unknown_ids(
    client: TestClient,
) -> None:
    asset_id = _create(client, "局部导出全字段")

    response = client.post("/api/v1/assets/export-selection", json={"ids": [asset_id]})
    assert response.status_code == 200
    ws = load_workbook(BytesIO(response.content))["案件数据"]
    assert ws.max_column >= 20  # 字段为空时回退为目录全量

    missing = client.post(
        "/api/v1/assets/export-selection", json={"ids": [asset_id, 999999]}
    )
    assert missing.status_code == 200  # 存在的部分仍导出

    gone = client.post("/api/v1/assets/export-selection", json={"ids": [999999]})
    assert gone.status_code == 404

    empty = client.post("/api/v1/assets/export-selection", json={"ids": []})
    assert empty.status_code == 422


def test_export_accepts_blank_date_strings(client: TestClient) -> None:
    """未选日期时列表页会传空字符串，导出接口应等同「不限日期」而非 422。"""
    _create(client, "导出列表日期空值回归")

    payload = {
        "fields": ["name", "ip_type"],
        "search": "",
        "stage": "",
        "ip_type": "",
        "company": "",
        "center": "",
        "owner": "",
        "agency": "",
        "legal_status": "",
        "date_field": "",
        "date_from": "",
        "date_to": "",
        "use_ai": False,
        "ai_prompt": "",
    }
    response = client.post("/api/v1/assets/export", json=payload)
    assert response.status_code == 200, response.text
    assert response.headers["content-type"] == "application/zip"
    assert response.content[:2] == b"PK"
