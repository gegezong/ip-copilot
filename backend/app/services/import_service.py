"""Excel 台账导入：解析预览（不落库）与按勾选行批量写入。

流程分两阶段：
1. parse_excel  读取工作簿，按分表识别字段，输出逐行预览与四分类判定（不写库）；
2. commit_rows 接收前端勾选的行，做后端强校验后写入资产库并生成导入结果明细。

旧的一键导入 import_excel 保留为兼容通道，内部复用同一套引擎。
"""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import pandas as pd
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.seed import (
    SUMMARY_SHEETS,
    fee_deadline,
    normalize_type,
    owner_for,
    parse_date,
    text,
    unique_case_no,
)
from app.models.ip import Activity, AssetTransition, Deadline, IpAsset
from app.models.system import DictOption
from app.services import settings_service

SUMMARY_CODES = {"知识产权汇总表-达利": "DL", "知识产权汇总表-达峪": "DY", "知识产权汇总表-誉依": "YY"}

VERDICT_OK = "可导入"
VERDICT_CONFIRM = "需确认"
VERDICT_INVALID = "无法导入"
VERDICT_SKIP = "已跳过"
SUBMITTABLE = (VERDICT_OK, VERDICT_CONFIRM)

FALLBACK_STAGE = "撰写中"
FALLBACK_STATUS = "未提交"

# 已被内置列消费的 Excel 表头；未列出的列名全部作为自定义列表字段采集并自动登记
KNOWN_EXCEL_HEADERS = {
    "序号", "编号", "案件编号", "知识产权名称", "专利名称", "案件名称", "名称",
    "授权号", "专利号", "申请号", "类别", "类型", "专利类型",
    "受理日期", "受理时间", "申请日", "申请日期", "授权日期", "授权日",
    "专利事务所", "代理机构", "代理公司", "申请中心", "所属中心", "备注",
    "第一发明人", "提供人", "发明人", "申请人", "当前进展", "申请状态",
    "提交代理时间", "研发线", "公司", "所属公司", "负责人", "案件阶段",
    "法律状态", "缴费金额", "费用项目", "驳回通知时间", "是否复审",
    "驳回通知日期", "驳回日期", "终止日期", "失效日期", "终止 / 失效日期",
}


def _custom_excel_values(row: pd.Series, columns: list[str]) -> tuple[dict[str, str], dict[str, str]]:
    """提取 Excel 新增列的值与列名映射（列名 -> 自定义字段键由 settings_service 统一生成）。"""
    values: dict[str, str] = {}
    labels: dict[str, str] = {}
    for raw_col in columns:
        name = text(raw_col)
        if (
            not name
            or name.startswith("Unnamed:")
            or name in KNOWN_EXCEL_HEADERS
            or name.endswith("缴费日期")
        ):
            continue
        value = text(row.get(raw_col))
        if not value:
            continue
        key = settings_service.custom_field_key(name)
        values[key] = value
        labels[key] = name
    return values, labels

# 分表 -> (解析模式, 默认公司, 案件编号前缀)
FIXED_SPECS: dict[str, tuple[str, str, str]] = {
    "质押专利": ("pledge", "达利", "PL"),
    "申请中专利": ("applying", "达利", "AP"),
    "被驳回": ("rejected", "达利", "RJ"),
    "无效专利": ("invalid", "达利", "WX"),
}


def _spec_for(sheet: str) -> tuple[str, str, str]:
    for name, company, code in SUMMARY_SHEETS:
        if sheet == name:
            return "summary", company, code
    if sheet in FIXED_SPECS:
        return FIXED_SPECS[sheet]
    return "generic", "达利", "IM"


def _field(row: pd.Series, *names: str) -> str:
    for name in names:
        value = text(row.get(name))
        if value:
            return value
    return ""


def _date(row: pd.Series, *names: str) -> date | None:
    for name in names:
        value = row.get(name)
        parsed = parse_date(value)
        if parsed:
            return parsed
        if text(value):
            break
    return None


