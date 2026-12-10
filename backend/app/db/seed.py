import argparse
import json
import re
from datetime import date, datetime, timedelta
from pathlib import Path

import pandas as pd
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import ROOT_DIR
from app.core.time import utcnow
from app.db.session import SessionLocal
from app.models.ip import (
    Activity,
    Deadline,
    IpAsset,
    IpDocument,
    ReviewItem,
    Task,
    TeamMember,
)
from app.services.ip_service import CHECKLIST_POOL

DEFAULT_FILE = ROOT_DIR / "data" / "samples" / "专利汇总（参考）.xls"
SUMMARY_SHEETS = (
    ("知识产权汇总表-达利", "达利", "DL"),
    ("知识产权汇总表-达峪", "达峪", "DY"),
    ("知识产权汇总表-誉依", "誉依", "YY"),
)

TEAM = [
    ("Alex Morgan", "alex.morgan@example.com", "工作台管理员", 0),
    ("陈思远", "siyuan.chen@example.com", "专利代理师", 6),
    ("林悦", "yue.lin@example.com", "专利代理师", 18),
    ("周宁", "ning.zhou@example.com", "审核专员", 35),
    ("许知行", "zhixing.xu@example.com", "流程专员", 120),
    ("沈嘉", "jia.shen@example.com", "文档专员", 240),
]

OWNERS = {
    "AT": "陈思远",
    "GB": "林悦",
    "达峪": "周宁",
    "研发线": "周宁",
    "誉依": "许知行",
}


def text(value) -> str:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return ""
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    result = str(value).strip()
    # pandas 空 NaT/NaN 单元格字符串化后的残留
    return "" if result.lower() in ("nat", "nan", "none") else result


def parse_date(value) -> date | None:
    if value is None:
        return None
    try:
        if pd.isna(value):
            return None
    except (TypeError, ValueError):
        pass
    if isinstance(value, (datetime, pd.Timestamp)):
        return value.date()
    if isinstance(value, date):
        return value
    if isinstance(value, (int, float)):
        try:
            return (datetime(1899, 12, 30) + timedelta(days=float(value))).date()
        except (ValueError, OverflowError):
            return None
    raw = text(value).replace("前", "").replace(" ", "")
    raw = raw.replace("年", "-").replace("月", "-").replace("日", "")
    if not raw or raw in {"-", "/"}:
        return None
    for fmt in ("%Y-%m-%d", "%Y/%m/%d", "%Y.%m.%d", "%y.%m.%d", "%y/%m/%d", "%y-%m-%d"):
        try:
            return datetime.strptime(raw, fmt).date()
        except ValueError:
            continue
    match = re.match(r"^(\d{2,4})[.\-/](\d{1,2})$", raw)
    if match:
        year = int(match.group(1))
        if year < 100:
            year += 2000
        try:
            return date(year, int(match.group(2)), 1)
        except ValueError:
            return None
    return None


def normalize_type(value: str) -> str:
    if "软" in value or "著作权" in value:
        return "软件著作权"
    if "实用新型" in value:
        return "实用新型"
    if "外观" in value:
        return "外观设计"
    if "发明" in value:
        return "发明专利"
    return value or "发明专利"


def owner_for(center: str, company: str) -> str:
    return OWNERS.get(center.strip(), OWNERS.get(company, "陈思远"))


def fee_deadline(row: pd.Series, columns: list[str]) -> tuple[date | None, bool]:
    candidates = [col for col in columns if col.endswith("缴费日期")]
    if not candidates:
        return None, False
    column = sorted(candidates)[-1]
    raw = row.get(column)
    parsed = parse_date(raw)
    ambiguous = "前" in text(raw) or "/" in text(raw)
    return parsed, not ambiguous


def unique_case_no(used: set[str], prefix: str, preferred: int) -> str:
    serial = max(preferred, 1)
    candidate = f"{prefix}-{serial:03d}"
    while candidate in used:
        serial += 1
        candidate = f"{prefix}-{serial:03d}"
    used.add(candidate)
    return candidate


