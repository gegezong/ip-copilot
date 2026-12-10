from datetime import date, datetime, timedelta
import json
import re

from sqlalchemy import delete, func, or_, select
from sqlalchemy.orm import Session

from app.models.auth import User, UserSession
from app.models.ip import (
    Activity,
    AssetTransition,
    BusinessRole,
    BusinessRoleMember,
    CommunicationLog,
    Deadline,
    IpAsset,
    IpDocument,
    ReviewItem,
    Task,
)
from app.models.system import WorkflowTemplate
from app.core.time import utcnow
from app.schemas.ip import (
    AssetCreate,
    AssetUpdate,
    BatchTransitionCreate,
    BusinessRoleCreate,
    BusinessRoleUpdate,
    DeadlineCreate,
    TaskCreate,
    TeamMemberCreate,
    TeamMemberUpdate,
    TransitionCreate,
)
from app.services import settings_service

ACTIVE_STAGES = ("撰写中", "审核中", "待提交", "提交跟进")
STAGE_ORDER = ("草稿", "撰写中", "审核中", "待提交", "提交跟进", "已授权", "已驳回", "已失效")
# 列表筛选「已归档（全部）」使用的前端聚合值，匹配所有归档终态
ARCHIVED_STAGE_FILTER = "__closed__"
STAGE_HINTS = {
    "草稿": "尚未正式提交，可继续补充",
    "撰写中": "完善申请文件与技术交底",
    "审核中": "等待复核与反馈",
    "待提交": "材料齐备，准备递交",
    "提交跟进": "等待受理与官方回执",
}

STAGE_TONE = {
    "草稿": "gray",
    "撰写中": "beige",
    "审核中": "violet",
    "待提交": "green",
    "提交跟进": "blue",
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


def _due_meta(due_on: date | None) -> tuple[int | None, str]:
    if not due_on:
        return None, "待定"
    days = (due_on - date.today()).days
    if days < 0:
        return days, "已逾期"
    if days == 0:
        return days, "今天到期"
    return days, f"{days} 天后到期"


def _first_name(inventors: str) -> str:
    """从「甲、乙、丙」中取第一发明人。"""
    parts = [part.strip() for part in re.split(r"[、,，;；/]", inventors or "") if part.strip()]
    return parts[0] if parts else ""


def _asset_brief(asset: IpAsset, doc_count: int = 0) -> dict:
    days, label = _due_meta(asset.due_on)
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
        "due_on": asset.due_on,
        "due_label": label,
        "days_left": days,
        "pledge_status": asset.pledge_status,
        "rd_code": asset.rd_code,
        "note": asset.note,
        "document_count": doc_count,
    }


def _doc_counts(session: Session) -> dict[int, int]:
    rows = session.execute(
        select(IpDocument.asset_id, func.count(IpDocument.id)).group_by(IpDocument.asset_id)
    ).all()
    return {asset_id: count for asset_id, count in rows}


def _valid_option(value: str | None) -> bool:
    return bool(value) and value not in ("NaT", "nan", "-", "无")


def _owner_options(session: Session) -> list[str]:
    """负责人候选取并集：业务角色「案件负责人」的独立业务人员 + 历史案件 owner 去重。

    业务角色的独立人员表是唯一真相源；历史 owner 字段 DISTINCT 做兜底兼容。
    """
    names: set[str] = set()
    ensure_business_roles(session)
    owner_role = session.scalar(select(BusinessRole).where(BusinessRole.name == OWNER_ROLE_NAME))
    if owner_role is not None:
        for member in session.scalars(
            select(BusinessRoleMember).where(BusinessRoleMember.role_id == owner_role.id)
        ).all():
            if _valid_option(member.name):
                names.add(member.name)
    for (name,) in session.execute(
        select(IpAsset.owner).distinct().where(IpAsset.owner.isnot(None), IpAsset.owner != "")
    ).all():
        if _valid_option(name):
            names.add(name)
    return sorted(names)


def _fee_map(session: Session, asset_ids: list[int]) -> dict[int, tuple[date, str, float]]:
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
) -> dict:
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
    if company:
        stmt = stmt.where(IpAsset.company == company)
    if center:
        stmt = stmt.where(IpAsset.center == center)
    if owner:
        stmt = stmt.where(IpAsset.owner == owner)
    if agency:
        stmt = stmt.where(IpAsset.agency == agency)

    total = session.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = session.scalars(
        stmt.order_by(IpAsset.filed_on.desc(), IpAsset.id.desc())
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
            "companies": [item for item in ("达利", "达峪", "誉依")],
            "owners": _owner_options(session),
            "agencies": [
                name
                for (name,) in session.execute(
                    select(IpAsset.agency).distinct().order_by(IpAsset.agency)
                ).all()
                if _valid_option(name)
            ],
        },
    }


