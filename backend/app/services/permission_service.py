"""细粒度权限：三种账户类型 + 页面 / 功能 / 案件字段三维策略。

账户类型（users.role）：
- admin 管理员：固定拥有全部页面、功能与案件字段，并可进行管理类操作；
- operator 操作员：按「默认策略」或「个人指定策略」访问页面、执行功能与查看案件字段；
- viewer 只读用户：固定不开放写功能（仅允许 asset_export），可进一步指定页面与案件字段限制。

个人策略（users.permissions，JSON 对象；NULL 表示沿用对应账户类型默认策略）：
{
  "pages": ["dashboard", "assets", ...],
  "features": ["asset_edit", ...],
  "case_fields": ["case_no", "name", ...],
  "case_masked_fields": ["fee_amount", ...],
  "case_list_limit": 0   # 0 = 不限；否则案件列表最多可见条数
}
兼容历史上存储为 JSON 数组的 users.permissions（仅含功能 key），自动升级解析。
"""

import json
from uuid import uuid4

from sqlalchemy.orm import Session

from app.models.auth import User
from app.models.system import SystemConfig

DEFAULT_PERMISSIONS_KEY = "feature_permissions_default"
TEMPLATES_KEY = "feature_permission_templates"
DEFAULT_PAGES_KEY = "page_permissions_default"
DEFAULT_CASE_FIELDS_KEY = "case_field_permissions_default"
DEFAULT_MASKED_FIELDS_KEY = "case_masked_fields_default"
DEFAULT_LIST_LIMIT_KEY = "case_list_limit_default"

ADMIN_ONLY = "__admin__"

# 仅三种账户类型，取消角色分层
ACCOUNT_TYPES: list[dict] = [
    {
        "key": "admin",
        "label": "管理员",
        "desc": "全部页面、功能与案件字段，负责人员与系统管理",
    },
    {
        "key": "operator",
        "label": "操作员",
        "desc": "按页面、功能与案件字段策略开展业务，可单独指定限制",
    },
    {
        "key": "viewer",
        "label": "只读用户",
        "desc": "仅查看与导出，可进一步指定页面与案件字段限制",
    },
]
ACCOUNT_TYPE_KEYS = {item["key"] for item in ACCOUNT_TYPES}

# 页面目录（与前端路由一一对应）
PAGES: list[dict] = [
    {"key": "dashboard", "label": "概览", "group": "工作台", "desc": "数据总览与关键指标"},
    {"key": "activities", "label": "最近动态", "group": "工作台", "desc": "案件与系统操作时间线"},
    {"key": "assistant", "label": "AI 小助手", "group": "工作台", "desc": "智能问答与案件检索"},
    {"key": "assets", "label": "专利案件", "group": "案件业务", "desc": "案件列表、详情与筛选"},
    {"key": "asset_create", "label": "新建案件", "group": "案件业务", "desc": "录入新案件页面"},
    {"key": "asset_import", "label": "数据导入", "group": "案件业务", "desc": "Excel 批量导入页面"},
    {"key": "asset_flow", "label": "流程操作", "group": "案件业务", "desc": "案件阶段与状态流转页面"},
    {"key": "deadlines", "label": "期限管理", "group": "管控协同", "desc": "期限日历与清单"},
    {"key": "fees", "label": "费用管理", "group": "管控协同", "desc": "费用台账与缴费计划"},
    {"key": "todos", "label": "待办复核", "group": "管控协同", "desc": "待办任务与复核事项"},
    {"key": "team", "label": "人员管理", "group": "系统管理", "desc": "成员与权限中心（仅查看）"},
    {"key": "settings", "label": "系统设置", "group": "系统管理", "desc": "管理员专用配置"},
]
PAGE_KEYS = {item["key"] for item in PAGES}
PAGE_LABELS = {item["key"]: item["label"] for item in PAGES}
ADMIN_ONLY_PAGES = {"team", "settings"}