def seed(session: Session, excel_path: Path) -> dict:
    frame = pd.ExcelFile(excel_path)
    seen: dict[str, IpAsset] = {}
    used: set[str] = set()
    now = utcnow()
    stats = {"assets": 0, "deadlines": 0, "tasks": 0, "reviews": 0, "skipped": 0}

    for sheet, company, code in SUMMARY_SHEETS:
        rows = pd.read_excel(excel_path, sheet_name=sheet, header=0)
        columns = [text(col) for col in rows.columns]
        rows.columns = columns
        for index, row in rows.iterrows():
            name = text(row.get("知识产权名称"))
            if not name or name in seen:
                stats["skipped"] += 1
                continue
            seq = text(row.get("序号"))
            serial = int(seq) if seq.isdigit() else index + 1
            center = text(row.get("申请中心"))
            grant_no = text(row.get("授权号"))
            asset = IpAsset(
                case_no=unique_case_no(used, code, serial),
                name=name,
                ip_type=normalize_type(text(row.get("类别"))),
                company=company,
                center=center,
                agency=text(row.get("专利事务所")),
                first_inventor=text(row.get("第一发明人")),
                inventors=text(row.get("发明人")),
                grant_no=grant_no,
                filed_on=parse_date(row.get("受理日期")),
                granted_on=parse_date(row.get("授权日期")),
                stage="已授权" if grant_no else "申请中",
                legal_status="有效" if grant_no else "待核实",
                owner=owner_for(center, company),
                rd_code=text(row.get("费用项目")),
                note=text(row.get("备注")),
                source_sheet=sheet,
                source_row=index + 2,
            )
            session.add(asset)
            session.flush()
            seen[name] = asset
            stats["assets"] += 1
            _seed_documents(session, asset, granted=bool(grant_no))
            session.add(
                Activity(
                    asset_id=asset.id,
                    title="导入台账",
                    detail=f"{sheet} 第 {index + 2} 行导入",
                    created_at=now - timedelta(minutes=stats["assets"] * 7),
                )
            )
            fee_on, verified = fee_deadline(row, columns)
            if fee_on:
                status = "已完成" if fee_on < date.today() else "待处理"
                session.add(
                    Deadline(
                        asset_id=asset.id,
                        title=f"{fee_on.year} 年度年费缴纳",
                        kind="年费缴纳",
                        due_on=fee_on,
                        status=status,
                        verified=verified,
                        note="来源：汇总表缴费日期，需与代理机构核实",
                    )
                )
                stats["deadlines"] += 1
                if status != "已完成":
                    _set_due(asset, fee_on)

    stats.update(_seed_pending(session, frame, seen, used, now, excel_path))
    stats.update(_seed_rejected(session, frame, seen, used, now, excel_path))
    stats.update(_seed_invalid(session, frame, seen, used, now, excel_path))
    stats.update(_seed_pledge(session, frame, seen, used))
    _seed_team(session, now)
    stats.update(_seed_tasks(session, seen, now))
    stats.update(_seed_reviews(session, seen, now))
    session.commit()
    return stats


def _set_due(asset: IpAsset, due_on: date | None) -> None:
    if due_on and (asset.due_on is None or due_on < asset.due_on):
        asset.due_on = due_on


def _seed_documents(session: Session, asset: IpAsset, granted: bool) -> None:
    docs = [
        ("技术交底书", "技术交底书", "v1"),
        ("说明书与权利要求书", "申请文件", "v2"),
        ("附图文件", "附图", "v1"),
    ]
    if granted:
        docs.append(("授权证书", "证书", "v1"))
    for order, (name, category, version) in enumerate(docs):
        session.add(
            IpDocument(
                asset_id=asset.id,
                name=f"{asset.name}-{name}",
                category=category,
                version=version,
                size_bytes=180_000 + order * 95_000,
            )
        )


def _seed_pending(
    session: Session,
    frame: pd.ExcelFile,
    seen: dict[str, IpAsset],
    used: set[str],
    now: datetime,
    path: Path,
) -> dict:
    rows = pd.read_excel(path, sheet_name="申请中专利", header=0)
    rows.columns = [text(col) for col in rows.columns]
    stats = {"assets": 0, "deadlines": 0, "tasks": 0, "reviews": 0, "skipped": 0}
    for index, row in rows.iterrows():
        name = text(row.get("专利名称"))
        if not name or name in seen:
            stats["skipped"] += 1
            continue
        center = text(row.get("所属中心"))
        progress = text(row.get("当前进展"))
        apply_status = text(row.get("申请状态"))
        accepted_on = parse_date(row.get("受理时间"))
        if "补正" in progress or "审查" in progress:
            stage = "审核中"
        elif apply_status == "完成":
            stage = "审核中"
        elif accepted_on:
            stage = "提交跟进"
        elif text(row.get("提交代理时间")):
            stage = "待提交"
        else:
            stage = "撰写中"
        company = "达峪" if center == "研发线" else "达利"
        asset = IpAsset(
            case_no=unique_case_no(used, "AP", index + 1),
            name=name,
            ip_type=normalize_type(text(row.get("类型"))),
            company=company,
            center=center,
            agency=text(row.get("代理机构")),
            first_inventor=text(row.get("提供人")),
            filed_on=accepted_on,
            stage=stage,
            legal_status="已受理" if accepted_on else "申请中",
            owner=owner_for(center, company),
            note=text(row.get("备注")),
            source_sheet="申请中专利",
            source_row=index + 2,
        )
        session.add(asset)
        session.flush()
        seen[name] = asset
        stats["assets"] += 1
        _seed_documents(session, asset, granted=bool(accepted_on))
        if progress:
            session.add(
                Activity(
                    asset_id=asset.id,
                    title="更新申请进展",
                    detail=progress[:240],
                    created_at=now - timedelta(hours=index + 1),
                )
            )
        if accepted_on:
            _set_due(asset, date.today() + timedelta(days=10 + index * 4))
    return stats


