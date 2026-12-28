"""费用管理台账服务：与案件、缴费期限双向同步，形成登记→提醒→缴费→归档闭环。"""

from __future__ import annotations

from datetime import date

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.time import utcnow
from app.models.ip import Activity, Deadline, FeeRecord, IpAsset
from app.schemas.fee import (
    FeePayPayload,
    FeePlanGeneratePayload,
    FeeRecordCreate,
    FeeRecordUpdate,
)
from app.services import ip_service, settings_service

FEE_TYPES = ("专利年费", "专利授权费", "软著登记费", "商标注册费", "其他费用")
FEE_STATUSES = ("待缴费", "已缴费", "已逾期", "已终止")
FEE_DEADLINE_KINDS = frozenset({"年费缴纳", "官费缴纳"})
FEE_NOTE_PREFIX = "费用管理："


class FeeError(Exception):
    """费用业务校验错误（映射为 400/404）。"""


def _deadline_kind(fee_type: str) -> str:
    return "年费缴纳" if fee_type == "专利年费" else "官费缴纳"


def _deadline_note(fee: FeeRecord) -> str:
    text = f"{FEE_NOTE_PREFIX}{fee.remark}".strip()
    return text[:256] if text != FEE_NOTE_PREFIX else "费用管理同步"


def _clean_note(note: str | None) -> str:
    text = (note or "").strip()
    if text.startswith(FEE_NOTE_PREFIX):
        return text[len(FEE_NOTE_PREFIX):][:256]
    if text.startswith("费用管理同步"):
        return ""
    return text[:256]


def _payable(fee: FeeRecord) -> float:
    return max(0.0, round(float(fee.original_amount or 0) - float(fee.saved_amount or 0), 2))


def _patent_no(asset: IpAsset | None) -> str:
    if asset is None:
        return ""
    return (asset.grant_no or asset.application_no or asset.case_no or "")[:128]


def _department(asset: IpAsset | None) -> str:
    if asset is None:
        return "未分配部门"
    return (asset.center or asset.owner or "未分配部门")[:64]


def _annuity_year(asset: IpAsset | None, due_on: date) -> int:
    if asset is not None and asset.filed_on is not None:
        return max(1, min(50, due_on.year - asset.filed_on.year + 1))
    return 1


def effective_status(status: str, due_on: date) -> str:
    """落库状态为待缴费/已缴费/已终止；未缴且已过截止日 → 实时推导为已逾期。"""
    if status in ("已缴费", "已终止"):
        return status
    return "已逾期" if due_on < date.today() else "待缴费"


def _serialize(fee: FeeRecord, asset: IpAsset | None) -> dict:
    status = effective_status(fee.status, fee.due_on)
    days = (fee.due_on - date.today()).days
    if status == "已终止":
        label = "已终止"
    elif status == "已缴费":
        label = "已完成"
    elif days < 0:
        label = f"已逾期 {-days} 天"
    elif days == 0:
        label = "今天到期"
    else:
        label = f"距缴费 {days} 天"
    return {
        "id": fee.id,
        "asset_id": fee.asset_id,
        "deadline_id": fee.deadline_id,
        "asset_name": asset.name if asset else "",
        "case_no": asset.case_no if asset else "",
        "title": fee.title,
        "fee_type": fee.fee_type,
        "patent_no": fee.patent_no,
        "department": fee.department or "未分配部门",
        "fee_year": fee.fee_year,
        "annuity_year": fee.annuity_year,
        "due_on": fee.due_on.isoformat(),
        "original_amount": round(float(fee.original_amount or 0), 2),
        "saved_amount": round(float(fee.saved_amount or 0), 2),
        "payable": _payable(fee),
        "status": status,
        "paid_on": fee.paid_on.isoformat() if fee.paid_on else None,
        "remark": fee.remark,
        "countdown_days": days,
        "countdown_label": label,
        "updated_at": fee.updated_at.isoformat(sep=" ", timespec="minutes") if fee.updated_at else "",
    }


def _resolve_asset(session: Session, asset_id: int) -> IpAsset:
    asset = session.get(IpAsset, asset_id)
    if asset is None:
        raise FeeError("关联案件不存在，请重新选择")
    return asset


def _add_activity(session: Session, asset_id: int, title: str, detail: str, operator: str = "") -> None:
    session.add(
        Activity(
            asset_id=asset_id,
            title=title,
            detail=detail[:240],
            operator=(operator or "").strip()[:64],
        )
    )


