"""案件列表自定义排序：字段白名单、方向切换与空值后置。"""

from fastapi.testclient import TestClient

from app.db.session import SessionLocal
from app.models.ip import IpAsset
from app.services import ip_service


def _mk_asset(session: SessionLocal, name: str, case_no: str, company: str) -> None:
    session.add(
        IpAsset(
            name=name,
            case_no=case_no,
            ip_type="发明专利",
            stage="撰写中",
            company=company,
        )
    )
    session.commit()


def test_asset_ordering(client: TestClient) -> None:
    with SessionLocal() as session:
        _mk_asset(session, "甲案", "A-2", "乙公司")
        _mk_asset(session, "乙案", "A-1", "甲公司")
        # 公司为空：无论升降序都应排在最后
        _mk_asset(session, "丙案", "A-3", "")

        # 注意：SQLite 按字符编码排序中文（乙 U+4E59 < 甲 U+7532），非拼音序
        asc = ip_service.list_assets(session, order_by="company", order_dir="asc")
        assert [item["company"] for item in asc["items"]] == ["乙公司", "甲公司", ""]

        desc = ip_service.list_assets(session, order_by="company", order_dir="desc")
        assert [item["company"] for item in desc["items"]] == ["甲公司", "乙公司", ""]

        # 编号降序 + 非法字段回退默认（申请日期倒序，同日按 id 降序）
        by_no = ip_service.list_assets(session, order_by="case_no", order_dir="desc")
        assert [item["case_no"] for item in by_no["items"]] == ["A-3", "A-2", "A-1"]

        # 非法字段回退默认（申请日期倒序，全部为空时按 id 降序：丙案→乙案→甲案）
        fallback = ip_service.list_assets(session, order_by="hack_field", order_dir="asc")
        assert [item["case_no"] for item in fallback["items"]] == ["A-3", "A-1", "A-2"]
        session.close()


def test_asset_ordering_via_api(client: TestClient) -> None:
    """API 层透传 order_by / order_dir；非法方向被参数校验拦截。"""
    with SessionLocal() as session:
        _mk_asset(session, "排序接口案件", "B-1", "接口公司")
        session.close()

    resp = client.get("/api/v1/assets", params={"order_by": "case_no", "order_dir": "asc"})
    assert resp.status_code == 200, resp.text
    assert resp.json()["items"][0]["case_no"] == "B-1"

    resp = client.get("/api/v1/assets", params={"order_dir": "sideways"})
    assert resp.status_code == 422