def _walk_closed(
    session: Session,
    path: Path,
    sheet: str,
    name_column: str,
    code: str,
    stage: str,
    legal_status: str,
    seen: dict[str, IpAsset],
    used: set[str],
    now: datetime,
    activity_title: str,
) -> dict:
    rows = pd.read_excel(path, sheet_name=sheet, header=0)
    rows.columns = [text(col) for col in rows.columns]
    stats = {"assets": 0, "deadlines": 0, "tasks": 0, "reviews": 0, "skipped": 0}
    for index, row in rows.iterrows():
        name = text(row.get(name_column))
        if not name:
            stats["skipped"] += 1
            continue
        asset = seen.get(name)
        if asset is None:
            seq = text(row.get("序号"))
            serial = int(seq) if seq.isdigit() else index + 1
            center = text(row.get("申请中心"))
            asset = IpAsset(
                case_no=unique_case_no(used, code, serial),
                name=name,
                ip_type=normalize_type(text(row.get("类别"))),
                company="达利",
                center=center,
                agency=text(row.get("代理机构")) or text(row.get("专利事务所")),
                first_inventor=text(row.get("第一发明人")),
                inventors=text(row.get("发明人")),
                grant_no=text(row.get("授权号")),
                filed_on=parse_date(row.get("受理日期")),
                stage=stage,
                legal_status=legal_status,
                owner=owner_for(center, "达利"),
                note=text(row.get("备注")),
                source_sheet=sheet,
                source_row=index + 2,
            )
            session.add(asset)
            session.flush()
            seen[name] = asset
            stats["assets"] += 1
        else:
            asset.stage = stage
            asset.legal_status = legal_status
        session.add(
            Activity(
                asset_id=asset.id,
                title=activity_title,
                detail=text(row.get("备注"))[:240] or f"来源：{sheet}",
                created_at=now - timedelta(days=index + 1),
            )
        )
    return stats


def _seed_rejected(
    session: Session,
    frame: pd.ExcelFile,
    seen: dict[str, IpAsset],
    used: set[str],
    now: datetime,
    path: Path,
) -> dict:
    return _walk_closed(
        session, path, "被驳回", "知识产权名称", "RJ", "已驳回", "被驳回", seen, used, now, "记录驳回结果"
    )


def _seed_invalid(
    session: Session,
    frame: pd.ExcelFile,
    seen: dict[str, IpAsset],
    used: set[str],
    now: datetime,
    path: Path,
) -> dict:
    return _walk_closed(
        session, path, "无效专利", "知识产权名称", "IV", "已失效", "失效", seen, used, now, "登记失效状态"
    )


def _seed_pledge(
    session: Session, frame: pd.ExcelFile, seen: dict[str, IpAsset], used: set[str]
) -> dict:
    rows = pd.read_excel(frame, sheet_name="质押专利", header=0)
    rows.columns = [text(col) for col in rows.columns]
    stats = {"assets": 0, "deadlines": 0, "tasks": 0, "reviews": 0, "skipped": 0}
    for index, row in rows.iterrows():
        name = text(row.get("知识产权名称"))
        if not name:
            stats["skipped"] += 1
            continue
        asset = seen.get(name)
        if asset is None:
            seq = text(row.get("序号"))
            serial = int(seq) if seq.isdigit() else index + 1
            asset = IpAsset(
                case_no=unique_case_no(used, "PL", serial),
                name=name,
                ip_type=normalize_type(text(row.get("类别"))),
                company="达利",
                center=text(row.get("申请中心")),
                first_inventor=text(row.get("第一发明人")),
                inventors=text(row.get("发明人")),
                grant_no=text(row.get("授权号")),
                filed_on=parse_date(row.get("受理日期")),
                granted_on=parse_date(row.get("授权日期")),
                stage="已授权",
                legal_status="有效",
                owner=owner_for(text(row.get("申请中心")), "达利"),
                note=text(row.get("备注")),
                source_sheet="质押专利",
                source_row=index + 2,
            )
            session.add(asset)
            session.flush()
            seen[name] = asset
            stats["assets"] += 1
        asset.pledge_status = "是"
    return stats