# ---------------------------------------------------------------------------
# 与缴费期限的双向同步
# ---------------------------------------------------------------------------
def create_fee_from_deadline(
    session: Session, deadline: Deadline, asset: IpAsset | None = None
) -> FeeRecord | None:
    """期限管理新增缴费类期限时，自动登记到费用台账（不提交事务，由调用方提交）。"""
    if deadline.kind not in FEE_DEADLINE_KINDS:
        return None
    exists = session.scalar(
        select(FeeRecord.id).where(FeeRecord.deadline_id == deadline.id)
    )
    if exists:
        return None
    asset = asset or session.get(IpAsset, deadline.asset_id)
    paid = deadline.status == "已完成"
    fee = FeeRecord(
        asset_id=deadline.asset_id,
        deadline_id=deadline.id,
        title=deadline.title[:128],
        fee_type="专利年费" if deadline.kind == "年费缴纳" else "专利授权费",
        patent_no=_patent_no(asset),
        department=_department(asset),
        fee_year=deadline.due_on.year,
        annuity_year=_annuity_year(asset, deadline.due_on),
        due_on=deadline.due_on,
        original_amount=round(float(deadline.amount or 0), 2),
        saved_amount=0.0,
        status="已缴费" if paid else "待缴费",
        paid_on=date.today() if paid else None,
        remark=_clean_note(deadline.note),
        created_at=utcnow(),
        updated_at=utcnow(),
    )
    session.add(fee)
    session.flush()
    return fee


def sync_fee_from_deadline(session: Session, deadline: Deadline) -> None:
    """期限管理编辑/办理缴费期限后，反向同步费用台账（不提交事务）。"""
    fee = session.scalar(
        select(FeeRecord).where(FeeRecord.deadline_id == deadline.id)
    )
    if fee is None:
        return
    if deadline.kind not in FEE_DEADLINE_KINDS:
        session.delete(fee)
        session.flush()
        return
    fee.title = deadline.title[:128]
    fee.due_on = deadline.due_on
    fee.fee_year = deadline.due_on.year
    payable = max(0.0, round(float(deadline.amount or 0), 2))
    if abs(_payable(fee) - payable) > 0.005:
        fee.saved_amount = min(float(fee.saved_amount or 0), payable)
        fee.original_amount = round(payable + fee.saved_amount, 2)
    if settings_service.LIFECYCLE_CLOSE_NOTE in (deadline.note or ""):
        # 法律状态驳回 / 终止导致的自动关闭：标记已终止，不伪造缴费日期与已缴统计
        if fee.status != "已终止":
            fee.status = "已终止"
            fee.paid_on = None
    else:
        was_paid = fee.status == "已缴费"
        now_paid = deadline.status == "已完成"
        if now_paid and not was_paid:
            fee.status = "已缴费"
            fee.paid_on = date.today()
        elif was_paid and not now_paid:
            fee.status = "待缴费"
            fee.paid_on = None
    if deadline.kind == "年费缴纳" and fee.fee_type != "专利年费":
        fee.fee_type = "专利年费"
    elif deadline.kind == "官费缴纳" and fee.fee_type == "专利年费":
        fee.fee_type = "专利授权费"
    fee.remark = _clean_note(deadline.note)
    fee.updated_at = utcnow()
    session.add(fee)
    session.flush()


def remove_fee_by_deadline(session: Session, deadline_id: int) -> None:
    """期限管理删除缴费期限后，移除对应费用记录（不提交事务）。"""
    fee = session.scalar(select(FeeRecord).where(FeeRecord.deadline_id == deadline_id))
    if fee is not None:
        session.delete(fee)
        session.flush()


def _create_mirror(session: Session, fee: FeeRecord, asset: IpAsset) -> None:
    from app.schemas.ip import DeadlineCreate

    payload = DeadlineCreate(
        asset_id=fee.asset_id,
        title=fee.title,
        kind=_deadline_kind(fee.fee_type),
        category="fee",
        due_on=fee.due_on,
        status="已完成" if fee.status == "已缴费" else "待处理",
        amount=_payable(fee),
        note=_deadline_note(fee),
    )
    created = ip_service.create_deadline(session, payload, sync_fee=False)
    if created is None:
        raise FeeError("关联案件不存在，无法生成缴费期限")
    fee.deadline_id = created["id"]
    session.add(fee)
    session.commit()