# 功能目录（key 与前端 session.can 保持一致）
FEATURES: list[dict] = [
    {"key": "asset_create", "label": "新建案件", "group": "案件管理", "desc": "创建新的专利案件并录入基础信息"},
    {"key": "asset_edit", "label": "编辑案件", "group": "案件管理", "desc": "修改案件信息，上传或删除文件、沟通记录"},
    {"key": "asset_delete", "label": "删除案件", "group": "案件管理", "desc": "删除不再需要的案件及其关联数据"},
    {"key": "asset_import", "label": "批量导入", "group": "数据", "desc": "通过 Excel 模板批量导入案件数据"},
    {"key": "asset_export", "label": "数据导出", "group": "数据", "desc": "导出案件列表与勾选案件为 Excel"},
    {"key": "workflow_ops", "label": "流程推进", "group": "案件流转", "desc": "推进案件阶段、批量流转与逾期处理"},
    {"key": "deadline_manage", "label": "期限办理", "group": "案件流转", "desc": "新增、修改、删除期限并办理或处理逾期"},
    {"key": "todo_manage", "label": "待办复核与任务处理", "group": "案件流转", "desc": "处理待办、复核事项、待办标签与协作任务"},
    {"key": "progress_map", "label": "进展地图维护", "group": "案件流转", "desc": "记录、修改、删除案件进展事件"},
]
FEATURE_KEYS = {item["key"] for item in FEATURES}
FEATURE_LABELS = {item["key"]: item["label"] for item in FEATURES}

# 案件字段目录：key 与案件列表列 / 详情字段 / 导出字段保持一致
CASE_FIELDS: list[dict] = [
    {"key": "name", "label": "专利名称", "group": "基础信息", "desc": "案件标题，始终保留用于识别", "sensitive": False, "mask": "none", "always": True},
    {"key": "case_no", "label": "案件编号", "group": "基础信息", "desc": "内部案件编号", "sensitive": True, "mask": "code"},
    {"key": "ip_type", "label": "申请类型", "group": "基础信息", "desc": "发明 / 实用新型 / 外观等", "sensitive": False, "mask": "none"},
    {"key": "stage", "label": "案件阶段", "group": "基础信息", "desc": "当前流程阶段", "sensitive": False, "mask": "none"},
    {"key": "legal_status", "label": "法律状态", "group": "基础信息", "desc": "官方法律状态", "sensitive": False, "mask": "none"},
    {"key": "application_no", "label": "申请号", "group": "编号与日期", "desc": "官方申请号", "sensitive": True, "mask": "code"},
    {"key": "grant_no", "label": "授权号", "group": "编号与日期", "desc": "官方授权号", "sensitive": True, "mask": "code"},
    {"key": "filed_on", "label": "申请日", "group": "编号与日期", "desc": "受理 / 申请日期", "sensitive": False, "mask": "date"},
    {"key": "granted_on", "label": "授权日", "group": "编号与日期", "desc": "授权公告日期", "sensitive": False, "mask": "date"},
    {"key": "rejected_on", "label": "驳回通知日期", "group": "编号与日期", "desc": "驳回通知日期，复审恢复后保留为历史节点", "sensitive": False, "mask": "date"},
    {"key": "terminated_on", "label": "终止 / 失效日期", "group": "编号与日期", "desc": "撤回、放弃、终止或届满失效日期", "sensitive": False, "mask": "date"},
    {"key": "due_on", "label": "下一截止日期", "group": "编号与日期", "desc": "案件到期日", "sensitive": False, "mask": "date"},
    {"key": "fee_due", "label": "缴费日期", "group": "费用信息", "desc": "年费缴纳截止日", "sensitive": False, "mask": "date"},
    {"key": "fee_amount", "label": "缴费金额", "group": "费用信息", "desc": "年费金额（元）", "sensitive": True, "mask": "money"},
    {"key": "fee_status", "label": "年费状态", "group": "费用信息", "desc": "待缴 / 已缴", "sensitive": False, "mask": "none"},
    {"key": "company", "label": "公司", "group": "归属与人员", "desc": "所属公司", "sensitive": False, "mask": "none"},
    {"key": "center", "label": "申请中心", "group": "归属与人员", "desc": "申请中心", "sensitive": False, "mask": "none"},
    {"key": "agency", "label": "代理公司", "group": "归属与人员", "desc": "外部代理机构", "sensitive": True, "mask": "text"},
    {"key": "owner", "label": "负责人", "group": "归属与人员", "desc": "案件负责人", "sensitive": True, "mask": "person"},
    {"key": "first_inventor", "label": "第一发明人", "group": "归属与人员", "desc": "第一发明人", "sensitive": True, "mask": "person"},
    {"key": "inventors", "label": "发明人", "group": "归属与人员", "desc": "全部发明人", "sensitive": True, "mask": "person"},
    {"key": "applicant", "label": "申请人", "group": "归属与人员", "desc": "申请人名称", "sensitive": True, "mask": "text"},
    {"key": "pledge_status", "label": "是否质押", "group": "扩展信息", "desc": "质押状态", "sensitive": False, "mask": "none"},
    {"key": "rd_code", "label": "RD编号", "group": "扩展信息", "desc": "研发项目编号", "sensitive": True, "mask": "code"},
    {"key": "document_count", "label": "文件数", "group": "扩展信息", "desc": "案件附件数量", "sensitive": False, "mask": "none"},
    {"key": "note", "label": "备注", "group": "扩展信息", "desc": "案件备注内容", "sensitive": True, "mask": "text"},
    {"key": "custom_fields", "label": "自定义字段", "group": "扩展信息", "desc": "系统设置中启用的自定义列", "sensitive": False, "mask": "none"},
]
CASE_FIELD_KEYS = {item["key"] for item in CASE_FIELDS}
CASE_FIELD_LABELS = {item["key"]: item["label"] for item in CASE_FIELDS}
CASE_FIELD_MASK = {item["key"]: item["mask"] for item in CASE_FIELDS}
ALWAYS_VISIBLE_FIELDS = {item["key"] for item in CASE_FIELDS if item.get("always")}