def _seed_team(session: Session, now: datetime) -> None:
    """成员账号统一由 init_auth 写入 users 表，这里不再生成 team_members 影子数据。"""
    return


def _seed_tasks(session: Session, seen: dict[str, IpAsset], now: datetime) -> dict:
    titles = {
        "撰写中": ("完善申请文件", "材料准备", 7),
        "审核中": ("完成材料复核", "复核", 3),
        "待提交": ("准备递交材料", "材料准备", 2),
        "提交跟进": ("跟进官方受理进度", "进度跟进", 10),
    }
    stats = {"assets": 0, "deadlines": 0, "tasks": 0, "reviews": 0, "skipped": 0}
    for asset in seen.values():
        if asset.stage not in titles:
            continue
        title, kind, days = titles[asset.stage]
        due_on = date.today() + timedelta(days=days)
        session.add(
            Task(
                asset_id=asset.id,
                title=f"{title}：{asset.name}",
                assignee=asset.owner,
                status="待处理",
                priority="高" if days <= 3 else "普通",
                due_on=due_on,
                kind=kind,
                created_at=now - timedelta(hours=stats["tasks"] + 1),
            )
        )
        session.add(
            Deadline(
                asset_id=asset.id,
                title=f"内部节点：{title}",
                kind="内部节点",
                due_on=due_on,
                status="待处理",
                verified=True,
                note="内部协作期限，不替代官方法定期限",
            )
        )
        stats["tasks"] += 1
        stats["deadlines"] += 1
        if asset.due_on is None or due_on < asset.due_on:
            _set_due(asset, due_on)
    return stats


def _seed_reviews(session: Session, seen: dict[str, IpAsset], now: datetime) -> dict:
    titles = ["说明书与权利要求复核", "附图及术语一致性复核", "PCT 申请材料复核"]
    stats = {"assets": 0, "deadlines": 0, "tasks": 0, "reviews": 0, "skipped": 0}
    candidates = [
        asset for asset in seen.values() if asset.stage in ("审核中", "待提交", "提交跟进")
    ]
    for index, asset in enumerate(candidates[:6]):
        session.add(
            ReviewItem(
                asset_id=asset.id,
                title=titles[index % len(titles)],
                status="待复核",
                checklist=json.dumps(CHECKLIST_POOL[index % len(CHECKLIST_POOL)], ensure_ascii=False),
                created_at=now - timedelta(hours=index * 2 + 1),
            )
        )
        stats["reviews"] += 1
    return stats


def main() -> None:
    parser = argparse.ArgumentParser(description="从 Excel 导入知识产权台账")
    parser.add_argument("--file", default=str(DEFAULT_FILE))
    parser.add_argument("--force", action="store_true", help="清空现有业务数据后重新导入")
    args = parser.parse_args()
    path = Path(args.file)
    if not path.exists():
        raise SystemExit(f"未找到 Excel 文件：{path}")
    with SessionLocal() as session:
        existing = session.scalar(select(func.count()).select_from(IpAsset)) or 0
        if existing and not args.force:
            print(f"已有 {existing} 条案件数据，跳过导入。使用 --force 重新导入。")
            return
        if args.force:
            for model in (Activity, IpDocument, ReviewItem, Task, Deadline, IpAsset, TeamMember):
                session.query(model).delete()
            session.commit()
        seed(session, path)
        counts = {
            "案件": session.scalar(select(func.count()).select_from(IpAsset)) or 0,
            "期限": session.scalar(select(func.count()).select_from(Deadline)) or 0,
            "任务": session.scalar(select(func.count()).select_from(Task)) or 0,
            "复核": session.scalar(select(func.count()).select_from(ReviewItem)) or 0,
        }
        session.commit()
    print("导入完成：" + "，".join(f"{key} {value}" for key, value in counts.items()))


if __name__ == "__main__":
    main()