def _update_mirror(session: Session, fee: FeeRecord, asset: IpAsset) -> None:
    from app.schemas.ip import DeadlineUpdate

    payload = DeadlineUpdate(
        title=fee.title,
        kind=_deadline_kind(fee.fee_type),
        category="fee",
        due_on=fee.due_on,
        status="已完成" if fee.status == "已缴费" else "待处理",
        amount=_payable(fee),
        note=_deadline_note(fee),
    )
    updated = None
    if fee.deadline_id:
        updated = ip_service.update_deadline(session, fee.deadline_id, payload, sync_fee=False)
    if updated is None:
        fee.deadline_id = None
        session.add(fee)
        session.commit()
        _create_mirror(session, fee, asset)


def _delete_mirror(session: Session, fee: FeeRecord, operator: str = "") -> None:
    if fee.deadline_id:
        ip_service.delete_deadline(session, fee.deadline_id, operator, sync_fee=False)
        fee.deadline_id = None


# ---------------------------------------------------------------------------
# 查询
# ---------------------------------------------------------------------------
def fee_page(
    session: Session,
    *,
    year: int | None = None,
    fee_type: str = "",
    status: str = "",
    keyword: str = "",
) -> dict:
    assets = {asset.id: asset for asset in session.scalars(select(IpAsset)).all()}
    all_fees = session.scalars(
        select(FeeRecord).order_by(FeeRecord.due_on.asc(), FeeRecord.id.asc())
    ).all()

    years = sorted({fee.fee_year for fee in all_fees}, reverse=True)
    if not years:
        years = [date.today().year]
    departments = sorted(
        {
            (fee.department or _department(assets.get(fee.asset_id))).strip()
            for fee in all_fees
            if (fee.department or _department(assets.get(fee.asset_id))).strip()
        }
    )

    query = keyword.strip().lower()
    items: list[dict] = []
    for fee in all_fees:
        asset = assets.get(fee.asset_id)
        item = _serialize(fee, asset)
        if year is not None and fee.fee_year != year:
            continue
        if fee_type and fee.fee_type != fee_type:
            continue
        if status and item["status"] != status:
            continue
        if query:
            haystack = " ".join(
                [
                    item["title"],
                    item["patent_no"],
                    item["asset_name"],
                    item["case_no"],
                    item["department"],
                    item["fee_type"],
                    item["remark"],
                ]
            ).lower()
            if query not in haystack:
                continue
        items.append(item)

    latest = max((fee.updated_at for fee in all_fees if fee.updated_at), default=None)
    return {
        "items": items,
        "total": len(items),
        "years": years,
        "departments": departments,
        "fee_types": list(FEE_TYPES),
        "latest_updated_at": latest.isoformat(sep=" ", timespec="minutes") if latest else "",
    }


def _fee_stopped(asset: IpAsset | None) -> bool:
    """驳回 / 终态案件不再生成下一年度年费计划。

    「已授权」虽然属于流程归档阶段，但专利权维持有效，仍应继续生成年费计划。
    """
    if asset is None:
        return True
    return (
        asset.stage in ("已驳回", "已失效")
        or asset.legal_status in settings_service.TERMINAL_LEGAL_STATUSES
        or asset.legal_status == settings_service.REJECTED_LEGAL_STATUS
    )


def plan_candidates(session: Session, source_year: int, target_year: int) -> dict:
    """下一年度计划候选：来源年度中尚未生成下一年度记录的在办专利年费。"""
    rows = session.scalars(
        select(FeeRecord)
        .where(FeeRecord.fee_year == source_year)
        .order_by(FeeRecord.due_on.asc(), FeeRecord.id.asc())
    ).all()
    existing = session.scalars(
        select(FeeRecord).where(FeeRecord.fee_year == target_year)
    ).all()
    existing_keys = {(fee.asset_id, fee.fee_type, fee.annuity_year) for fee in existing}
    assets = {asset.id: asset for asset in session.scalars(select(IpAsset)).all()}
    candidates = []
    for fee in rows:
        if fee.fee_type != "专利年费":
            continue
        if fee.annuity_year >= 50:
            continue
        key = (fee.asset_id, fee.fee_type, fee.annuity_year + 1)
        if key in existing_keys:
            continue
        asset = assets.get(fee.asset_id)
        if _fee_stopped(asset):
            continue
        candidates.append(
            {
                **{
                    k: v
                    for k, v in _serialize(fee, asset).items()
                    if k
                    in (
                        "id",
                        "asset_id",
                        "title",
                        "patent_no",
                        "asset_name",
                        "case_no",
                        "department",
                        "fee_type",
                        "fee_year",
                        "annuity_year",
                        "due_on",
                        "original_amount",
                        "saved_amount",
                        "payable",
                    )
                },
                "next_annuity_year": fee.annuity_year + 1,
                "next_due_on": _shift_year(fee.due_on, target_year - source_year).isoformat(),
            }
        )
    return {
        "source_year": source_year,
        "target_year": target_year,
        "candidates": candidates,
        "existing_count": sum(1 for fee in existing if fee.fee_type == "专利年费"),
    }


