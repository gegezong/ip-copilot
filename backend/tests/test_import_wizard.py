"""Excel 导入向导：解析预览不落库、按勾选行提交、重复策略与失败明细。"""

from pathlib import Path

import pandas as pd
from fastapi.testclient import TestClient


def _workbook(path: Path, sheets: dict[str, list[dict]]) -> Path:
    with pd.ExcelWriter(path, engine="openpyxl") as writer:
        for name, rows in sheets.items():
            pd.DataFrame(rows).to_excel(writer, sheet_name=name, index=False)
    return path


def _preview(client: TestClient, path: Path) -> dict:
    with path.open("rb") as handle:
        response = client.post(
            "/api/v1/assets/import/preview",
            files={"file": (path.name, handle, "application/vnd.ms-excel")},
        )
    assert response.status_code == 200, response.text
    return response.json()


def _commit(client: TestClient, rows: list[dict], on_duplicate: str = "skip") -> dict:
    response = client.post(
        "/api/v1/assets/import/commit",
        json={"rows": rows, "on_duplicate": on_duplicate},
    )
    assert response.status_code == 200, response.text
    return response.json()


def _sample_sheet() -> list[dict]:
    return [
        {
            "知识产权名称": "导入向导专利A",
            "类别": "发明专利",
            "授权号": "ZL 2026 1 0000001.1",
            "受理日期": "2026-01-10",
            "授权日期": "2026-06-01",
            "专利事务所": "知见",
            "2026年缴费日期": "2027-01-10",
        },
        {
            "知识产权名称": "导入向导专利B",
            "类别": "实用新型",
            "授权号": "",
            "受理日期": "2026-02-01",
            "专利事务所": "九洲",
        },
        {"知识产权名称": "软著登记", "类别": "软件著作权", "授权号": ""},
        {"知识产权名称": "缺类型", "类别": "", "授权号": ""},
        {"知识产权名称": "", "类别": "发明专利", "授权号": "ZL 2026 1 0000009.9"},
    ]


def test_preview_parses_without_writing(client: TestClient, tmp_path: Path) -> None:
    path = _workbook(
        tmp_path / "台账.xlsx",
        {"知识产权汇总表-达利": _sample_sheet(), "节约费用": [{"专利节约费用": 100}]},
    )
    data = _preview(client, path)

    assert data["total_rows"] == 5
    assert len(data["sheets"]) == 1
    stat = data["sheets"][0]
    assert stat["name"] == "知识产权汇总表-达利"
    assert stat["rows"] == 5
    assert stat["importable"] == 2
    assert stat["invalid"] == 1
    assert stat["skipped"] == 2
    assert any("节约费用" in item for item in data["warnings"])

    first = data["rows"][0]
    assert first["name"] == "导入向导专利A"
    assert first["patent_no"] == "ZL 2026 1 0000001.1"
    assert first["ip_type"] == "发明专利"
    assert first["stage"] == "已授权"
    assert first["filed_on"] == "2026-01-10"
    assert first["verdict"] == "可导入"
    assert first["selected"] is True

    skipped = [item for item in data["rows"] if item["verdict"] == "已跳过"]
    assert all(item["selected"] is False for item in skipped)

    # 关键：预览阶段不写入任何案件
    assert client.get("/api/v1/assets").json()["total"] == 0


def test_commit_selected_rows_creates_assets(client: TestClient, tmp_path: Path) -> None:
    path = _workbook(tmp_path / "台账.xlsx", {"知识产权汇总表-达利": _sample_sheet()})
    data = _preview(client, path)
    selected = [item for item in data["rows"] if item["selected"]]

    result = _commit(client, selected)
    assert result["submitted"] == len(selected)
    assert result["created"] == 2
    assert result["skipped"] == 0
    assert result["failures"] == []
    assert result["deadlines"] >= 1  # A 行带缴费日期 -> 生成年费提醒

    listing = client.get("/api/v1/assets").json()
    assert listing["total"] == 2
    names = {item["name"] for item in listing["items"]}
    assert {"导入向导专利A", "导入向导专利B"} <= names

    # B 行无授权号 -> 阶段「待提交」，导入后自动派发复核事项
    pending = client.get("/api/v1/reviews", params={"status": "待复核"}).json()["items"]
    assert [item["asset_name"] for item in pending] == ["导入向导专利B"]


def test_duplicate_skip_and_update(client: TestClient, tmp_path: Path) -> None:
    created = client.post(
        "/api/v1/assets",
        json={"name": "导入向导专利A", "ip_type": "发明专利", "stage": "撰写中"},
    )
    assert created.status_code == 201

    path = _workbook(tmp_path / "台账.xlsx", {"知识产权汇总表-达利": _sample_sheet()})
    data = _preview(client, path)
    row = next(item for item in data["rows"] if item["name"] == "导入向导专利A")
    assert row["duplicate"] is True

    skipped = _commit(client, [row], "skip")
    assert skipped["created"] == 0
    assert skipped["skipped"] == 1
    assert "已存在" in skipped["failures"][0]["reason"]
    assert skipped["failures"][0]["excel_row"] == row["excel_row"]

    updated = _commit(client, [row], "update")
    assert updated["updated"] == 1
    assert updated["created"] == 0
    assert client.get("/api/v1/assets").json()["total"] == 1