def _iso(value: date | None) -> str:
    return value.isoformat() if value else ""


def _known_options(session: Session, group: str) -> set[str]:
    """只读取字典，不触发默认值写入，保证预览阶段绝不写库。"""
    try:
        return set(
            session.scalars(
                select(DictOption.name).where(
                    DictOption.group == group, DictOption.enabled.is_(True)
                )
            ).all()
        )
    except Exception:  # noqa: BLE001 - 字典表未就绪时回退到内置白名单
        return set()


def _resolve(value: str, known: set[str], fallback: str) -> str:
    if not known:
        return value or fallback
    return value if value in known else fallback


def _existing_index(session: Session | None) -> tuple[set[str], dict[str, IpAsset]]:
    """已有案件的名称集合与「专利号 -> 案件」索引，用于重复检测。"""
    if session is None:
        return set(), {}
    names: set[str] = set()
    by_no: dict[str, IpAsset] = {}
    for asset in session.scalars(select(IpAsset)).all():
        if asset.name:
            names.add(asset.name.strip())
        for number in (asset.application_no, asset.grant_no):
            if number and number.strip():
                by_no.setdefault(number.strip(), asset)
    return names, by_no


def _apply_status(kind: str, row: pd.Series) -> tuple[str, str]:
    """按分表语义推导入库时的建议阶段与法律状态。"""
    grant_no = _field(row, "授权号", "专利号")
    if kind == "rejected":
        return "已驳回", "驳回"
    if kind == "invalid":
        return "已失效", "未缴年费终止"
    if kind == "pledge":
        return "", ""
    if kind == "applying":
        progress = _field(row, "当前进展")
        apply_status = _field(row, "申请状态")
        accepted_on = _date(row, "受理时间", "受理日期")
        if "补正" in progress or "审查" in progress:
            stage = "审核中"
        elif apply_status == "完成":
            stage = "审核中"
        elif accepted_on:
            stage = "已受理"
        elif _field(row, "提交代理时间"):
            stage = "待提交"
        else:
            stage = "撰写中"
        return stage, "已受理" if accepted_on else "申请中"
    # summary / generic
    return ("已授权", "授权") if grant_no else ("待提交", "未提交")