def _shift_year(due_on: date, delta: int) -> date:
    try:
        return due_on.replace(year=due_on.year + delta)
    except ValueError:
        # 2 月 29 日顺延为 2 月 28 日
        return due_on.replace(year=due_on.year + delta, day=28)


def _get_fee(session: Session, fee_id: int) -> FeeRecord:
    fee = session.get(FeeRecord, fee_id)
    if fee is None:
        raise FeeError("费用记录不存在")
    return fee


# ---------------------------------------------------------------------------
# 写操作
# ---------------------------------------------------------------------------
def create_fee(session: Session, payload: FeeRecordCreate) -> dict:
    asset = _resolve_asset(session, payload.asset_id)
    fee = FeeRecord(
        asset_id=asset.id,
        title=payload.title.strip(),
        fee_type=payload.fee_type,
        patent_no=(payload.patent_no.strip() or _patent_no(asset)),
        department=(payload.department.strip() or _department(asset)),
        fee_year=payload.due_on.year,
        annuity_year=payload.annuity_year,
        due_on=payload.due_on,
        original_amount=round(payload.original_amount, 2),
        saved_amount=round(payload.saved_amount, 2),
        status=payload.status,
        paid_on=payload.paid_on,
        remark=payload.remark.strip(),
        created_at=utcnow(),
        updated_at=utcnow(),
    )
    session.add(fee)
    session.flush()
    _add_activity(
        session,
        asset.id,
        "登记费用",
        f"{fee.fee_type}：{fee.title}（{fee.due_on.isoformat()}，实付 ¥{_payable(fee):g}）",
        payload.operator,
    )
    session.commit()
    _create_mirror(session, fee, asset)
    session.refresh(fee)
    return _serialize(fee, asset)


def update_fee(session: Session, fee_id: int, payload: FeeRecordUpdate) -> dict:
    fee = _get_fee(session, fee_id)
    asset = _resolve_asset(session, fee.asset_id)
    changes: list[str] = []
    if payload.title is not None and payload.title.strip() and payload.title.strip() != fee.title:
        changes.append(f"费用项目：{fee.title} → {payload.title.strip()}")
        fee.title = payload.title.strip()
    if payload.fee_type is not None and payload.fee_type != fee.fee_type:
        changes.append(f"费用类型：{fee.fee_type} → {payload.fee_type}")
        fee.fee_type = payload.fee_type
    if payload.patent_no is not None and payload.patent_no.strip() != fee.patent_no:
        fee.patent_no = payload.patent_no.strip()
    if payload.department is not None and payload.department.strip() != fee.department:
        fee.department = payload.department.strip()
    if payload.annuity_year is not None and payload.annuity_year != fee.annuity_year:
        fee.annuity_year = payload.annuity_year
    if payload.due_on is not None and payload.due_on != fee.due_on:
        changes.append(f"缴费日期：{fee.due_on.isoformat()} → {payload.due_on.isoformat()}")
        fee.due_on = payload.due_on
        fee.fee_year = payload.due_on.year
    if payload.original_amount is not None and abs(payload.original_amount - fee.original_amount) > 0.005:
        changes.append(f"原价：{fee.original_amount:g} → {payload.original_amount:g}")
        fee.original_amount = round(payload.original_amount, 2)
    if payload.saved_amount is not None and abs(payload.saved_amount - fee.saved_amount) > 0.005:
        changes.append(f"节约费用：{fee.saved_amount:g} → {payload.saved_amount:g}")
        fee.saved_amount = round(payload.saved_amount, 2)
    if payload.remark is not None and payload.remark.strip() != fee.remark:
        fee.remark = payload.remark.strip()
    if fee.saved_amount > fee.original_amount:
        raise FeeError("节约费用不能大于原价")
    if payload.status is not None and payload.status != fee.status:
        changes.append(f"状态：{fee.status} → {payload.status}")
        fee.status = payload.status
        if payload.status == "已缴费":
            fee.paid_on = payload.paid_on or date.today()
        else:
            fee.paid_on = None
    elif payload.paid_on is not None and fee.status == "已缴费":
        fee.paid_on = payload.paid_on
    if not changes:
        session.rollback()
        return _serialize(fee, asset)
    fee.updated_at = utcnow()
    session.add(fee)
    _add_activity(
        session,
        fee.asset_id,
        "更新费用",
        "；".join(changes),
        payload.operator,
    )
    session.flush()
    session.commit()
    _update_mirror(session, fee, asset)
    session.refresh(fee)
    return _serialize(fee, asset)


