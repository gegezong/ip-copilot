"""消息通知：渠道配置、推送策略、预览与投递日志。

写操作由全局 auth_guard 中间件限制为管理员，这里不再重复校验。
"""

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.notify import NotifyChannelInput, NotifyPolicy
from app.services import notify_service
from app.services.notify_service import NotifyError

router = APIRouter(tags=["notify"])


@router.get("/notify/channels")
def list_channels(db: Session = Depends(get_db)) -> dict:
    return {"items": notify_service.list_channels(db)}


@router.post("/notify/channels", status_code=201)
def create_channel(payload: NotifyChannelInput, db: Session = Depends(get_db)) -> dict:
    try:
        return notify_service.create_channel(db, payload)
    except NotifyError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.put("/notify/channels/{channel_id}")
def update_channel(
    channel_id: int, payload: NotifyChannelInput, db: Session = Depends(get_db)
) -> dict:
    try:
        item = notify_service.update_channel(db, channel_id, payload)
    except NotifyError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    if item is None:
        raise HTTPException(status_code=404, detail="渠道不存在")
    return item


@router.delete("/notify/channels/{channel_id}", status_code=204)
def delete_channel(channel_id: int, db: Session = Depends(get_db)) -> None:
    if not notify_service.delete_channel(db, channel_id):
        raise HTTPException(status_code=404, detail="渠道不存在")


@router.post("/notify/channels/{channel_id}/test")
def test_channel(channel_id: int, db: Session = Depends(get_db)) -> dict:
    try:
        return notify_service.send_test(db, channel_id)
    except NotifyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/notify/policy")
def read_policy(db: Session = Depends(get_db)) -> dict:
    return notify_service.get_policy(db)


@router.put("/notify/policy")
def update_policy(payload: NotifyPolicy, db: Session = Depends(get_db)) -> dict:
    return notify_service.update_policy(db, payload.model_dump())


@router.get("/notify/preview")
def preview_events(db: Session = Depends(get_db)) -> dict:
    """只计算将要推送什么，不实际发送，便于管理员确认范围。含到期闹钟。"""
    events = notify_service.collect_events(db)
    alarm_events = notify_service.collect_alarm_events(db)
    items = [
        {
            "event": item["event"],
            "event_label": item["event_label"],
            "title": item["title"],
            "body": item["body"],
        }
        for item in (events + alarm_events)[:50]
    ]
    return {"total": len(events) + len(alarm_events), "items": items}


@router.post("/notify/dispatch")
def dispatch(db: Session = Depends(get_db)) -> dict:
    return notify_service.dispatch(db)


@router.get("/notify/deliveries")
def list_deliveries(
    limit: int = Query(default=50, ge=1, le=200), db: Session = Depends(get_db)
) -> dict:
    return {"items": notify_service.list_deliveries(db, limit)}


@router.delete("/notify/deliveries/{delivery_id}", status_code=204)
def delete_delivery(delivery_id: int, db: Session = Depends(get_db)) -> None:
    if not notify_service.delete_delivery(db, delivery_id):
        raise HTTPException(status_code=404, detail="投递记录不存在")


@router.delete("/notify/deliveries")
def delete_all_deliveries(db: Session = Depends(get_db)) -> dict:
    count = notify_service.delete_all_deliveries(db)
    return {"deleted": count}
