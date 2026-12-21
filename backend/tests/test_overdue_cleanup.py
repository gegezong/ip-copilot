"""逾期自动清理：配置校验、影响预览、实际删除与防重复生成。"""

from datetime import date, timedelta

from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.db.session import SessionLocal
from app.models.ip import Activity, Deadline, IpAsset, ReviewItem, Task
from app.services import todo_service


def _mk_asset(session: SessionLocal, name: str, due_on: date | None = None) -> IpAsset:
    asset = IpAsset(
        name=name,
        case_no=name,
        company="甲公司",
        owner="张三",
        ip_type="发明专利",
        stage="撰写中",
        due_on=due_on,
    )
    session.add(asset)
    session.commit()
    return asset


def _mk_deadline(
    session: SessionLocal, asset: IpAsset, due_on: date, status: str = "待处理"
) -> Deadline:
    item = Deadline(
        asset_id=asset.id,
        title=f"期限 {due_on.isoformat()}",
        kind="年费缴纳",
        due_on=due_on,
        status=status,
    )
    session.add(item)
    session.commit()
    return item


def _mk_task(
    session: SessionLocal,
    asset: IpAsset,
    due_on: date | None,
    status: str = "待处理",
    **kwargs,
) -> Task:
    item = Task(
        asset_id=asset.id,
        title=f"待办 {due_on} {kwargs.get('source_type', 'manual')}",
        status=status,
        due_on=due_on,
        source_type=kwargs.get("source_type", "manual"),
        source_id=kwargs.get("source_id"),
        rule_key=kwargs.get("rule_key", ""),
        dedupe_key=kwargs.get("dedupe_key"),
    )
    session.add(item)
    session.commit()
    return item


def test_cleanup_rule_defaults_and_validation(client: TestClient) -> None:
    res = client.get("/api/v1/settings/overdue-cleanup")
    assert res.status_code == 200, res.text
    data = res.json()
    assert data["enabled"] is False
    assert data["overdue_days"] == 30
    assert data["include_deadlines"] is True
    assert data["include_todos"] is True
    assert data["preview"]["total"] == 0

    bad_days = client.put("/api/v1/settings/overdue-cleanup", json={"overdue_days": 0})
    assert bad_days.status_code == 422
    bad_scope = client.put(
        "/api/v1/settings/overdue-cleanup",
        json={"include_deadlines": False, "include_todos": False},
    )
    assert bad_scope.status_code == 409

    saved = client.put(
        "/api/v1/settings/overdue-cleanup",
        json={"enabled": True, "overdue_days": 45, "include_deadlines": True, "include_todos": True},
    )
    assert saved.status_code == 200, saved.text
    assert saved.json()["enabled"] is True
    assert saved.json()["overdue_days"] == 45
    # 全局设置接口同步暴露规则
    settings_rule = client.get("/api/v1/settings").json()["overdue_cleanup"]
    assert settings_rule["overdue_days"] == 45


def test_cleanup_preview_and_run(client: TestClient) -> None:
    today = date.today()
    old = today - timedelta(days=40)
    recent = today - timedelta(days=5)
    with SessionLocal() as session:
        asset = _mk_asset(session, "清理测试案件")
        old_deadline = _mk_deadline(session, asset, old)
        _mk_deadline(session, asset, recent)
        _mk_deadline(session, asset, old, status="已完成")
        _mk_task(session, asset, old)
        _mk_task(session, asset, recent)
        _mk_task(session, asset, None)
        _mk_task(session, asset, old, status="已完成")
        # 逾期期限关联的提醒待办：随期限一并删除
        linked = _mk_task(
            session, asset, old,
            source_type="deadline", source_id=old_deadline.id,
            rule_key=todo_service.DEADLINE_RULE_KEY,
        )
        # 待复核记录关联的待办：删除时同步移除待复核记录
        review = ReviewItem(
            asset_id=asset.id, title="复核项", status="待复核", todo_id=None
        )
        session.add(review)
        session.flush()
        review_todo = _mk_task(
            session, asset, old, source_type="review", source_id=review.id
        )
        review.todo_id = review_todo.id
        session.commit()
        old_deadline_id = old_deadline.id
        linked_id = linked.id
        review_todo_id = review_todo.id
        review_id = review.id

        rule = client.put(
            "/api/v1/settings/overdue-cleanup",
            json={"enabled": True, "overdue_days": 30},
        ).json()
        assert rule["preview"]["cutoff"] == (today - timedelta(days=30)).isoformat()
        assert rule["preview"]["deadlines"] == 1
        # 1 条普通逾期待办 + 关联提醒待办 + 复核待办
        assert rule["preview"]["todos"] == 3

        res = client.post("/api/v1/settings/overdue-cleanup/run")
        assert res.status_code == 200, res.text
        assert res.json()["deleted_deadlines"] == 1
        assert res.json()["deleted_todos"] == 3

        session.expunge_all()
        assert session.get(Deadline, old_deadline_id) is None
        assert session.get(Task, linked_id) is None
        assert session.get(Task, review_todo_id) is None
        assert session.get(ReviewItem, review_id) is None
        assert (
            session.scalar(select(func.count()).select_from(Activity).where(Activity.title == "自动清理"))
            == 3
        )

        # 再次执行幂等，不会再删recent / 已完成 / 无截止日记录
        again = client.post("/api/v1/settings/overdue-cleanup/run").json()
        assert again["total"] == 0
        remaining = session.scalars(select(Task)).all()
        assert len(remaining) == 3


def test_overdue_asset_todo_not_recreated_within_cleanup_window(client: TestClient) -> None:
    today = date.today()
    with SessionLocal() as session:
        asset = _mk_asset(session, "长期逾期案件", today - timedelta(days=60))
        client.put(
            "/api/v1/settings/overdue-cleanup",
            json={"enabled": True, "overdue_days": 30},
        )
        blocked = todo_service.ensure_overdue_asset_todos(session)
        assert blocked["created"] == 0

        client.put(
            "/api/v1/settings/overdue-cleanup",
            json={"enabled": False, "overdue_days": 30},
        )
        created = todo_service.ensure_overdue_asset_todos(session)
        assert created["created"] == 1
