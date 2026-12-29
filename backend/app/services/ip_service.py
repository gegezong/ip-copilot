import calendar
from datetime import date, datetime, timedelta, timezone
import json
import re

from sqlalchemy import Date, String, and_, case, cast, delete, false, func, or_, select, update
from sqlalchemy.orm import Session

from app.models.auth import User, UserSession
from app.models.ip import (
    Activity,
    AssetTransition,
    CommunicationLog,
    Deadline,
    IpAsset,
    IpDocument,
    ProgressEvent,
    ReviewItem,
    Task,
)
from app.models.system import WorkflowTemplate
from app.core.time import utcnow
from app.schemas.ip import (
    AssetCreate,
    AssetUpdate,
    BatchTransitionCreate,
    DeadlineCreate,
    DeadlineHandle,
    DeadlineOverdueHandle,
    DeadlineUpdate,
    OverdueHandle,
    ProgressEventCreate,
    ProgressEventUpdate,
    TaskCreate,
    TeamMemberCreate,
    TeamMemberUpdate,
    TransitionCreate,
)
from app.services import settings_service, todo_service

ACTIVE_STAGES = ("撰写中", "审核中", "待提交", "提交跟进", "已受理", "待答复")
STAGE_ORDER = (
    "草稿",
    "撰写中",
    "审核中",
    "待提交",
    "提交跟进",
    "已受理",
    "待答复",
    "已授权",
    "已驳回",
    "已失效",
)
# 列表筛选「已归档（全部）」使用的前端聚合值，匹配所有归档终态
ARCHIVED_STAGE_FILTER = "__closed__"
STAGE_HINTS = {
    "草稿": "尚未正式提交，可继续补充",
    "撰写中": "完善申请文件与技术交底",
    "审核中": "等待复核与反馈",
    "待提交": "材料齐备，准备递交",
    "提交跟进": "等待受理与官方回执",
    "已受理": "官方已受理，进入审查程序",
    "待答复": "收到审查意见，准备答复材料",
}

# 概览页生命周期饼图：「进行中」按管理含义细分的口径。
# 每项 = (名称, 包含的工作流阶段, 色调, 悬浮说明=所含阶段列表)。
# 分组依据「球在谁手里」：内部处理（己方）→ 提交跟进（代理/递交）→ 官方审查（官方）。
LIFECYCLE_PHASES = (
    (
        "内部处理",
        ("草稿", "撰写中", "审核中", "待提交", "待答复"),
        "beige",
        "草稿、撰写中、审核中、待提交、待答复",
    ),
    (
        "提交跟进",
        ("提交跟进",),
        "blue",
        "提交跟进",
    ),
    (
        "官方审查",
        ("已受理",),
        "cyan",
        "已受理",
    ),
)

STAGE_TONE = {
    "草稿": "gray",
    "撰写中": "beige",
    "审核中": "violet",
    "待提交": "green",
    "提交跟进": "blue",
    "已受理": "cyan",
    "待答复": "violet",
    "已授权": "green",
    "已驳回": "red",
    "已失效": "gray",
}

CHECKLIST_POOL = [
    [
        "权利要求中的关键技术术语与说明书一致",
        "附图符号与正文引用一一对应",
        "申请主体、发明人信息已核对",
    ],
    [
        "说明书与权利要求书的保护范围一致",
        "技术方案、实施方式与术语表述已核对",
        "独立权利要求、从属关系与引用无误",
    ],
    [
        "提交文件与文件清单一致",
        "申请主体与发明人信息已核对",
        "已确认收件及后续办理时间",
    ],
]

# 进入这些阶段时自动派发待复核事项：阶段 -> (事项标题, 复核要点)
REVIEW_TEMPLATES = {
    "审核中": ("说明书与权利要求复核", CHECKLIST_POOL[1]),
    "待提交": ("提交材料复核", CHECKLIST_POOL[2]),
}


def _due_meta(due_on: date | None) -> tuple[int | None, str]:
    if not due_on:
        return None, "待定"
    days = (due_on - date.today()).days
    if days < 0:
        return days, "已逾期"
    if days == 0:
        return days, "今天到期"
    return days, f"{days} 天后到期"


_INVENTOR_SEPARATORS = re.compile(r"[、,，;；/]+")


def normalize_inventors(value: str | None) -> str:
    """规范发明人串：顿号/逗号/分号等分隔统一改为单个空格，人名内部空白折叠。

    空格是发明人之间的正式分隔符，因此已用空格分隔的串原样保留（不按空格再拆分）。
    """
    parts = []
    for chunk in _INVENTOR_SEPARATORS.split((value or "").strip()):
        name = re.sub(r"\s+", " ", chunk).strip()
        if name:
            parts.append(name)
    return " ".join(parts)


def _first_name(inventors: str) -> str:
    """取第一发明人（发明人串已规范为空格分隔）。"""
    parts = normalize_inventors(inventors).split(" ")
    return parts[0] if parts and parts[0] else ""


def _overdue_meta(asset: IpAsset) -> tuple[int | None, str, bool]:
    """返回 (days_left, due_label, 是否仍处于逾期待处理态)。

    已归档案件不再算逾期；已标记「已处理」的逾期不再标红，标签改为「逾期已处理」。
    """
    days, label = _due_meta(asset.due_on)
    active = asset.stage not in settings_service.CLOSED_STAGES
    resolved = (getattr(asset, "overdue_action", "") or "") == "已处理"
    overdue = bool(active and days is not None and days < 0 and not resolved)
    if days is not None and days < 0 and active and resolved:
        label = "逾期已处理"
    return days, label, overdue


def _validate_legal_status(session: Session, status: str) -> str:
    """法律状态需在字典中（阶段与法律状态已解耦，允许人工指定但值必须合法）。"""
    known = settings_service.enabled_options(session, "legal_status")
    if known and status not in known:
        raise ValueError(f"法律状态「{status}」不在法律状态字典中")
    return status


def _parse_custom_fields(asset: IpAsset) -> dict[str, str]:
    """解析案件自定义字段值；损坏或空值时返回空字典。"""
    try:
        data = json.loads(asset.custom_fields or "{}")
    except (ValueError, TypeError):
        return {}
    if not isinstance(data, dict):
        return {}
    return {
        str(key): str(value)
        for key, value in data.items()
        if isinstance(key, str) and value is not None and str(value) != ""
    }


def _custom_expr(key: str):
    """自定义字段的 SQL 表达式（仅允许合法 cf_ 键，避免 JSON 路径注入）。"""
    key = str(key or "").strip()
    if not re.fullmatch(settings_service.CUSTOM_FIELD_KEY_PATTERN, key):
        return None
    return cast(func.json_extract(IpAsset.custom_fields, f'$."{key}"'), String)


def _asset_brief(asset: IpAsset, doc_count: int = 0) -> dict:
    days, label, overdue = _overdue_meta(asset)
    return {
        "id": asset.id,
        "case_no": asset.case_no,
        "name": asset.name,
        "ip_type": asset.ip_type,
        "stage": asset.stage,
        "stage_tone": STAGE_TONE.get(asset.stage, "gray"),
        "legal_status": asset.legal_status,
        "company": asset.company,
        "center": asset.center,
        "agency": asset.agency,
        "owner": asset.owner,
        "first_inventor": asset.first_inventor,
        "inventors": asset.inventors,
        "applicant": asset.applicant,
        "application_no": asset.application_no,
        "grant_no": asset.grant_no,
        "filed_on": asset.filed_on,
        "granted_on": asset.granted_on,
        "rejected_on": asset.rejected_on,
        "terminated_on": asset.terminated_on,
        "due_on": asset.due_on,
        "due_label": label,
        "days_left": days,
        "overdue": overdue,
        "overdue_days": abs(days) if overdue and days is not None else 0,
        "overdue_action": asset.overdue_action or "",
        "overdue_note": asset.overdue_note or "",
        "overdue_handled_at": asset.overdue_handled_at,
        "overdue_handled_by": asset.overdue_handled_by or "",
        "pledge_status": asset.pledge_status,
        "rd_code": asset.rd_code,
        "note": asset.note,
        "custom_fields": _parse_custom_fields(asset),
        "document_count": doc_count,
    }


def _doc_counts(session: Session) -> dict[int, int]:
    rows = session.execute(
        select(IpDocument.asset_id, func.count(IpDocument.id)).group_by(
            IpDocument.asset_id
        )
    ).all()
    return {asset_id: count for asset_id, count in rows}


def _valid_option(value: str | None) -> bool:
    return bool(value) and value not in ("NaT", "nan", "-", "无")


def _owner_options(session: Session) -> list[str]:
    """负责人候选取并集：启用成员姓名 + 历史案件 owner 去重。"""
    names: set[str] = set()
    for (name,) in session.execute(
        select(User.display_name).where(User.active.is_(True))
    ).all():
        if _valid_option(name):
            names.add(name)
    for (name,) in session.execute(
        select(IpAsset.owner)
        .distinct()
        .where(IpAsset.owner.isnot(None), IpAsset.owner != "")
    ).all():
        if _valid_option(name):
            names.add(name)
    return sorted(names)


def _fee_map(
    session: Session, asset_ids: list[int]
) -> dict[int, tuple[date, str, float]]:
    """每个案件优先取待缴年费，其次取最近一次已缴记录。"""
    if not asset_ids:
        return {}
    rows = session.execute(
        select(Deadline.asset_id, Deadline.due_on, Deadline.status, Deadline.amount)
        .where(Deadline.asset_id.in_(asset_ids), Deadline.kind == "年费缴纳")
        .order_by(Deadline.due_on.asc())
    ).all()
    result: dict[int, tuple[date, str, float]] = {}
    for asset_id, due_on, status, amount in rows:
        current = result.get(asset_id)
        if status != "已完成":
            if current is None or current[1] == "已完成" or due_on < current[0]:
                result[asset_id] = (due_on, status, float(amount or 0))
        elif current is None:
            result[asset_id] = (due_on, status, float(amount or 0))
    return result


# 列表「日期范围筛选」支持的日期字段：受理日期 / 授权日期为案件表字段，缴费日期取年费缴纳期限
ASSET_DATE_FIELDS = {
    "filed_on": IpAsset.filed_on,
    "granted_on": IpAsset.granted_on,
    "rejected_on": IpAsset.rejected_on,
    "terminated_on": IpAsset.terminated_on,
    "fee_due": None,  # 特殊处理：来自 Deadline 表（kind=年费缴纳）
}

# 列表「自定义排序」支持的字段：均为案件表普通列；年费金额来自期限派生值，不支持服务端排序
ASSET_ORDER_FIELDS = {
    "case_no": IpAsset.case_no,
    "grant_no": IpAsset.grant_no,
    "name": IpAsset.name,
    "ip_type": IpAsset.ip_type,
    "stage": IpAsset.stage,
    "legal_status": IpAsset.legal_status,
    "company": IpAsset.company,
    "agency": IpAsset.agency,
    "owner": IpAsset.owner,
    "filed_on": IpAsset.filed_on,
    "granted_on": IpAsset.granted_on,
    "rejected_on": IpAsset.rejected_on,
    "terminated_on": IpAsset.terminated_on,
    "due_on": IpAsset.due_on,
}


def _asset_order_clauses(order_by: str, order_dir: str, sort_rules: str = "") -> list:
    """自定义排序：支持按拖拽优先级的多字段排序；空字符串与 NULL 一律排在最后。"""
    rules: list[tuple[object, str]] = []
    if sort_rules:
        try:
            parsed = json.loads(sort_rules)
            if isinstance(parsed, list):
                for item in parsed[:8]:
                    if not isinstance(item, dict):
                        continue
                    key = str(item.get("field", "")).strip()
                    col = ASSET_ORDER_FIELDS.get(key) or _custom_expr(key)
                    direction = "asc" if item.get("dir") == "asc" else "desc"
                    if col is not None and all(c is not col for c, _ in rules):
                        rules.append((col, direction))
        except (ValueError, TypeError):
            rules = []
    if not rules:
        key = (order_by or "").strip()
        col = ASSET_ORDER_FIELDS.get(key) or _custom_expr(key)
        if col is None:
            return [IpAsset.filed_on.desc(), IpAsset.id.desc()]
        rules = [(col, "asc" if (order_dir or "").lower() == "asc" else "desc")]

    clauses: list = []
    for col, direction in rules:
        ordered = col.asc() if direction == "asc" else col.desc()
        # 空值后置标志位：非空=0 排前，空串/NULL=1 排后
        clauses.append(case((col == "", 1), (col.is_(None), 1), else_=0).asc())
        clauses.append(ordered)
    clauses.append(IpAsset.id.desc())
    return clauses


# 多维表格条件筛选：只允许案件表已知列，杜绝 SQL 注入与任意字段访问
VIEW_FILTER_FIELDS = {
    "name": IpAsset.name,
    "case_no": IpAsset.case_no,
    "ip_type": IpAsset.ip_type,
    "company": IpAsset.company,
    "center": IpAsset.center,
    "agency": IpAsset.agency,
    "first_inventor": IpAsset.first_inventor,
    "inventors": IpAsset.inventors,
    "application_no": IpAsset.application_no,
    "grant_no": IpAsset.grant_no,
    "stage": IpAsset.stage,
    "legal_status": IpAsset.legal_status,
    "owner": IpAsset.owner,
    "due_on": IpAsset.due_on,
    "filed_on": IpAsset.filed_on,
    "granted_on": IpAsset.granted_on,
    "rejected_on": IpAsset.rejected_on,
    "terminated_on": IpAsset.terminated_on,
    "note": IpAsset.note,
}


def _view_field(key: str):
    """按字段键取内置列或自定义字段表达式。"""
    return VIEW_FILTER_FIELDS.get(key) or _custom_expr(key)


def _apply_view_conditions(stmt, conditions: str):
    """应用多维表格式条件筛选（JSON），条件与分页/总数共用同一 stmt。"""
    if not conditions:
        return stmt
    try:
        payload = json.loads(conditions)
    except (ValueError, TypeError):
        return stmt
    if not isinstance(payload, dict) or not isinstance(payload.get("conditions"), list):
        return stmt
    clauses = []
    for item in payload["conditions"][:20]:
        if not isinstance(item, dict):
            continue
        col = _view_field(str(item.get("field", "")).strip())
        op = str(item.get("op", "")).strip()
        val = str(item.get("value", "") or "").strip()
        if col is None:
            continue
        is_date = isinstance(col.type, Date)
        if op == "empty":
            clauses.append(or_(col.is_(None), col == ""))
            continue
        if op == "not_empty":
            clauses.append(and_(col.is_not(None), col != ""))
            continue
        if not val:
            continue
        if is_date:
            if val.startswith("preset:"):
                today = date.today()
                key = val[7:]
                weekday = (today.weekday())  # 周一=0
                start = end = None
                if key == "today":
                    start = end = today
                elif key == "tomorrow":
                    start = end = today + timedelta(days=1)
                elif key == "yesterday":
                    start = end = today - timedelta(days=1)
                elif key == "this_week":
                    start, end = today - timedelta(days=weekday), today + timedelta(days=6 - weekday)
                elif key == "last_week":
                    start, end = today - timedelta(days=weekday + 7), today - timedelta(days=weekday + 1)
                elif key == "this_month":
                    start = today.replace(day=1)
                    end = start.replace(day=calendar.monthrange(start.year, start.month)[1])
                elif key == "last_month":
                    end = today.replace(day=1) - timedelta(days=1)
                    start = end.replace(day=1)
                elif key == "last_7_days":
                    start, end = today - timedelta(days=6), today
                elif key == "next_7_days":
                    start, end = today, today + timedelta(days=6)
                elif key == "last_30_days":
                    start, end = today - timedelta(days=29), today
                elif key == "next_30_days":
                    start, end = today, today + timedelta(days=29)
                if start and end:
                    in_range = and_(col >= start, col <= end)
                    clauses.append(or_(col.is_(None), ~in_range) if op == "neq" else in_range)
                continue
            day_val = val[5:] if val.startswith("date:") else val
            try:
                day = date.fromisoformat(day_val[:10])
            except ValueError:
                continue
            if op == "eq":
                clauses.append(col == day)
            elif op == "neq":
                clauses.append(or_(col.is_(None), col != day))
            elif op == "gt":
                clauses.append(col > day)
            elif op == "lt":
                clauses.append(col < day)
            elif op == "contains":
                clauses.append(cast(col, String).ilike(f"%{val}%"))
            elif op == "not_contains":
                clauses.append(or_(col.is_(None), cast(col, String).notilike(f"%{val}%")))
        else:
            if op == "eq":
                clauses.append(col == val)
            elif op == "neq":
                clauses.append(or_(col.is_(None), col != val))
            elif op == "gt":
                clauses.append(col > val)
            elif op == "lt":
                clauses.append(col < val)
            elif op == "contains":
                clauses.append(col.ilike(f"%{val}%"))
            elif op == "not_contains":
                clauses.append(or_(col.is_(None), col.notilike(f"%{val}%")))
    if not clauses:
        return stmt
    combined = or_(*clauses) if payload.get("logic") == "or" else and_(*clauses)
    return stmt.where(combined)