def _parse_row(
    sheet: str,
    kind: str,
    company: str,
    excel_row: int,
    row: pd.Series,
    columns: list[str],
    existing_names: set[str],
    existing_by_no: dict[str, IpAsset],
) -> dict | None:
    name = _field(row, "知识产权名称", "专利名称", "案件名称", "名称")
    patent_no = _field(row, "授权号", "专利号", "申请号")
    raw_type = _field(row, "类别", "类型", "专利类型")
    filed_on = _date(row, "受理日期", "受理时间", "申请日", "申请日期")
    granted_on = _date(row, "授权日期", "授权日")
    rejected_on = _date(row, "驳回通知时间", "驳回通知日期", "驳回日期")
    terminated_on = _date(row, "终止 / 失效日期", "终止日期", "失效日期")
    agency = _field(row, "专利事务所", "代理机构", "代理公司")
    raw_center = _field(row, "申请中心", "所属中心")
    note = _field(row, "备注")
    fee_on, fee_verified = fee_deadline(row, columns)

    # 整行无有效信息：不计入预览，也不计入分表统计
    if not name and not patent_no and not raw_type and not filed_on and not granted_on:
        return None

    reasons: list[str] = []
    verdict = VERDICT_OK
    if not name:
        verdict = VERDICT_SKIP
        reasons.append("缺少专利名称")
    elif not raw_type or "未识别" in raw_type:
        verdict = VERDICT_INVALID
        reasons.append("类型无法识别")
    elif "软" in raw_type or "著作权" in raw_type:
        verdict = VERDICT_SKIP
        reasons.append("软著等非专利行不参与导入")
    elif len(name) < 2 or "未识别" in name:
        verdict = VERDICT_CONFIRM
        reasons.append("专利名称待人工核对")
    elif kind not in ("pledge",) and not filed_on and not granted_on:
        verdict = VERDICT_CONFIRM
        reasons.append("缺少申请/授权日期，请核对")

    # 发明人统一规范为空格分隔，预览与落库口径一致（延迟导入避免循环依赖）
    from app.services import ip_service as _ip_service

    duplicate = bool(name and name.strip() in existing_names) or bool(
        patent_no and patent_no.strip() in existing_by_no
    )
    if duplicate:
        reasons.append("系统中已存在相同专利号或名称")
    if fee_on and not fee_verified:
        reasons.append("缴费日期含「前 / /」，需与代理机构核实")

    stage, legal_status = _apply_status(kind, row)
    ip_type = normalize_type(raw_type) if raw_type else ""
    if ip_type == "软件著作权" and verdict == VERDICT_OK:
        verdict = VERDICT_SKIP
        reasons.insert(0, "软著等非专利行不参与导入")

    # 「研发线」不是申请中心，仅用于把 applying 表归到达峪；
    # 与公司名称同值的中心属于误填，一律不写进 center，避免生成脏的二级公司。
    center = (raw_center or "").strip()
    asset_company = "达峪" if kind == "applying" and center == "研发线" else company
    if center == "研发线" or center == asset_company:
        center = ""

    custom_values, custom_labels = _custom_excel_values(row, columns)

    return {
        "key": f"{sheet}::{excel_row}",
        "sheet": sheet,
        "custom": custom_values,
        "custom_labels": custom_labels,
        "excel_row": excel_row,
        "name": name,
        "patent_no": patent_no,
        "ip_type": ip_type,
        "raw_type": raw_type,
        "legal_status": legal_status,
        "stage": stage,
        "filed_on": _iso(filed_on),
        "granted_on": _iso(granted_on),
        "rejected_on": _iso(rejected_on),
        "terminated_on": _iso(terminated_on),
        "agency": agency,
        "fee_due": _iso(fee_on),
        "fee_verified": fee_verified,
        "company": asset_company,
        "center": center,
        "first_inventor": _field(row, "第一发明人", "提供人", "发明人"),
        # 导入的发明人同样规范为空格分隔，预览与落库口径一致
        "inventors": _ip_service.normalize_inventors(_field(row, "发明人")),
        "note": note,
        "pledge": kind == "pledge",
        "source_kind": kind,
        "verdict": verdict,
        "reason": "；".join(reasons),
        "duplicate": duplicate,
        "selected": verdict in SUBMITTABLE,
    }


def parse_excel(path: Path, session: Session | None = None) -> dict:
    """解析 Excel 生成预览数据，不写入任何业务表。"""
    # ExcelFile 需显式关闭，否则 Windows 上临时文件句柄会阻止删除
    with pd.ExcelFile(path) as book:
        sheet_names = list(book.sheet_names)
    existing_names, existing_by_no = _existing_index(session)

    rows: list[dict] = []
    warnings: list[str] = []
    sheet_order: list[str] = []

    for sheet in sheet_names:
        if "费用" in sheet and "汇总" not in sheet and sheet not in FIXED_SPECS:
            warnings.append(f"「{sheet}」为费用统计表，不参与专利导入")
            continue
        frame = pd.read_excel(path, sheet_name=sheet, header=0)
        frame.columns = [text(col) for col in frame.columns]
        columns = list(frame.columns)
        kind, company, _code = _spec_for(sheet)
        if kind == "generic" and not any(
            col in columns for col in ("知识产权名称", "专利名称", "案件名称", "名称")
        ):
            warnings.append(f"工作表「{sheet}」未识别出专利数据列，已跳过")
            continue
        sheet_order.append(sheet)
        for index, row in frame.iterrows():
            parsed = _parse_row(
                sheet, kind, company, index + 2, row, columns, existing_names, existing_by_no
            )
            if parsed:
                rows.append(parsed)

    for name, _company, _code in SUMMARY_SHEETS:
        if name not in sheet_names:
            warnings.append(f"未找到工作表「{name}」，已跳过")

    sheets = []
    for sheet in sheet_order:
        subset = [item for item in rows if item["sheet"] == sheet]
        sheets.append(
            {
                "name": sheet,
                "rows": len(subset),
                "importable": sum(1 for item in subset if item["verdict"] == VERDICT_OK),
                "needs_confirm": sum(1 for item in subset if item["verdict"] == VERDICT_CONFIRM),
                "invalid": sum(1 for item in subset if item["verdict"] == VERDICT_INVALID),
                "skipped": sum(1 for item in subset if item["verdict"] == VERDICT_SKIP),
                "duplicates": sum(1 for item in subset if item["duplicate"]),
            }
        )

    discovered: dict[str, str] = {}
    for item in rows:
        discovered.update(item.get("custom_labels") or {})

    return {
        "total_rows": len(rows),
        "submittable": sum(1 for item in rows if item["verdict"] in SUBMITTABLE),
        "duplicates": sum(1 for item in rows if item["duplicate"]),
        "sheets": sheets,
        "rows": rows,
        "warnings": warnings,
        "discovered_columns": [
            {"key": key, "label": label} for key, label in discovered.items()
        ],
    }


