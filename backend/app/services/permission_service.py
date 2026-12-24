"""功能权限：三层账号角色与操作员功能配置。

账号角色（users.role）：
- admin 管理员：固定拥有全部业务功能，并可进入人员管理、系统设置等管理模块；
- auditor 只读审计员：可查看人员管理与操作审计，但不可执行任何写操作；
- operator 操作员：按功能权限开展业务，生效功能 = 个性化配置（users.permissions 非空）
  或「操作员默认开放功能」；不可执行管理类写操作；
- viewer 只读用户：固定只读，仅可查看数据与导出（asset_export），不可被开放业务写功能。

约定：
- 人员管理、系统设置、通知、备份、审计等管理类写操作不可下放，仅管理员可执行；
- AI 助手、登出、修改本人密码始终允许，不占功能开关。
"""

import json
from uuid import uuid4

from sqlalchemy.orm import Session

from app.models.auth import User
from app.models.system import SystemConfig

DEFAULT_PERMISSIONS_KEY = "feature_permissions_default"
TEMPLATES_KEY = "feature_permission_templates"

# 管理类写操作哨兵：非管理员永远不可执行
ADMIN_ONLY = "__admin__"

# 可配置功能目录（key 与前端 session.can 保持一致）
FEATURES: list[dict] = [
    {
        "key": "asset_create",
        "label": "新建案件",
        "group": "案件管理",
        "desc": "创建新的专利案件并录入基础信息",
    },
    {
        "key": "asset_edit",
        "label": "编辑案件",
        "group": "案件管理",
        "desc": "修改案件信息，上传或删除文件、沟通记录",
    },
    {
        "key": "asset_delete",
        "label": "删除案件",
        "group": "案件管理",
        "desc": "删除不再需要的案件及其关联数据",
    },
    {
        "key": "asset_import",
        "label": "批量导入",
        "group": "数据",
        "desc": "通过 Excel 模板批量导入案件数据",
    },
    {
        "key": "asset_export",
        "label": "数据导出",
        "group": "数据",
        "desc": "导出案件列表与勾选案件为 Excel",
    },
    {
        "key": "workflow_ops",
        "label": "流程推进",
        "group": "案件流转",
        "desc": "推进案件阶段、批量流转与逾期处理",
    },
    {
        "key": "deadline_manage",
        "label": "期限办理",
        "group": "案件流转",
        "desc": "新增、修改、删除期限并办理或处理逾期",
    },
    {
        "key": "todo_manage",
        "label": "待办复核与任务处理",
        "group": "案件流转",
        "desc": "处理待办、复核事项、待办标签与协作任务",
    },
    {
        "key": "progress_map",
        "label": "进展地图维护",
        "group": "案件流转",
        "desc": "记录、修改、删除案件进展事件",
    },
]

_FEATURE_KEYS = [item["key"] for item in FEATURES]
_FEATURE_LABELS = {item["key"]: item["label"] for item in FEATURES}

# 只读用户固定可查看与导出，其余写功能一律不可配置
VIEWER_PERMISSIONS = ["asset_export"]

# 操作员默认开放功能：覆盖日常案件办理主流程（不含删除案件）
DEFAULT_OPERATOR_PERMISSIONS = [
    "asset_create",
    "asset_edit",
    "asset_export",
    "workflow_ops",
    "deadline_manage",
    "todo_manage",
    "progress_map",
]

# 内置权限模板：便于按岗位一键套用，管理员可在功能权限页签中增删改
DEFAULT_TEMPLATES: list[dict] = [
    {
        "id": "case_officer",
        "name": "案件专员",
        "desc": "负责案件创建、编辑与日常办理，可推进流程、办理期限与复核待办",
        "features": [
            "asset_create",
            "asset_edit",
            "asset_export",
            "workflow_ops",
            "deadline_manage",
            "todo_manage",
            "progress_map",
        ],
    },
    {
        "id": "flow_collaborator",
        "name": "流程协作",
        "desc": "协助编辑案件并推进流程、办理期限和复核待办，不含新建与删除",
        "features": [
            "asset_edit",
            "asset_export",
            "workflow_ops",
            "deadline_manage",
            "todo_manage",
        ],
    },
    {
        "id": "data_maintainer",
        "name": "数据维护",
        "desc": "仅开放批量导入与数据导出，适合数据录入与整理人员",
        "features": ["asset_import", "asset_export"],
    },
]