def _apply_search_text(stmt, search_text: str, search_fields: str):
    """工具条「搜索」：在选中字段范围内做 OR 模糊匹配，字段限定在案件列白名单内。"""
    text = search_text.strip()
    if not text:
        return stmt
    allowed = [
        name.strip()
        for name in search_fields.split(",")
        if _view_field(name.strip()) is not None
    ]
    if not allowed:
        return stmt.where(false())
    like = f"%{text}%"
    clauses = []
    for name in allowed:
        col = _view_field(name)
        clauses.append(cast(col, String).ilike(like) if isinstance(col.type, Date) else col.ilike(like))
    return stmt.where(or_(*clauses))


def _assets_stmt(
    search: str = "",
    stage: str = "",
    ip_type: str = "",
    company: str = "",
    center: str = "",
    owner: str = "",
    agency: str = "",
    legal_status: str = "",
    date_field: str = "",
    date_from: date | None = None,
    date_to: date | None = None,
    conditions: str = "",
    search_text: str = "",
    search_fields: str = "",
):
    """案件列表与「全选列表」共用的筛选条件，保证两者口径一致。"""
    stmt = select(IpAsset)
    if search:
        like = f"%{search.strip()}%"
        stmt = stmt.where(
            or_(
                IpAsset.name.ilike(like),
                IpAsset.case_no.ilike(like),
                IpAsset.first_inventor.ilike(like),
                IpAsset.inventors.ilike(like),
                IpAsset.application_no.ilike(like),
                IpAsset.grant_no.ilike(like),
            )
        )
    if stage:
        if stage == ARCHIVED_STAGE_FILTER:
            stmt = stmt.where(IpAsset.stage.in_(settings_service.CLOSED_STAGES))
        else:
            stmt = stmt.where(IpAsset.stage == stage)
    if ip_type:
        stmt = stmt.where(IpAsset.ip_type == ip_type)
    if legal_status:
        stmt = stmt.where(IpAsset.legal_status == legal_status)
    if company:
        stmt = stmt.where(IpAsset.company == company)
    if center:
        stmt = stmt.where(IpAsset.center == center)
    if owner:
        stmt = stmt.where(IpAsset.owner == owner)
    if agency:
        stmt = stmt.where(IpAsset.agency == agency)
    # 日期指定/范围筛选：只给了一端就是「从某日起」/「到某日止」，两端一致即指定日期
    if date_from or date_to:
        field = (date_field or "filed_on").strip()
        if field == "fee_due":
            sub = select(Deadline.asset_id).where(Deadline.kind == "年费缴纳")
            if date_from:
                sub = sub.where(Deadline.due_on >= date_from)
            if date_to:
                sub = sub.where(Deadline.due_on <= date_to)
            stmt = stmt.where(IpAsset.id.in_(sub))
        else:
            col = ASSET_DATE_FIELDS.get(field, IpAsset.filed_on)
            if date_from:
                stmt = stmt.where(col >= date_from)
            if date_to:
                stmt = stmt.where(col <= date_to)
    return _apply_search_text(_apply_view_conditions(stmt, conditions), search_text, search_fields)


def list_asset_ids(
    session: Session,
    search: str = "",
    stage: str = "",
    ip_type: str = "",
    company: str = "",
    center: str = "",
    owner: str = "",
    agency: str = "",
    legal_status: str = "",
    date_field: str = "",
    date_from: date | None = None,
    date_to: date | None = None,
    conditions: str = "",
    search_text: str = "",
    search_fields: str = "",
) -> dict:
    """按当前筛选条件返回全部案件 ID（不分页），供批量处理「全选列表」跨页选择。"""
    stmt = _assets_stmt(
        search, stage, ip_type, company, center, owner, agency,
        legal_status, date_field, date_from, date_to, conditions,
        search_text=search_text, search_fields=search_fields,
    )
    ids = session.scalars(
        stmt.with_only_columns(IpAsset.id).order_by(
            IpAsset.filed_on.desc(), IpAsset.id.desc()
        )
    ).all()
    return {"ids": list(ids), "total": len(ids)}