def get_asset(session: Session, asset_id: int) -> dict | None:
    asset = session.get(IpAsset, asset_id)
    if not asset:
        return None
    counts = _doc_counts(session)
    detail = _asset_brief(asset, counts.get(asset.id, 0))
    deadlines = session.scalars(
        select(Deadline).where(Deadline.asset_id == asset.id).order_by(Deadline.due_on.asc())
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
    detail["deadlines"] = [
        {
            "id": item.id,
            "title": item.title,
            "kind": item.kind,
            "due_on": item.due_on,
            "status": item.status,
            "verified": item.verified,
        }
        for item in deadlines
    ]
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
            "created_at": item.created_at,
        }
        for item in activities
    ]
    next_task = next((task for task in tasks if task.status != "已完成"), None)
    detail["next_action"] = (
        {
            "title": next_task.title,
            "due_on": next_task.due_on,
            "assignee": next_task.assignee,
            "kind": next_task.kind,
        }
        if next_task
        else {
            "title": STAGE_HINTS.get(asset.stage, "跟进案件进展"),
            "due_on": asset.due_on,
            "assignee": asset.owner,
            "kind": asset.stage,
        }
    )
    template_nodes = settings_service.template_stage_flow(session, asset.template_id, asset.stage)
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
    return detail


# ---------------------------------------------------------------------------
# 生命周期线路：抽象阶段（卡片）→ 细节节点（流程）
# ---------------------------------------------------------------------------
LIFECYCLE_NODES = [
    {"name": "交底登记", "stage": "交底登记", "kind": "step", "hint": "确认技术方案与发明人信息"},
    {
        "name": "申请撰写",
        "stage": "申请撰写",
        "kind": "step",
        "hint": "撰写说明书、权利要求与附图",
        "chips": ["草拟", "代理准备"],
    },
    {"name": "材料审核", "stage": "材料审核", "kind": "step", "hint": "核验文件完整性与形式要求"},
    {"name": "申请提交", "stage": "申请提交", "kind": "step", "hint": "递交申请并留存回执"},
    {"name": "已受理", "stage": "审查与结案", "kind": "step", "hint": "取得受理通知书"},
    {"name": "审查中", "stage": "审查与结案", "kind": "step", "hint": "等待审查意见"},
    {"name": "审查结论", "stage": "审查与结案", "kind": "gateway", "hint": "作出授权或驳回决定"},
    {"name": "授权", "stage": "审查与结案", "kind": "step", "hint": "办理登记、缴费并归档"},
]

LIFECYCLE_STAGES = [
    {"name": "交底登记", "hint": "收录技术交底，确认申请方向"},
    {"name": "申请撰写", "hint": "撰写申请文件并完成递交前准备", "chips": ["草拟", "代理准备"]},
    {"name": "材料审核", "hint": "核验申请文件完整性与形式要求"},
    {"name": "申请提交", "hint": "向主管机关递交申请并留存回执"},
    {
        "name": "审查与结案",
        "hint": "跟进审查结论并完成授权归档",
        "chips": ["已受理", "审查中", "授权"],
    },
]

LIFECYCLE_LANES = [
    {"name": "申请准备", "nodes": ["交底登记", "申请撰写", "材料审核", "申请提交"]},
    {"name": "审查与结案", "nodes": ["已受理", "审查中", "审查结论", "授权"]},
]

# 工作流阶段 → 细节节点下标（用于定位「当前环节」与变更日期）
STAGE_NODE_INDEX = {"草稿": 0, "撰写中": 1, "审核中": 2, "待提交": 3, "提交跟进": 4}
CLOSED_NODE_INDEX = {"已授权": 7, "已驳回": 6, "已失效": 6}
CONCLUSION_RESULT = {"已授权": "授权", "已驳回": "驳回", "已失效": "失效"}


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


