"""案件编号（内部案卷号）可编辑：唯一性、非空与详情/列表同步。"""

from fastapi.testclient import TestClient

from app.db.session import SessionLocal
from app.models.ip import IpAsset


def _mk_asset(name: str, case_no: str) -> int:
    with SessionLocal() as session:
        asset = IpAsset(name=name, case_no=case_no, ip_type="发明专利", stage="撰写中")
        session.add(asset)
        session.commit()
        return asset.id


def test_update_case_no(client: TestClient) -> None:
    first = _mk_asset("编号案件甲", "DY-002")
    second = _mk_asset("编号案件乙", "DL-102")

    resp = client.patch(f"/api/v1/assets/{first}", json={"case_no": "  DY-900  "})
    assert resp.status_code == 200, resp.text
    assert resp.json()["case_no"] == "DY-900"

    detail = client.get(f"/api/v1/assets/{first}")
    assert detail.status_code == 200
    assert detail.json()["case_no"] == "DY-900"

    listed = client.get("/api/v1/assets", params={"search": "DY-900"})
    assert listed.status_code == 200
    assert [item["id"] for item in listed.json()["items"]] == [first]

    # 空编号、与其他案件重复均应拒绝，且原值不被破坏
    assert client.patch(f"/api/v1/assets/{first}", json={"case_no": "  "}).status_code == 400
    assert client.patch(f"/api/v1/assets/{first}", json={"case_no": "DL-102"}).status_code == 400
    assert client.get(f"/api/v1/assets/{first}").json()["case_no"] == "DY-900"

    # 与自己相同不算重复
    assert client.patch(f"/api/v1/assets/{second}", json={"case_no": "DL-102"}).status_code == 200