# 案件详情等响应中的结构性字段（非案件业务字段，不参与字段级隐藏）
STRUCTURAL_KEYS = {
    "id", "stage_tone", "due_label", "days_left", "overdue", "overdue_days",
    "overdue_action", "overdue_note", "overdue_handled_at", "overdue_handled_by",
    "deadlines", "tasks", "documents", "activities", "transitions",
    "progress_events", "communications", "filters", "case_fields",
    "case_masked_fields", "case_list_limit",
}

CASE_LIST_LIMIT_OPTIONS = [
    {"value": 0, "label": "不限制"},
    {"value": 10, "label": "最多 10 件"},
    {"value": 20, "label": "最多 20 件"},
    {"value": 50, "label": "最多 50 件"},
    {"value": 100, "label": "最多 100 件"},
    {"value": 200, "label": "最多 200 件"},
]
LIST_LIMIT_VALUES = {item["value"] for item in CASE_LIST_LIMIT_OPTIONS}

WRITE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}

# 只读用户固定允许导出，其余写功能一律不可配置
VIEWER_PERMISSIONS = ["asset_export"]

DEFAULT_OPERATOR_PERMISSIONS = [
    "asset_create",
    "asset_edit",
    "asset_export",
    "workflow_ops",
    "deadline_manage",
    "todo_manage",
    "progress_map",
]
DEFAULT_OPERATOR_PAGES = [
    "dashboard",
    "activities",
    "assistant",
    "assets",
    "asset_create",
    "asset_import",
    "asset_flow",
    "deadlines",
    "fees",
    "todos",
]
DEFAULT_VIEWER_PAGES = [
    "dashboard",
    "activities",
    "assistant",
    "assets",
    "deadlines",
    "fees",
    "todos",
]
DEFAULT_CASE_FIELDS = [item["key"] for item in CASE_FIELDS]