def set_fee_paid(session: Session, fee_id: int, payload: FeePayPayload) -> dict:
    fee = _get_fee(session, fee_id)
    asset = _resolve_asset(session, fee.asset_id)
    if payload.paid:
        fee.status = "已缴费"
        fee.paid_on = payload.paid_on or date.today()
        title = "确认费用已缴"
        detail = f"{fee.fee_type}：{fee.title}（实付 ¥{_payable(fee):g}）"
    else:
        fee.status = "待缴费"
        fee.paid_on = None
        title = "撤销费用缴费"
        detail = f"{fee.fee_type}：{fee.title} 已恢复为待缴费"
    fee.updated_at = utcnow()
    session.add(fee)
    _add_activity(session, fee.asset_id, title, detail, payload.operator)
    session.flush()
    session.commit()
    _update_mirror(session, fee, asset)
    session.refresh(fee)
    return _serialize(fee, asset)


def delete_fee(session: Session, fee_id: int, operator: str = "") -> dict:
    fee = _get_fee(session, fee_id)
    info = {"id": fee.id, "title": fee.title, "asset_id": fee.asset_id}
    mirror_id = fee.deadline_id
    session.delete(fee)
    session.flush()
    _add_activity(
        session,
        info["asset_id"],
        "删除费用",
        f"{info['title']} 已从费用台账移除",
        operator,
    )
    session.commit()
    if mirror_id:
        ip_service.delete_deadline(session, mirror_id, operator, sync_fee=False)
    return info


def generate_plan(session: Session, payload: FeePlanGeneratePayload) -> dict:
    preview = plan_candidates(session, payload.source_year, payload.target_year)
    candidates = preview["candidates"]
    selected_ids = set(payload.ids)
    if selected_ids:
        candidates = [item for item in candidates if item["id"] in selected_ids]
    elif not candidates:
        return {"created": [], "skipped": [], "target_year": payload.target_year}
    factor = 1 + payload.growth_percent / 100
    created: list[dict] = []
    skipped: list[dict] = []
    sources = {
        fee.id: fee
        for fee in session.scalars(
            select(FeeRecord).where(FeeRecord.id.in_([item["id"] for item in candidates]))
        ).all()
    }
    for item in candidates:
        source = sources.get(item["id"])
        if source is None:
            skipped.append({"id": item["id"], "reason": "来源记录已不存在"})
            continue
        asset = session.get(IpAsset, source.asset_id)
        if asset is None:
            skipped.append({"id": item["id"], "reason": "关联案件已不存在"})
            continue
        due_on = _shift_year(source.due_on, payload.target_year - payload.source_year)
        try:
            record = create_fee(
                session,
                FeeRecordCreate(
                    asset_id=source.asset_id,
                    title=source.title,
                    fee_type=source.fee_type,
                    patent_no=source.patent_no,
                    department=source.department,
                    annuity_year=source.annuity_year + 1,
                    due_on=due_on,
                    original_amount=round(source.original_amount * factor, 2),
                    saved_amount=round(source.saved_amount * factor, 2),
                    status="待缴费",
                    remark=f"由 {payload.source_year} 年计划生成",
                    operator=payload.operator,
                ),
            )
        except FeeError as exc:
            skipped.append({"id": item["id"], "reason": str(exc)})
            continue
        created.append(record)
    return {"created": created, "skipped": skipped, "target_year": payload.target_year}