def test_commit_validates_rows_server_side(client: TestClient, tmp_path: Path) -> None:
    """即使前端伪造判定，后端仍按字段强校验，且不影响同批次的其它行。"""
    rows = [
        {
            "key": "x::2",
            "sheet": "知识产权汇总表-达利",
            "excel_row": 2,
            "name": "脏数据",
            "patent_no": "",
            "ip_type": "未识别",
            "verdict": "可导入",
            "selected": True,
        },
        {
            "key": "x::3",
            "sheet": "知识产权汇总表-达利",
            "excel_row": 3,
            "name": "被标记跳过",
            "patent_no": "",
            "ip_type": "发明专利",
            "verdict": "已跳过",
            "stage": "撰写中",
            "legal_status": "待核实",
        },
        {
            "key": "x::4",
            "sheet": "知识产权汇总表-达利",
            "excel_row": 4,
            "name": "正常行",
            "patent_no": "",
            "ip_type": "发明专利",
            "verdict": "可导入",
            "stage": "撰写中",
            "legal_status": "待核实",
        },
    ]
    result = _commit(client, rows)
    assert result["submitted"] == 3
    assert result["created"] == 1
    assert result["skipped"] == 2
    reasons = [item["reason"] for item in result["failures"]]
    assert any("类型无法识别" in item for item in reasons)
    assert any("不满足导入条件" in item for item in reasons)
    assert client.get("/api/v1/assets").json()["total"] == 1


def test_preview_rejects_bad_file_type(client: TestClient, tmp_path: Path) -> None:
    path = tmp_path / "not-excel.txt"
    path.write_text("hello", encoding="utf-8")
    with path.open("rb") as handle:
        response = client.post(
            "/api/v1/assets/import/preview",
            files={"file": (path.name, handle, "text/plain")},
        )
    assert response.status_code == 400


def test_legacy_one_step_import_still_works(client: TestClient, tmp_path: Path) -> None:
    path = _workbook(tmp_path / "台账.xlsx", {"知识产权汇总表-达利": _sample_sheet()[:2]})
    with path.open("rb") as handle:
        response = client.post(
            "/api/v1/assets/import",
            files={"file": (path.name, handle, "application/vnd.ms-excel")},
        )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["created"] == 2
    assert body["sheets"][0]["name"] == "知识产权汇总表-达利"
    assert client.get("/api/v1/assets").json()["total"] == 2


def test_import_does_not_write_company_names_as_center(client: TestClient, tmp_path: Path) -> None:
    rows = [
        {
            "知识产权名称": "研发线归集专利",
            "类别": "发明专利",
            "申请号": "AP-DEV-1",
            "申请日": "2026-01-10",
            "所属中心": "研发线",
        },
        {
            "知识产权名称": "公司名误填中心专利",
            "类别": "发明专利",
            "申请号": "AP-DEV-2",
            "申请日": "2026-01-11",
            "所属中心": "达利",
        },
        {
            "知识产权名称": "正常申请中心专利",
            "类别": "发明专利",
            "申请号": "AP-DEV-3",
            "申请日": "2026-01-12",
            "所属中心": "AT",
        },
    ]
    path = _workbook(tmp_path / "center.xlsx", {"申请中专利": rows})
    preview = _preview(client, path)
    by_name = {row["name"]: row for row in preview["rows"]}

    assert by_name["研发线归集专利"]["center"] == ""
    assert by_name["研发线归集专利"]["company"] == "达峪"
    assert by_name["公司名误填中心专利"]["center"] == ""
    assert by_name["公司名误填中心专利"]["company"] == "达利"
    assert by_name["正常申请中心专利"]["center"] == "AT"


def test_import_does_not_write_company_names_as_center(client: TestClient, tmp_path: Path) -> None:
    rows = [
        {
            "知识产权名称": "研发线归集专利",
            "类别": "发明专利",
            "申请号": "AP-DEV-1",
            "申请日": "2026-01-10",
            "所属中心": "研发线",
        },
        {
            "知识产权名称": "公司名误填中心专利",
            "类别": "发明专利",
            "申请号": "AP-DEV-2",
            "申请日": "2026-01-11",
            "所属中心": "达利",
        },
        {
            "知识产权名称": "正常申请中心专利",
            "类别": "发明专利",
            "申请号": "AP-DEV-3",
            "申请日": "2026-01-12",
            "所属中心": "AT",
        },
    ]
    path = _workbook(tmp_path / "center.xlsx", {"申请中专利": rows})
    preview = _preview(client, path)
    by_name = {row["name"]: row for row in preview["rows"]}

    assert by_name["研发线归集专利"]["center"] == ""
    assert by_name["研发线归集专利"]["company"] == "达峪"
    assert by_name["公司名误填中心专利"]["center"] == ""
    assert by_name["公司名误填中心专利"]["company"] == "达利"
    assert by_name["正常申请中心专利"]["center"] == "AT"