DEFAULT_TEMPLATES: list[dict] = [
    {
        "id": "case_officer",
        "name": "案件专员",
        "desc": "负责案件创建、编辑与日常办理，可推进流程、办理期限与复核待办",
        "features": list(DEFAULT_OPERATOR_PERMISSIONS),
        "pages": list(DEFAULT_OPERATOR_PAGES),
        "case_fields": list(DEFAULT_CASE_FIELDS),
        "case_masked_fields": [],
        "case_list_limit": 0,
    },
    {
        "id": "flow_collaborator",
        "name": "流程协作",
        "desc": "仅办理流程、期限与待办，不含新建与删除案件，费用金额脱敏",
        "features": ["asset_edit", "asset_export", "workflow_ops", "deadline_manage", "todo_manage"],
        "pages": ["dashboard", "activities", "assets", "asset_flow", "deadlines", "fees", "todos"],
        "case_fields": list(DEFAULT_CASE_FIELDS),
        "case_masked_fields": ["fee_amount"],
        "case_list_limit": 100,
    },
    {
        "id": "data_maintainer",
        "name": "数据维护",
        "desc": "仅开放批量导入与数据导出，适合数据录入与整理人员",
        "features": ["asset_import", "asset_export"],
        "pages": ["dashboard", "assets", "asset_import"],
        "case_fields": list(DEFAULT_CASE_FIELDS),
        "case_masked_fields": [],
        "case_list_limit": 0,
    },
    {
        "id": "readonly_brief",
        "name": "只读摘要",
        "desc": "仅查看案件基础信息，隐藏费用与备注并限制列表 20 件",
        "features": ["asset_export"],
        "pages": ["dashboard", "assets", "deadlines", "todos"],
        "case_fields": ["name", "case_no", "ip_type", "stage", "legal_status", "owner", "filed_on"],
        "case_masked_fields": ["owner"],
        "case_list_limit": 20,
    },
]


class PermissionConfigError(ValueError):
    """权限配置错误，路由层转 400。"""


def _clean_keys(items, allowed: set[str], label: str) -> list[str]:
    cleaned = list(dict.fromkeys(item.strip() for item in (items or []) if item and item.strip()))
    unknown = [item for item in cleaned if item not in allowed]
    if unknown:
        raise PermissionConfigError(f"未知的{label}：{'、'.join(unknown)}")
    return cleaned


def _validate_features(features: list[str] | None) -> list[str]:
    return _clean_keys(features, FEATURE_KEYS, "功能项")


def _validate_pages(pages: list[str] | None) -> list[str]:
    cleaned = _clean_keys(pages, PAGE_KEYS, "页面")
    if not cleaned:
        raise PermissionConfigError("至少保留一个可访问页面，避免成员登录后无可用菜单")
    return cleaned


def _validate_case_fields(fields: list[str] | None) -> list[str]:
    cleaned = _clean_keys(fields, CASE_FIELD_KEYS, "案件字段")
    for key in ALWAYS_VISIBLE_FIELDS:
        if key not in cleaned:
            cleaned.insert(0, key)
    return cleaned


def _validate_masked_fields(fields: list[str] | None, visible: list[str]) -> list[str]:
    cleaned = _clean_keys(fields, CASE_FIELD_KEYS, "脱敏字段")
    return [key for key in cleaned if key in visible and key not in ALWAYS_VISIBLE_FIELDS]


def _validate_limit(value) -> int:
    try:
        limit = int(value or 0)
    except (TypeError, ValueError) as exc:
        raise PermissionConfigError("案件列表展示条数不合法") from exc
    if limit not in LIST_LIMIT_VALUES:
        raise PermissionConfigError("案件列表展示条数必须在可选项内")
    return limit


def _parse_json(raw: str | None):
    if raw is None:
        return None
    try:
        return json.loads(raw)
    except (TypeError, json.JSONDecodeError):
        return None


def _config_value(session: Session, key: str) -> str | None:
    config = session.get(SystemConfig, key)
    return config.value if config is not None else None


def _save_config(session: Session, key: str, value: str) -> None:
    config = session.get(SystemConfig, key)
    if config is None:
        session.add(SystemConfig(key=key, value=value))
    else:
        config.value = value


def _config_list(session: Session, key: str, default: list[str]) -> list[str]:
    parsed = _parse_json(_config_value(session, key))
    if parsed is None or not isinstance(parsed, list):
        return list(default)
    return [str(item) for item in parsed if str(item) in set(default)]


def _config_int(session: Session, key: str, default: int = 0) -> int:
    raw = _config_value(session, key)
    if raw is None:
        return default
    try:
        value = int(raw)
    except (TypeError, ValueError):
        return default
    return value if value in LIST_LIMIT_VALUES else default


def get_default_permissions(session: Session) -> list[str]:
    return _config_list(session, DEFAULT_PERMISSIONS_KEY, DEFAULT_OPERATOR_PERMISSIONS)


