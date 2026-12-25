"""专利案件列表自定义字段：设置编辑、Excel 新增列自动登记、筛选/搜索/排序/导出。"""

import io
import json
from pathlib import Path

import pandas as pd
from fastapi.testclient import TestClient

from app.services import settings_service


def _workbook(path: Path, rows: list[dict]) -> Path:
    with pd.ExcelWriter(path, engine="openpyxl") as writer:
        pd.DataFrame(rows).to_excel(writer, sheet_name="知识产权汇总表-达利", index=False)
    return path


def _sample_with_extra() -> list[dict]:
    return [
        {
            "知识产权名称": "自定义字段专利A",
            "类别": "发明专利",
            "授权号": "ZL 2026 1 9000001.1",
            "受理日期": "2026-01-10",
            "授权日期": "2026-06-01",
            "研发项目编号": "RD-2026-A",
            "技术分类": "人工智能",
        },
        {
            "知识产权名称": "自定义字段专利B",
            "类别": "实用新型",
            "授权号": "ZL 2026 2 9000002.2",
            "受理日期": "2026-02-10",
            "授权日期": "2026-07-01",
            "研发项目编号": "RD-2026-B",
            "技术分类": "智能制造",
        },
    ]


def test_settings_asset_columns_crud(client: TestClient) -> None:
    data = client.get("/api/v1/settings").json()
    columns = data["asset_columns"]["columns"]
    assert columns[0]["key"] == "name"
    assert columns[0]["fixed"] is True
    # 原「专利号」列已取消，默认第二位改为「授权号」，且不再存在 patent_no 列
    assert columns[1]["key"] == "grant_no"
    assert columns[1]["label"] == "授权号"
    assert columns[1]["visible"] is True
    assert all(col["key"] != "patent_no" for col in columns)
    assert sum(1 for col in columns if col["key"] == "grant_no") == 1

    # 新增自定义字段 + 开启可选内置列 + 隐藏非固定内置列
    updated = [
        {**col, "visible": False if col["key"] == "agency" else col["visible"]}
        for col in columns
    ]
    updated.append(
        {
            "key": "",
            "label": "技术分类",
            "visible": True,
            "fixed": False,
            "builtin": False,
            "field_type": "date",
        }
    )
    response = client.put("/api/v1/settings/asset-columns", json={"columns": updated})
    assert response.status_code == 200, response.text
    saved = response.json()["columns"]
    custom = next(col for col in saved if col["label"] == "技术分类")
    assert custom["key"] == settings_service.custom_field_key("技术分类")
    assert custom["field_type"] == "date"
    assert next(col for col in saved if col["key"] == "agency")["visible"] is False
    assert next(col for col in saved if col["key"] == "name")["visible"] is True

    # 重复名称应拒绝
    duplicate = client.put(
        "/api/v1/settings/asset-columns",
        json={"columns": [*saved, {**custom, "key": ""}]},
    )
    assert duplicate.status_code == 409

    # 固定列不可隐藏
    hidden_fixed = client.put(
        "/api/v1/settings/asset-columns",
        json={"columns": [{**col, "visible": False} for col in saved]},
    )
    assert hidden_fixed.status_code == 200
    assert next(col for col in hidden_fixed.json()["columns"] if col["key"] == "name")["visible"] is True