_WRITE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}


class PermissionConfigError(ValueError):
    """功能权限配置错误，路由层转 400。"""


def _validate_features(features: list[str] | None) -> list[str]:
    cleaned = list(dict.fromkeys(item.strip() for item in (features or []) if item and item.strip()))
    unknown = [item for item in cleaned if item not in _FEATURE_KEYS]
    if unknown:
        raise PermissionConfigError(f"未知的功能项：{'、'.join(unknown)}")
    return cleaned


def _parse_list(raw: str | None) -> list[str] | None:
    if raw is None:
        return None
    try:
        data = json.loads(raw)
    except (TypeError, json.JSONDecodeError):
        return []
    if not isinstance(data, list):
        return []
    return [str(item) for item in data if str(item) in _FEATURE_KEYS]


def get_default_permissions(session: Session) -> list[str]:
    """读取操作员默认开放功能；未配置时回退 DEFAULT_OPERATOR_PERMISSIONS。"""
    config = session.get(SystemConfig, DEFAULT_PERMISSIONS_KEY)
    if config is None:
        return list(DEFAULT_OPERATOR_PERMISSIONS)
    parsed = _parse_list(config.value)
    if parsed is None:
        return list(DEFAULT_OPERATOR_PERMISSIONS)
    return parsed


def update_default_permissions(session: Session, features: list[str]) -> list[str]:
    cleaned = _validate_features(features)
    config = session.get(SystemConfig, DEFAULT_PERMISSIONS_KEY)
    value = json.dumps(cleaned, ensure_ascii=False)
    if config is None:
        session.add(SystemConfig(key=DEFAULT_PERMISSIONS_KEY, value=value))
    else:
        config.value = value
    session.commit()
    return cleaned


def _parse_templates(raw: str | None) -> list[dict] | None:
    if raw is None:
        return None
    try:
        data = json.loads(raw)
    except (TypeError, json.JSONDecodeError):
        return None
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
        features = list(
            dict.fromkeys(
                str(key) for key in (item.get("features") or []) if str(key) in _FEATURE_KEYS
            )
        )
        result.append(
            {
                "id": template_id,
                "name": name,
                "desc": str(item.get("desc") or "").strip(),
                "features": features,
            }
        )
    return result


def _save_templates(session: Session, templates: list[dict]) -> None:
    config = session.get(SystemConfig, TEMPLATES_KEY)
    value = json.dumps(templates, ensure_ascii=False)
    if config is None:
        session.add(SystemConfig(key=TEMPLATES_KEY, value=value))
    else:
        config.value = value


def get_templates(session: Session) -> list[dict]:
    """读取权限模板；未配置过时返回内置模板，配置为空数组时尊重清空结果。"""
    config = session.get(SystemConfig, TEMPLATES_KEY)
    parsed = _parse_templates(config.value) if config is not None else None
    if parsed is None:
        return [
            {**item, "features": list(item["features"])} for item in DEFAULT_TEMPLATES
        ]
    return parsed


def _validate_template(
    session: Session,
    name: str,
    desc: str,
    features: list[str],
    *,
    exclude_id: str | None = None,
) -> tuple[str, str, list[str]]:
    cleaned_name = (name or "").strip()
    if not cleaned_name:
        raise PermissionConfigError("模板名称不能为空")
    if len(cleaned_name) > 32:
        raise PermissionConfigError("模板名称不能超过 32 个字符")
    cleaned_desc = (desc or "").strip()
    if len(cleaned_desc) > 120:
        raise PermissionConfigError("模板说明不能超过 120 个字符")
    cleaned_features = _validate_features(features)
    if not cleaned_features:
        raise PermissionConfigError("权限模板至少需要选择一项功能")
    for item in get_templates(session):
        if item["id"] == exclude_id:
            continue
        if item["name"] == cleaned_name:
            raise PermissionConfigError("同名权限模板已存在")
    return cleaned_name, cleaned_desc, cleaned_features


def create_template(
    session: Session, name: str, desc: str, features: list[str]
) -> dict:
    cleaned_name, cleaned_desc, cleaned_features = _validate_template(
        session, name, desc, features
    )
    templates = get_templates(session)
    template = {
        "id": f"tpl_{uuid4().hex[:8]}",
        "name": cleaned_name,
        "desc": cleaned_desc,
        "features": cleaned_features,
    }
    templates.append(template)
    _save_templates(session, templates)
    session.commit()
    return template