def update_default_permissions(session: Session, features: list[str]) -> list[str]:
    cleaned = _validate_features(features)
    _save_config(session, DEFAULT_PERMISSIONS_KEY, json.dumps(cleaned, ensure_ascii=False))
    session.commit()
    return cleaned


def get_default_pages(session: Session) -> list[str]:
    return _config_list(session, DEFAULT_PAGES_KEY, DEFAULT_OPERATOR_PAGES)


def update_default_pages(session: Session, pages: list[str]) -> list[str]:
    cleaned = _validate_pages(pages)
    _save_config(session, DEFAULT_PAGES_KEY, json.dumps(cleaned, ensure_ascii=False))
    session.commit()
    return cleaned


def get_default_case_fields(session: Session) -> list[str]:
    return _config_list(session, DEFAULT_CASE_FIELDS_KEY, DEFAULT_CASE_FIELDS)


def update_default_case_fields(session: Session, fields: list[str]) -> list[str]:
    cleaned = _validate_case_fields(fields)
    _save_config(session, DEFAULT_CASE_FIELDS_KEY, json.dumps(cleaned, ensure_ascii=False))
    session.commit()
    return cleaned


def get_default_masked_fields(session: Session) -> list[str]:
    allowed = set(get_default_case_fields(session))
    return [key for key in _config_list(session, DEFAULT_MASKED_FIELDS_KEY, []) if key in allowed]


def update_default_masked_fields(session: Session, fields: list[str]) -> list[str]:
    cleaned = _validate_masked_fields(fields, get_default_case_fields(session))
    _save_config(session, DEFAULT_MASKED_FIELDS_KEY, json.dumps(cleaned, ensure_ascii=False))
    session.commit()
    return cleaned


def get_default_list_limit(session: Session) -> int:
    return _config_int(session, DEFAULT_LIST_LIMIT_KEY, 0)


def update_default_list_limit(session: Session, limit: int) -> int:
    cleaned = _validate_limit(limit)
    _save_config(session, DEFAULT_LIST_LIMIT_KEY, str(cleaned))
    session.commit()
    return cleaned


def get_default_policy(session: Session, account_type: str = "operator") -> dict:
    if account_type == "viewer":
        return {
            "pages": list(DEFAULT_VIEWER_PAGES),
            "features": list(VIEWER_PERMISSIONS),
            "case_fields": list(get_default_case_fields(session)),
            "case_masked_fields": list(get_default_masked_fields(session)),
            "case_list_limit": get_default_list_limit(session),
        }
    return {
        "pages": list(get_default_pages(session)),
        "features": list(get_default_permissions(session)),
        "case_fields": list(get_default_case_fields(session)),
        "case_masked_fields": list(get_default_masked_fields(session)),
        "case_list_limit": get_default_list_limit(session),
    }


def _normalize_policy(raw: dict | list | None, base: dict, account_type: str) -> dict:
    """解析个人策略；缺省维度回退所属账户类型默认策略。"""
    policy = {key: list(value) if isinstance(value, list) else value for key, value in base.items()}
    if raw is None:
        return policy
    if isinstance(raw, list):
        # 历史格式：仅功能数组
        policy["features"] = [key for key in raw if key in FEATURE_KEYS]
        return policy
    if not isinstance(raw, dict):
        return policy
    if "pages" in raw:
        policy["pages"] = _validate_pages(raw["pages"])
    if "features" in raw:
        features = _validate_features(raw["features"])
        policy["features"] = VIEWER_PERMISSIONS[:] if account_type == "viewer" else features
    if "case_fields" in raw:
        policy["case_fields"] = _validate_case_fields(raw["case_fields"])
    if "case_masked_fields" in raw:
        policy["case_masked_fields"] = _validate_masked_fields(
            raw["case_masked_fields"], policy["case_fields"]
        )
    if "case_list_limit" in raw:
        policy["case_list_limit"] = _validate_limit(raw["case_list_limit"])
    return policy