def _fill(asset: IpAsset, fields: dict) -> None:
    for key, value in fields.items():
        if value not in (None, ""):
            setattr(asset, key, value)


def _merge_custom(asset: IpAsset, item: dict, allowed_keys: set[str]) -> None:
    """把导入行的自定义列值合并写入案件；未导入的列保留原值。"""
    values = item.get("custom") or {}
    if not isinstance(values, dict):
        return
    cleaned = {
        str(key): text(value)
        for key, value in values.items()
        if key in allowed_keys and text(value)
    }
    if not cleaned:
        return
    try:
        stored = json.loads(asset.custom_fields or "{}")
        if not isinstance(stored, dict):
            stored = {}
    except (ValueError, TypeError):
        stored = {}
    stored.update(cleaned)
    asset.custom_fields = json.dumps(stored, ensure_ascii=False)


def _add_fee_deadline(session: Session, asset: IpAsset, fee_on: date, verified: bool) -> bool:
    exists = session.scalar(
        select(Deadline.id).where(
            Deadline.asset_id == asset.id,
            Deadline.kind == "年费缴纳",
            Deadline.due_on == fee_on,
        )
    )
    if exists:
        return False
    deadline = Deadline(
        asset_id=asset.id,
        title=f"{fee_on.year} 年度年费缴纳",
        kind="年费缴纳",
        due_on=fee_on,
        status="已完成" if fee_on < date.today() else "待处理",
        verified=verified,
        note="来源：Excel 缴费日期，需与代理机构核实",
    )
    session.add(deadline)
    session.flush()
    from app.services import fee_service

    fee_service.create_fee_from_deadline(session, deadline, asset)
    if fee_on >= date.today() and (asset.due_on is None or fee_on < asset.due_on):
        asset.due_on = fee_on
    return True