def test_excel_new_columns_auto_register_and_query(client: TestClient, tmp_path: Path) -> None:
    path = _workbook(tmp_path / "custom.xlsx", _sample_with_extra())
    with path.open("rb") as handle:
        preview = client.post(
            "/api/v1/assets/import/preview",
            files={"file": (path.name, handle, "application/vnd.ms-excel")},
        )
    assert preview.status_code == 200, preview.text
    data = preview.json()
    discovered = {item["label"]: item["key"] for item in data["discovered_columns"]}
    assert discovered == {
        "研发项目编号": settings_service.custom_field_key("研发项目编号"),
        "技术分类": settings_service.custom_field_key("技术分类"),
    }
    assert data["rows"][0]["custom"][discovered["研发项目编号"]] == "RD-2026-A"

    # 预览不写库、不登记字段
    assert client.get("/api/v1/assets").json()["total"] == 0
    assert all(
        col["label"] not in ("研发项目编号", "技术分类")
        for col in client.get("/api/v1/settings/asset-columns").json()["columns"]
    )

    commit = client.post(
        "/api/v1/assets/import/commit",
        json={"rows": data["rows"], "on_duplicate": "skip"},
    )
    assert commit.status_code == 200, commit.text
    assert commit.json()["created"] == 2

    columns = client.get("/api/v1/settings/asset-columns").json()["columns"]
    assert {col["label"] for col in columns} >= {"研发项目编号", "技术分类"}
    key_rd = discovered["研发项目编号"]
    key_tech = discovered["技术分类"]

    items = client.get("/api/v1/assets").json()["items"]
    assert items[0]["custom_fields"][key_rd] == "RD-2026-B"
    assert items[1]["custom_fields"][key_tech] == "人工智能"

    # 条件筛选 / 字段范围搜索 / 服务端排序均支持自定义字段
    conditions = json.dumps(
        {"logic": "and", "conditions": [{"field": key_tech, "op": "eq", "value": "人工智能"}]}
    )
    filtered = client.get("/api/v1/assets", params={"conditions": conditions}).json()
    assert filtered["total"] == 1
    assert filtered["items"][0]["name"] == "自定义字段专利A"

    searched = client.get(
        "/api/v1/assets",
        params={"search_text": "RD-2026-B", "search_fields": key_rd},
    ).json()
    assert searched["total"] == 1
    assert searched["items"][0]["name"] == "自定义字段专利B"

    sorted_items = client.get(
        "/api/v1/assets",
        params={"sort_rules": json.dumps([{"field": key_rd, "dir": "asc"}])},
    ).json()["items"]
    assert [item["custom_fields"][key_rd] for item in sorted_items] == [
        "RD-2026-A",
        "RD-2026-B",
    ]

    # 导出（局部导出）包含自定义列与值
    export = client.post(
        "/api/v1/assets/export-selection",
        json={"ids": [items[0]["id"]], "fields": ["name", key_rd, key_tech]},
    )
    assert export.status_code == 200, export.text
    import openpyxl

    wb = openpyxl.load_workbook(io.BytesIO(export.content))
    ws = wb.active
    assert [cell.value for cell in ws[1]] == ["专利名称", "研发项目编号", "技术分类"]
    assert ws.cell(row=2, column=2).value == "RD-2026-B"


def test_custom_field_type_normalization(client: TestClient) -> None:
    """创建字段的类型写入后可读回；非法类型回退为 text。"""
    columns = client.get("/api/v1/settings/asset-columns").json()["columns"]
    updated = [
        *columns,
        {"key": "", "label": "授权日", "visible": True, "field_type": "date"},
        {"key": "", "label": "预算", "visible": True, "field_type": "unknown"},
    ]
    saved = client.put(
        "/api/v1/settings/asset-columns", json={"columns": updated}
    ).json()["columns"]
    assert next(c for c in saved if c["label"] == "授权日")["field_type"] == "date"
    assert next(c for c in saved if c["label"] == "预算")["field_type"] == "text"


def test_legacy_patent_no_column_migrates_to_grant_no() -> None:
    """历史保存的「专利号」列读取时按原位置迁移为「授权号」，且不会重复。"""
    stored = {
        "columns": [
            {"key": "name", "label": "知识产权名称", "visible": True},
            {"key": "patent_no", "label": "专利号", "visible": True},
            {"key": "ip_type", "label": "申请类型", "visible": True},
            {"key": "grant_no", "label": "授权号", "visible": False},
        ]
    }
    columns = settings_service._normalize_asset_columns(stored)["columns"]
    keys = [col["key"] for col in columns]
    assert "patent_no" not in keys
    assert keys.count("grant_no") == 1
    migrated = columns[keys.index("grant_no")]
    assert migrated["label"] == "授权号"
    assert migrated["visible"] is True
    assert keys[:3] == ["name", "grant_no", "ip_type"]

    # 旧配置里专利号被隐藏、授权号已开启 → 迁移后授权号仍应可见
    stored["columns"][1]["visible"] = False
    stored["columns"][3]["visible"] = True
    columns = settings_service._normalize_asset_columns(stored)["columns"]
    assert next(col for col in columns if col["key"] == "grant_no")["visible"] is True


def test_legacy_patent_no_column_migrates_to_grant_no() -> None:
    """历史保存的「专利号」列读取时按原位置迁移为「授权号」，且不会重复。"""
    stored = {
        "columns": [
            {"key": "name", "label": "知识产权名称", "visible": True},
            {"key": "patent_no", "label": "专利号", "visible": True},
            {"key": "ip_type", "label": "申请类型", "visible": True},
            {"key": "grant_no", "label": "授权号", "visible": False},
        ]
    }
    columns = settings_service._normalize_asset_columns(stored)["columns"]
    keys = [col["key"] for col in columns]
    assert "patent_no" not in keys
    assert keys.count("grant_no") == 1
    migrated = columns[keys.index("grant_no")]
    assert migrated["label"] == "授权号"
    assert migrated["visible"] is True
    assert keys[:3] == ["name", "grant_no", "ip_type"]

    # 旧配置里专利号被隐藏、授权号已开启 → 迁移后授权号仍应可见
    stored["columns"][1]["visible"] = False
    stored["columns"][3]["visible"] = True
    columns = settings_service._normalize_asset_columns(stored)["columns"]
    assert next(col for col in columns if col["key"] == "grant_no")["visible"] is True