def _parse_templates(raw: str | None) -> list[dict] | None:
    if raw is None:
        return None
    data = _parse_json(raw)
    if not isinstance(data, list):
        return None
    result: list[dict] = []
    seen_ids: set[str] = set()
    for item in data:
        if not isinstance(item, dict):
            continue
        template_id = str(item.get("id") or "").strip()
        name = str(item.get("name") or "").strip()
        if not template_id or not name or template_id in seen_ids:
            continue
        seen_ids.add(template_id)
        features = list(dict.fromkeys(str(key) for key in (item.get("features") or []) if str(key) in FEATURE_KEYS))
        pages = list(dict.fromkeys(str(key) for key in (item.get("pages") or []) if str(key) in PAGE_KEYS))
        case_fields = list(dict.fromkeys(str(key) for key in (item.get("case_fields") or []) if str(key) in CASE_FIELD_KEYS))
        if not case_fields:
            case_fields = list(DEFAULT_CASE_FIELDS)
        for key in ALWAYS_VISIBLE_FIELDS:
            if key not in case_fields:
                case_fields.insert(0, key)
        masked = [str(key) for key in (item.get("case_masked_fields") or []) if str(key) in case_fields and str(key) in CASE_FIELD_KEYS]
        try:
            limit = _validate_limit(item.get("case_list_limit", 0))
        except PermissionConfigError:
            limit = 0
        result.append(
            {
                "id": template_id,
                "name": name,
                "desc": str(item.get("desc") or "").strip(),
                "features": features,
                "pages": pages,
                "case_fields": case_fields,
                "case_masked_fields": masked,
                "case_list_limit": limit,
            }
        )
    return result


def _save_templates(session: Session, templates: list[dict]) -> None:
    _save_config(session, TEMPLATES_KEY, json.dumps(templates, ensure_ascii=False))


def get_templates(session: Session) -> list[dict]:
    config = _config_value(session, TEMPLATES_KEY)
    parsed = _parse_templates(config) if config is not None else None
    if parsed is None:
        return [{**item, "features": list(item["features"]), "pages": list(item["pages"]), "case_fields": list(item["case_fields"]), "case_masked_fields": list(item["case_masked_fields"])} for item in DEFAULT_TEMPLATES]
    return parsed


def _validate_template(session: Session, data: dict, *, exclude_id: str | None = None) -> dict:
    name = str(data.get("name") or "").strip()
    if not name:
        raise PermissionConfigError("模板名称不能为空")
    if len(name) > 32:
        raise PermissionConfigError("模板名称不能超过 32 个字符")
    desc = str(data.get("desc") or "").strip()
    if len(desc) > 120:
        raise PermissionConfigError("模板说明不能超过 120 个字符")
    features = _validate_features(data.get("features"))
    if not features:
        raise PermissionConfigError("权限模板至少需要选择一项功能")
    raw_pages = data.get("pages")
    pages = _validate_pages(get_default_pages(session) if raw_pages is None else raw_pages)
    case_fields = _validate_case_fields(data.get("case_fields") or DEFAULT_CASE_FIELDS)
    masked = _validate_masked_fields(data.get("case_masked_fields"), case_fields)
    limit = _validate_limit(data.get("case_list_limit", 0))
    for item in get_templates(session):
        if item["id"] == exclude_id:
            continue
        if item["name"] == name:
            raise PermissionConfigError("同名权限模板已存在")
    return {
        "name": name,
        "desc": desc,
        "features": features,
        "pages": pages,
        "case_fields": case_fields,
        "case_masked_fields": masked,
        "case_list_limit": limit,
    }


def create_template(session: Session, data: dict) -> dict:
    cleaned = _validate_template(session, data)
    template = {"id": f"tpl_{uuid4().hex[:8]}", **cleaned}
    templates = get_templates(session)
    templates.append(template)
    _save_templates(session, templates)
    session.commit()
    return template


def update_template(session: Session, template_id: str, data: dict) -> dict | None:
    templates = get_templates(session)
    target = next((item for item in templates if item["id"] == template_id), None)
    if target is None:
        return None
    cleaned = _validate_template(session, data, exclude_id=template_id)
    target.update(cleaned)
    _save_templates(session, templates)
    session.commit()
    return target


def delete_template(session: Session, template_id: str) -> str | None:
    templates = get_templates(session)
    target = next((item for item in templates if item["id"] == template_id), None)
    if target is None:
        return None
    name = target["name"]
    _save_templates(session, [item for item in templates if item["id"] != template_id])
    session.commit()
    return name