def commit_rows(session: Session, rows: list[dict], on_duplicate: str = "skip") -> dict:
    """写入前端勾选的行，逐行返回结果明细（单件失败不影响其它行）。"""
    from app.services import ip_service as _ip_service
    from app.services import settings_service as _settings_service
    from app.services import todo_service as _todo_service

    used = set(session.scalars(select(IpAsset.case_no)).all())
    existing_names, existing_by_no = _existing_index(session)
    by_name: dict[str, IpAsset] = {
        asset.name.strip(): asset
        for asset in session.scalars(select(IpAsset)).all()
        if asset.name
    }
    known_stages = _known_options(session, "stage")
    # 先按本次导入识别到的新增列名登记自定义列表字段，再写入每行值
    discovered_labels: dict[str, str] = {}
    for item in rows:
        labels = item.get("custom_labels") or {}
        if isinstance(labels, dict):
            discovered_labels.update({str(k): str(v) for k, v in labels.items()})
    _settings_service.register_custom_columns(session, list(discovered_labels.values()))
    allowed_custom = set(discovered_labels)

    result: dict = {
        "submitted": len(rows),
        "created": 0,
        "updated": 0,
        "skipped": 0,
        "deadlines": 0,
        "failures": [],
        "by_sheet": {},
    }

    def bump(sheet: str, key: str) -> None:
        stat = result["by_sheet"].setdefault(
            sheet, {"rows": 0, "created": 0, "updated": 0, "skipped": 0}
        )
        stat["rows"] += 1
        stat[key] += 1

    def fail(item: dict, reason: str) -> None:
        result["skipped"] += 1
        result["failures"].append(
            {
                "excel_row": item.get("excel_row", 0),
                "sheet": item.get("sheet", ""),
                "name": text(item.get("name")),
                "reason": reason,
            }
        )
        bump(text(item.get("sheet")), "skipped")

    for item in rows:
        sheet = text(item.get("sheet"))
        name = text(item.get("name"))
        ip_type = text(item.get("ip_type"))
        patent_no = text(item.get("patent_no"))
        verdict = text(item.get("verdict"))
        fee_on = parse_date(item.get("fee_due"))
        fee_added = False
        outcome: tuple[str, str] = ("failed", "")

        try:
            if not name:
                outcome = ("failed", "缺少专利名称，未写入")
            elif not ip_type or "未识别" in ip_type:
                outcome = ("failed", "类型无法识别，未写入")
            elif verdict in (VERDICT_INVALID, VERDICT_SKIP):
                outcome = ("failed", text(item.get("reason")) or "该行不满足导入条件，未写入")
            else:
                fields = {
                    "ip_type": ip_type,
                    "company": text(item.get("company")),
                    "center": text(item.get("center")),
                    "agency": text(item.get("agency")),
                    "first_inventor": text(item.get("first_inventor")),
                    "inventors": text(item.get("inventors")),
                    "application_no": text(item.get("application_no")),
                    "grant_no": patent_no,
                    "filed_on": parse_date(item.get("filed_on")),
                    "granted_on": parse_date(item.get("granted_on")),
                    "rejected_on": parse_date(item.get("rejected_on")),
                    "terminated_on": parse_date(item.get("terminated_on")),
                    "note": text(item.get("note")),
                }
                matched = by_name.get(name.strip()) or existing_by_no.get(patent_no.strip())
                duplicate = matched is not None or name.strip() in existing_names

                if duplicate and on_duplicate == "skip":
                    outcome = ("failed", "系统中已存在相同专利号或名称")
                elif bool(item.get("pledge")):
                    if matched is None:
                        outcome = ("failed", "系统中未找到对应案件，无法标记质押")
                    else:
                        matched.pledge_status = "是"
                        if fields["note"] and fields["note"] not in matched.note:
                            matched.note = f"{matched.note}；质押{fields['note']}".strip("；")
                        _merge_custom(matched, item, allowed_custom)
                        outcome = ("updated", "")
                elif matched is not None:
                    _fill(matched, fields)
                    _merge_custom(matched, item, allowed_custom)
                    outcome = ("updated", "")
                else:
                    prefix = SUMMARY_CODES.get(sheet) or FIXED_SPECS.get(sheet, ("", "", "IM"))[2]
                    stage = _resolve(text(item.get("stage")), known_stages, FALLBACK_STAGE)
                    # 法律状态不采用导入列，统一按流程阶段映射推导
                    status = settings_service.resolve_legal_status(
                        session, stage, FALLBACK_STATUS
                    )
                    target = IpAsset(
                        case_no=unique_case_no(used, prefix or "IM", 1),
                        name=name,
                        company=fields["company"],
                        center=fields["center"],
                        agency=fields["agency"],
                        first_inventor=fields["first_inventor"],
                        inventors=fields["inventors"],
                        grant_no=patent_no,
                        filed_on=fields["filed_on"],
                        granted_on=fields["granted_on"],
                        rejected_on=fields["rejected_on"],
                        terminated_on=fields["terminated_on"],
                        ip_type=ip_type,
                        stage=stage,
                        legal_status=status,
                        owner=owner_for(fields["center"], fields["company"]),
                        pledge_status="否",
                        note=fields["note"],
                        source_sheet=sheet,
                        source_row=int(item.get("excel_row") or 0),
                        custom_fields=json.dumps(
                            {
                                str(k): text(v)
                                for k, v in (item.get("custom") or {}).items()
                                if k in allowed_custom and text(v)
                            },
                            ensure_ascii=False,
                        ),
                    )
                    session.add(target)
                    session.flush()
                    by_name[name.strip()] = target
                    existing_names.add(name.strip())
                    if patent_no:
                        existing_by_no.setdefault(patent_no.strip(), target)
                    session.add(
                        Activity(asset_id=target.id, title="Excel 导入", detail=f"来源：{sheet}")
                    )
                    _todo_service.sync_case_todos(
                        session, target.id, "asset_created", operator="",
                        context={"stage": target.stage, "to_stage": target.stage},
                    )
                    _todo_service.sync_case_todos(
                        session, target.id, "stage_changed", operator="",
                        context={"from_stage": "", "to_stage": target.stage, "transition_due": target.due_on},
                    )
                    if fee_on and _add_fee_deadline(
                        session, target, fee_on, bool(item.get("fee_verified", True))
                    ):
                        fee_added = True
                    outcome = ("created", "")

                if outcome[0] in ("created", "updated") and not fee_added and fee_on:
                    target = by_name.get(name.strip()) or matched
                    if target is not None and _add_fee_deadline(
                        session, target, fee_on, bool(item.get("fee_verified", True))
                    ):
                        fee_added = True

            # 逐行提交：单行异常只回滚当前行，已成功的行不会丢失
            session.commit()
        except Exception as exc:  # noqa: BLE001 - 汇总为失败明细
            session.rollback()
            by_name.pop(name.strip(), None)
            existing_names.discard(name.strip())
            if patent_no:
                existing_by_no.pop(patent_no.strip(), None)
            outcome = ("failed", f"写入失败：{exc}")

        if outcome[0] == "failed":
            fail(item, outcome[1])
        else:
            result[outcome[0]] += 1
            bump(sheet, outcome[0])
            if fee_added:
                result["deadlines"] += 1

    # 导入完成后自动同步字典 + 业务人员（失败不影响主结果）
    synced: dict = {}
    try:
        dict_stats = _settings_service.sync_dicts_from_assets(
            session, ("agency", "company", "center")
        )
        synced["dicts"] = dict_stats
    except Exception:  # noqa: BLE001
        pass
    result["synced"] = synced

    return result


def import_excel(session: Session, path: Path) -> dict:
    """兼容旧的一键导入端点：全量解析后按「同名更新」写入。"""
    preview = parse_excel(path, session)
    rows = [item for item in preview["rows"] if item["selected"]]
    result = commit_rows(session, rows, on_duplicate="update")

    sheets = []
    for stat in preview["sheets"]:
        by = result["by_sheet"].get(stat["name"], {})
        sheets.append(
            {
                "name": stat["name"],
                "rows": stat["rows"],
                "created": by.get("created", 0),
                "updated": by.get("updated", 0),
                "skipped": by.get("skipped", 0) + stat["invalid"] + stat["skipped"],
            }
        )
    return {
        "created": result["created"],
        "updated": result["updated"],
        "skipped": result["skipped"]
        + sum(1 for item in preview["rows"] if not item["selected"]),
        "deadlines": result["deadlines"],
        "sheets": sheets,
        "warnings": preview["warnings"]
        + [f"第 {item['excel_row']} 行 {item['name']}：{item['reason']}" for item in result["failures"][:6]],
    }