def update_template(
    session: Session, template_id: str, name: str, desc: str, features: list[str]
) -> dict | None:
    templates = get_templates(session)
    target = next((item for item in templates if item["id"] == template_id), None)
    if target is None:
        return None
    cleaned_name, cleaned_desc, cleaned_features = _validate_template(
        session, name, desc, features, exclude_id=template_id
    )
    target["name"] = cleaned_name
    target["desc"] = cleaned_desc
    target["features"] = cleaned_features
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


def user_permission_payload(
    session: Session, user: User, default: list[str] | None = None
) -> dict:
    """返回成员的功能权限态：mode=admin/viewer/default/custom，含自定义值与最终生效值。"""
    if user.role == "admin":
        return {"mode": "admin", "custom": None, "effective": list(_FEATURE_KEYS)}
    if user.role == "viewer":
        return {"mode": "viewer", "custom": None, "effective": list(VIEWER_PERMISSIONS)}
    if user.role == "auditor":
        return {"mode": "viewer", "custom": None, "effective": list(VIEWER_PERMISSIONS)}
    defaults = get_default_permissions(session) if default is None else default
    custom = _parse_list(user.permissions)
    if custom is None:
        return {"mode": "default", "custom": None, "effective": list(defaults)}
    return {"mode": "custom", "custom": custom, "effective": list(custom)}


def effective_permissions(session: Session, user: User) -> list[str]:
    return user_permission_payload(session, user)["effective"]


def update_user_permissions(
    session: Session, user: User, mode: str, features: list[str]
) -> dict:
    if user.role == "admin":
        raise PermissionConfigError("管理员固定拥有全部功能，无需配置")
    if user.role == "viewer":
        raise PermissionConfigError(
            "只读用户固定仅查看与数据导出，不能开放业务功能；请先将成员角色调整为操作员"
        )
    if user.role == "auditor":
        raise PermissionConfigError(
            "只读审计员固定仅查看成员与审计日志，不能开放业务功能；请先将成员角色调整为操作员"
        )
    if mode == "default":
        user.permissions = None
        session.commit()
        return user_permission_payload(session, user)
    if mode != "custom":
        raise PermissionConfigError("权限模式仅支持沿用默认配置或自定义")
    user.permissions = json.dumps(_validate_features(features), ensure_ascii=False)
    session.commit()
    return user_permission_payload(session, user)


def required_feature(method: str, path: str) -> str | None:
    """根据请求方法 + 路径判断所需功能。

    返回：
    - None：始终允许（读请求、AI 助手、登出、修改本人密码）；
    - ADMIN_ONLY：仅管理员可执行（人员、设置、通知、备份、审计及未知写操作）；
    - 功能 key：操作员需在生效功能列表中才可执行；只读用户仅固定允许导出。
    """
    if method.upper() not in _WRITE_METHODS:
        return None
    if not path.startswith("/api/v1/"):
        return None
    rel = path[len("/api/v1/"):].strip("/")
    segments = rel.split("/") if rel else []
    if not segments:
        return ADMIN_ONLY
    head = segments[0]
    if head == "ai":
        return None
    if head == "auth":
        if len(segments) >= 2 and segments[1] in (
            "logout",
            "change-password",
            "sessions",
            "dingtalk",
        ):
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
        if sub in ("documents", "communications"):
            return "asset_edit"
        return ADMIN_ONLY
    if head == "deadlines":
        return "deadline_manage"
    if head == "fees":
        # 费用台账与缴费期限联动，写操作沿用「期限办理」权限
        return "deadline_manage"
    if head in ("todos", "todo-tags", "reviews", "tasks"):
        return "todo_manage"
    return ADMIN_ONLY


def denied_message(feature: str, role: str = "") -> str:
    if feature == ADMIN_ONLY:
        return "该操作仅管理员可执行"
    if role == "viewer":
        return "只读用户仅可查看和导出数据，不能执行该操作"
    if role == "auditor":
        return "只读审计员仅可查看成员与审计日志，不能执行该操作"
    label = _FEATURE_LABELS.get(feature, feature)
    return f"当前账号未开放「{label}」功能，请联系管理员配置"