def account_type(user: User) -> str:
    role = getattr(user, "role", "") or "viewer"
    return role if role in ACCOUNT_TYPE_KEYS else "viewer"


def effective_policy(session: Session, user: User) -> dict:
    """返回用户生效的完整三维权限策略。管理员恒为全量。"""
    kind = account_type(user)
    if kind == "admin":
        return {
            "pages": list(PAGE_KEYS),
            "features": list(FEATURE_KEYS),
            "case_fields": list(DEFAULT_CASE_FIELDS),
            "case_masked_fields": [],
            "case_list_limit": 0,
        }
    base = get_default_policy(session, kind)
    return _normalize_policy(_parse_json(getattr(user, "permissions", None)), base, kind)


def user_permission_payload(session: Session, user: User, default: list[str] | None = None) -> dict:
    """返回成员权限态（兼容既有 mode/custom/effective 字段并扩展三维策略）。"""
    kind = account_type(user)
    policy = effective_policy(session, user)
    if kind == "admin":
        mode = "admin"
        custom = None
    else:
        raw = _parse_json(getattr(user, "permissions", None))
        custom = raw if raw is not None and kind == "operator" else None
        if raw is not None and kind == "viewer":
            custom = _normalize_policy(raw, get_default_policy(session, "viewer"), "viewer")
        mode = "custom" if raw is not None else ("viewer" if kind == "viewer" else "default")
    return {
        "mode": mode,
        "custom": custom,
        "effective": list(policy["features"]),
        "account_type": kind,
        "pages": list(policy["pages"]),
        "case_fields": list(policy["case_fields"]),
        "case_masked_fields": list(policy["case_masked_fields"]),
        "case_list_limit": policy["case_list_limit"],
        "policy": policy,
    }


def update_user_permissions(
    session: Session,
    user: User,
    mode: str,
    features: list[str] | None = None,
    policy: dict | None = None,
) -> dict:
    kind = account_type(user)
    if kind == "admin":
        raise PermissionConfigError("管理员固定拥有全部权限，无需单独配置")
    if mode == "default":
        user.permissions = None
        session.commit()
        return user_permission_payload(session, user)
    if mode != "custom":
        raise PermissionConfigError("权限模式仅支持沿用默认或单独指定")
    base = get_default_policy(session, kind)
    data = policy if policy is not None else {}
    if not isinstance(data, dict):
        raise PermissionConfigError("权限配置格式不正确")
    if features is not None and "features" not in data:
        data = {**data, "features": features}
    normalized = _normalize_policy(data, base, kind)
    user.permissions = json.dumps(normalized, ensure_ascii=False)
    session.commit()
    return user_permission_payload(session, user)


def required_feature(method: str, path: str) -> str | None:
    """写操作所需功能；返回 None 表示无需功能开关，ADMIN_ONLY 表示仅管理员。"""
    if method.upper() not in WRITE_METHODS or not path.startswith("/api/v1/"):
        return None
    rel = path[len("/api/v1/"):].strip("/")
    segments = rel.split("/") if rel else []
    if not segments:
        return ADMIN_ONLY
    head = segments[0]
    if head == "ai":
        return None
    if head == "auth":
        if len(segments) >= 2 and segments[1] in ("logout", "change-password", "sessions", "dingtalk"):
            return None
        return ADMIN_ONLY
    if head == "assets":
        if len(segments) >= 2 and segments[1] in ("export", "export-selection"):
            return "asset_export"
        if len(segments) >= 2 and segments[1] == "import":
            return "asset_import"
        if len(segments) >= 2 and segments[1] == "batch-transition":
            return "workflow_ops"
        if len(segments) == 1:
            return "asset_create"
        if len(segments) == 2:
            return "asset_delete" if method.upper() == "DELETE" else "asset_edit"
        sub = segments[2]
        if sub in ("transitions", "overdue-handle"):
            return "workflow_ops"
        if sub == "progress-events":
            return "progress_map"
        if sub in ("documents", "communications", "lifecycle-events"):
            return "asset_edit"
        return ADMIN_ONLY
    if head == "deadlines":
        return "deadline_manage"
    if head == "fees":
        return "deadline_manage"
    if head in ("todos", "todo-tags", "reviews", "tasks"):
        return "todo_manage"
    return ADMIN_ONLY


