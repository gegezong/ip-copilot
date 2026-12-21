"""多维表格式条件筛选：字段/运算符白名单、AND/OR 与分页口径一致。"""

import json
from datetime import date, timedelta

from fastapi.testclient import TestClient

from app.db.session import SessionLocal
from app.models.ip import IpAsset
from app.services import ip_service


def _mk(
    session: SessionLocal,
    name: str,
    case_no: str,
    company: str,
    owner: str,
    filed_on: date | None = None,
) -> IpAsset:
    item = IpAsset(
        name=name,
        case_no=case_no,
        company=company,
        owner=owner,
        ip_type="发明专利",
        stage="撰写中",
        filed_on=filed_on,
    )
    session.add(item)
    session.commit()
    return item


def test_view_conditions_and_or(client: TestClient) -> None:
    with SessionLocal() as session:
        today = date.today()
        _mk(session, "药品专利", "C-1", "甲公司", "张三", today)
        _mk(session, "芯片专利", "C-2", "乙公司", "", today - timedelta(days=40))
        _mk(session, "医疗器械", "C-3", "甲公司", "李四", None)

        conds = {
            "logic": "and",
            "conditions": [
                {"field": "company", "op": "eq", "value": "甲公司"},
                {"field": "name", "op": "contains", "value": "专利"},
            ],
        }
        res = ip_service.list_assets(session, conditions=json.dumps(conds))
        assert [i["case_no"] for i in res["items"]] == ["C-1"]
        assert res["total"] == 1

        conds["logic"] = "or"
        res = ip_service.list_assets(session, conditions=json.dumps(conds))
        assert res["total"] == 3

        # 空值判断
        conds = {"logic": "and", "conditions": [{"field": "owner", "op": "empty", "value": ""}]}
        res = ip_service.list_assets(session, conditions=json.dumps(conds))
        assert [i["case_no"] for i in res["items"]] == ["C-2"]

        # 日期预设与具体日期编码
        conds = {"logic": "and", "conditions": [{"field": "filed_on", "op": "eq", "value": "preset:today"}]}
        res = ip_service.list_assets(session, conditions=json.dumps(conds))
        assert [i["case_no"] for i in res["items"]] == ["C-1"]
        conds = {"logic": "and", "conditions": [{"field": "filed_on", "op": "eq", "value": f"date:{today.isoformat()}"}]}
        res = ip_service.list_assets(session, conditions=json.dumps(conds))
        assert [i["case_no"] for i in res["items"]] == ["C-1"]
        conds = {"logic": "and", "conditions": [{"field": "filed_on", "op": "eq", "value": "preset:last_30_days"}]}
        res = ip_service.list_assets(session, conditions=json.dumps(conds))
        assert [i["case_no"] for i in res["items"]] == ["C-1"]
        session.close()


def test_view_conditions_whitelist_and_pagination(client: TestClient) -> None:
    with SessionLocal() as session:
        _mk(session, "甲案", "D-1", "甲公司", "张三")
        _mk(session, "乙案", "D-2", "乙公司", "张三")
        _mk(session, "丙案", "D-3", "甲公司", "李四")

        # 非法字段 / 损坏 JSON 直接忽略，不影响列表
        bad = {"logic": "and", "conditions": [{"field": "password", "op": "eq", "value": "x"}]}
        assert ip_service.list_assets(session, conditions=json.dumps(bad))["total"] == 3
        assert ip_service.list_assets(session, conditions="{broken")["total"] == 3

        # 条件与分页组合：page_size=1 时总数仍按全体条件计算
        conds = {"logic": "and", "conditions": [{"field": "company", "op": "eq", "value": "甲公司"}]}
        res = ip_service.list_assets(session, conditions=json.dumps(conds), page=1, page_size=1)
        assert res["total"] == 2
        assert len(res["items"]) == 1
        assert res["items"][0]["case_no"] == "D-3"

        ids = ip_service.list_asset_ids(session, conditions=json.dumps(conds))
        assert sorted(ids["ids"]) == sorted([i["id"] for i in res["items"]]) or ids["total"] == 2
        session.close()

    resp = client.get("/api/v1/assets", params={"conditions": json.dumps(conds)})
    assert resp.status_code == 200, resp.text
    assert resp.json()["total"] == 2


def test_multi_sort_rules_priority(client: TestClient) -> None:
    with SessionLocal() as session:
        _mk(session, "甲案", "S-1", "甲公司", "张三")
        _mk(session, "乙案", "S-2", "乙公司", "张三")
        _mk(session, "丙案", "S-3", "甲公司", "李四")
        _mk(session, "丁案", "S-4", "乙公司", "李四")

        rules = json.dumps([{"field": "owner", "dir": "asc"}, {"field": "case_no", "dir": "desc"}])
        res = ip_service.list_assets(session, sort_rules=rules)
        assert [i["case_no"] for i in res["items"]] == ["S-2", "S-1", "S-4", "S-3"]

        # 非法字段与损坏 JSON 回退默认排序
        assert ip_service.list_assets(session, sort_rules="{broken")["total"] == 4
        assert ip_service.list_assets(session, sort_rules=json.dumps([{"field": "password", "dir": "asc"}]))["total"] == 4
        session.close()

    resp = client.get("/api/v1/assets", params={"sort_rules": rules})
    assert resp.status_code == 200, resp.text
    assert [i["case_no"] for i in resp.json()["items"]] == ["S-2", "S-1", "S-4", "S-3"]