def lifecycle_flow(session: Session, asset: IpAsset) -> tuple[list[dict], list[dict], list[dict]]:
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
            chips.append({"label": label, "state": matched["state"] if matched else state})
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
    """条件事件节点：仅在收到审查意见时触发（驳回即需答复）。"""
    triggered = asset.stage == "已驳回"
    return {
        "index": "C1",
        "name": "待答复",
        "stage": "审查与结案",
        "kind": "condition",
        "hint": "收到审查意见或补正通知时触发",
        "state": "待触发" if triggered else "未触发",
        "note": "需答复或复审" if triggered else "本案无需答复",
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


def create_asset(session: Session, payload: AssetCreate) -> dict:
    year = date.today().year
    prefix = f"PAT-{year}-"
    used = session.scalar(
        select(func.count()).select_from(IpAsset).where(IpAsset.case_no.like(f"{prefix}%"))
    ) or 0
    case_no = f"{prefix}{used + 1:03d}"
    while session.scalar(select(IpAsset).where(IpAsset.case_no == case_no)):
        used += 1
        case_no = f"{prefix}{used + 1:03d}"
    template_id = payload.template_id
    if template_id is not None and session.get(WorkflowTemplate, template_id) is None:
        template_id = None
    inventors = (payload.inventors or payload.first_inventor or "").strip()
    first_inventor = (payload.first_inventor or "").strip() or _first_name(inventors)
    due_on = payload.due_on or payload.fee_due
    stage = payload.stage or "撰写中"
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
        rd_code=payload.rd_code,
        pledge_status=payload.pledge_status or "否",
        due_on=due_on,
        note=payload.note,
        stage=stage,
        legal_status=settings_service.resolve_legal_status(session, stage, "待核实"),
        template_id=template_id,
    )
    session.add(asset)
    session.flush()
    # 录入年费信息时自动建立一条年费缴纳期限，供概览/期限页提醒
    if payload.fee_due or payload.fee_amount or payload.fee_status:
        session.add(
            Deadline(
                asset_id=asset.id,
                title="年费缴纳",
                kind="年费缴纳",
                due_on=payload.fee_due or date.today(),
                status=payload.fee_status or "待处理",
                amount=payload.fee_amount or 0,
            )
        )
    session.add(
        Activity(
            asset_id=asset.id,
            title="创建案件",
            detail=f"{payload.name} 已登记",
        )
    )
    session.commit()
    return _asset_brief(asset)