def required_page(method: str, path: str) -> str | None:
    """读操作所需页面访问权限；返回 None 表示不按页面限制。"""
    if method.upper() not in ("GET", "HEAD") or not path.startswith("/api/v1/"):
        return None
    rel = path[len("/api/v1/"):].strip("/")
    segments = rel.split("/") if rel else []
    if not segments:
        return None
    head = segments[0]
    if head in ("auth", "health", "ready", "backup", "audit"):
        return None
    if head == "notify":
        return "settings"
    if head == "dashboard":
        return "dashboard"
    if head == "activities":
        return "activities"
    if head == "ai":
        return "assistant"
    if head == "assets":
        if len(segments) >= 2 and segments[1] == "import":
            return "asset_import"
        if len(segments) >= 3 and segments[2] == "transitions":
            return "asset_flow"
        return "assets"
    if head == "deadlines":
        return "deadlines"
    if head == "fees":
        return "fees"
    if head in ("todos", "todo-tags", "reviews", "tasks"):
        return "todos"
    if head == "team":
        return "team"
    if head == "settings":
        return "settings"
    return None


def denied_message(feature: str = "", role: str = "", page: str = "") -> str:
    if page:
        return f"当前账号未开放「{PAGE_LABELS.get(page, page)}」页面访问权限，请联系管理员配置"
    if feature == ADMIN_ONLY:
        return "该操作仅管理员可执行"
    if role == "viewer":
        return "只读用户仅可查看和导出数据，不能执行该操作"
    label = FEATURE_LABELS.get(feature, feature)
    return f"当前账号未开放「{label}」功能，请联系管理员配置"


def mask_case_value(field_key: str, value):
    """按字段类型对案件字段内容脱敏。"""
    if value in (None, ""):
        return value
    kind = CASE_FIELD_MASK.get(field_key, "text")
    if kind == "none":
        return value
    if kind == "money":
        return "***"
    if kind == "date":
        text = str(value)
        return text[:4] + "-**-**" if len(text) >= 4 else "****"
    if kind == "person":
        text = str(value)
        if "," in text or "、" in text:
            parts = [p.strip() for p in text.replace("、", ",").split(",") if p.strip()]
            return "、".join(mask_case_value("owner", p) for p in parts)
        return text[:1] + "**" if len(text) > 1 else "*"
    if kind == "code":
        text = str(value)
        if len(text) <= 4:
            return "****"
        return text[:2] + "****" + text[-2:]
    text = str(value)
    return text[:1] + "***" if len(text) > 1 else "*"


def apply_case_field_policy(
    user: User, item: dict, session: Session | None = None, policy: dict | None = None
) -> dict:
    """对案件字典执行字段可见性与内容脱敏；id 始终保留用于页面渲染。"""
    if account_type(user) == "admin":
        return item
    rules = policy or (effective_policy(session, user) if session is not None else None)
    if rules is None:
        return item
    visible = set(rules["case_fields"]) | ALWAYS_VISIBLE_FIELDS
    masked = set(rules["case_masked_fields"])
    result = {}
    for key, value in item.items():
        if key in STRUCTURAL_KEYS:
            result[key] = value
            continue
        if key not in visible:
            continue
        result[key] = mask_case_value(key, value) if key in masked else value
    if "fee_amount" in masked and isinstance(result.get("deadlines"), list):
        result["deadlines"] = [
            {**entry, "amount": "***"} if entry.get("amount") not in (None, "", 0) else entry
            for entry in result["deadlines"]
        ]
    return result


def allowed_export_fields(
    user: User, fields: list[str], session: Session | None = None, policy: dict | None = None
) -> list[str]:
    """导出字段与账户可见案件字段取交集。"""
    if account_type(user) == "admin":
        return fields
    rules = policy or (effective_policy(session, user) if session is not None else None)
    if rules is None:
        return fields
    visible = set(rules["case_fields"]) | ALWAYS_VISIBLE_FIELDS
    return [key for key in fields if key in visible or key.startswith("cf_")]