def list_assets(
    session: Session,
    search: str = "",
    stage: str = "",
    ip_type: str = "",
    company: str = "",
    center: str = "",
    owner: str = "",
    agency: str = "",
    page: int = 1,
    page_size: int = 10,
    asset_ids: list[int] | None = None,
    legal_status: str = "",
    date_field: str = "",
    date_from: date | None = None,
    date_to: date | None = None,
    order_by: str = "",
    order_dir: str = "desc",
    conditions: str = "",
    sort_rules: str = "",
    search_text: str = "",
    search_fields: str = "",
) -> dict:
    stmt = _assets_stmt(
        search, stage, ip_type, company, center, owner, agency,
        legal_status, date_field, date_from, date_to, conditions,
        search_text=search_text, search_fields=search_fields,
    )
    if asset_ids is not None:
        stmt = stmt.where(IpAsset.id.in_(asset_ids))

    total = session.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = session.scalars(
        stmt.order_by(*_asset_order_clauses(order_by, order_dir, sort_rules))
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    counts = _doc_counts(session)
    fees = _fee_map(session, [item.id for item in rows])
    items = []
    for item in rows:
        brief = _asset_brief(item, counts.get(item.id, 0))
        fee = fees.get(item.id)
        brief["fee_due"] = fee[0] if fee else None
        brief["fee_status"] = fee[1] if fee else ""
        brief["fee_amount"] = fee[2] if fee else 0
        items.append(brief)
    return {
        "items": items,
        "total": total,
        "page": page,
        "page_size": page_size,
        "filters": {
            "stages": settings_service.stage_names(session) or list(STAGE_ORDER),
            "types": settings_service.enabled_options(session, "ip_type")
            or ["发明专利", "实用新型", "外观设计", "软件著作权"],
            "companies": settings_service.enabled_options(session, "company"),
            "owners": _owner_options(session),
            "agencies": settings_service.enabled_options(session, "agency"),
        },
    }


def get_asset(session: Session, asset_id: int) -> dict | None:
    asset = session.get(IpAsset, asset_id)
    if not asset:
        return None
    counts = _doc_counts(session)
    detail = _asset_brief(asset, counts.get(asset.id, 0))
    deadlines = session.scalars(
        select(Deadline)
        .where(Deadline.asset_id == asset.id)
        .order_by(Deadline.due_on.asc())
    ).all()
    tasks = session.scalars(
        select(Task).where(Task.asset_id == asset.id).order_by(Task.created_at.desc())
    ).all()
    documents = session.scalars(
        select(IpDocument)
        .where(IpDocument.asset_id == asset.id)
        .order_by(IpDocument.created_at.desc())
    ).all()
    activities = session.scalars(
        select(Activity)
        .where(Activity.asset_id == asset.id)
        .order_by(Activity.created_at.desc())
        .limit(20)
    ).all()
    detail["deadlines"] = []
    for item in deadlines:
        days, label = _due_meta(item.due_on)
        if item.status == "已完成":
            label = "已完成"
        detail["deadlines"].append(
            {
                "id": item.id,
                "title": item.title,
                "kind": item.kind,
                "due_on": item.due_on,
                "status": item.status,
                "verified": item.verified,
                "amount": float(item.amount or 0),
                "note": item.note,
                "days_left": days,
                "due_label": label,
                "overdue": item.status != "已完成" and days is not None and days < 0,
            }
        )
    fee = next(
        (d for d in deadlines if d.kind == "年费缴纳" and d.status != "已完成"), None
    ) or next((d for d in deadlines if d.kind == "年费缴纳"), None)
    detail["fee_due"] = fee.due_on if fee else None
    detail["fee_status"] = fee.status if fee else ""
    detail["fee_amount"] = float(fee.amount or 0) if fee else 0
    detail["tasks"] = [
        {
            "id": item.id,
            "title": item.title,
            "assignee": item.assignee,
            "status": item.status,
            "priority": item.priority,
            "due_on": item.due_on,
            "kind": item.kind,
        }
        for item in tasks
    ]
    # 关联材料只统计可下载的有效文件：磁盘上没有对应文件的一律不展示，
    # 避免"台账登记"式的幽灵条目出现在列表与文件数里
    from app.core.config import settings

    upload_root = (settings.upload_dir / str(asset.id)).resolve()
    detail["documents"] = [
        {
            "id": item.id,
            "name": item.name,
            "category": item.category,
            "version": item.version,
            "size_bytes": item.size_bytes,
            "created_at": item.created_at,
        }
        for item in documents
        if (upload_root / item.name).is_file()
    ]
    communications = session.scalars(
        select(CommunicationLog)
        .where(CommunicationLog.asset_id == asset.id)
        .order_by(CommunicationLog.happened_on.desc(), CommunicationLog.id.desc())
    ).all()
    detail["communications"] = [
        {
            "id": item.id,
            "kind": item.kind,
            "contact": item.contact,
            "happened_on": item.happened_on,
            "summary": item.summary,
            "content": item.content,
            "file_name": item.file_name,
            "mime_type": item.mime_type,
            "size_bytes": item.size_bytes,
            "created_by": item.created_by,
            "created_at": item.created_at,
        }
        for item in communications
    ]
    detail["activities"] = [
        {
            "id": item.id,
            "title": item.title,
            "detail": item.detail,
            "operator": _activity_operator(item),
            "category": activity_category(item.title),
            "created_at": item.created_at,
        }
        for item in activities
    ]
    next_task = next(
        (task for task in tasks if task.status not in ("已完成", "已取消")), None
    )
    # 没有未完成任务时，优先指向最紧急的未完成期限，而不是给一个与当前工作无关的阶段提示
    pending_deadline = next((d for d in deadlines if d.status != "已完成"), None)
    if next_task:
        detail["next_action"] = {
            "title": next_task.title,
            "due_on": next_task.due_on,
            "assignee": next_task.assignee,
            "kind": next_task.kind,
        }
    elif pending_deadline:
        detail["next_action"] = {
            "title": f"{pending_deadline.kind}：{pending_deadline.title}",
            "due_on": pending_deadline.due_on,
            "assignee": asset.owner,
            "kind": pending_deadline.kind,
        }
    else:
        detail["next_action"] = {
            "title": STAGE_HINTS.get(asset.stage, "跟进案件进展"),
            "due_on": asset.due_on,
            "assignee": asset.owner,
            "kind": asset.stage,
        }
    template_nodes = settings_service.template_stage_flow(
        session, asset.template_id, asset.stage
    )
    if template_nodes:
        for item in template_nodes:
            item["stage"] = item["name"]
            item["kind"] = "step"
            item["date"] = ""
            item["chips"] = []
        detail["stage_flow"] = template_nodes
        detail["stage_groups"] = _template_groups(template_nodes)
        detail["flow_lanes"] = [
            {"name": "流程阶段", "nodes": [node["name"] for node in template_nodes]}
        ]
        detail["flow_condition"] = None
    else:
        nodes, groups, lanes = lifecycle_flow(session, asset)
        detail["stage_flow"] = nodes
        detail["stage_groups"] = groups
        detail["flow_lanes"] = lanes
        detail["flow_condition"] = lifecycle_condition(asset)
    detail["workflow"] = workflow_context(session, asset)
    detail["transitions"] = list_transitions(session, asset.id)
    # 生命周期事件账本：时间线 + 当前状态下可执行的下一步动作
    from app.services import lifecycle_service

    detail["lifecycle_events"] = lifecycle_service.list_events(session, asset.id)
    detail["lifecycle_actions"] = lifecycle_service.next_actions(session, asset)
    detail["lifecycle_summary"] = lifecycle_service.summary(session, asset)
    return detail


# ---------------------------------------------------------------------------
# 生命周期线路：抽象阶段（卡片）→ 细节节点（流程）
# ---------------------------------------------------------------------------
LIFECYCLE_NODES = [
    {
        "name": "交底登记",
        "stage": "交底登记",
        "kind": "step",
        "hint": "确认技术方案与发明人信息",
    },
    {
        "name": "申请撰写",
        "stage": "申请撰写",
        "kind": "step",
        "hint": "撰写说明书、权利要求与附图",
        "chips": ["草拟", "代理准备"],
    },
    {
        "name": "材料审核",
        "stage": "材料审核",
        "kind": "step",
        "hint": "核验文件完整性与形式要求",
    },
    {
        "name": "申请提交",
        "stage": "申请提交",
        "kind": "step",
        "hint": "递交申请并留存回执",
    },
    {"name": "已受理", "stage": "审查与结案", "kind": "step", "hint": "取得受理通知书"},
    {
        "name": "审查与答复",
        "stage": "审查与结案",
        "kind": "step",
        "hint": "跟进审查意见，收到后及时答复",
    },
    {
        "name": "审查结论",
        "stage": "审查与结案",
        "kind": "gateway",
        "hint": "作出授权或驳回决定",
    },
    {
        "name": "授权",
        "stage": "审查与结案",
        "kind": "step",
        "hint": "办理登记、缴费并归档",
    },
]

LIFECYCLE_STAGES = [
    {"name": "交底登记", "hint": "收录技术交底，确认申请方向"},
    {
        "name": "申请撰写",
        "hint": "撰写申请文件并完成递交前准备",
        "chips": ["草拟", "代理准备"],
    },
    {"name": "材料审核", "hint": "核验申请文件完整性与形式要求"},
    {"name": "申请提交", "hint": "向主管机关递交申请并留存回执"},
    {
        "name": "审查与结案",
        "hint": "跟进审查结论并完成授权归档",
        "chips": ["已受理", "审查与答复", "授权"],
    },
]

LIFECYCLE_LANES = [
    {"name": "申请准备", "nodes": ["交底登记", "申请撰写", "材料审核", "申请提交"]},
    {"name": "审查与结案", "nodes": ["已受理", "审查与答复", "审查结论", "授权"]},
]

# 工作流阶段 → 细节节点下标（用于定位「当前环节」与变更日期）
STAGE_NODE_INDEX = {
    "草稿": 0,
    "撰写中": 1,
    "审核中": 2,
    "待提交": 3,
    # 提交跟进 = 已递交、等官方回执，尚未取得受理通知书，落在「申请提交」环节。
    "提交跟进": 3,
    "已受理": 4,
    "待答复": 5,
}
CLOSED_NODE_INDEX = {"已授权": 7, "已驳回": 6, "已失效": 6}
CONCLUSION_RESULT = {"已授权": "授权", "已驳回": "驳回", "已失效": "终止"}


def _node_dates(session: Session, asset_id: int) -> dict[int, str]:
    """把流转记录映射到细节节点，取最近一次进入该节点的时间。"""
    rows = session.scalars(
        select(AssetTransition)
        .where(AssetTransition.asset_id == asset_id)
        .order_by(AssetTransition.created_at.asc(), AssetTransition.id.asc())
    ).all()
    dates: dict[int, str] = {}
    for row in rows:
        index = STAGE_NODE_INDEX.get(row.to_stage or "")
        if index is None or row.created_at is None:
            continue
        dates[index] = row.created_at.strftime("%Y.%m.%d")
    return dates


def lifecycle_flow(
    session: Session, asset: IpAsset
) -> tuple[list[dict], list[dict], list[dict]]:
    """返回 (细节节点, 抽象阶段, 泳道) 三层数据。"""
    stage = asset.stage or "草稿"
    last = CLOSED_NODE_INDEX.get(stage, STAGE_NODE_INDEX.get(stage, 0))
    result = CONCLUSION_RESULT.get(stage, "待判定")
    dates = _node_dates(session, asset.id)

    nodes: list[dict] = []
    for index, meta in enumerate(LIFECYCLE_NODES):
        if index < last:
            state = "已完成"
        elif index == last:
            state = "当前环节"
        else:
            state = "未开始"
        node = {
            "index": f"{index + 1:02d}",
            "name": meta["name"],
            "stage": meta["stage"],
            "kind": meta["kind"],
            "hint": meta["hint"],
            "state": state,
            "date": dates.get(index, ""),
            "chips": meta.get("chips", []),
        }
        if meta["kind"] == "gateway":
            node["result"] = result
        nodes.append(node)

    groups: list[dict] = []
    for group_index, meta in enumerate(LIFECYCLE_STAGES):
        members = [node for node in nodes if node["stage"] == meta["name"]]
        done = sum(1 for node in members if node["state"] == "已完成")
        has_current = any(node["state"] == "当前环节" for node in members)
        if not members or (done == 0 and not has_current):
            state = "未开始"
        elif done == len(members) and not has_current:
            state = "已完成"
        else:
            state = "当前环节"
        chips = []
        for label in meta.get("chips", []):
            matched = next((node for node in members if node["name"] == label), None)
            chips.append(
                {"label": label, "state": matched["state"] if matched else state}
            )
        dates_in_group = [node["date"] for node in members if node["date"]]
        summary = f"审查结论：{result}" if meta["name"] == "审查与结案" else ""
        groups.append(
            {
                "index": f"{group_index + 1:02d}",
                "name": meta["name"],
                "hint": meta["hint"],
                "state": state,
                "date": max(dates_in_group) if dates_in_group else "",
                "summary": summary,
                "chips": chips,
                "done": done,
                "total": len(members),
            }
        )

    lanes = [
        {"name": lane["name"], "nodes": list(lane["nodes"])} for lane in LIFECYCLE_LANES
    ]
    return nodes, groups, lanes


def lifecycle_condition(asset: IpAsset) -> dict:
    """条件事件节点：进入「待答复」阶段即视为收到审查意见并触发；归档驳回案件保留追溯标记。"""
    stage = asset.stage or ""
    in_progress = stage == "待答复"
    archived_rejected = stage == "已驳回"
    return {
        "index": "C1",
        "name": "待答复",
        "stage": "审查与结案",
        "kind": "condition",
        "hint": "收到审查意见或补正通知时触发",
        "state": (
            "当前环节" if in_progress else ("已触发" if archived_rejected else "未触发")
        ),
        "note": (
            "需答复审查意见"
            if in_progress
            else ("曾需答复或复审" if archived_rejected else "本案无需答复")
        ),
        "date": "",
    }


def _template_groups(nodes: list[dict]) -> list[dict]:
    """模板流程没有抽象阶段，按节点一一映射为阶段卡片。"""
    groups = []
    for index, node in enumerate(nodes):
        groups.append(
            {
                "index": f"{index + 1:02d}",
                "name": node["name"],
                "hint": node.get("hint", ""),
                "state": node["state"],
                "date": "",
                "summary": "",
                "chips": [],
                "done": 1 if node["state"] == "已完成" else 0,
                "total": 1,
            }
        )
    return groups


LIFECYCLE_CLOSE_NOTE = settings_service.LIFECYCLE_CLOSE_NOTE
FEE_DEADLINE_KINDS_ON_TERMINAL = ("年费缴纳", "官费缴纳")


def _validate_lifecycle_dates(
    *,
    filed_on: date | None,
    granted_on: date | None,
    rejected_on: date | None,
    terminated_on: date | None,
    legal_status: str = "",
) -> None:
    """校验事件日期顺序与当前生效态；驳回后可复审恢复，因此驳回日期保留为历史节点。"""
    if rejected_on and filed_on and rejected_on < filed_on:
        raise ValueError("驳回通知日期不能早于申请日")
    if terminated_on:
        if filed_on and terminated_on < filed_on:
            raise ValueError("终止 / 失效日期不能早于申请日")
        if granted_on and terminated_on < granted_on:
            raise ValueError("终止 / 失效日期不能早于授权日期")
        if legal_status == settings_service.REJECTED_LEGAL_STATUS:
            raise ValueError("当前法律状态为「驳回」，请清空终止 / 失效日期或先变更法律状态")


def _apply_lifecycle_effect(session: Session, asset: IpAsset, operator: str = "") -> int:
    """驳回 / 终态生效闭环：关闭未完成的缴费类期限与提醒待办，历史记录不硬删。

    - 驳回态：只停年费类提醒，答复 / 复审类期限继续有效；
    - 终态（视为撤回、主动撤回、放弃、未缴年费终止、期限届满终止、无效，或已归档阶段）：
      关闭所有缴费类期限与逾期提醒待办。
    """
    from app.services import fee_service

    # 注意：CLOSED_STAGES 含「已授权」，授权案件仍维持有效、需继续缴年费，不能视为终态
    terminal = (
        asset.stage in ("已驳回", "已失效")
        or asset.legal_status in settings_service.TERMINAL_LEGAL_STATUSES
    )
    rejected = asset.legal_status == settings_service.REJECTED_LEGAL_STATUS
    if not (terminal or rejected):
        return 0
    kinds = FEE_DEADLINE_KINDS_ON_TERMINAL if terminal else ("年费缴纳",)
    deadlines = session.scalars(
        select(Deadline).where(
            Deadline.asset_id == asset.id,
            Deadline.kind.in_(kinds),
            Deadline.status != "已完成",
        )
    ).all()
    closed = 0
    for item in deadlines:
        item.status = "已完成"
        item.note = f"{LIFECYCLE_CLOSE_NOTE}：{asset.legal_status}"
        fee_service.sync_fee_from_deadline(session, item)
        todo_service.close_deadline_todos(session, item.id, operator=operator or "system")
        closed += 1
    if terminal:
        closed += todo_service.close_overdue_todos(
            session, asset.id, operator=operator or "system"
        )
    return closed


def create_asset(session: Session, payload: AssetCreate, operator: str = "") -> dict:
    year = date.today().year
    prefix = f"PAT-{year}-"
    used = (
        session.scalar(
            select(func.count())
            .select_from(IpAsset)
            .where(IpAsset.case_no.like(f"{prefix}%"))
        )
        or 0
    )
    case_no = f"{prefix}{used + 1:03d}"
    while session.scalar(select(IpAsset).where(IpAsset.case_no == case_no)):
        used += 1
        case_no = f"{prefix}{used + 1:03d}"
    template_id = payload.template_id
    if template_id is not None and session.get(WorkflowTemplate, template_id) is None:
        template_id = None
    inventors = normalize_inventors(payload.inventors or payload.first_inventor)
    first_inventor = (payload.first_inventor or "").strip() or _first_name(inventors)
    due_on = payload.due_on or payload.fee_due
    stage = payload.stage or "撰写中"
    legal_status = (
        _validate_legal_status(session, payload.legal_status)
        if payload.legal_status
        else settings_service.resolve_legal_status(session, stage, "未提交")
    )
    _validate_lifecycle_dates(
        filed_on=payload.filed_on,
        granted_on=payload.granted_on,
        rejected_on=payload.rejected_on,
        terminated_on=payload.terminated_on,
        legal_status=legal_status,
    )
    asset = IpAsset(
        case_no=case_no,
        name=payload.name,
        ip_type=payload.ip_type,
        company=payload.company,
        center=payload.center,
        agency=payload.agency,
        first_inventor=first_inventor,
        inventors=inventors,
        applicant=payload.applicant,
        owner=payload.owner,
        application_no=payload.application_no,
        grant_no=payload.grant_no,
        filed_on=payload.filed_on,
        granted_on=payload.granted_on,
        rejected_on=payload.rejected_on,
        terminated_on=payload.terminated_on,
        rd_code=payload.rd_code,
        pledge_status=payload.pledge_status or "否",
        due_on=due_on,
        note=payload.note,
        stage=stage,
        # 法律状态与阶段解耦：显式指定优先，否则按阶段带出建议值
        legal_status=legal_status,
        template_id=template_id,
    )
    session.add(asset)
    session.flush()
    # 录入年费信息时自动建立一条年费缴纳期限，供概览/期限页提醒
    if payload.fee_due or payload.fee_amount or payload.fee_status:
        fee_deadline = Deadline(
            asset_id=asset.id,
            title="年费缴纳",
            kind="年费缴纳",
            due_on=payload.fee_due or date.today(),
            status=payload.fee_status or "待处理",
            amount=payload.fee_amount or 0,
        )
        session.add(fee_deadline)
        session.flush()
        from app.services import fee_service

        fee_service.create_fee_from_deadline(session, fee_deadline, asset)
    _apply_lifecycle_effect(session, asset)
    # 新建时直接带入的事件日期也进入账本，保证时间线起点完整
    from app.services import lifecycle_service

    for date_field, value in (
        ("filed_on", payload.filed_on),
        ("granted_on", payload.granted_on),
        ("rejected_on", payload.rejected_on),
        ("terminated_on", payload.terminated_on),
    ):
        lifecycle_service.record_snapshot_change(
            session, asset,
            date_field=date_field, old_value=None, new_value=value,
            source="form", operator=operator,
        )
    session.add(
        Activity(
            asset_id=asset.id,
            title="创建案件",
            detail=f"{payload.name} 已登记",
            operator=operator[:64],
        )
    )
    # 待办中心：新建案件触发规则引擎（含进入复核阶段的派发）
    todo_service.sync_case_todos(
        session,
        asset.id,
        "asset_created",
        operator="",
        context={"stage": asset.stage, "to_stage": asset.stage},
    )
    todo_service.sync_case_todos(
        session,
        asset.id,
        "stage_changed",
        operator="",
        context={
            "from_stage": "",
            "to_stage": asset.stage,
            "transition_due": asset.due_on,
        },
    )
    session.commit()
    return _asset_brief(asset)


def update_asset(
    session: Session, asset_id: int, payload: AssetUpdate, operator: str = ""
) -> dict | None:
    asset = session.get(IpAsset, asset_id)
    if not asset:
        return None
    from app.services import lifecycle_service

    # 记录变更前的值，供待办规则引擎判断负责人/期限同步
    old_owner = asset.owner
    old_due_on = asset.due_on
    changes: list[str] = []
    field_labels = {
        "name": "案件名称",
        "case_no": "案件编号",
        "ip_type": "专利类型",
        "company": "所属公司",
        "center": "所属中心",
        "agency": "代理公司",
        "first_inventor": "第一发明人",
        "inventors": "发明人",
        "applicant": "申请人",
        "owner": "负责人",
        "application_no": "申请号",
        "grant_no": "授权号",
        "rd_code": "RD 编号",
        "pledge_status": "质押状态",
        "template_id": "流程模板",
        "legal_status": "法律状态",
    }

    # 案件编号可人工修正，但必须非空且不能与其他案件重复
    if payload.case_no is not None:
        new_case_no = payload.case_no.strip()
        if not new_case_no:
            raise ValueError("案件编号不能为空")
        duplicate = session.scalar(
            select(IpAsset.id).where(IpAsset.case_no == new_case_no, IpAsset.id != asset_id).limit(1)
        )
        if duplicate is not None:
            raise ValueError(f"案件编号「{new_case_no}」已被其他案件使用")
        payload.case_no = new_case_no

    # 法律状态可独立修改，但值需在字典中（与阶段解耦）
    if payload.legal_status is not None:
        _validate_legal_status(session, payload.legal_status)

    # 发明人统一规范为空格分隔，顿号/逗号等历史写法在此收口
    if payload.inventors is not None:
        payload.inventors = normalize_inventors(payload.inventors)

    for field in tuple(field_labels):
        new_val = getattr(payload, field)
        old_val = getattr(asset, field)
        if new_val is not None and old_val != new_val:
            label = field_labels[field]
            changes.append(f"{label}：{old_val or '空'} → {new_val or '空'}")
            setattr(asset, field, new_val)

    for date_field, label in (
        ("filed_on", "申请日"),
        ("granted_on", "授权日"),
        ("due_on", "下一截止日期"),
    ):
        new_val = getattr(payload, date_field)
        old_val = getattr(asset, date_field)
        if new_val is not None and old_val != new_val:
            changes.append(f"{label}：{old_val or '空'} → {new_val}")
            setattr(asset, date_field, new_val)
            if date_field in ("filed_on", "granted_on"):
                lifecycle_service.record_snapshot_change(
                    session, asset,
                    date_field=date_field, old_value=old_val, new_value=new_val,
                    source="form", operator=operator,
                )

    # 事件日期允许显式传 null 清空（如驳回后复审恢复、误填终止日期后撤销）。
    # 任何改动都要在事件账本补记：首次填写记正式事件，修订追加「日期更正」，
    # 原事件行与原始日期永久保留，不会被后续操作覆盖。
    for date_field, label in (
        ("rejected_on", "驳回通知日期"),
        ("terminated_on", "终止 / 失效日期"),
    ):
        if date_field in payload.model_fields_set:
            new_val = getattr(payload, date_field)
            old_val = getattr(asset, date_field)
            if old_val != new_val:
                changes.append(f"{label}：{old_val or '空'} → {new_val or '空'}")
                setattr(asset, date_field, new_val)
                lifecycle_service.record_snapshot_change(
                    session,
                    asset,
                    date_field=date_field,
                    old_value=old_val,
                    new_value=new_val,
                    source="form",
                    operator=operator,
                )

    _validate_lifecycle_dates(
        filed_on=asset.filed_on,
        granted_on=asset.granted_on,
        rejected_on=asset.rejected_on,
        terminated_on=asset.terminated_on,
        legal_status=asset.legal_status,
    )

    if payload.note is not None and payload.note != asset.note:
        changes.append("备注已更新")
        asset.note = payload.note

    if (
        payload.fee_due is not None
        or (payload.fee_status or "").strip()
        or payload.fee_amount is not None
    ):
        fee = session.scalars(
            select(Deadline)
            .where(Deadline.asset_id == asset.id, Deadline.kind == "年费缴纳")
            .order_by(Deadline.due_on.desc())
        ).first()
        created_fee_deadline = False
        if fee is None:
            fee = Deadline(
                asset_id=asset.id,
                title="年费缴纳",
                kind="年费缴纳",
                due_on=payload.fee_due or date.today(),
                status=payload.fee_status or "待处理",
                amount=payload.fee_amount or 0,
            )
            session.add(fee)
            session.flush()
            created_fee_deadline = True
        else:
            if payload.fee_due is not None:
                fee.due_on = payload.fee_due
            if payload.fee_status:
                fee.status = payload.fee_status
            if payload.fee_amount is not None:
                fee.amount = payload.fee_amount
        from app.services import fee_service

        if created_fee_deadline:
            fee_service.create_fee_from_deadline(session, fee, asset)
        else:
            fee_service.sync_fee_from_deadline(session, fee)
        changes.append("年费信息变更")

    _apply_lifecycle_effect(session, asset)

    if changes:
        session.add(
            Activity(
                asset_id=asset.id,
                title="更新案件信息",
                detail="；".join(changes)[:240],
            )
        )
    asset.updated_at = utcnow()
    # 手工改了截止日视为重新排期：清掉上一次的逾期处理标记，按新日期重新判断
    if old_due_on != asset.due_on:
        asset.overdue_action = ""
        asset.overdue_note = ""
        asset.overdue_handled_at = None
        asset.overdue_handled_by = ""
    changed_fields: list[str] = []
    if old_owner != asset.owner:
        changed_fields.append("owner")
    if old_due_on != asset.due_on:
        changed_fields.append("due_on")
    if changed_fields:
        todo_service.sync_case_todos(
            session,
            asset.id,
            "asset_updated",
            operator="",
            context={"changed_fields": changed_fields},
        )
    session.commit()
    return _asset_brief(asset)


# ---------------------------------------------------------------------------
# 专利管理员：阶段 / 法律状态流转
# ---------------------------------------------------------------------------

ACTION_LABELS = {
    "advance": "推进阶段",
    "back": "回退阶段",
    "set_stage": "指定阶段",
    "set_status": "变更法律状态",
    "set_type": "指定类型",
    "close": "归档结案",
    "reopen": "重新激活",
    "lifecycle": "生命周期事件",
}


class TransitionError(Exception):
    """流转规则校验失败；status_code 用于 API 层映射。"""

    def __init__(self, message: str, status_code: int = 409):
        super().__init__(message)
        self.status_code = status_code


def _stage_sequence(session: Session, asset: IpAsset) -> list[str]:
    """优先按案件绑定的流程模板，回退到系统阶段字典（启用项）。"""
    if asset.template_id is not None:
        template = session.get(WorkflowTemplate, asset.template_id)
        if template is not None:
            try:
                stages = json.loads(template.stages)
            except json.JSONDecodeError:
                stages = []
            if stages:
                return stages
    return settings_service.stage_names(session)


def workflow_context(session: Session, asset: IpAsset) -> dict:
    """案件详情页管理员控制台所需的全部上下文。"""
    stages = _stage_sequence(session, asset)
    policy = settings_service.get_workflow_policy(session)
    template = (
        session.get(WorkflowTemplate, asset.template_id)
        if asset.template_id is not None
        else None
    )
    current = stages.index(asset.stage) if asset.stage in stages else None
    is_closed = asset.stage in settings_service.CLOSED_STAGES
    next_stage = (
        stages[current + 1] if current is not None and current + 1 < len(stages) else ""
    )
    prev_stage = stages[current - 1] if current is not None and current > 0 else ""
    active = [
        name
        for name in stages
        if name not in settings_service.CLOSED_STAGES and name != "草稿"
    ]
    operator = policy["current_operator"]
    return {
        "template_id": asset.template_id,
        "template_name": template.name if template else "",
        "stages": stages,
        "all_stages": settings_service.stage_names(session, enabled_only=False),
        "legal_statuses": settings_service.enabled_options(session, "legal_status"),
        "close_stages": list(settings_service.CLOSED_STAGES),
        "current_stage": asset.stage,
        "current_status": asset.legal_status,
        # 推进弹窗的「建议法律状态」默认值（可修改）
        "next_legal_suggestion": (
            settings_service.resolve_legal_status(session, next_stage, asset.legal_status)
            if next_stage
            else ""
        ),
        "current_index": current,
        "next_stage": next_stage,
        "prev_stage": prev_stage,
        "is_closed": is_closed,
        "can_advance": bool(next_stage) and not is_closed,
        "can_back": bool(prev_stage) and policy["allow_back"],
        "reopen_stage": active[0] if active else (stages[0] if stages else "撰写中"),
        "policy": {
            "admins": policy["admins"],
            "current_operator": operator,
            "allow_back": policy["allow_back"],
            "require_note": policy["require_note"],
            "stage_status_map": policy["stage_status_map"],
            "is_admin": settings_service.is_admin(policy, operator),
        },
    }


def sync_all_legal_status(session: Session) -> dict:
    """按「阶段 -> 法律状态」映射校准全部案件，返回变更统计。"""
    policy = settings_service.get_workflow_policy(session)
    known_status = set(settings_service.enabled_options(session, "legal_status"))
    updated = 0
    unmapped: set[str] = set()
    for asset in session.scalars(select(IpAsset)).all():
        mapped = (policy["stage_status_map"].get(asset.stage) or "").strip()
        if not mapped or mapped not in known_status:
            unmapped.add(asset.stage)
            continue
        if asset.legal_status == mapped:
            continue
        session.add(
            Activity(
                asset_id=asset.id,
                title="按流程校准法律状态",
                detail=f"阶段「{asset.stage}」：{asset.legal_status} → {mapped}",
            )
        )
        asset.legal_status = mapped
        updated += 1
    session.commit()
    return {"updated": updated, "unmapped_stages": sorted(unmapped)}


def _resolve_transition(
    session: Session,
    asset: IpAsset,
    payload: TransitionCreate,
    stages: list[str],
    policy: dict,
) -> tuple[str, str]:
    """计算流转后的目标阶段与法律状态，并对非法动作抛出 TransitionError。"""
    action = payload.action
    from_stage = asset.stage
    from_status = asset.legal_status
    known_stages = set(settings_service.stage_names(session, enabled_only=False))
    current = stages.index(from_stage) if from_stage in stages else None
    is_closed = from_stage in settings_service.CLOSED_STAGES
    target = (payload.target or "").strip()
    to_stage = from_stage

    if action == "advance":
        if is_closed:
            raise TransitionError("案件已归档，请先「重新激活」再推进")
        if current is None:
            raise TransitionError("当前阶段不在流程序列中，请改用「指定阶段」")
        if current + 1 >= len(stages):
            raise TransitionError("已是流程最后阶段，可直接归档结案")
        to_stage = stages[current + 1]
    elif action == "back":
        if not policy["allow_back"]:
            raise TransitionError("系统设置已禁止阶段回退", 403)
        if current is None or current == 0:
            raise TransitionError("当前已是流程第一个阶段，无法回退")
        to_stage = stages[current - 1]
    elif action == "set_stage":
        if not target:
            raise TransitionError("请选择目标阶段")
        if target not in known_stages:
            raise TransitionError(f"阶段「{target}」不在阶段字典中")
        to_stage = target
    elif action == "close":
        to_stage = target or "已授权"
        if to_stage not in settings_service.CLOSED_STAGES:
            raise TransitionError("归档只能选择「已授权 / 已驳回 / 已失效」")
    elif action == "reopen":
        if not is_closed:
            raise TransitionError("案件未归档，无需重新激活")
        active = [
            name
            for name in stages
            if name not in settings_service.CLOSED_STAGES and name != "草稿"
        ]
        to_stage = target or (active[0] if active else "撰写中")
        if to_stage in settings_service.CLOSED_STAGES:
            raise TransitionError("重新激活的目标不能是归档阶段")
    elif action == "set_status":
        # 法律状态与阶段解耦：允许仅修改法律状态，不动阶段
        if not (payload.legal_status or "").strip():
            raise TransitionError("请选择目标法律状态")
        to_stage = from_stage
    else:
        raise TransitionError("未知的流转动作")

    # 阶段与法律状态已解耦：显式指定法律状态优先；未指定时按阶段带出建议值，
    # 未配置建议映射时沿用当前状态（不再强制覆盖）
    if (payload.legal_status or "").strip():
        try:
            to_status = _validate_legal_status(session, payload.legal_status.strip())
        except ValueError as exc:
            raise TransitionError(str(exc)) from exc
    else:
        to_status = settings_service.resolve_legal_status(session, to_stage, from_status)

    if to_stage == from_stage and to_status == from_status:
        raise TransitionError("目标阶段与法律状态均与当前一致，无需变更")
    return to_stage, to_status


def apply_transition(
    session: Session, asset_id: int, payload: TransitionCreate
) -> dict | None:
    """执行一次状态 / 工作流变更，写入可审计的变更记录与案件进展。"""
    asset = session.get(IpAsset, asset_id)
    if asset is None:
        return None
    policy = settings_service.get_workflow_policy(session)
    operator = (payload.operator or "").strip() or policy["current_operator"]
    # 权限统一由登录角色把关（main.py 中间件）；operator 仅作为操作记录的留痕字段
    if policy["require_note"] and not (payload.note or "").strip():
        raise TransitionError("系统设置要求填写变更说明")

    stages = _stage_sequence(session, asset)
    from_stage, from_status = asset.stage, asset.legal_status
    note = (payload.note or "").strip()
    follow_up = (payload.follow_up or "").strip()
    contact = (payload.contact or "").strip()

    if payload.action == "set_type":
        new_type = (payload.ip_type or "").strip()
        if not new_type:
            raise TransitionError("请选择目标类型")
        known_types = set(settings_service.enabled_options(session, "ip_type"))
        if known_types and new_type not in known_types:
            raise TransitionError(f"类型「{new_type}」不在类型字典中")
        if new_type == asset.ip_type:
            raise TransitionError("目标类型与当前一致，无需变更")
        from_type = asset.ip_type
        asset.ip_type = new_type
        asset.updated_at = utcnow()
        if payload.due_on is not None:
            asset.due_on = payload.due_on
        session.add(
            AssetTransition(
                asset_id=asset.id,
                action="set_type",
                from_stage=from_stage,
                to_stage=from_stage,
                from_status=from_status,
                to_status=from_status,
                operator=operator,
                note=note,
                due_on=payload.due_on,
                follow_up=follow_up,
                contact=contact,
            )
        )
        detail = f"申请类型 {from_type} → {new_type}；操作人：{operator or '未记录'}"
        if note:
            detail += f"；说明：{note}"
        if payload.due_on:
            detail += f"；截止：{payload.due_on.isoformat()}"
        if follow_up:
            detail += f"；跟进：{follow_up}"
        if contact:
            detail += f"；对接：{contact}"
        session.add(
            Activity(
                asset_id=asset.id,
                title=f"状态流转 · {ACTION_LABELS.get('set_type', '指定类型')}",
                detail=detail[:240],
                operator=operator[:64],
            )
        )
        session.commit()
        return get_asset(session, asset.id)

    to_stage, to_status = _resolve_transition(session, asset, payload, stages, policy)

    asset.stage = to_stage
    asset.legal_status = to_status
    asset.updated_at = utcnow()
    if payload.due_on is not None:
        asset.due_on = payload.due_on
    session.add(
        AssetTransition(
            asset_id=asset.id,
            action=payload.action,
            from_stage=from_stage,
            to_stage=to_stage,
            from_status=from_status,
            to_status=to_status,
            operator=operator,
            note=note,
            due_on=payload.due_on,
            follow_up=follow_up,
            contact=contact,
        )
    )
    parts = []
    if to_stage != from_stage:
        parts.append(f"阶段 {from_stage} → {to_stage}")
    if to_status != from_status:
        parts.append(f"状态 {from_status} → {to_status}")
    detail = f"{'；'.join(parts)}；操作人：{operator or '未记录'}"
    if note:
        detail += f"；说明：{note}"
    if payload.due_on:
        detail += f"；截止：{payload.due_on.isoformat()}"
    if follow_up:
        detail += f"；跟进：{follow_up}"
    if contact:
        detail += f"；对接：{contact}"
    session.add(
        Activity(
            asset_id=asset.id,
            title=f"状态流转 · {ACTION_LABELS.get(payload.action, payload.action)}",
            detail=detail[:240],
            operator=operator[:64],
        )
    )
    if to_stage != from_stage:
        todo_service.sync_case_todos(
            session,
            asset.id,
            "stage_changed",
            operator=operator,
            context={
                "from_stage": from_stage,
                "to_stage": to_stage,
                "transition_due": payload.due_on,
            },
        )
    _apply_lifecycle_effect(session, asset, operator=operator)
    session.commit()
    return get_asset(session, asset.id)


def batch_transition(session: Session, payload: BatchTransitionCreate) -> dict:
    """批量流转：逐件执行，单件失败不影响其它案件。"""
    single = TransitionCreate(
        action=payload.action,
        target=payload.target,
        ip_type=payload.ip_type,
        operator=payload.operator,
        note=payload.note,
        legal_status=payload.legal_status,
        due_on=payload.due_on,
        follow_up=payload.follow_up,
        contact=payload.contact,
    )
    updated: list[int] = []
    skipped: list[dict] = []
    failed: list[dict] = []
    for asset_id in dict.fromkeys(payload.asset_ids):
        if session.get(IpAsset, asset_id) is None:
            failed.append({"asset_id": asset_id, "reason": "案件不存在"})
            continue
        try:
            apply_transition(session, asset_id, single)
            updated.append(asset_id)
        except TransitionError as exc:
            if "无需变更" in str(exc):
                skipped.append({"asset_id": asset_id, "reason": str(exc)})
            else:
                failed.append({"asset_id": asset_id, "reason": str(exc)})
    return {"updated": updated, "skipped": skipped, "failed": failed}


class OverdueError(Exception):
    """逾期处理校验失败，消息直接返回给用户。"""


def handle_overdue(
    session: Session, asset_id: int, payload: OverdueHandle
) -> dict | None:
    """逾期案件处理闭环：延期 / 标记已处理 / 转失效 / 指派跟进。

    每次处理都会写入案件动态（操作人、原因）并同步相关待办：
    - 延期：改截止日并按既有规则同步未完成待办期限；
    - 已处理：关闭该案件的逾期提醒待办；
    - 转失效：流转到归档阶段并关闭全部待办；
    - 指派跟进：更换负责人、同步待办并确保有一条指派给新负责人的逾期跟进待办。
    """
    asset = session.get(IpAsset, asset_id)
    if asset is None:
        return None
    days, _, overdue = _overdue_meta(asset)
    if asset.stage in settings_service.CLOSED_STAGES:
        raise OverdueError("案件已归档，无需逾期处理")
    if not overdue:
        raise OverdueError("案件当前未逾期或已处理，无需再次处理")

    operator = (payload.operator or "").strip()[:64]
    note = (payload.note or "").strip()[:256]
    action = payload.action
    from_stage, from_status = asset.stage, asset.legal_status
    now = utcnow()
    detail_parts = [f"案件逾期 {abs(days or 0)} 天"]

    if action == "延期":
        new_due = payload.new_due_on
        if new_due is None:
            raise OverdueError("请选择延期后的截止日期")
        if new_due <= date.today():
            raise OverdueError("延期后的截止日期必须晚于今天")
        if not note:
            raise OverdueError("请填写延期原因")
        old_due = asset.due_on
        asset.due_on = new_due
        detail_parts.append(f"延期：{old_due} → {new_due}")
        if note:
            detail_parts.append(f"原因：{note}")
        # 同步该案件下原截止日对应的未完成期限，避免期限管理页仍停留在旧日期/逾期态
        for item in session.scalars(
            select(Deadline).where(
                Deadline.asset_id == asset.id,
                Deadline.status != "已完成",
                Deadline.due_on == old_due,
            )
        ).all():
            item.due_on = new_due
    elif action == "已处理":
        detail_parts.append("标记为已处理")
        if note:
            detail_parts.append(f"说明：{note}")
        todo_service.close_overdue_todos(session, asset.id, operator=operator)
    elif action == "转失效":
        to_stage = "已失效"
        to_status = settings_service.resolve_legal_status(session, to_stage, from_status)
        asset.stage = to_stage
        asset.legal_status = to_status
        session.add(
            AssetTransition(
                asset_id=asset.id,
                action="close",
                from_stage=from_stage,
                to_stage=to_stage,
                from_status=from_status,
                to_status=to_status,
                operator=operator,
                note=note or "逾期处理：转失效",
            )
        )
        detail_parts.append(f"转失效：阶段 {from_stage} → {to_stage}")
        if note:
            detail_parts.append(f"原因：{note}")
        todo_service.sync_case_todos(
            session,
            asset.id,
            "stage_changed",
            operator=operator,
            context={"from_stage": from_stage, "to_stage": to_stage},
        )
        todo_service.close_overdue_todos(session, asset.id, operator=operator)
    elif action == "指派跟进":
        assignee = (payload.assignee or "").strip()[:64]
        if not assignee:
            raise OverdueError("请选择或填写跟进负责人")
        old_owner = asset.owner
        asset.owner = assignee
        detail_parts.append(f"指派跟进：{old_owner or '未分配'} → {assignee}")
        if note:
            detail_parts.append(f"说明：{note}")
        if old_owner != assignee:
            todo_service.sync_case_todos(
                session,
                asset.id,
                "asset_updated",
                operator=operator,
                context={"changed_fields": ["owner"]},
            )
        todo_service.assign_overdue_followup(
            session, asset, assignee, operator=operator, note=note
        )
    else:  # pragma: no cover - schema 已限制
        raise OverdueError("未知的逾期处理动作")

    asset.overdue_action = action
    asset.overdue_note = note
    asset.overdue_handled_at = now
    asset.overdue_handled_by = operator
    asset.updated_at = now
    if operator:
        detail_parts.append(f"操作人：{operator}")
    session.add(
        Activity(
            asset_id=asset.id,
            title=f"逾期处理 · {action}",
            detail="；".join(detail_parts)[:240],
            operator=operator[:64],
        )
    )

    if action == "延期":
        # 截止日变化：同步未完成待办的期限（既有规则，按 due_on 刷新）
        todo_service.sync_case_todos(
            session,
            asset.id,
            "asset_updated",
            operator=operator,
            context={"changed_fields": ["due_on"]},
        )
    session.commit()
    return get_asset(session, asset.id)


def list_transitions(session: Session, asset_id: int, limit: int = 30) -> list[dict]:
    rows = session.scalars(
        select(AssetTransition)
        .where(AssetTransition.asset_id == asset_id)
        .order_by(AssetTransition.created_at.desc(), AssetTransition.id.desc())
        .limit(limit)
    ).all()
    return [
        {
            "id": row.id,
            "action": row.action,
            "action_label": ACTION_LABELS.get(row.action, row.action),
            "from_stage": row.from_stage,
            "to_stage": row.to_stage,
            "from_status": row.from_status,
            "to_status": row.to_status,
            "operator": row.operator,
            "note": row.note,
            "created_at": row.created_at,
        }
        for row in rows
    ]


def delete_asset(session: Session, asset_id: int) -> bool:
    from app.core.config import settings

    asset = session.get(IpAsset, asset_id)
    if not asset:
        return False

    # 先批量清理所有关联表（先用 bulk delete 刷 SQL 层，避免 ORM 延迟加载问题）
    from app.models.ip import (
        Activity,
        AssetLifecycleEvent,
        AssetTransition,
        Deadline,
        FeeRecord,
        IpDocument,
        ReviewItem,
        Task,
    )
    from app.models.ai import Conversation

    session.query(FeeRecord).filter(FeeRecord.asset_id == asset_id).delete(
        synchronize_session=False
    )
    session.query(AssetTransition).filter(AssetTransition.asset_id == asset_id).delete(
        synchronize_session=False
    )
    # 案件删除是唯一会移除账本行的场景（主数据已不存在），日常操作永不删事件
    session.query(AssetLifecycleEvent).filter(
        AssetLifecycleEvent.asset_id == asset_id
    ).delete(synchronize_session=False)
    session.query(CommunicationLog).filter(
        CommunicationLog.asset_id == asset_id
    ).delete(synchronize_session=False)
    session.query(IpDocument).filter(IpDocument.asset_id == asset_id).delete(
        synchronize_session=False
    )
    session.query(Activity).filter(Activity.asset_id == asset_id).delete(
        synchronize_session=False
    )
    session.query(Deadline).filter(Deadline.asset_id == asset_id).delete(
        synchronize_session=False
    )
    session.query(ReviewItem).filter(ReviewItem.asset_id == asset_id).delete(
        synchronize_session=False
    )
    session.query(Task).filter(Task.asset_id == asset_id).delete(
        synchronize_session=False
    )
    session.query(Conversation).filter(Conversation.asset_id == asset_id).delete(
        synchronize_session=False
    )
    session.flush()

    # 再清理磁盘文件
    try:
        asset_dir = settings.upload_dir / str(asset_id)
        if asset_dir.exists():
            for f in asset_dir.iterdir():
                if f.is_file():
                    try:
                        f.unlink()
                    except OSError:
                        pass
            try:
                asset_dir.rmdir()
            except OSError:
                pass
    except OSError:
        pass

    # 最后删除资产本身
    session.delete(asset)
    session.commit()
    return True


ACTIVITY_CATEGORIES = ("案件", "流程", "待办", "期限", "系统")
# 动态归类规则：按标题前缀匹配（顺序无关，前缀互不重叠），同时用于 Python 归类与 SQL 过滤。
ACTIVITY_CATEGORY_PREFIXES: dict[str, tuple[str, ...]] = {
    "流程": ("状态流转", "按流程校准", "记录驳回", "登记失效", "生命周期事件"),
    "待办": ("生成待办", "派发复核", "关闭待办", "复核", "完成任务", "更新待办"),
    "期限": (
        "新增期限",
        "更新期限",
        "删除期限",
        "期限办理",
        "逾期处理",
        "年费",
    ),
    "案件": (
        "创建案件",
        "更新案件",
        "删除案件",
        "导入台账",
        "Excel 导入",
        "更新申请进展",
        "上传文档",
        "删除文档",
        "新增沟通",
        "删除沟通",
    ),
}


def activity_category(title: str) -> str:
    """按标题把动态归入「案件 / 流程 / 待办 / 期限 / 系统」之一。"""
    text = title or ""
    for category, prefixes in ACTIVITY_CATEGORY_PREFIXES.items():
        if any(text.startswith(prefix) for prefix in prefixes):
            return category
    return "系统"


def _activity_operator(item: Activity) -> str:
    operator = (item.operator or "").strip()
    if not operator:
        # 兼容旧记录：操作人此前只写在 detail 里（如「……；操作人：管理员」）
        matched = re.search(r"操作人：([^；;]+)", item.detail or "")
        if matched and matched.group(1).strip() not in ("", "未记录"):
            operator = matched.group(1).strip()
    return operator


def _activity_item(item: Activity, asset_names: dict[int, str]) -> dict:
    operator = _activity_operator(item)
    return {
        "id": item.id,
        "title": item.title,
        "detail": item.detail,
        "asset_id": item.asset_id,
        "asset_name": asset_names.get(item.asset_id, "") if item.asset_id else "",
        "operator": operator,
        "category": activity_category(item.title),
        "source": "案件" if item.asset_id else "系统",
        "created_at": item.created_at,
    }


def _activity_asset_names(session: Session, items: list[Activity]) -> dict[int, str]:
    ids = {item.asset_id for item in items if item.asset_id}
    if not ids:
        return {}
    return {
        asset_id: name
        for asset_id, name in session.execute(
            select(IpAsset.id, IpAsset.name).where(IpAsset.id.in_(ids))
        ).all()
    }


def list_activities(
    session: Session,
    *,
    category: str = "",
    keyword: str = "",
    asset_id: int | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    page: int = 1,
    page_size: int = 20,
) -> dict:
    """全部动态（跨全部案件）分页查询，支持分类、关键词、案件与日期过滤。"""
    conditions = []
    if asset_id:
        conditions.append(Activity.asset_id == asset_id)
    if keyword and keyword.strip():
        like = f"%{keyword.strip()}%"
        conditions.append(
            or_(
                Activity.title.like(like),
                Activity.detail.like(like),
                Activity.operator.like(like),
            )
        )
    if date_from:
        conditions.append(
            Activity.created_at >= datetime.combine(date_from, datetime.min.time())
        )
    if date_to:
        conditions.append(
            Activity.created_at
            < datetime.combine(date_to + timedelta(days=1), datetime.min.time())
        )

    # 分类统计（受除分类外的其它筛选条件影响，便于切换标签时看到数量）
    counts_rows = session.execute(
        select(Activity.title).where(*conditions)
    ).all()
    category_counts = {name: 0 for name in ACTIVITY_CATEGORIES}
    for (title,) in counts_rows:
        category_counts[activity_category(title)] += 1

    query_conditions = list(conditions)
    if category and category in ACTIVITY_CATEGORY_PREFIXES:
        query_conditions.append(
            or_(
                *[
                    Activity.title.like(f"{prefix}%")
                    for prefix in ACTIVITY_CATEGORY_PREFIXES[category]
                ]
            )
        )
    elif category == "系统":
        query_conditions.append(
            ~or_(
                *[
                    Activity.title.like(f"{prefix}%")
                    for prefixes in ACTIVITY_CATEGORY_PREFIXES.values()
                    for prefix in prefixes
                ]
            )
        )

    total = session.scalar(
        select(func.count()).select_from(Activity).where(*query_conditions)
    ) or 0
    page = max(1, page)
    page_size = min(max(1, page_size), 100)
    rows = session.scalars(
        select(Activity)
        .where(*query_conditions)
        .order_by(Activity.created_at.desc(), Activity.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    names = _activity_asset_names(session, rows)
    return {
        "items": [_activity_item(item, names) for item in rows],
        "total": total,
        "page": page,
        "page_size": page_size,
        "categories": [
            {"name": name, "count": category_counts[name]}
            for name in ACTIVITY_CATEGORIES
        ],
    }


def dashboard(session: Session) -> dict:
    today = date.today()
    week_end = today + timedelta(days=7)

    active_stage_names = settings_service.active_stages(session) or list(ACTIVE_STAGES)
    closed_stage_names = settings_service.closed_stages(session) or [
        "已授权",
        "已驳回",
        "已失效",
    ]
    fee_rule = settings_service.get_annual_fee_rule(session)

    active = (
        session.scalar(
            select(func.count())
            .select_from(IpAsset)
            .where(IpAsset.stage.in_(active_stage_names))
        )
        or 0
    )
    week_due = (
        session.scalar(
            select(func.count())
            .select_from(Deadline)
            .where(
                Deadline.status != "已完成",
                Deadline.due_on >= today,
                Deadline.due_on <= week_end,
            )
        )
        or 0
    )

    stage_rows = session.execute(
        select(IpAsset.stage, func.count()).group_by(IpAsset.stage)
    ).all()
    stage_counts = {stage: count for stage, count in stage_rows}
    stage_distribution = [
        {
            "stage": stage,
            "count": stage_counts.get(stage, 0),
            "hint": STAGE_HINTS.get(stage, "归档案件"),
        }
        for stage in ("撰写中", "审核中", "待提交")
    ]

    total_assets = sum(stage_counts.values())

    # 资产生命周期（饼图）：分组口径、名称、颜色与显示开关均来自系统设置（lifecycle_chart）。
    chart = settings_service.get_lifecycle_chart(session)
    closed_set = set(closed_stage_names)
    phase_tones = {
        "internal": "beige",
        "follow": "blue",
        "official": "cyan",
        "granted": "blue",
        "rejected": "red",
        "expired": "gray",
    }
    assigned_stages = {
        stage for group in chart["groups"] for stage in group.get("stages", [])
    }
    status_distribution: list[dict] = []
    for group in chart["groups"]:
        if not group.get("visible", True):
            continue
        stages = [stage for stage in group.get("stages", []) if stage not in closed_set]
        phase_value = sum(stage_counts.get(stage, 0) for stage in stages)
        if phase_value > 0:
            status_distribution.append(
                {
                    "key": group.get("key", ""),
                    "name": group["name"],
                    "value": phase_value,
                    "color": group.get("color", ""),
                    "tone": phase_tones.get(group.get("key", ""), "gray"),
                    # 悬浮说明 = 该分组包含的阶段名列表
                    "hint": "、".join(stages),
                }
            )
    # 兜底：未归入任何（含已隐藏）分组的进行中阶段单独列出，避免漏计
    stage_order = {name: index for index, name in enumerate(settings_service.stage_names(session))}
    other_stages = sorted(
        (
            stage
            for stage in stage_counts
            if stage and stage not in closed_set and stage not in assigned_stages
        ),
        key=lambda stage: stage_order.get(stage, len(stage_order)),
    )
    other_value = sum(stage_counts[stage] for stage in other_stages)
    if other_value > 0:
        status_distribution.append(
            {
                "key": settings_service.LIFECYCLE_OTHER["key"],
                "name": settings_service.LIFECYCLE_OTHER["name"],
                "value": other_value,
                "color": settings_service.LIFECYCLE_OTHER["color"],
                "tone": "violet",
                "hint": "、".join(other_stages),
            }
        )
    closed_counts = {name: stage_counts.get(name, 0) for name in closed_stage_names}
    for item in chart["closed"]:
        if not item.get("visible", True):
            continue
        closed_value = closed_counts.get(item["name"], 0)
        if closed_value > 0:
            status_distribution.append(
                {
                    "key": item.get("key", ""),
                    "name": item["name"],
                    "value": closed_value,
                    "color": item.get("color", ""),
                    "tone": phase_tones.get(item.get("key", ""), "gray"),
                }
            )

    # 知识产权类别分布（进度条）：类别与顺序来自系统设置字典
    type_order = tuple(settings_service.enabled_options(session, "ip_type")) or (
        "发明专利",
        "实用新型",
        "外观设计",
        "软件著作权",
    )
    type_rows = session.execute(
        select(IpAsset.ip_type, func.count()).group_by(IpAsset.ip_type)
    ).all()
    type_counts: dict[str, int] = {}
    for ip_type, count in type_rows:
        key = ip_type if ip_type in type_order else "其他类型"
        type_counts[key] = type_counts.get(key, 0) + count
    ip_type_distribution = [
        {"name": name, "value": type_counts.get(name, 0)}
        for name in (*type_order, "其他类型")
        if type_counts.get(name, 0) > 0
    ]

    # 授权率：整体 = 已授权 / 总案件；年度、月度 = 授权数 / 受理数
    granted_total = stage_counts.get("已授权", 0)

    def _rate(numerator: int, denominator: int) -> float | None:
        if not denominator:
            return None
        return round(numerator / denominator * 100, 1)

    year_start = date(today.year, 1, 1)
    year_end = date(today.year, 12, 31)
    month_start = today.replace(day=1)
    next_month = (
        date(today.year + 1, 1, 1)
        if today.month == 12
        else date(today.year, today.month + 1, 1)
    )
    month_end = next_month - timedelta(days=1)

    year_filed = (
        session.scalar(
            select(func.count())
            .select_from(IpAsset)
            .where(IpAsset.filed_on >= year_start, IpAsset.filed_on <= year_end)
        )
        or 0
    )
    year_granted = (
        session.scalar(
            select(func.count())
            .select_from(IpAsset)
            .where(IpAsset.granted_on >= year_start, IpAsset.granted_on <= year_end)
        )
        or 0
    )
    month_filed = (
        session.scalar(
            select(func.count())
            .select_from(IpAsset)
            .where(IpAsset.filed_on >= month_start, IpAsset.filed_on <= month_end)
        )
        or 0
    )
    month_granted = (
        session.scalar(
            select(func.count())
            .select_from(IpAsset)
            .where(IpAsset.granted_on >= month_start, IpAsset.granted_on <= month_end)
        )
        or 0
    )

    grant_rates = {
        "overall": _rate(granted_total, total_assets),
        "year": _rate(year_granted, year_filed),
        "month": _rate(month_granted, month_filed),
        "granted": granted_total,
        "total": total_assets,
        "year_granted": year_granted,
        "year_filed": year_filed,
        "month_granted": month_granted,
        "month_filed": month_filed,
        "year_label": f"{today.year} 年",
        "month_label": f"{today.month} 月",
    }

    # 未完成待办
    open_todos = (
        session.scalar(
            select(func.count()).select_from(Task).where(Task.status != "已完成")
        )
        or 0
    )
    priority_tasks = session.scalars(
        select(Task)
        .where(Task.status != "已完成")
        .order_by(
            (Task.priority == "高").desc(),
            Task.due_on.is_(None),
            Task.due_on.asc(),
        )
        .limit(5)
    ).all()
    task_asset_info = {
        asset_id: (name, stage)
        for asset_id, name, stage in session.execute(
            select(IpAsset.id, IpAsset.name, IpAsset.stage)
        ).all()
    }
    priority_tasks_payload = [
        {
            "id": item.id,
            "asset_id": item.asset_id,
            "title": item.title,
            "asset_name": (task_asset_info.get(item.asset_id or 0) or ("", ""))[0],
            "asset_stage": (task_asset_info.get(item.asset_id or 0) or ("", ""))[1],
            "assignee": item.assignee,
            "due_on": item.due_on,
            "status": item.status,
            "priority": item.priority,
        }
        for item in priority_tasks
    ]

    counts = _doc_counts(session)
    recent_assets = session.scalars(
        select(IpAsset).order_by(IpAsset.updated_at.desc(), IpAsset.id.desc()).limit(4)
    ).all()

    upcoming = session.scalars(
        select(Deadline)
        .where(
            Deadline.status != "已完成",
            Deadline.kind != "年费缴纳",
            Deadline.due_on >= today - timedelta(days=3),
        )
        .order_by(Deadline.due_on.asc())
        .limit(5)
    ).all()
    asset_info = {
        asset_id: (name, case_no, owner)
        for asset_id, name, case_no, owner in session.execute(
            select(IpAsset.id, IpAsset.name, IpAsset.case_no, IpAsset.owner)
        ).all()
    }
    asset_name = {
        asset_id: (values[0], values[1])
        for asset_id, values in asset_info.items()
    }
    upcoming_payload = []
    for item in upcoming:
        name, case_no = asset_name.get(item.asset_id, ("", ""))
        days, label = _due_meta(item.due_on)
        upcoming_payload.append(
            {
                "id": item.id,
                "asset_id": item.asset_id,
                "asset_name": name,
                "case_no": case_no,
                "title": item.title,
                "kind": item.kind,
                "due_on": item.due_on,
                "days_left": days,
                "due_label": label,
                "verified": item.verified,
            }
        )

    # 年费缴纳提醒：待缴优先（逾期>临近），已缴纳排在后面
    annual_rows = session.scalars(
        select(Deadline)
        .where(Deadline.kind == "年费缴纳")
        .order_by((Deadline.status == "已完成").asc(), Deadline.due_on.asc())
        .limit(6)
    ).all()
    annual_fees = []
    warning_days = int(fee_rule.get("warning_days", 30))
    include_overdue = bool(fee_rule.get("include_overdue", True))
    for item in annual_rows:
        name, case_no = asset_name.get(item.asset_id, ("", ""))
        days, _ = _due_meta(item.due_on)
        if item.status == "已完成":
            state, tone = "已缴纳", "done"
        elif days is not None and days < 0:
            if not include_overdue:
                continue
            state, tone = "已逾期", "overdue"
        elif days is not None and days <= warning_days:
            state, tone = f"{warning_days} 天内到期", "soon"
        else:
            state, tone = "待缴纳", "pending"
        annual_fees.append(
            {
                "id": item.id,
                "asset_id": item.asset_id,
                "asset_name": name,
                "case_no": case_no,
                "title": item.title,
                "due_on": item.due_on,
                "days_left": days,
                "status": item.status,
                "state": state,
                "tone": tone,
            }
        )

    # 案件流程漏斗：阶段与说明来自系统设置
    flow_stage_names = settings_service.flow_stages(session) or [
        "撰写中",
        "审核中",
        "待提交",
        "提交跟进",
        "已授权",
    ]
    flow_hints = settings_service.stage_hints(session)
    case_flow = [
        {
            "stage": stage,
            "count": stage_counts.get(stage, 0),
            "hint": "已完成授权" if stage == "已授权" else flow_hints.get(stage, ""),
        }
        for stage in flow_stage_names
    ]
    rejected = stage_counts.get("已驳回", 0)
    expired = stage_counts.get("已失效", 0)

    activities = session.scalars(
        select(Activity)
        .order_by(Activity.created_at.desc(), Activity.id.desc())
        .limit(5)
    ).all()
    activity_asset = _activity_asset_names(session, list(activities))
    activity_payload = [_activity_item(item, activity_asset) for item in activities]
    activity_total = session.scalar(select(func.count()).select_from(Activity)) or 0

    # 工作队列：把真正需要人处理的期限和待办汇总成一条有优先级的清单。
    # 期限提醒已经会镜像生成待办，因此这里只纳入非期限来源的任务，避免同一事项在概览中出现两次。
    queue: list[dict] = []
    queue_deadlines = session.scalars(
        select(Deadline)
        .where(
            Deadline.status != "已完成",
            Deadline.due_on <= today + timedelta(days=14),
        )
        .order_by(Deadline.due_on.asc(), Deadline.id.asc())
        .limit(24)
    ).all()
    for item in queue_deadlines:
        name, case_no = asset_name.get(item.asset_id, ("", ""))
        days, due_label = _due_meta(item.due_on)
        queue.append(
            {
                "id": item.id,
                "asset_id": item.asset_id,
                "asset_name": name,
                "case_no": case_no,
                "title": item.title,
                "source": "fee" if item.kind in FEE_DEADLINE_KINDS else "deadline",
                "source_label": "缴费" if item.kind in FEE_DEADLINE_KINDS else "流程",
                "action_label": "确认缴费" if item.kind in FEE_DEADLINE_KINDS else "办理期限",
                "assignee": (asset_info.get(item.asset_id) or ("", "", ""))[2],
                "due_on": item.due_on,
                "days_left": days,
                "due_label": due_label,
                "priority": "urgent" if days is not None and days < 0 else (
                    "high" if days is not None and days <= 3 else "normal"
                ),
            }
        )

    queue_tasks = session.scalars(
        select(Task)
        .where(
            Task.status != "已完成",
            Task.source_type != "deadline",
            or_(Task.due_on.is_(None), Task.due_on <= today + timedelta(days=14)),
        )
        .order_by(
            (Task.priority == "高").desc(),
            Task.due_on.is_(None),
            Task.due_on.asc(),
            Task.id.asc(),
        )
        .limit(24)
    ).all()
    for item in queue_tasks:
        name, case_no = asset_name.get(item.asset_id or 0, ("", ""))
        days, due_label = _due_meta(item.due_on) if item.due_on else (None, "未设置期限")
        queue.append(
            {
                "id": item.id,
                "asset_id": item.asset_id,
                "asset_name": name,
                "case_no": case_no,
                "title": item.title,
                "source": "todo",
                "source_label": "待办",
                "action_label": "处理待办",
                "assignee": item.assignee,
                "due_on": item.due_on,
                "days_left": days,
                "due_label": due_label,
                "priority": "urgent" if days is not None and days < 0 else (
                    "high" if item.priority == "高" or (days is not None and days <= 3) else "normal"
                ),
            }
        )

    priority_rank = {"urgent": 0, "high": 1, "normal": 2}
    queue.sort(
        key=lambda item: (
            priority_rank.get(item["priority"], 2),
            item["due_on"] is None,
            item["due_on"] or date.max,
            item["id"],
        )
    )

    return {
        "metrics": [
            {
                "key": "total",
                "label": "总资产记录",
                "value": total_assets,
                "hint": "覆盖全部知识产权案件",
            },
            {
                "key": "open_todos",
                "label": "未完成待办",
                "value": open_todos,
                "hint": f"{open_todos} 项等待处理",
            },
            {
                "key": "active",
                "label": "进行中的案件",
                "value": active,
                "hint": "撰写、审核到提交跟进",
            },
            {
                "key": "week_due",
                "label": "本周到期",
                "value": week_due,
                "hint": f"{week_due} 项需要关注",
            },
        ],
        "stage_distribution": stage_distribution,
        "status_distribution": status_distribution,
        "ip_type_distribution": ip_type_distribution,
        "grant_rates": grant_rates,
        "case_flow": case_flow,
        "rejected_count": rejected,
        "expired_count": expired,
        "annual_fees": annual_fees,
        "priority_tasks": priority_tasks_payload,
        "recent_assets": [
            _asset_brief(item, counts.get(item.id, 0)) for item in recent_assets
        ],
        "upcoming_deadlines": upcoming_payload,
        "recent_activities": activity_payload,
        "activity_total": activity_total,
        "total_assets": total_assets,
        "action_queue": queue[:8],
    }


# 期限业务分类：缴费期限（年费/官费）与案件流程（节点/答复等）分账管理
FEE_DEADLINE_KINDS = frozenset({"年费缴纳", "官费缴纳"})
DEADLINE_CATEGORIES = ("workflow", "fee")


def deadline_category(kind: str | None) -> str:
    """按期限类型归入「缴费期限」或「案件流程」。"""
    return "fee" if (kind or "") in FEE_DEADLINE_KINDS else "workflow"


def _deadline_category_condition(category: str | None):
    if category == "fee":
        return Deadline.kind.in_(FEE_DEADLINE_KINDS)
    if category == "workflow":
        return Deadline.kind.not_in(FEE_DEADLINE_KINDS)
    return None


def deadline_page(session: Session, scope: str = "all", category: str | None = None) -> dict:
    today = date.today()
    week_end = today + timedelta(days=7)
    month_start = today.replace(day=1)
    cat_cond = _deadline_category_condition(category)

    def _scoped(stmt):
        return stmt.where(cat_cond) if cat_cond is not None else stmt

    if scope == "week":
        base = _scoped(
            select(Deadline).where(
                Deadline.status != "已完成", Deadline.due_on >= today, Deadline.due_on <= week_end
            )
        )
    elif scope == "attention":
        base = _scoped(
            select(Deadline).where(Deadline.status != "已完成", Deadline.due_on <= week_end)
        )
    elif scope == "done":
        base = _scoped(select(Deadline).where(Deadline.status == "已完成"))
    else:
        # 全部期限：未完成在前（按截止日升序），已完成不消失、排在其后（最近办完的在前）
        base = _scoped(select(Deadline))
    done_flag = case((Deadline.status == "已完成", 1), else_=0)
    if scope == "done":
        rows = session.scalars(base.order_by(Deadline.due_on.desc())).all()
    else:
        rows = session.scalars(
            base.order_by(done_flag.asc(), Deadline.due_on.asc(), Deadline.id.asc())
        ).all()

    pending = (
        session.scalar(
            _scoped(
                select(func.count())
                .select_from(Deadline)
                .where(Deadline.status != "已完成")
            )
        )
        or 0
    )
    week_count = (
        session.scalar(
            _scoped(
                select(func.count())
                .select_from(Deadline)
                .where(
                    Deadline.status != "已完成",
                    Deadline.due_on >= today,
                    Deadline.due_on <= week_end,
                )
            )
        )
        or 0
    )
    attention = (
        session.scalar(
            _scoped(
                select(func.count())
                .select_from(Deadline)
                .where(Deadline.status != "已完成", Deadline.due_on <= week_end)
            )
        )
        or 0
    )
    done_month = (
        session.scalar(
            _scoped(
                select(func.count())
                .select_from(Deadline)
                .where(Deadline.status == "已完成", Deadline.due_on >= month_start)
            )
        )
        or 0
    )
    category_counts = {
        "workflow": session.scalar(
            select(func.count()).select_from(Deadline).where(
                Deadline.kind.not_in(FEE_DEADLINE_KINDS)
            )
        )
        or 0,
        "fee": session.scalar(
            select(func.count()).select_from(Deadline).where(
                Deadline.kind.in_(FEE_DEADLINE_KINDS)
            )
        )
        or 0,
    }

    asset_info = {
        asset_id: (name, case_no, owner)
        for asset_id, name, case_no, owner in session.execute(
            select(IpAsset.id, IpAsset.name, IpAsset.case_no, IpAsset.owner)
        ).all()
    }
    items = []
    for item in rows:
        name, case_no, owner = asset_info.get(item.asset_id, ("", "", ""))
        days, label = _due_meta(item.due_on)
        if item.status == "已完成":
            label = "已完成"
        overdue = item.status != "已完成" and days is not None and days < 0
        items.append(
            {
                "id": item.id,
                "asset_id": item.asset_id,
                "asset_name": name,
                "case_no": case_no,
                "owner": owner,
                "title": item.title,
                "kind": item.kind,
                "category": deadline_category(item.kind),
                "due_on": item.due_on,
                "days_left": days,
                "due_label": label,
                "status": item.status,
                "verified": item.verified,
                "amount": item.amount,
                "note": item.note,
                "overdue": overdue,
                "overdue_days": abs(days) if overdue and days is not None else 0,
            }
        )
    return {
        "metrics": [
            {"label": "全部待办期限", "value": pending, "hint": "统一追踪到期事项"},
            {"label": "本周到期", "value": week_count, "hint": "按时间安排工作"},
            {"label": "需要关注", "value": attention, "hint": "优先处理紧急事项"},
            {"label": "本月已完成", "value": done_month, "hint": "每个节点都记录"},
        ],
        "category_counts": category_counts,
        "items": items,
    }


def _user_role_label(role: str) -> str:
    if role in ("admin", "operator", "viewer"):
        return role
    return "viewer"


def _member_dict(session: Session, user: User, workload: dict[str, int]) -> dict:
    """成员信息统一以登录账号（users 表）为真实来源。"""
    from app.services import auth_service, permission_service

    perm = permission_service.user_permission_payload(session, user)
    return {
        "id": user.id,
        "username": user.username,
        "name": user.display_name,
        "email": user.email,
        "account_type": _user_role_label(user.role),
        "system_role": _user_role_label(user.role),
        "role": user.job_title or "",
        "active": user.active,
        "workload": workload.get(user.display_name, 0),
        "last_active": None,
        "permission_mode": perm["mode"],
        "permissions_custom": perm["custom"],
        "permissions_effective": perm["effective"],
        "permission_policy": perm["policy"],
        "must_change_password": bool(getattr(user, "must_change_password", False)),
        "last_login_at": user.last_login_at.isoformat() if user.last_login_at else None,
        "last_login_ip": getattr(user, "last_login_ip", "") or "",
        "active_sessions": auth_service.count_active_sessions(session, user.id),
        "dingtalk_bound": bool(getattr(user, "dingtalk_union_id", None)),
        "dingtalk_nick": getattr(user, "dingtalk_nick", "") or "",
        "dingtalk_mobile": getattr(user, "dingtalk_mobile", "") or "",
        "temp_password_expires_at": (
            user.temp_password_expires_at.isoformat()
            if getattr(user, "temp_password_expires_at", None)
            else None
        ),
    }


def _other_active_admin_exists(session: Session, exclude_id: int) -> bool:
    """除指定成员外，是否仍有启用状态的管理员。"""
    count = session.scalar(
        select(func.count())
        .select_from(User)
        .where(User.role == "admin", User.active.is_(True), User.id != exclude_id)
    )
    return bool(count)


def team_page(session: Session, request=None) -> dict:
    """成员列表以 users 表为准，与真实登录账号一一对应。

    current_operator 不再从 workflow policy 字典读取，自动跟随登录用户的 display_name。
    这样人员管理页顶部、设置页提示等位置看到的操作员与实际执行操作的人是同一人。
    """
    today = date.today()
    members = session.scalars(
        select(User).order_by(User.active.desc(), User.id.asc())
    ).all()
    workload_rows = session.execute(
        select(IpAsset.owner, func.count())
        .where(IpAsset.stage.in_(ACTIVE_STAGES))
        .group_by(IpAsset.owner)
    ).all()
    workload = {name: count for name, count in workload_rows}
    total_active = (
        session.scalar(
            select(func.count())
            .select_from(IpAsset)
            .where(IpAsset.stage.in_(ACTIVE_STAGES))
        )
        or 0
    )
    policy = settings_service.get_workflow_policy(session)
    admins = sorted(m.display_name for m in members if m.active and m.role == "admin")
    if admins != (policy.get("admins") or []):
        policy = settings_service.update_workflow_policy(
            session, {**policy, "admins": admins}
        )

    # current_operator = 登录用户的 display_name；无登录态则为空
    operator = ""
    if request is not None:
        try:
            from app.services.auth_service import current_user as _get_current

            operator = _get_current(request, session).display_name
        except Exception:
            operator = ""

    from app.services import permission_service

    payloads = [_member_dict(session, member, workload) for member in members]
    return {
        "metrics": [
            {
                "label": "系统成员",
                "value": sum(1 for m in members if m.active),
                "hint": "可登录并操作系统",
            },
            {"label": "操作员", "value": sum(1 for m in members if m.active and m.role == "operator"), "hint": "按策略开展业务"},
            {"label": "管理员", "value": len(admins), "hint": "可变更流程与权限"},
            {"label": "进行中案件", "value": total_active, "hint": "按负责人统计"},
        ],
        "members": payloads,
        "distribution": [
            {"name": item["name"], "count": item["workload"]}
            for item in sorted(
                payloads, key=lambda item: item["workload"], reverse=True
            )
        ],
        "policy": {
            "admins": admins,
            "current_operator": policy.get("current_operator", ""),
        },
        "permission_account_types": permission_service.ACCOUNT_TYPES,
        "permission_page_catalog": permission_service.PAGES,
        "permission_feature_catalog": permission_service.FEATURES,
        "permission_case_field_catalog": permission_service.CASE_FIELDS,
        "permission_limit_options": permission_service.CASE_LIST_LIMIT_OPTIONS,
        "permission_defaults": permission_service.get_default_permissions(session),
        "permission_default_pages": permission_service.get_default_pages(session),
        "permission_default_case_fields": permission_service.get_default_case_fields(session),
        "permission_default_masked_fields": permission_service.get_default_masked_fields(session),
        "permission_default_list_limit": permission_service.get_default_list_limit(session),
        "permission_viewer_default_policy": permission_service.get_default_policy(session, "viewer"),
        "permission_templates": permission_service.get_templates(session),
    }


def dispatch_review(session: Session, asset: IpAsset) -> bool:
    """案件进入待复核阶段时派发一条复核事项；已有未处理事项时不重复派发。"""
    template = REVIEW_TEMPLATES.get(asset.stage)
    if template is None or asset.id is None:
        return False
    pending = session.scalar(
        select(ReviewItem.id).where(
            ReviewItem.asset_id == asset.id, ReviewItem.status == "待复核"
        )
    )
    if pending:
        return False
    title, checklist = template
    session.add(
        ReviewItem(
            asset_id=asset.id,
            title=title,
            status="待复核",
            checklist=json.dumps(checklist, ensure_ascii=False),
        )
    )
    session.add(
        Activity(
            asset_id=asset.id,
            title="派发复核事项",
            detail=f"阶段「{asset.stage}」自动派发：{title}",
        )
    )
    return True


def review_page(session: Session, status: str = "待复核") -> dict:
    stmt = select(ReviewItem)
    if status:
        stmt = stmt.where(ReviewItem.status == status)
    rows = session.scalars(stmt.order_by(ReviewItem.created_at.desc())).all()
    asset_info = {
        asset_id: (name, case_no, owner, stage, due_on, ip_type)
        for asset_id, name, case_no, owner, stage, due_on, ip_type in session.execute(
            select(
                IpAsset.id,
                IpAsset.name,
                IpAsset.case_no,
                IpAsset.owner,
                IpAsset.stage,
                IpAsset.due_on,
                IpAsset.ip_type,
            )
        ).all()
    }
    doc_counts = _doc_counts(session)
    import json

    items = []
    for item in rows:
        name, case_no, owner, stage, due_on, ip_type = asset_info.get(
            item.asset_id, ("", "", "", "", None, "")
        )
        document_count = doc_counts.get(item.asset_id, 0)
        items.append(
            {
                "id": item.id,
                "asset_id": item.asset_id,
                "asset_name": name,
                "case_no": case_no,
                "owner": owner,
                "title": item.title,
                "status": item.status,
                "checklist": json.loads(item.checklist or "[]"),
                "note": item.note,
                "created_at": item.created_at,
                "stage": stage,
                "due_on": due_on.isoformat() if due_on else None,
                "ip_type": ip_type,
                "document_count": document_count,
            }
        )
    pending = (
        session.scalar(
            select(func.count())
            .select_from(ReviewItem)
            .where(ReviewItem.status == "待复核")
        )
        or 0
    )
    approved = (
        session.scalar(
            select(func.count())
            .select_from(ReviewItem)
            .where(ReviewItem.status == "通过复核")
        )
        or 0
    )
    returned = (
        session.scalar(
            select(func.count())
            .select_from(ReviewItem)
            .where(ReviewItem.status == "退回修改")
        )
        or 0
    )
    return {
        "items": items,
        "counts": {"pending": pending, "approved": approved, "returned": returned},
    }


def decide_review(
    session: Session, review_id: int, decision: str, note: str
) -> dict | None:
    """兼容旧入口：按 review_id 决策，内部转发到待办中心决策闭环。"""
    item = session.get(ReviewItem, review_id)
    if not item:
        return None
    todo_id = item.todo_id
    if todo_id is None:
        # 存量未回填的复核记录：按幂等键兜底找关联待办
        task = session.scalar(
            select(Task).where(
                Task.source_type == "review", Task.source_id == review_id
            )
        )
        todo_id = task.id if task else None
    if todo_id is None:
        return None
    return todo_service.decide_review(session, todo_id, decision, note)


def task_page(session: Session, status: str = "") -> dict:
    stmt = select(Task)
    if status:
        stmt = stmt.where(Task.status == status)
    rows = session.scalars(stmt.order_by(Task.created_at.desc())).all()
    asset_info = {
        asset_id: (name, case_no)
        for asset_id, name, case_no in session.execute(
            select(IpAsset.id, IpAsset.name, IpAsset.case_no)
        ).all()
    }
    items = []
    for item in rows:
        name, case_no = asset_info.get(item.asset_id, ("", ""))
        days, label = _due_meta(item.due_on)
        items.append(
            {
                "id": item.id,
                "asset_id": item.asset_id,
                "asset_name": name,
                "case_no": case_no,
                "title": item.title,
                "assignee": item.assignee,
                "status": item.status,
                "priority": item.priority,
                "due_on": item.due_on,
                "due_label": label,
                "kind": item.kind,
            }
        )
    return {
        "items": items,
        "counts": {
            "pending": session.scalar(
                select(func.count()).select_from(Task).where(Task.status == "待处理")
            )
            or 0,
            "doing": session.scalar(
                select(func.count()).select_from(Task).where(Task.status == "处理中")
            )
            or 0,
            "done": session.scalar(
                select(func.count()).select_from(Task).where(Task.status == "已完成")
            )
            or 0,
        },
    }


def create_task(session: Session, payload: TaskCreate) -> dict:
    task = Task(
        asset_id=payload.asset_id,
        title=payload.title,
        assignee=payload.assignee,
        status="待处理",
        priority=payload.priority,
        due_on=payload.due_on,
        kind=payload.kind,
    )
    session.add(task)
    session.commit()
    return {"id": task.id, "title": task.title, "status": task.status}


def update_task(session: Session, task_id: int, status: str) -> dict | None:
    task = session.get(Task, task_id)
    if not task:
        return None
    task.status = status
    if status == "已完成" and task.asset_id:
        session.add(
            Activity(asset_id=task.asset_id, title="完成任务", detail=task.title)
        )
    session.commit()
    return {"id": task.id, "status": task.status}


def _deadline_item(deadline: Deadline, asset: IpAsset | None) -> dict:
    days, label = _due_meta(deadline.due_on)
    if deadline.status == "已完成":
        label = "已完成"
    overdue = deadline.status != "已完成" and days is not None and days < 0
    return {
        "id": deadline.id,
        "asset_id": deadline.asset_id,
        "asset_name": asset.name if asset else "",
        "case_no": asset.case_no if asset else "",
        "owner": asset.owner if asset else "",
        "title": deadline.title,
        "kind": deadline.kind,
        "category": deadline_category(deadline.kind),
        "due_on": deadline.due_on,
        "days_left": days,
        "due_label": label,
        "status": deadline.status,
        "verified": deadline.verified,
        "amount": deadline.amount,
        "note": deadline.note,
        "overdue": overdue,
        "overdue_days": abs(days) if overdue and days is not None else 0,
    }


def _earliest_pending_deadline_due(
    session: Session, asset_id: int, *, exclude_id: int | None = None
) -> date | None:
    stmt = select(func.min(Deadline.due_on)).where(
        Deadline.asset_id == asset_id, Deadline.status != "已完成"
    )
    if exclude_id is not None:
        stmt = stmt.where(Deadline.id != exclude_id)
    return session.scalar(stmt)


def _mark_asset_rescheduled(asset: IpAsset) -> None:
    """截止日变化视为重新排期：清掉上一次的逾期处理标记，按新日期重新判断。"""
    asset.overdue_action = ""
    asset.overdue_note = ""
    asset.overdue_handled_at = None
    asset.overdue_handled_by = ""


def get_deadline(session: Session, deadline_id: int) -> dict | None:
    """按 ID 取单条期限（待办办理、深链定位使用，不受列表筛选/类别限制）。"""
    deadline = session.get(Deadline, deadline_id)
    if deadline is None:
        return None
    return _deadline_item(deadline, session.get(IpAsset, deadline.asset_id))


def create_deadline(
    session: Session, payload: DeadlineCreate, *, sync_fee: bool = True
) -> dict | None:
    """新增期限：案件不存在返回 None；成功时同步案件的最近截止日期并记录活动。

    sync_fee=False 供费用管理创建镜像期限时使用，避免双向同步递归。
    """
    asset = session.get(IpAsset, payload.asset_id)
    if asset is None:
        return None
    deadline = Deadline(
        asset_id=payload.asset_id,
        title=payload.title.strip(),
        kind=payload.kind,
        due_on=payload.due_on,
        status=payload.status,
        amount=payload.amount,
        verified=payload.verified,
        note=payload.note.strip(),
    )
    session.add(deadline)
    if asset.due_on is None or payload.due_on < asset.due_on:
        asset.due_on = payload.due_on
    session.add(
        Activity(
            asset_id=asset.id,
            title="新增期限",
            detail=f"{deadline.kind}：{deadline.title}（{deadline.due_on.isoformat()}）",
        )
    )
    session.flush()
    if sync_fee and deadline.kind in FEE_DEADLINE_KINDS:
        from app.services import fee_service

        fee_service.create_fee_from_deadline(session, deadline, asset)
    # 期限提醒走简单模式：每条期限对应一条提醒待办（受「期限提醒」开关控制）
    todo_service.sync_deadline_warning(session, deadline, asset=asset)
    session.commit()
    return _deadline_item(deadline, asset)


def update_deadline(
    session: Session, deadline_id: int, payload: DeadlineUpdate, *, sync_fee: bool = True
) -> dict | None:
    """编辑期限：同步案件的最近截止日、期限提醒待办与案件动态。"""
    deadline = session.get(Deadline, deadline_id)
    if deadline is None:
        return None
    asset = session.get(IpAsset, deadline.asset_id)
    old_due, old_status = deadline.due_on, deadline.status
    old_asset_due = asset.due_on if asset else None
    changes: list[str] = []
    if payload.title is not None and payload.title.strip() != deadline.title:
        old_title = deadline.title
        deadline.title = payload.title.strip()
        changes.append(f"标题：{old_title} → {deadline.title}")
    if (
        payload.kind is not None
        and payload.kind.strip()
        and payload.kind.strip() != deadline.kind
    ):
        old_kind = deadline.kind
        deadline.kind = payload.kind.strip()
        changes.append(f"类型：{old_kind} → {deadline.kind}")
    if payload.due_on is not None and payload.due_on != deadline.due_on:
        changes.append(f"截止日：{deadline.due_on} → {payload.due_on}")
        deadline.due_on = payload.due_on
    if payload.status is not None and payload.status != deadline.status:
        changes.append(f"状态：{deadline.status} → {payload.status}")
        deadline.status = payload.status
    if payload.amount is not None and payload.amount != deadline.amount:
        changes.append(f"预计金额：{deadline.amount:g} → {payload.amount:g}")
        deadline.amount = payload.amount
    if payload.note is not None and payload.note.strip() != deadline.note:
        deadline.note = payload.note.strip()
        changes.append("备注已更新")
    if not changes:
        return _deadline_item(deadline, asset)

    operator = (payload.operator or "").strip()[:64]
    session.flush()
    if sync_fee:
        from app.services import fee_service

        fee_service.sync_fee_from_deadline(session, deadline)

    asset_due_changed = False
    if asset is not None:
        if old_asset_due is None or old_asset_due == old_due:
            # 案件截止日本来就跟着这条期限走：按剩余未完成期限重算最近截止日
            asset.due_on = _earliest_pending_deadline_due(session, asset.id)
        elif deadline.status != "已完成" and deadline.due_on < old_asset_due:
            asset.due_on = deadline.due_on
        asset_due_changed = asset.due_on != old_asset_due
        if asset_due_changed:
            _mark_asset_rescheduled(asset)
            asset.updated_at = utcnow()

    session.add(
        Activity(
            asset_id=deadline.asset_id,
            title="更新期限",
            detail="；".join(changes)[:240],
            operator=operator,
        )
    )
    if asset is not None:
        if asset_due_changed:
            todo_service.sync_case_todos(
                session,
                asset.id,
                "asset_updated",
                operator=operator,
                context={"changed_fields": ["due_on"]},
            )
        # 期限提醒待办：完成则关闭；改期/重开则同步截止日或重新激活
        todo_service.sync_deadline_warning(
            session, deadline, asset=asset, operator=operator
        )
    session.commit()
    return _deadline_item(deadline, asset)


def delete_deadline(
    session: Session, deadline_id: int, operator: str = "", *, sync_fee: bool = True
) -> bool | None:
    """删除期限：关闭对应提醒待办，必要时重算案件最近截止日，并写入动态。"""
    deadline = session.get(Deadline, deadline_id)
    if deadline is None:
        return None
    operator = (operator or "").strip()[:64]
    asset = session.get(IpAsset, deadline.asset_id)
    asset_id = deadline.asset_id
    old_due = deadline.due_on
    info = f"{deadline.kind}：{deadline.title}（{old_due.isoformat()}）"
    old_asset_due = asset.due_on if asset else None
    # 期限删除：连带删除它自己的提醒待办，不在已完成清单里留下无主提醒
    todo_service.delete_deadline_todos(session, deadline.id)
    if sync_fee and deadline.kind in FEE_DEADLINE_KINDS:
        from app.services import fee_service

        fee_service.remove_fee_by_deadline(session, deadline.id)
    session.delete(deadline)
    session.flush()

    if asset is not None and old_asset_due is not None and old_asset_due == old_due:
        asset.due_on = _earliest_pending_deadline_due(session, asset.id)
        if asset.due_on != old_asset_due:
            _mark_asset_rescheduled(asset)
            asset.updated_at = utcnow()
            todo_service.sync_case_todos(
                session,
                asset.id,
                "asset_updated",
                operator=operator,
                context={"changed_fields": ["due_on"]},
            )
    session.add(
        Activity(
            asset_id=asset_id,
            title="删除期限",
            detail=info[:240],
            operator=operator,
        )
    )
    session.commit()
    return True


def handle_deadline_overdue(
    session: Session, deadline_id: int, payload: DeadlineOverdueHandle
) -> dict | None:
    """期限级逾期处理闭环：延期 / 标记已处理 / 指派跟进。

    与案件级逾期处理（handle_overdue）共用同一套留痕与待办口径：
    - 延期：改期限截止日（若案件截止日跟着这条期限走则一并顺延），原因必填；
    - 已处理：期限标记为已完成并关闭其提醒待办；
    - 指派跟进：改派案件负责人，并把该期限的提醒待办指派给新负责人。
    """
    deadline = session.get(Deadline, deadline_id)
    if deadline is None:
        return None
    asset = session.get(IpAsset, deadline.asset_id)
    if asset is None:
        raise OverdueError("关联案件不存在，无法处理逾期")
    if deadline.status == "已完成":
        raise OverdueError("该期限已完成，无需逾期处理")
    days, _ = _due_meta(deadline.due_on)
    if days is None or days >= 0:
        raise OverdueError("该期限当前未逾期，无需逾期处理")

    operator = (payload.operator or "").strip()[:64]
    note = (payload.note or "").strip()[:256]
    action = payload.action
    now = utcnow()
    late_days = abs(days)
    detail_parts = [f"期限「{deadline.title}」逾期 {late_days} 天"]
    # 案件截止日为空或与本期限同日：视为这条期限代表案件的截止日
    tracks_asset_due = asset.due_on is None or asset.due_on == deadline.due_on
    asset_due_changed = False
    owner_changed = False

    if action == "延期":
        new_due = payload.new_due_on
        if new_due is None:
            raise OverdueError("请选择延期后的截止日期")
        if new_due <= date.today():
            raise OverdueError("延期后的截止日期必须晚于今天")
        if not note:
            raise OverdueError("请填写延期原因")
        old_due = deadline.due_on
        deadline.due_on = new_due
        detail_parts.append(f"延期：{old_due} → {new_due}")
        detail_parts.append(f"原因：{note}")
        if tracks_asset_due:
            asset.due_on = new_due
            asset_due_changed = True
        asset.overdue_action = "延期"
        asset.overdue_note = note
        asset.overdue_handled_at = now
        asset.overdue_handled_by = operator
    elif action == "已处理":
        deadline.status = "已完成"
        detail_parts.append("标记为已处理")
        if note:
            detail_parts.append(f"说明：{note}")
        if tracks_asset_due:
            asset.overdue_action = "已处理"
            asset.overdue_note = note
            asset.overdue_handled_at = now
            asset.overdue_handled_by = operator
            todo_service.close_overdue_todos(session, asset.id, operator=operator)
    elif action == "指派跟进":
        assignee = (payload.assignee or "").strip()[:64]
        if not assignee:
            raise OverdueError("请选择或填写跟进负责人")
        old_owner = asset.owner
        asset.owner = assignee
        owner_changed = old_owner != assignee
        detail_parts.append(f"指派跟进：{old_owner or '未分配'} → {assignee}")
        if note:
            detail_parts.append(f"说明：{note}")
        if tracks_asset_due:
            asset.overdue_action = "指派跟进"
            asset.overdue_note = note
            asset.overdue_handled_at = now
            asset.overdue_handled_by = operator
        todo_service.assign_deadline_followup(
            session, deadline, asset, assignee, operator=operator, note=note
        )
    else:  # pragma: no cover - schema 已限制
        raise OverdueError("未知的逾期处理动作")

    asset.updated_at = now
    if asset_due_changed:
        todo_service.sync_case_todos(
            session,
            asset.id,
            "asset_updated",
            operator=operator,
            context={"changed_fields": ["due_on"]},
        )
    if owner_changed:
        todo_service.sync_case_todos(
            session,
            asset.id,
            "asset_updated",
            operator=operator,
            context={"changed_fields": ["owner"]},
        )
    if action == "延期":
        todo_service.sync_deadline_warning(
            session, deadline, asset=asset, operator=operator
        )
    elif action == "已处理":
        todo_service.close_deadline_todos(session, deadline.id, operator=operator)

    # 缴费类期限的延期/标记已处理，需要反向同步费用台账，保持费用管理闭环一致
    if action in ("延期", "已处理") and deadline.kind in FEE_DEADLINE_KINDS:
        from app.services import fee_service

        fee_service.sync_fee_from_deadline(session, deadline)

    if operator:
        detail_parts.append(f"操作人：{operator}")
    session.add(
        Activity(
            asset_id=asset.id,
            title=f"逾期处理 · {action}",
            detail="；".join(detail_parts)[:240],
            operator=operator[:64],
        )
    )
    session.commit()
    return _deadline_item(deadline, asset)


def handle_deadline(
    session: Session, deadline_id: int, payload: DeadlineHandle
) -> dict | None:
    """期限办理闭环：办结 / 延期 / 指派跟进。

    与仅限已逾期的 handle_deadline_overdue 不同，本入口覆盖「今天到期」
    与「临近到期」，让详情页能直接给出下一步动作，而不是只跳转到浏览页。
    """
    deadline = session.get(Deadline, deadline_id)
    if deadline is None:
        return None
    asset = session.get(IpAsset, deadline.asset_id)
    if asset is None:
        raise OverdueError("关联案件不存在，无法办理期限")
    if deadline.status == "已完成":
        raise OverdueError("该期限已办结，无需重复处理")

    operator = (payload.operator or "").strip()[:64]
    note = (payload.note or "").strip()[:256]
    action = payload.action
    now = utcnow()
    _, label = _due_meta(deadline.due_on)
    detail_parts = [f"期限「{deadline.title}」（{label}）"]
    old_asset_due = asset.due_on
    # 案件截止日为空或与本期限同日：视为这条期限代表案件的截止日
    tracks_asset_due = old_asset_due is None or old_asset_due == deadline.due_on
    asset_due_changed = False
    owner_changed = False

    if action == "办结":
        deadline.status = "已完成"
        detail_parts.append("办结：标记为已完成")
        if note:
            detail_parts.append(f"说明：{note}")
        if tracks_asset_due:
            asset.due_on = _earliest_pending_deadline_due(
                session, asset.id, exclude_id=deadline.id
            )
            asset_due_changed = asset.due_on != old_asset_due
    elif action == "延期":
        new_due = payload.new_due_on
        if new_due is None or new_due <= date.today():
            raise OverdueError("延期后的截止日期必须晚于今天")
        if not note:
            raise OverdueError("请填写延期原因")
        old_due = deadline.due_on
        deadline.due_on = new_due
        detail_parts.append(f"延期：{old_due} → {new_due}")
        detail_parts.append(f"原因：{note}")
        if tracks_asset_due:
            asset.due_on = new_due
            asset_due_changed = asset.due_on != old_asset_due
    elif action == "指派跟进":
        assignee = (payload.assignee or "").strip()[:64]
        if not assignee:
            raise OverdueError("请选择或填写跟进负责人")
        old_owner = asset.owner
        asset.owner = assignee
        owner_changed = old_owner != assignee
        detail_parts.append(f"指派跟进：{old_owner or '未分配'} → {assignee}")
        if note:
            detail_parts.append(f"说明：{note}")
        todo_service.assign_deadline_followup(
            session, deadline, asset, assignee, operator=operator, note=note
        )

    if asset_due_changed:
        _mark_asset_rescheduled(asset)
    asset.updated_at = now
    if asset_due_changed or owner_changed:
        changed = (["due_on"] if asset_due_changed else []) + (
            ["owner"] if owner_changed else []
        )
        todo_service.sync_case_todos(
            session, asset.id, "asset_updated", operator=operator,
            context={"changed_fields": changed},
        )
    if action in ("办结", "延期"):
        todo_service.sync_deadline_warning(
            session, deadline, asset=asset, operator=operator
        )
        # 缴费类期限办结/延期后反向同步费用台账
        if deadline.kind in FEE_DEADLINE_KINDS:
            from app.services import fee_service

            fee_service.sync_fee_from_deadline(session, deadline)

    if operator:
        detail_parts.append(f"操作人：{operator}")
    session.add(
        Activity(
            asset_id=asset.id,
            title=f"期限办理 · {action}",
            detail="；".join(detail_parts)[:240],
            operator=operator,
        )
    )
    session.commit()
    return _deadline_item(deadline, asset)


def _sync_admin_policy(session: Session) -> None:
    """管理员名单由登录账号角色推导，保证权限只有一处来源。"""
    policy = settings_service.get_workflow_policy(session)
    admins = list(
        session.scalars(
            select(User.display_name).where(User.active.is_(True), User.role == "admin")
        ).all()
    )
    operator = (policy.get("current_operator") or "").strip()
    if operator and not session.scalar(
        select(func.count())
        .select_from(User)
        .where(User.display_name == operator, User.active.is_(True))
    ):
        operator = ""
    settings_service.update_workflow_policy(
        session, {**policy, "admins": admins, "current_operator": operator}
    )


def create_team_member(session: Session, payload: TeamMemberCreate) -> dict | None:
    """新增成员 = 创建登录账号；姓名或账号重复时返回 None 由调用方返回 409。"""
    name = payload.name.strip()
    email = payload.email.strip()
    username = (getattr(payload, "username", "") or "").strip().lower()
    provided_password = (getattr(payload, "password", "") or "").strip()
    if not username:
        return None
    conditions = [User.username == username, User.display_name == name]
    if email:
        conditions.append(User.email == email)
    stmt = select(User).where(or_(*conditions))
    if session.scalar(stmt.limit(1)):
        return None
    from app.services import auth_service

    # 未显式提供初始密码时，由系统生成一次性临时密码（24 小时内有效）
    temp_password = ""
    if provided_password:
        problem = auth_service.validate_new_password(provided_password)
        if problem:
            raise ValueError(problem)
        initial_password = provided_password
    else:
        temp_password = auth_service.generate_temp_password()
        initial_password = temp_password
    expires_at = utcnow() + timedelta(hours=auth_service.TEMP_PASSWORD_HOURS)
    user = User(
        username=username,
        display_name=name,
        role=_user_role_label(payload.system_role),
        email=email,
        dingtalk_mobile=(getattr(payload, "dingtalk_mobile", "") or "").strip(),
        password_hash=auth_service.hash_password(initial_password),
        must_change_password=True,
        temp_password_expires_at=expires_at,
        active=True,
    )
    session.add(user)
    session.commit()
    _sync_admin_policy(session)
    member = _member_dict(session, user, {})
    member["temp_password"] = temp_password
    member["temp_password_expires_at"] = expires_at.isoformat()
    return member


def update_team_member(
    session: Session,
    member_id: int,
    payload: TeamMemberUpdate,
    *,
    current_user_id: int | None = None,
) -> dict | None:
    user = session.get(User, member_id)
    if user is None:
        return None
    new_role = _user_role_label(payload.system_role)
    new_active = bool(payload.active)
    # 当前登录账号不能被停用或降级，避免失去管理入口
    if current_user_id is not None and user.id == current_user_id:
        if new_role != "admin" or not new_active:
            raise ValueError("不能停用、降级或删除当前登录账号")
    # 至少保留一名启用状态的管理员
    if (
        user.role == "admin"
        and user.active
        and (new_role != "admin" or not new_active)
        and not _other_active_admin_exists(session, member_id)
    ):
        raise ValueError("至少需要保留一名启用状态的管理员")
    role_changed = user.role != new_role
    deactivating = user.active and not new_active
    name = payload.name.strip()
    email = payload.email.strip()
    duplicate = session.scalar(
        select(func.count())
        .select_from(User)
        .where(
            User.id != member_id,
            (
                or_(User.display_name == name, User.email == email)
                if email
                else User.display_name == name
            ),
        )
    )
    if duplicate:
        raise ValueError("同名或同邮箱的成员已存在")
    user.display_name = name
    user.email = email
    user.dingtalk_mobile = (getattr(payload, "dingtalk_mobile", "") or "").strip()
    user.role = new_role
    user.active = new_active
    if role_changed:
        # 账户类型变化时清空旧策略，避免旧类型的页面/字段限制残留到新类型
        user.permissions = None
    # 停用或角色变更时立即吊销该成员全部会话，防止旧登录态继续生效
    if deactivating or role_changed:
        session.execute(delete(UserSession).where(UserSession.user_id == user.id))
    session.commit()
    _sync_admin_policy(session)
    return _member_dict(session, user, {})


def delete_team_member(
    session: Session, member_id: int, *, current_user_id: int | None = None
) -> str | None:
    """删除成员 = 删除登录账号；当前登录账号与最后一名管理员禁止删除。"""
    user = session.get(User, member_id)
    if user is None:
        return None
    if current_user_id is not None and user.id == current_user_id:
        raise ValueError("不能停用、降级或删除当前登录账号")
    if (
        user.role == "admin"
        and user.active
        and not _other_active_admin_exists(session, member_id)
    ):
        raise ValueError("至少需要保留一名启用状态的管理员")
    name = user.display_name
    session.execute(delete(UserSession).where(UserSession.user_id == user.id))
    session.delete(user)
    session.commit()
    _sync_admin_policy(session)
    return name


def member_handover_summary(session: Session, member_id: int) -> dict | None:
    """离职交接预览：待转交的负责案件与未完成待办数量。"""
    user = session.get(User, member_id)
    if user is None:
        return None
    asset_count = (
        session.scalar(
            select(func.count())
            .select_from(IpAsset)
            .where(IpAsset.owner == user.display_name)
        )
        or 0
    )
    task_count = (
        session.scalar(
            select(func.count())
            .select_from(Task)
            .where(
                Task.assignee == user.display_name,
                Task.status.notin_(("已完成", "已取消")),
            )
        )
        or 0
    )
    return {
        "member_id": user.id,
        "name": user.display_name,
        "username": user.username,
        "active": bool(user.active),
        "asset_count": asset_count,
        "task_count": task_count,
    }


def handover_member(
    session: Session,
    member_id: int,
    to_member_id: int,
    disable: bool = False,
    *,
    current_user_id: int | None = None,
) -> dict | None:
    """把成员负责的案件与未完成待办转交给接手人，可选交接后停用账号。"""
    user = session.get(User, member_id)
    if user is None:
        return None
    target = session.get(User, to_member_id)
    if target is None or target.id == user.id or not target.active:
        raise ValueError("请选择其他启用状态的成员作为接手人")
    if current_user_id is not None and user.id == current_user_id:
        raise ValueError("不能交接当前登录账号的负责案件")
    if (
        disable
        and user.role == "admin"
        and user.active
        and not _other_active_admin_exists(session, member_id)
    ):
        raise ValueError("至少需要保留一名启用状态的管理员")
    old_name = user.display_name
    asset_result = session.execute(
        update(IpAsset)
        .where(IpAsset.owner == old_name)
        .values(owner=target.display_name)
    )
    task_result = session.execute(
        update(Task)
        .where(
            Task.assignee == old_name,
            Task.status.notin_(("已完成", "已取消")),
        )
        .values(assignee=target.display_name)
    )
    disabled = False
    if disable:
        user.active = False
        disabled = True
        session.execute(delete(UserSession).where(UserSession.user_id == user.id))
    session.commit()
    if disable:
        _sync_admin_policy(session)
    return {
        "member_id": user.id,
        "name": old_name,
        "to_member_id": target.id,
        "to_name": target.display_name,
        "asset_count": asset_result.rowcount or 0,
        "task_count": task_result.rowcount or 0,
        "disabled": disabled,
    }


def set_current_operator(session: Session, name: str) -> dict:
    operator = name.strip()
    if operator:
        exists = session.scalar(
            select(func.count())
            .select_from(User)
            .where(User.display_name == operator, User.active.is_(True))
        )
        if not exists:
            raise ValueError("当前操作员必须是启用状态的成员")
    policy = settings_service.get_workflow_policy(session)
    return settings_service.update_workflow_policy(
        session, {**policy, "current_operator": operator}
    )


def chat_answer(session: Session, question: str, asset_id: int | None = None) -> dict:
    asset = session.get(IpAsset, asset_id) if asset_id else None
    if asset is None:
        for item in session.scalars(select(IpAsset).limit(500)).all():
            if item.name and item.name in question:
                asset = item
                break
    if asset:
        days, label = _due_meta(asset.due_on)
        pending_task = session.scalar(
            select(Task)
            .where(Task.asset_id == asset.id, Task.status != "已完成")
            .order_by(Task.created_at.desc())
        )
        review = session.scalar(
            select(ReviewItem).where(
                ReviewItem.asset_id == asset.id, ReviewItem.status == "待复核"
            )
        )
        lines = [
            f"案件当前处于「{asset.stage}」阶段，内部负责人为 {asset.owner or '待分配'}。",
            f"下一截止日期为 {asset.due_on.isoformat() if asset.due_on else '待补充'}（{label}）。",
            f"官方登记编号：{asset.application_no or asset.grant_no or '待补充'}。",
        ]
        if review:
            lines.append("复核前建议重点检查：")
            import json

            for index, text in enumerate(json.loads(review.checklist or "[]"), start=1):
                lines.append(f"{index}. {text}")
        elif pending_task:
            lines.append(
                f"当前待办：{pending_task.title}（{pending_task.assignee or '待分配'}）。"
            )
        else:
            lines.append("当前没有待处理任务，可继续补充材料或推进下一流程。")
        return {
            "answer": "\n".join(lines),
            "sources": [
                {"label": f"{asset.name} · {asset.case_no}", "asset_id": asset.id}
            ],
            "suggestions": ["起草复核意见", "查看关联材料", "打开待办"],
            "mode": "本地规则",
        }
    return {
        "answer": (
            "我可以基于当前台账回答案件阶段、负责人、期限和复核要点。\n"
            "请告诉我案件名称，例如「自适应储能技术」，或直接在案件详情页提问。"
        ),
        "sources": [],
        "suggestions": ["本周有哪些到期事项？", "哪些案件等待复核？"],
        "mode": "本地规则",
    }


# ---------------------------------------------------------------------------
# 进展地图：自主进展事件（自由表单登记，不绑定固定阶段模板）
# ---------------------------------------------------------------------------


def _as_naive_utc(value: datetime) -> datetime:
    """前端提交带时区的 ISO 时间，统一转为 naive UTC 落库（与 created_at 口径一致）。"""
    if value.tzinfo is not None:
        return value.astimezone(timezone.utc).replace(tzinfo=None)
    return value


def _clean_materials(raw: list[str] | None) -> list[str]:
    if not raw:
        return []
    cleaned: list[str] = []
    for item in raw:
        name = str(item or "").strip()
        if name and name not in cleaned:
            cleaned.append(name[:128])
    return cleaned[:30]


def _progress_event_dict(row: ProgressEvent) -> dict:
    try:
        materials = json.loads(row.materials or "[]")
        if not isinstance(materials, list):
            materials = []
    except (TypeError, ValueError):
        materials = []
    return {
        "id": row.id,
        "asset_id": row.asset_id,
        "event_type": row.event_type,
        "occurred_at": row.occurred_at,
        "source": row.source,
        "source_detail": row.source_detail,
        "handler": row.handler,
        "stage_from": row.stage_from,
        "stage_to": row.stage_to,
        "content": row.content,
        "materials": [str(item) for item in materials],
        "created_by": row.created_by,
        "created_at": row.created_at,
        "updated_at": row.updated_at,
    }


def list_progress_events(session: Session, asset_id: int) -> list[dict]:
    rows = session.scalars(
        select(ProgressEvent)
        .where(ProgressEvent.asset_id == asset_id)
        .order_by(ProgressEvent.occurred_at.desc(), ProgressEvent.id.desc())
    ).all()
    return [_progress_event_dict(row) for row in rows]


def _apply_event_stage(
    session: Session,
    asset: IpAsset,
    stage_to: str,
    operator: str,
    event_type: str,
) -> tuple[str, str]:
    """事件填写目标阶段时同步案件主阶段；返回 (stage_from, stage_to)。"""
    target = (stage_to or "").strip()[:32]
    if not target:
        return "", ""
    stage_from = asset.stage or ""
    if target == stage_from:
        # 与当前阶段一致：仅记录阶段属性，不产生变更与动态
        return stage_from, target
    asset.stage = target
    asset.updated_at = utcnow()
    session.add(
        Activity(
            asset_id=asset.id,
            title="进展地图 · 阶段变更",
            detail=f"{event_type}：{stage_from or '未设置'} → {target}",
            operator=(operator or "")[:64],
        )
    )
    return stage_from, target


def _progress_activity_detail(row: ProgressEvent, stage_changed: bool) -> str:
    parts: list[str] = [row.source]
    if row.source_detail:
        parts.append(row.source_detail)
    if row.handler:
        parts.append(f"处理方：{row.handler}")
    if stage_changed and row.stage_to and row.stage_from != row.stage_to:
        parts.append(f"阶段：{row.stage_from or '—'} → {row.stage_to}")
    if row.content:
        parts.append(row.content[:120])
    return "；".join(parts)[:240]


def create_progress_event(
    session: Session,
    asset_id: int,
    payload: ProgressEventCreate,
    operator: str = "",
) -> dict:
    asset = session.get(IpAsset, asset_id)
    if asset is None:
        raise LookupError("案件不存在")

    stage_from, stage_to = _apply_event_stage(
        session, asset, payload.stage_to, operator, payload.event_type.strip()
    )
    materials = _clean_materials(payload.materials)
    row = ProgressEvent(
        asset_id=asset_id,
        event_type=payload.event_type.strip()[:48],
        occurred_at=_as_naive_utc(payload.occurred_at),
        source=(payload.source or "内部记录").strip()[:24],
        source_detail=payload.source_detail.strip()[:128],
        handler=payload.handler.strip()[:64],
        stage_from=stage_from,
        stage_to=stage_to,
        content=payload.content.strip()[:4000],
        materials=json.dumps(materials, ensure_ascii=False),
        created_by=(operator or payload.handler.strip())[:64],
    )
    session.add(row)
    session.flush()
    stage_changed = bool(stage_to and stage_from != stage_to)
    session.add(
        Activity(
            asset_id=asset_id,
            title=f"进展登记 · {row.event_type}",
            detail=_progress_activity_detail(row, stage_changed),
            operator=(operator or "")[:64],
        )
    )
    session.commit()
    session.refresh(row)
    return _progress_event_dict(row)


def update_progress_event(
    session: Session,
    event_id: int,
    payload: ProgressEventUpdate,
    operator: str = "",
) -> dict:
    row = session.get(ProgressEvent, event_id)
    if row is None:
        raise LookupError("进展事件不存在")
    data = payload.model_dump(exclude_unset=True)

    if data.get("occurred_at") is not None:
        row.occurred_at = _as_naive_utc(data["occurred_at"])
    for field, limit in (
        ("event_type", 48),
        ("source", 24),
        ("source_detail", 128),
        ("handler", 64),
        ("content", 4000),
    ):
        if field in data and data[field] is not None:
            setattr(row, field, str(data[field]).strip()[:limit])
    if "materials" in data and data["materials"] is not None:
        row.materials = json.dumps(_clean_materials(data["materials"]), ensure_ascii=False)

    if "stage_to" in data and data["stage_to"] is not None:
        target = str(data["stage_to"]).strip()[:32]
        if not target:
            # 取消阶段关联：仅清除事件上的阶段属性，不回滚案件主阶段
            row.stage_from = ""
            row.stage_to = ""
        elif target != row.stage_to:
            asset = session.get(IpAsset, row.asset_id)
            if asset is not None:
                stage_from, stage_to = _apply_event_stage(
                    session, asset, target, operator, row.event_type
                )
                row.stage_from = stage_from or row.stage_from
                row.stage_to = stage_to

    session.commit()
    session.refresh(row)
    return _progress_event_dict(row)


def delete_progress_event(session: Session, event_id: int) -> None:
    row = session.get(ProgressEvent, event_id)
    if row is None:
        raise LookupError("进展事件不存在")
    session.delete(row)
    session.commit()