def update_asset(session: Session, asset_id: int, payload: AssetUpdate) -> dict | None:
    asset = session.get(IpAsset, asset_id)
    if not asset:
        return None
    changes: list[str] = []
    field_labels = {
        "name": "案件名称",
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
    }

    for field in tuple(field_labels):
        new_val = getattr(payload, field)
        old_val = getattr(asset, field)
        if new_val is not None and old_val != new_val:
            label = field_labels[field]
            changes.append(f"{label}：{old_val or '空'} → {new_val or '空'}")
            setattr(asset, field, new_val)

    for date_field, label in (("filed_on", "申请日"), ("granted_on", "授权日"), ("due_on", "截止日")):
        new_val = getattr(payload, date_field)
        old_val = getattr(asset, date_field)
        if new_val is not None and old_val != new_val:
            changes.append(f"{label}：{old_val or '空'} → {new_val}")
            setattr(asset, date_field, new_val)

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
        else:
            if payload.fee_due is not None:
                fee.due_on = payload.fee_due
            if payload.fee_status:
                fee.status = payload.fee_status
            if payload.fee_amount is not None:
                fee.amount = payload.fee_amount
        changes.append("年费信息变更")

    if changes:
        session.add(
            Activity(
                asset_id=asset.id,
                title="更新案件信息",
                detail="；".join(changes)[:240],
            )
        )
    asset.updated_at = utcnow()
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
    next_stage = stages[current + 1] if current is not None and current + 1 < len(stages) else ""
    prev_stage = stages[current - 1] if current is not None and current > 0 else ""
    active = [name for name in stages if name not in settings_service.CLOSED_STAGES and name != "草稿"]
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
            name for name in stages if name not in settings_service.CLOSED_STAGES and name != "草稿"
        ]
        to_stage = target or (active[0] if active else "撰写中")
        if to_stage in settings_service.CLOSED_STAGES:
            raise TransitionError("重新激活的目标不能是归档阶段")
    elif action == "set_status":
        raise TransitionError("法律状态由流程阶段自动决定，请改为变更流程阶段")
    else:
        raise TransitionError("未知的流转动作")

    # 法律状态唯一来源是流程阶段：按阶段映射推导，未配置映射时沿用当前状态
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
        )
    )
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
    from app.models.ip import Activity, AssetTransition, Deadline, IpDocument, ReviewItem, Task
    from app.models.ai import Conversation

    session.query(AssetTransition).filter(AssetTransition.asset_id == asset_id).delete(
        synchronize_session=False
    )
    session.query(CommunicationLog).filter(CommunicationLog.asset_id == asset_id).delete(
        synchronize_session=False
    )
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

    active = session.scalar(
        select(func.count())
        .select_from(IpAsset)
        .where(IpAsset.stage.in_(active_stage_names))
    ) or 0
    week_due = session.scalar(
        select(func.count())
        .select_from(Deadline)
        .where(
            Deadline.status != "已完成",
            Deadline.due_on >= today,
            Deadline.due_on <= week_end,
        )
    ) or 0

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

    # 资产生命周期（饼图）
    active_count = sum(stage_counts.get(stage, 0) for stage in active_stage_names)
    closed_tones = ("blue", "red", "gray")
    status_distribution = [{"name": "进行中", "value": active_count, "tone": "green"}]
    status_distribution.extend(
        {
            "name": name,
            "value": stage_counts.get(name, 0),
            "tone": closed_tones[index] if index < len(closed_tones) else "gray",
        }
        for index, name in enumerate(closed_stage_names)
    )
    status_distribution = [item for item in status_distribution if item["value"] > 0]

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

    year_filed = session.scalar(
        select(func.count())
        .select_from(IpAsset)
        .where(IpAsset.filed_on >= year_start, IpAsset.filed_on <= year_end)
    ) or 0
    year_granted = session.scalar(
        select(func.count())
        .select_from(IpAsset)
        .where(IpAsset.granted_on >= year_start, IpAsset.granted_on <= year_end)
    ) or 0
    month_filed = session.scalar(
        select(func.count())
        .select_from(IpAsset)
        .where(IpAsset.filed_on >= month_start, IpAsset.filed_on <= month_end)
    ) or 0
    month_granted = session.scalar(
        select(func.count())
        .select_from(IpAsset)
        .where(IpAsset.granted_on >= month_start, IpAsset.granted_on <= month_end)
    ) or 0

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
    open_todos = session.scalar(
        select(func.count()).select_from(Task).where(Task.status != "已完成")
    ) or 0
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
    task_asset_name = {
        asset_id: name
        for asset_id, name in session.execute(select(IpAsset.id, IpAsset.name)).all()
    }
    priority_tasks_payload = [
        {
            "id": item.id,
            "asset_id": item.asset_id,
            "title": item.title,
            "asset_name": task_asset_name.get(item.asset_id or 0, ""),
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
    asset_name = {
        asset_id: (name, case_no)
        for asset_id, name, case_no in session.execute(
            select(IpAsset.id, IpAsset.name, IpAsset.case_no)
        ).all()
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
        select(Activity).order_by(Activity.created_at.desc()).limit(6)
    ).all()
    activity_asset = {
        asset_id: name
        for asset_id, name in session.execute(select(IpAsset.id, IpAsset.name)).all()
    }
    activity_payload = [
        {
            "id": item.id,
            "title": item.title,
            "detail": item.detail,
            "asset_name": activity_asset.get(item.asset_id, ""),
            "created_at": item.created_at,
        }
        for item in activities
    ]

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
        "recent_assets": [_asset_brief(item, counts.get(item.id, 0)) for item in recent_assets],
        "upcoming_deadlines": upcoming_payload,
        "recent_activities": activity_payload,
        "total_assets": total_assets,
    }


def workflow_board(session: Session) -> dict:
    today = date.today()
    counts = _doc_counts(session)
    board_stages = settings_service.active_stages(session) or list(ACTIVE_STAGES)
    closed_names = settings_service.closed_stages(session) or ["已授权", "已驳回", "已失效"]
    stage_hint_map = settings_service.stage_hints(session)
    columns = []
    for stage in board_stages:
        rows = session.scalars(
            select(IpAsset)
            .where(IpAsset.stage == stage)
            .order_by(IpAsset.updated_at.desc())
            .limit(4)
        ).all()
        total = session.scalar(
            select(func.count()).select_from(IpAsset).where(IpAsset.stage == stage)
        ) or 0
        latest = {}
        if rows:
            activity_rows = session.execute(
                select(Activity.asset_id, Activity.detail)
                .where(Activity.asset_id.in_([row.id for row in rows]))
                .order_by(Activity.created_at.desc())
            ).all()
            for asset_id, detail in activity_rows:
                latest.setdefault(asset_id, detail)
        columns.append(
            {
                "stage": stage,
                "count": total,
                "hint": stage_hint_map.get(stage, ""),
                "items": [
                    {
                        **_asset_brief(item, counts.get(item.id, 0)),
                        "progress": latest.get(item.id, stage_hint_map.get(stage, "")),
                    }
                    for item in rows
                ],
                "remaining": max(total - len(rows), 0),
            }
        )
    return {
        "columns": columns,
        "summary": [
            {
                "stage": stage,
                "count": session.scalar(
                    select(func.count()).select_from(IpAsset).where(IpAsset.stage == stage)
                )
                or 0,
            }
            for stage in closed_names
        ],
        "metrics": [
            {
                "label": "进行中的案件",
                "value": session.scalar(
                    select(func.count())
                    .select_from(IpAsset)
                    .where(IpAsset.stage.in_(board_stages))
                )
                or 0,
                "hint": f"覆盖 {len(board_stages)} 个流程阶段",
            },
            {
                "label": "待我处理",
                "value": session.scalar(
                    select(func.count())
                    .select_from(Task)
                    .where(Task.status.in_(("待处理", "处理中")))
                )
                or 0,
                "hint": "优先推进关键事项",
            },
            {
                "label": "本周已完成",
                "value": session.scalar(
                    select(func.count())
                    .select_from(Task)
                    .where(
                        Task.status == "已完成",
                        Task.created_at >= datetime.combine(today - timedelta(days=7), datetime.min.time()),
                    )
                )
                or 0,
                "hint": "协作成果持续积累",
            },
            {
                "label": "需关注的流程",
                "value": session.scalar(
                    select(func.count())
                    .select_from(Deadline)
                    .where(Deadline.due_on <= today + timedelta(days=7), Deadline.status != "已完成")
                )
                or 0,
                "hint": "及时处理临近期限",
            },
        ],
    }


def deadline_page(session: Session, scope: str = "all") -> dict:
    today = date.today()
    week_end = today + timedelta(days=7)
    month_start = today.replace(day=1)

    base = select(Deadline).where(Deadline.status != "已完成")
    if scope == "week":
        base = base.where(Deadline.due_on >= today, Deadline.due_on <= week_end)
    elif scope == "attention":
        base = base.where(Deadline.due_on <= week_end)
    elif scope == "done":
        base = select(Deadline).where(Deadline.status == "已完成")
    rows = session.scalars(base.order_by(Deadline.due_on.asc()).limit(60)).all()

    pending = session.scalar(
        select(func.count()).select_from(Deadline).where(Deadline.status != "已完成")
    ) or 0
    week_count = session.scalar(
        select(func.count())
        .select_from(Deadline)
        .where(
            Deadline.status != "已完成",
            Deadline.due_on >= today,
            Deadline.due_on <= week_end,
        )
    ) or 0
    attention = session.scalar(
        select(func.count())
        .select_from(Deadline)
        .where(Deadline.status != "已完成", Deadline.due_on <= week_end)
    ) or 0
    done_month = session.scalar(
        select(func.count())
        .select_from(Deadline)
        .where(Deadline.status == "已完成", Deadline.due_on >= month_start)
    ) or 0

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
        items.append(
            {
                "id": item.id,
                "asset_id": item.asset_id,
                "asset_name": name,
                "case_no": case_no,
                "owner": owner,
                "title": item.title,
                "kind": item.kind,
                "due_on": item.due_on,
                "days_left": days,
                "due_label": label,
                "status": item.status,
                "verified": item.verified,
            }
        )
    return {
        "metrics": [
            {"label": "全部待办期限", "value": pending, "hint": "统一追踪到期事项"},
            {"label": "本周到期", "value": week_count, "hint": "按时间安排工作"},
            {"label": "需要关注", "value": attention, "hint": "优先处理紧急事项"},
            {"label": "本月已完成", "value": done_month, "hint": "每个节点都记录"},
        ],
        "items": items,
    }


BUILTIN_ROLES = (
    ("案件负责人", "统筹案件进度与对外对接", "internal"),
    ("专利代理师", "撰写申请材料，跟进案件进度", "internal"),
    ("审核专员", "复核文件质量，记录审核意见", "internal"),
    ("流程专员", "推进流程节点与官方递交", "internal"),
    ("文档专员", "维护材料与归档记录", "internal"),
    ("发明人", "提供技术方案，配合交底确认", "external"),
    ("代理工作人员", "代理机构对接与手续办理", "external"),
)
OWNER_ROLE_NAME = "案件负责人"


def ensure_business_roles(session: Session) -> None:
    """首次访问时补齐内置角色字典，避免依赖重置数据库。"""
    existing = set(session.scalars(select(BusinessRole.name)).all())
    added = False
    for name, desc, kind in BUILTIN_ROLES:
        if name not in existing:
            session.add(BusinessRole(name=name, desc=desc, kind=kind, active=True, builtin=True))
            added = True
    if added:
        session.commit()


def role_dict(session: Session) -> list[dict]:
    ensure_business_roles(session)
    roles = session.scalars(select(BusinessRole).order_by(BusinessRole.id.asc())).all()
    member_rows = session.scalars(select(BusinessRoleMember).order_by(BusinessRoleMember.id.asc())).all()
    member_by_role: dict[int, list[dict]] = {}
    for member in member_rows:
        member_by_role.setdefault(member.role_id, []).append(
            {
                "member_id": member.id,
                "name": member.name,
                "company": member.company,
                "department": member.department,
                "function": member.function,
            }
        )
    return [
        {
            "id": role.id,
            "name": role.name,
            "desc": role.desc,
            "kind": role.kind,
            "active": role.active,
            "builtin": role.builtin,
            "member_count": len(member_by_role.get(role.id, [])),
            "members": member_by_role.get(role.id, []),
        }
        for role in roles
    ]


def _split_names(raw: str) -> list[str]:
    return [item.strip() for item in re.split(r"[,，、]", raw or "") if item.strip()]


def _user_role_label(role: str) -> str:
    return "admin" if role == "admin" else "viewer"


def _member_dict(user: User, workload: dict[str, int]) -> dict:
    """成员信息统一以登录账号（users 表）为真实来源。"""
    roles = _split_names(user.business_roles)
    return {
        "id": user.id,
        "username": user.username,
        "name": user.display_name,
        "email": user.email,
        "system_role": _user_role_label(user.role),
        "role": user.job_title or (roles[0] if roles else ""),
        "roles": roles,
        "active": user.active,
        "workload": workload.get(user.display_name, 0),
        "last_active": None,
    }


def team_page(session: Session, request=None) -> dict:
    """成员列表以 users 表为准，与真实登录账号一一对应。

    current_operator 不再从 workflow policy 字典读取，自动跟随登录用户的 display_name。
    这样人员管理页顶部、设置页提示等位置看到的操作员与实际执行操作的人是同一人。
    """
    today = date.today()
    roles = role_dict(session)
    members = session.scalars(
        select(User).order_by(User.active.desc(), User.id.asc())
    ).all()
    workload_rows = session.execute(
        select(IpAsset.owner, func.count())
        .where(IpAsset.stage.in_(ACTIVE_STAGES))
        .group_by(IpAsset.owner)
    ).all()
    workload = {name: count for name, count in workload_rows}
    total_active = session.scalar(
        select(func.count()).select_from(IpAsset).where(IpAsset.stage.in_(ACTIVE_STAGES))
    ) or 0
    policy = settings_service.get_workflow_policy(session)
    admins = sorted(m.display_name for m in members if m.active and m.role == "admin")
    if admins != (policy.get("admins") or []):
        policy = settings_service.update_workflow_policy(session, {**policy, "admins": admins})

    # current_operator = 登录用户的 display_name；无登录态则为空
    operator = ""
    if request is not None:
        try:
            from app.services.auth_service import current_user as _get_current

            operator = _get_current(request, session).display_name
        except Exception:
            operator = ""

    payloads = [_member_dict(member, workload) for member in members]
    return {
        "metrics": [
            {"label": "系统成员", "value": sum(1 for m in members if m.active), "hint": "可登录并操作系统"},
            {"label": "业务角色", "value": len(roles), "hint": "内部岗位与外部对接"},
            {"label": "管理员", "value": len(admins), "hint": "可变更流程与权限"},
            {"label": "进行中案件", "value": total_active, "hint": "按负责人统计"},
        ],
        "members": payloads,
        "roles": roles,
        "distribution": [
            {"name": item["name"], "count": item["workload"]}
            for item in sorted(payloads, key=lambda item: item["workload"], reverse=True)
        ],
        "policy": {
            "admins": admins,
            "current_operator": policy.get("current_operator", ""),
        },
    }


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
    pending = session.scalar(
        select(func.count()).select_from(ReviewItem).where(ReviewItem.status == "待复核")
    ) or 0
    approved = session.scalar(
        select(func.count()).select_from(ReviewItem).where(ReviewItem.status == "通过复核")
    ) or 0
    returned = session.scalar(
        select(func.count()).select_from(ReviewItem).where(ReviewItem.status == "退回修改")
    ) or 0
    return {"items": items, "counts": {"pending": pending, "approved": approved, "returned": returned}}


def decide_review(session: Session, review_id: int, decision: str, note: str) -> dict | None:
    item = session.get(ReviewItem, review_id)
    if not item:
        return None
    item.status = decision
    item.note = note
    item.decided_at = utcnow()
    asset = session.get(IpAsset, item.asset_id)
    if asset:
        session.add(
            Activity(
                asset_id=asset.id,
                title=f"复核{decision}",
                detail=note or f"{item.title} {decision}",
            )
        )
        if decision == "通过复核" and asset.stage in ("审核中", "待提交"):
            asset.stage = "待提交" if asset.stage == "审核中" else "提交跟进"
            asset.updated_at = utcnow()
    session.commit()
    return {"id": item.id, "status": item.status}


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


def create_deadline(session: Session, payload: DeadlineCreate) -> dict | None:
    """新增期限：案件不存在返回 None；成功时同步案件的最近截止日期并记录活动。"""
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
    days, label = _due_meta(deadline.due_on)
    session.add(
        Activity(
            asset_id=asset.id,
            title="新增期限",
            detail=f"{deadline.kind}：{deadline.title}（{deadline.due_on.isoformat()}）",
        )
    )
    session.commit()
    return {
        "id": deadline.id,
        "asset_id": deadline.asset_id,
        "asset_name": asset.name,
        "case_no": asset.case_no,
        "owner": asset.owner,
        "title": deadline.title,
        "kind": deadline.kind,
        "due_on": deadline.due_on,
        "days_left": days,
        "due_label": label,
        "status": deadline.status,
        "verified": deadline.verified,
    }


def _validate_role_names(session: Session, names: list[str]) -> list[str]:
    cleaned = list(dict.fromkeys(item.strip() for item in names if item and item.strip()))
    if not cleaned:
        return []
    enabled = set(session.scalars(select(BusinessRole.name).where(BusinessRole.active.is_(True))).all())
    unknown = [name for name in cleaned if name not in enabled]
    if unknown:
        raise ValueError(f"业务角色不存在或已停用：{'、'.join(unknown)}")
    return cleaned[:8]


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
    settings_service.update_workflow_policy(session, {**policy, "admins": admins, "current_operator": operator})


def create_team_member(session: Session, payload: TeamMemberCreate) -> dict | None:
    """新增成员 = 创建登录账号；姓名或账号重复时返回 None 由调用方返回 409。"""
    name = payload.name.strip()
    email = payload.email.strip()
    username = (getattr(payload, "username", "") or "").strip().lower()
    password = (getattr(payload, "password", "") or "").strip()
    if not username or len(password) < 8:
        return None
    conditions = [User.username == username, User.display_name == name]
    if email:
        conditions.append(User.email == email)
    stmt = select(User).where(or_(*conditions))
    if session.scalar(stmt.limit(1)):
        return None
    roles = _validate_role_names(session, payload.roles)
    from app.services.auth_service import hash_password

    user = User(
        username=username,
        display_name=name,
        role=_user_role_label(payload.system_role),
        email=email,
        job_title=roles[0] if roles else "",
        business_roles=",".join(roles),
        password_hash=hash_password(payload.password),
        active=True,
    )
    session.add(user)
    session.commit()
    _sync_admin_policy(session)
    return _member_dict(user, {})


def update_team_member(session: Session, member_id: int, payload: TeamMemberUpdate) -> dict | None:
    user = session.get(User, member_id)
    if user is None:
        return None
    name = payload.name.strip()
    email = payload.email.strip()
    duplicate = session.scalar(
        select(func.count())
        .select_from(User)
        .where(
            User.id != member_id,
            or_(User.display_name == name, User.email == email) if email else User.display_name == name,
        )
    )
    if duplicate:
        raise ValueError("同名或同邮箱的成员已存在")
    roles = _validate_role_names(session, payload.roles)
    user.display_name = name
    user.email = email
    user.job_title = roles[0] if roles else ""
    user.business_roles = ",".join(roles)
    user.role = _user_role_label(payload.system_role)
    user.active = payload.active
    session.commit()
    _sync_admin_policy(session)
    return _member_dict(user, {})


def delete_team_member(session: Session, member_id: int) -> str | None:
    """删除成员 = 删除登录账号；当前登录用户与操作员绑定，禁止删除。"""
    user = session.get(User, member_id)
    if user is None:
        return None
    policy = settings_service.get_workflow_policy(session)
    if user.display_name == (policy.get("current_operator") or "").strip():
        raise ValueError("当前操作员与登录账号绑定，不能删除")
    name = user.display_name
    session.execute(delete(UserSession).where(UserSession.user_id == user.id))
    session.delete(user)
    session.commit()
    _sync_admin_policy(session)
    return name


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


def create_business_role(session: Session, payload: BusinessRoleCreate) -> dict | None:
    name = payload.name.strip()
    if session.scalar(select(func.count()).select_from(BusinessRole).where(BusinessRole.name == name)):
        return None
    role = BusinessRole(name=name, desc=payload.desc.strip(), kind=payload.kind, active=True, builtin=False)
    session.add(role)
    session.commit()
    return next(item for item in role_dict(session) if item["id"] == role.id)


def update_business_role(session: Session, role_id: int, payload: BusinessRoleUpdate) -> dict | None:
    role = session.get(BusinessRole, role_id)
    if role is None:
        return None
    name = payload.name.strip()
    duplicate = session.scalar(
        select(func.count()).select_from(BusinessRole).where(BusinessRole.name == name, BusinessRole.id != role_id)
    )
    if duplicate:
        raise ValueError("同名角色已存在")
    old_name = role.name
    role.name = name
    role.desc = payload.desc.strip()
    role.kind = payload.kind
    role.active = payload.active
    session.commit()
    if old_name != name:
        for member in session.scalars(select(User)).all():
            names = _split_names(member.business_roles)
            if old_name in names:
                member.business_roles = ",".join(
                    name if item == old_name else item for item in names
                )
                member.job_title = name if member.job_title == old_name else member.job_title
        session.commit()
    return next(item for item in role_dict(session) if item["id"] == role_id)


def set_business_role_active(session: Session, role_id: int, active: bool) -> dict | None:
    role = session.get(BusinessRole, role_id)
    if role is None:
        return None
    role.active = active
    session.commit()
    return next(item for item in role_dict(session) if item["id"] == role_id)


def delete_business_role(session: Session, role_id: int) -> str | None:
    """删除业务角色。只要角色下还有独立业务人员记录就不允许删。
    数据库外键已配置 ondelete CASCADE，有成员就拒绝。"""
    role = session.get(BusinessRole, role_id)
    if role is None:
        return None
    name = role.name
    ensure_business_roles(session)
    member_count = session.scalar(
        select(func.count()).select_from(BusinessRoleMember).where(BusinessRoleMember.role_id == role_id)
    ) or 0
    if member_count > 0:
        raise ValueError(f"角色「{name}」当前有 {member_count} 位成员，无法删除（请先移除成员）")
    session.delete(role)
    session.commit()
    return name


def create_business_role_member(
    session: Session, role_id: int, *, name: str, company: str = "", department: str = "", function: str = ""
) -> dict | None:
    role = session.get(BusinessRole, role_id)
    if role is None:
        return None
    member = BusinessRoleMember(
        role_id=role_id,
        name=name.strip(),
        company=company.strip(),
        department=department.strip(),
        function=function.strip(),
    )
    session.add(member)
    session.commit()
    return {
        "member_id": member.id,
        "name": member.name,
        "company": member.company,
        "department": member.department,
        "function": member.function,
    }


def update_business_role_member(
    session: Session, member_id: int, *, name: str, company: str = "", department: str = "", function: str = ""
) -> dict | None:
    member = session.get(BusinessRoleMember, member_id)
    if member is None:
        return None
    member.name = name.strip()
    member.company = company.strip()
    member.department = department.strip()
    member.function = function.strip()
    session.commit()
    return {
        "member_id": member.id,
        "name": member.name,
        "company": member.company,
        "department": member.department,
        "function": member.function,
    }


def delete_business_role_member(session: Session, member_id: int) -> str | None:
    member = session.get(BusinessRoleMember, member_id)
    if member is None:
        return None
    name = member.name
    session.delete(member)
    session.commit()
    return name


def sync_business_role_members_from_owners(session: Session, role_id: int) -> int:
    """把案件 ip_assets.owner DISTINCT 里漂着的人名补录进业务人员表（去重）。

    返回本次新增的条数。角色不存在则 raise ValueError。
    """
    role = session.get(BusinessRole, role_id)
    if role is None:
        raise ValueError("角色不存在")

    existing_names = {
        row[0]
        for row in session.execute(
            select(BusinessRoleMember.name).where(BusinessRoleMember.role_id == role_id)
        ).all()
    }

    historical_owners = [
        name.strip()
        for (name,) in session.execute(
            select(IpAsset.owner).distinct().where(IpAsset.owner.isnot(None), IpAsset.owner != "")
        ).all()
        if name and name.strip() and _valid_option(name.strip())
    ]

    added = 0
    for owner in historical_owners:
        if owner in existing_names:
            continue
        session.add(
            BusinessRoleMember(
                role_id=role_id,
                name=owner,
                company="",
                department="",
                function="",
            )
        )
        existing_names.add(owner)
        added += 1
    session.commit()
    return added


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
            lines.append(f"当前待办：{pending_task.title}（{pending_task.assignee or '待分配'}）。")
        else:
            lines.append("当前没有待处理任务，可继续补充材料或推进下一流程。")
        return {
            "answer": "\n".join(lines),
            "sources": [{"label": f"{asset.name} · {asset.case_no}", "asset_id": asset.id}],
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
