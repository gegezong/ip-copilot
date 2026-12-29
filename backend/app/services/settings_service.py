"""系统设置：字段字典、流程阶段与年费预警规则。"""

import hashlib
import json
import re
from copy import deepcopy
from datetime import date, timedelta
from urllib.parse import urlparse

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.ip import IpAsset
from app.models.system import DictOption, SystemConfig, WorkflowTemplate

DICT_GROUPS = ("ip_type", "legal_status", "stage", "agency", "company", "center")

# 字典组 -> IpAsset 字段（重命名时级联更新案件数据）
GROUP_COLUMN = {
    "ip_type": IpAsset.ip_type,
    "legal_status": IpAsset.legal_status,
    "stage": IpAsset.stage,
    "agency": IpAsset.agency,
    "company": IpAsset.company,
    "center": IpAsset.center,
}

# 归档阶段：不参与进行中流转，但保留在阶段字典中供展示与筛选
CLOSED_STAGES = ("已授权", "已驳回", "已失效")

# (name, color, hint, parent_name)；parent_name 仅 center 组使用
DEFAULT_DICTS: dict[str, list[tuple[str, str, str, str]]] = {
    "ip_type": [
        ("发明专利", "#4a7796", "", ""),
        ("实用新型", "#3f8a63", "", ""),
        ("外观设计", "#bf7f5c", "", ""),
        ("软件著作权", "#8574a8", "", ""),
    ],
    "legal_status": [
        # 对齐国知局公示口径；「未提交」为唯一内部前置状态（案件尚未递交官方）
        ("未提交", "#94a298", "尚未递交官方，内部在办", ""),
        ("申请中", "#c2a878", "申请文件已递交待受理", ""),
        ("已受理", "#4a7796", "官方已受理待审", ""),
        ("公开", "#5f8fae", "发明专利申请公布", ""),
        ("实质审查", "#6f7fae", "发明专利实质审查中", ""),
        ("授权", "#3f8a63", "授予专利权且维持有效", ""),
        ("驳回", "#b4544a", "审查未通过", ""),
        ("视为撤回", "#b4845c", "未缴费或未答复视为撤回", ""),
        ("主动撤回", "#a08c78", "申请人主动撤回申请", ""),
        ("放弃", "#8f8a80", "声明放弃专利权", ""),
        ("未缴年费终止", "#c9cdc4", "年费逾期专利权终止", ""),
        ("期限届满终止", "#9aa39b", "保护期限届满自然终止", ""),
        ("无效", "#8b5e52", "无效宣告成立", ""),
    ],
    "stage": [
        ("草稿", "", "尚未正式提交，可继续补充", ""),
        ("撰写中", "", "完善申请文件与技术交底", ""),
        ("审核中", "", "等待复核与反馈", ""),
        ("待提交", "", "材料齐备，准备递交", ""),
        ("提交跟进", "", "等待受理与官方回执", ""),
        ("已受理", "", "官方已受理，进入审查程序", ""),
        ("待答复", "", "收到审查意见/补正通知，准备答复材料", ""),
        ("已授权", "", "已完成授权", ""),
        ("已驳回", "", "审查未通过", ""),
        ("已失效", "", "不再维持", ""),
    ],
    # 一级公司（全部公司）
    "company": [
        ("达利", "", "", ""),
        ("达峪", "", "", ""),
        ("誉依", "", "", ""),
    ],
    # 二级公司 / 申请中心：parent_name 指向所属一级公司
    "center": [
        ("AT", "", "达利申请中心", "达利"),
        ("GB", "", "达利申请中心", "达利"),
        ("KN", "", "达利申请中心", "达利"),
    ],
    "agency": [
        ("知见", "", "", ""),
        ("九洲", "", "", ""),
        ("杭诚", "", "", ""),
        ("华进知识产权", "", "", ""),
        ("中科专利商标", "", "", ""),
    ],
}

# 状态驱动的事件日期：驳回与终止/失效分开落点，避免复审恢复后字段语义错位
REJECTED_LEGAL_STATUS = "驳回"
TERMINAL_LEGAL_STATUSES: frozenset[str] = frozenset(
    {"视为撤回", "主动撤回", "放弃", "未缴年费终止", "期限届满终止", "无效"}
)
LIFECYCLE_DATE_RULES: dict[str, list[str]] = {
    "rejected_on": [REJECTED_LEGAL_STATUS],
    "terminated_on": sorted(TERMINAL_LEGAL_STATUSES),
}
# 案件进入驳回 / 终态后自动关闭年费提醒写入期限备注，供费用台账识别为「已终止」而非「已缴费」
LIFECYCLE_CLOSE_NOTE = "法律状态自动关闭"


def lifecycle_date_field(legal_status: str) -> str:
    """按法律状态返回对应的事件日期字段；普通状态返回空串。"""
    if legal_status == REJECTED_LEGAL_STATUS:
        return "rejected_on"
    if legal_status in TERMINAL_LEGAL_STATUSES:
        return "terminated_on"
    return ""


# ---------------------------------------------------------------------------
# 生命周期事件账本：只追加、不覆盖、不删除
#
# 设计口径：
# - 每个有法律意义的时间点都是一条独立事件（occurred_on 为业务发生日），
#   主表 rejected_on / terminated_on 仅是"当前生效快照"，由事件同步而来；
# - 复审恢复、再次驳回、终止结案都以新事件追加，历史驳回日期永不消失；
# - applies 用法律状态分组约束"下一步能做什么"，前端据此渲染操作入口；
# - filed / granted / correction 为账本基线或维护事件，不出现在手动动作里。
# ---------------------------------------------------------------------------
IN_REVIEW_STATUSES = ("申请中", "已受理", "公开", "实质审查")
ACTIVE_STATUSES = (*IN_REVIEW_STATUSES, "授权")
AFTER_REJECTION_STATUSES = (*IN_REVIEW_STATUSES, "驳回")
GRANTED_STATUSES = ("授权",)


def _event(
    key: str,
    label: str,
    *,
    group: str,
    applies: tuple[str, ...] = (),
    date_field: str = "",
    date_label: str = "",
    to_status: str = "",
    to_stage: str = "",
    tone: str = "info",
    hint: str = "",
    requires_date: bool = True,
    requires_note: bool = False,
    recommended: bool = False,
    allow_due: bool = False,
    follow_up_title: str = "",
) -> dict:
    return {
        "key": key,
        "label": label,
        "group": group,
        "applies": list(applies),
        "date_field": date_field,
        "date_label": date_label or label + "日期",
        "to_status": to_status,
        "to_stage": to_stage,
        "tone": tone,
        "hint": hint,
        "requires_date": requires_date,
        "requires_note": requires_note,
        "recommended": recommended,
        "allow_due": allow_due,
        "follow_up_title": follow_up_title,
    }


LIFECYCLE_EVENT_TYPES: list[dict] = [
    _event(
        "filed", "申请提交", group="基线", date_label="申请日", tone="success",
        hint="案件递交官方，作为生命周期时间线的起点",
    ),
    _event(
        "granted", "授权登记", group="基线", date_label="授权日", tone="success",
        hint="授予专利权，进入年费维持阶段",
    ),
    _event(
        "rejection", "驳回通知", group="驳回处置", applies=IN_REVIEW_STATUSES,
        date_field="rejected_on", date_label="驳回通知日期", to_status=REJECTED_LEGAL_STATUS,
        tone="danger", recommended=True,
        hint="收到驳回通知书后登记；登记后可继续发起复审、恢复审查或放弃结案，日期永久留痕",
    ),
    _event(
        "review_request", "请求复审", group="驳回处置", applies=(REJECTED_LEGAL_STATUS,),
        date_label="复审请求日期", tone="warn", recommended=True, allow_due=True,
        follow_up_title="复审答复 / 复审请求期限",
        hint="在法定期限内提出复审请求，可同时登记复审答复截止日形成待办提醒",
    ),
    _event(
        "review_restored", "复审恢复", group="驳回处置", applies=(REJECTED_LEGAL_STATUS,),
        date_label="复审决定 / 恢复日期", to_status="实质审查", to_stage="待答复",
        tone="success", recommended=True,
        hint="复审决定撤销驳回、恢复审查；驳回通知日期作为历史节点保留，不会被覆盖",
    ),
    _event(
        "review_upheld", "维持驳回", group="驳回处置", applies=(REJECTED_LEGAL_STATUS,),
        date_label="复审决定日期", to_status=REJECTED_LEGAL_STATUS, tone="danger",
        hint="复审决定维持驳回，案件仍可按终态处置结案",
    ),
    _event(
        "withdraw", "主动撤回", group="终止结案", applies=AFTER_REJECTION_STATUSES,
        date_field="terminated_on", date_label="撤回 / 终止日期", to_status="主动撤回",
        to_stage="已失效", tone="gray",
        hint="申请人主动撤回申请，登记后自动关闭年费提醒与逾期待办",
    ),
    _event(
        "abandon", "主动放弃", group="终止结案", applies=(*ACTIVE_STATUSES, REJECTED_LEGAL_STATUS),
        date_field="terminated_on", date_label="放弃 / 失效日期", to_status="放弃",
        to_stage="已失效", tone="gray",
        hint="声明放弃申请或专利权，登记后停止年费计划",
    ),
    _event(
        "terminate_unpaid", "未缴年费终止", group="终止结案", applies=GRANTED_STATUSES,
        date_field="terminated_on", date_label="终止 / 失效日期", to_status="未缴年费终止",
        to_stage="已失效", tone="gray",
        hint="年费逾期导致专利权终止，费用台账标记为「已终止」",
    ),
    _event(
        "expire", "保护期届满", group="终止结案", applies=GRANTED_STATUSES,
        date_field="terminated_on", date_label="届满 / 失效日期", to_status="期限届满终止",
        to_stage="已失效", tone="gray",
        hint="保护期限届满自然终止，不再生成下一年度年费计划",
    ),
    _event(
        "invalidate", "无效宣告", group="终止结案", applies=GRANTED_STATUSES,
        date_field="terminated_on", date_label="无效宣告日期", to_status="无效",
        to_stage="已失效", tone="gray",
        hint="无效宣告请求成立，专利权视为自始无效",
    ),
    _event(
        "correction", "日期更正", group="账本维护", requires_note=True,
        date_label="更正后的日期", tone="info",
        hint="表单修订事件日期时自动追加，原记录与原始日期永久保留",
    ),
]

LIFECYCLE_EVENT_TYPE_MAP = {item["key"]: item for item in LIFECYCLE_EVENT_TYPES}
# 终态法律状态 -> 记账时使用的事件类型
TERMINATION_EVENT_BY_STATUS = {
    "视为撤回": "withdraw",
    "主动撤回": "withdraw",
    "放弃": "abandon",
    "未缴年费终止": "terminate_unpaid",
    "期限届满终止": "expire",
    "无效": "invalidate",
}


ANNUAL_FEE_KEY = "annual_fee_rule"
DEFAULT_ANNUAL_FEE = {
    "enabled": True,
    "warning_days": 30,
    "urgent_days": 7,
    "include_overdue": True,
    "notify_email": "",
}

# 逾期未处理记录自动清理：默认关闭，需管理员明确启用后每日执行
OVERDUE_CLEANUP_KEY = "overdue_cleanup"
DEFAULT_OVERDUE_CLEANUP = {
    "enabled": False,
    "overdue_days": 30,
    "include_deadlines": True,
    "include_todos": True,
}

WORKFLOW_POLICY_KEY = "workflow_policy"
# 流程阶段 -> 建议法律状态（对齐官方口径的推荐值）。
# 推进阶段时作为默认值带出，可单独修改；历史键名 stage_status_map 保持不变以兼容旧配置。
DEFAULT_STAGE_STATUS_MAP = {
    "草稿": "未提交",
    "撰写中": "未提交",
    "审核中": "未提交",
    "待提交": "未提交",
    "提交跟进": "申请中",
    "已受理": "已受理",
    "待答复": "实质审查",
    "已授权": "授权",
    "已驳回": "驳回",
    "已失效": "未缴年费终止",
}
# 兼容旧配置键：原「归档阶段映射」并入新的阶段映射
LEGACY_CLOSE_MAP_KEY = "close_status_map"
DEFAULT_WORKFLOW_POLICY = {
    # 留空表示不限制（任何成员均可操作）；填写后仅名单内人员可变更状态与流程
    "admins": [],
    "current_operator": "",
    "allow_back": True,
    "require_note": False,
    "stage_status_map": dict(DEFAULT_STAGE_STATUS_MAP),
}

# 概览页「常用工具与网站」：分组 + 站点（名称 / 悬浮说明 / 链接）
USEFUL_LINKS_KEY = "useful_links"
USEFUL_LINK_TONES = ("green", "blue", "amber", "violet")
DEFAULT_USEFUL_LINKS: list[dict] = [
    {
        "key": "official",
        "title": "官方办理与查询",
        "subtitle": "国家知识产权局权威入口，办理、检索、缴费一站直达",
        "icon": "doc",
        "tone": "green",
        "links": [
            {"name": "国家知识产权局", "desc": "政策公告、专利法规与审查指南", "url": "https://www.cnipa.gov.cn"},
            {"name": "专利业务办理系统", "desc": "申请递交、缴费、复审无效在线办理", "url": "https://cponline.cnipa.gov.cn"},
            {"name": "专利检索及分析系统", "desc": "官方免费检索（PSS），支持多维分析", "url": "https://pss-system.cponline.cnipa.gov.cn"},
            {"name": "多国专利审查信息查询", "desc": "中国及多国专利审查状态查询", "url": "https://cpquery.cponline.cnipa.gov.cn"},
            {"name": "中国专利公布公告", "desc": "公布公告文本查询与下载", "url": "http://epub.cnipa.gov.cn"},
            {"name": "国家知识产权公共服务平台", "desc": "代理机构公示、数据资源与办事指南", "url": "https://ggfw.cnipa.gov.cn"},
        ],
    },
    {
        "key": "search",
        "title": "专利检索与分析",
        "subtitle": "第三方数据库，查新、竞品监控与专利布局分析",
        "icon": "search",
        "tone": "blue",
        "links": [
            {"name": "佰腾网", "desc": "全球专利检索与法律状态查询", "url": "https://www.baiten.cn"},
            {"name": "智慧芽 PatSnap", "desc": "全球专利数据库与创新情报", "url": "https://www.zhihuiya.com"},
            {"name": "incoPat", "desc": "专利检索、分析与竞争情报", "url": "https://www.incopat.com"},
            {"name": "Patentics", "desc": "语义检索与专利分析平台", "url": "https://www.patentics.com"},
            {"name": "专利之星", "desc": "免费专利检索与统计分析", "url": "https://cprs.patentstar.com.cn"},
            {"name": "SOOPAT", "desc": "专利检索、法律状态与批量下载", "url": "http://www.soopat.com"},
        ],
    },
    {
        "key": "overseas",
        "title": "海外专利检索",
        "subtitle": "主要国家与国际组织官方入口，支撑海外布局",
        "icon": "overview",
        "tone": "amber",
        "links": [
            {"name": "Google Patents", "desc": "全球专利全文检索", "url": "https://patents.google.com"},
            {"name": "WIPO PATENTSCOPE", "desc": "PCT 国际专利检索", "url": "https://patentscope.wipo.int"},
            {"name": "Espacenet", "desc": "欧洲专利局全球专利检索", "url": "https://worldwide.espacenet.com"},
            {"name": "美国 USPTO", "desc": "美国专利商标局检索与业务", "url": "https://www.uspto.gov/patents"},
            {"name": "日本 J-PlatPat", "desc": "日本特许厅专利检索", "url": "https://www.j-platpat.inpit.go.jp"},
            {"name": "韩国 KIPRIS", "desc": "韩国工业产权信息检索", "url": "https://www.kipris.or.kr"},
        ],
    },
    {
        "key": "assist",
        "title": "企业与辅助工具",
        "subtitle": "主体核查、商标版权与日常办公查询",
        "icon": "folder",
        "tone": "violet",
        "links": [
            {"name": "国家企业信用信息公示系统", "desc": "企业工商与信用信息查询", "url": "https://www.gsxt.gov.cn"},
            {"name": "中国商标网", "desc": "商标注册、公告与状态查询", "url": "https://sbj.cnipa.gov.cn"},
            {"name": "中国版权保护中心", "desc": "软件著作权登记与查询", "url": "https://www.ccopyright.com.cn"},
            {"name": "企查查", "desc": "企业与知识产权信息聚合查询", "url": "https://www.qcc.com"},
            {"name": "天眼查", "desc": "企业关系与工商信息查询", "url": "https://www.tianyancha.com"},
        ],
    },
]

DEFAULT_TEMPLATES: list[tuple[str, str, list[str]]] = [
    (
        "标准发明专利流程",
        "适用于发明专利申请：从撰写到授权的默认阶段序列。",
        ["草稿", "撰写中", "审核中", "待提交", "提交跟进", "待答复", "已授权"],
    ),
    (
        "实用新型快速流程",
        "实用新型与外观设计等周期较短的申请。",
        ["撰写中", "审核中", "待提交", "提交跟进", "待答复", "已授权"],
    ),
    (
        "软件著作权登记流程",
        "软著登记材料准备与提交（补正时进入待答复）。",
        ["撰写中", "待提交", "提交跟进", "待答复", "已授权"],
    ),
]

# ---------------------------------------------------------------------------
# 待办中心规则配置
# ---------------------------------------------------------------------------

TODO_RULES_KEY = "todo_rules"

DEFAULT_TODO_RULES: dict = {
    "enabled": True,
    "default_due_days": 3,
    "require_all_checklist": True,
    "auto_back_stage_on_return": False,
    "checklists": {
        "spec_claims": [
            "说明书与权利要求书的保护范围一致",
            "技术方案、实施方式与术语表述已核对",
            "独立权利要求、从属关系与引用无误",
        ],
        "submit_docs": [
            "提交文件与文件清单一致",
            "申请主体与发明人信息已核对",
            "已确认收件及后续办理时间",
        ],
    },
    "rules": [
        {
            "key": "review_on_audit",
            "name": "进入审核中派发复核",
            "enabled": False,
            "event": "stage_changed",
            "conditions": {"to_stage": ["审核中"]},
            "action": {
                "type": "create_review",
                "title": "说明书与权利要求复核",
                "checklist_key": "spec_claims",
                "reviewer": "admin_role",
                "due": {"mode": "asset_due", "fallback_days": 3},
                "priority": "高",
            },
            "dedupe": "review:{asset_id}:审核中:{rule_key}",
        },
        {
            "key": "review_on_ready",
            "name": "进入待提交派发提交材料复核",
            "enabled": False,
            "event": "stage_changed",
            "conditions": {"to_stage": ["待提交"]},
            "action": {
                "type": "create_review",
                "title": "提交材料复核",
                "checklist_key": "submit_docs",
                "reviewer": "admin_role",
                "due": {"mode": "asset_due", "fallback_days": 3},
                "priority": "高",
            },
            "dedupe": "review:{asset_id}:待提交:{rule_key}",
        },
        {
            "key": "close_review_on_pass",
            "name": "复核通过后关闭当前待办",
            "enabled": False,
            "event": "review_decided",
            "conditions": {"decision": ["通过复核"]},
            "action": {"type": "close_todos", "source_type": "review"},
            "dedupe": "",
        },
        {
            "key": "correction_on_return",
            "name": "复核退回后生成补正任务",
            "enabled": False,
            "event": "review_decided",
            "conditions": {"decision": ["退回修改"]},
            "action": {
                "type": "combo",
                "steps": [
                    {"type": "close_todos", "source_type": "review"},
                    {
                        "type": "create_task",
                        "title": "按复核意见补正材料",
                        "assignee": "asset_owner",
                        "due": {"mode": "fixed_days", "days": 3},
                        "priority": "高",
                        "kind": "材料准备",
                    },
                ],
            },
            "dedupe": "correction:{asset_id}:{source_id}:{rule_key}",
        },
        {
            "key": "close_on_archive",
            "name": "案件归档时关闭全部待办",
            "enabled": False,
            "event": "stage_changed",
            "conditions": {"to_stage": list(CLOSED_STAGES)},
            "action": {"type": "close_all"},
            "dedupe": "",
        },
        {
            "key": "sync_on_owner_change",
            "name": "负责人变化时同步待办",
            "enabled": False,
            "event": "asset_updated",
            "conditions": {"changed_fields": ["owner"]},
            "action": {"type": "sync_owner"},
            "dedupe": "",
        },
        {
            "key": "sync_on_due_change",
            "name": "期限变化时同步待办",
            "enabled": False,
            "event": "asset_updated",
            "conditions": {"changed_fields": ["due_on"]},
            "action": {"type": "sync_due"},
            "dedupe": "",
        },
        {
            "key": "response_on_pending",
            "name": "进入待答复派发审查意见答复任务",
            "enabled": False,
            "event": "stage_changed",
            "conditions": {"to_stage": ["待答复"]},
            "action": {
                "type": "create_task",
                "title": "答复审查意见/补正通知",
                "assignee": "asset_owner",
                "due": {"mode": "asset_due", "fallback_days": 15},
                "priority": "高",
                "kind": "审查答复",
            },
            "dedupe": "response:{asset_id}:待答复:{rule_key}",
        },
        {
            "key": "deadline_warning",
            "name": "设置期限后生成一条提醒待办",
            "enabled": True,
            "event": "deadline_changed",
            "conditions": {},
            "action": {
                "type": "create_task",
                "title": "期限提醒",
                "source_type": "deadline",
                "assignee": "asset_owner",
                "due": {"mode": "source_due"},
                "priority": "普通",
                "kind": "期限提醒",
            },
            "dedupe": "deadline:{source_id}:{rule_key}",
        },
    ],
}


class SettingsError(Exception):
    """业务校验失败，消息直接展示给用户。"""


# ---------------------------------------------------------------------------
# 概览页「资产生命周期分布」饼图配置（分组口径 / 名称 / 颜色 / 显示开关）
# ---------------------------------------------------------------------------

LIFECYCLE_CHART_KEY = "lifecycle_chart"
LIFECYCLE_COLOR_PATTERN = r"^#[0-9a-fA-F]{6}$"
# 未归入任何分组的进行中阶段统一落在该兜底块，名称与颜色不可编辑
LIFECYCLE_OTHER = {"key": "other", "name": "其他进行中", "color": "#9fb39a"}
DEFAULT_LIFECYCLE_CHART: dict = {
    "groups": [
        {
            "key": "internal",
            "name": "内部处理",
            "color": "#c9a45c",
            "stages": ["草稿", "撰写中", "审核中", "待提交", "待答复"],
            "visible": True,
        },
        {
            "key": "follow",
            "name": "提交跟进",
            "color": "#2e5b45",
            "stages": ["提交跟进"],
            "visible": True,
        },
        {
            "key": "official",
            "name": "官方审查",
            "color": "#6f96a8",
            "stages": ["已受理"],
            "visible": True,
        },
    ],
    "closed": [
        {"key": "granted", "name": "已授权", "color": "#6f9c7c", "visible": True},
        {"key": "rejected", "name": "已驳回", "color": "#b4544a", "visible": True},
        {"key": "expired", "name": "已失效", "color": "#c9cdc4", "visible": True},
    ],
}


def lifecycle_stage_pool(session: Session) -> list[str]:
    """可归入进行中分组的阶段：全部非归档阶段（含草稿）。"""
    closed = set(closed_stages(session))
    return [name for name in stage_names(session, enabled_only=False) if name not in closed]


def _normalize_lifecycle_chart(stored: object) -> dict:
    """把已存配置与默认结构合并，保证前端拿到的字段完整。"""
    default = deepcopy(DEFAULT_LIFECYCLE_CHART)
    if not isinstance(stored, dict):
        return default
    raw_groups = stored.get("groups")
    if isinstance(raw_groups, list) and raw_groups:
        groups: list[dict] = []
        for index, item in enumerate(raw_groups):
            if not isinstance(item, dict):
                continue
            base = default["groups"][min(index, len(default["groups"]) - 1)]
            stages = item.get("stages")
            groups.append(
                {
                    "key": str(item.get("key") or base["key"] or f"group-{index + 1}"),
                    "name": str(item.get("name") or base["name"]),
                    "color": str(item.get("color") or base["color"]),
                    "stages": [str(stage) for stage in stages] if isinstance(stages, list) else [],
                    "visible": bool(item.get("visible", True)),
                }
            )
        if groups:
            default["groups"] = groups
    raw_closed = stored.get("closed")
    if isinstance(raw_closed, list):
        by_name = {
            str(item.get("name")): item for item in raw_closed if isinstance(item, dict)
        }
        closed: list[dict] = []
        for base in default["closed"]:
            item = by_name.get(base["name"])
            if item is None:
                closed.append(base)
                continue
            closed.append(
                {
                    "key": base["key"],
                    "name": base["name"],
                    "color": str(item.get("color") or base["color"]),
                    "visible": bool(item.get("visible", True)),
                }
            )
        default["closed"] = closed
    return default


def get_lifecycle_chart(session: Session) -> dict:
    """读取生命周期分布图配置；缺失或损坏时回退内置默认。"""
    ensure_defaults(session)
    config = session.get(SystemConfig, LIFECYCLE_CHART_KEY)
    if config is None:
        return deepcopy(DEFAULT_LIFECYCLE_CHART)
    try:
        stored = json.loads(config.value)
    except json.JSONDecodeError:
        return deepcopy(DEFAULT_LIFECYCLE_CHART)
    return _normalize_lifecycle_chart(stored)


def update_lifecycle_chart(session: Session, payload: dict) -> dict:
    """整体保存生命周期分布图配置，校验名称、颜色与阶段归属。"""
    if not isinstance(payload, dict):
        raise SettingsError("分布图配置格式不正确")
    pool = lifecycle_stage_pool(session)
    closed_names = list(CLOSED_STAGES)
    reserved_names = {LIFECYCLE_OTHER["name"], *closed_names}

    raw_groups = payload.get("groups")
    if not isinstance(raw_groups, list) or not raw_groups:
        raise SettingsError("至少需要保留一个进行中分组")
    if len(raw_groups) > 6:
        raise SettingsError("进行中分组最多 6 个")

    cleaned_groups: list[dict] = []
    seen_names: set[str] = set()
    stage_owner: dict[str, str] = {}
    for index, item in enumerate(raw_groups):
        if not isinstance(item, dict):
            raise SettingsError(f"第 {index + 1} 个分组格式不正确")
        name = str(item.get("name") or "").strip()
        if not name:
            raise SettingsError(f"第 {index + 1} 个分组缺少名称")
        if len(name) > 16:
            raise SettingsError(f"分组名称「{name[:16]}…」过长，最多 16 个字")
        if name in seen_names:
            raise SettingsError(f"分组名称「{name}」重复")
        if name in reserved_names:
            raise SettingsError(f"分组名称「{name}」与系统保留名称冲突")
        seen_names.add(name)

        color = str(item.get("color") or "").strip()
        if not re.match(LIFECYCLE_COLOR_PATTERN, color):
            raise SettingsError(f"分组「{name}」的颜色格式无效，需为 #RRGGBB")
        stages_raw = item.get("stages")
        if not isinstance(stages_raw, list):
            raise SettingsError(f"分组「{name}」的阶段列表格式不正确")
        stages: list[str] = []
        for stage in stages_raw:
            stage_name = str(stage).strip()
            if stage_name not in pool:
                raise SettingsError(f"阶段「{stage_name}」不存在或属于归档阶段，不能归入分组")
            if stage_name in stages:
                continue
            owner = stage_owner.get(stage_name)
            if owner is not None:
                raise SettingsError(f"阶段「{stage_name}」同时归入了「{owner}」与「{name}」")
            stage_owner[stage_name] = name
            stages.append(stage_name)
        cleaned_groups.append(
            {
                "key": str(item.get("key") or "").strip() or f"group-{index + 1}",
                "name": name,
                "color": color.lower(),
                "stages": stages,
                "visible": bool(item.get("visible", True)),
            }
        )

    raw_closed = payload.get("closed")
    closed_list = raw_closed if isinstance(raw_closed, list) else []
    stored_closed = {
        str(item.get("name")): item for item in closed_list if isinstance(item, dict)
    }
    cleaned_closed: list[dict] = []
    for base in DEFAULT_LIFECYCLE_CHART["closed"]:
        item = stored_closed.get(base["name"], {})
        color = str(item.get("color") or base["color"]).strip()
        if not re.match(LIFECYCLE_COLOR_PATTERN, color):
            raise SettingsError(f"「{base['name']}」的颜色格式无效，需为 #RRGGBB")
        cleaned_closed.append(
            {
                "key": base["key"],
                "name": base["name"],
                "color": color.lower(),
                "visible": bool(item.get("visible", True)),
            }
        )

    if not any(group["visible"] for group in cleaned_groups) and not any(
        item["visible"] for item in cleaned_closed
    ):
        raise SettingsError("至少需要保留一个显示的版块")

    cleaned = {"groups": cleaned_groups, "closed": cleaned_closed}
    config = session.get(SystemConfig, LIFECYCLE_CHART_KEY)
    value = json.dumps(cleaned, ensure_ascii=False)
    if config is None:
        session.add(SystemConfig(key=LIFECYCLE_CHART_KEY, value=value))
    else:
        config.value = value
    session.commit()
    return get_lifecycle_chart(session)


# ---------------------------------------------------------------------------
# 专利案件列表字段：内置列开关/排序 + 自定义列（Excel 新增列自动登记）
# ---------------------------------------------------------------------------

ASSET_COLUMNS_KEY = "asset_columns"
CUSTOM_FIELD_KEY_PATTERN = r"^cf_[a-z0-9_]{4,32}$"
MAX_CUSTOM_COLUMNS = 30
CUSTOM_FIELD_TYPES = ("text", "date", "number")


def _clean_field_type(value: object) -> str:
    text = str(value or "").strip().lower()
    return text if text in CUSTOM_FIELD_TYPES else "text"

# 与专利案件列表单元格渲染一一对应；visible=False 的可选内置列可在设置中开启
BUILTIN_ASSET_COLUMNS: list[dict] = [
    {"key": "name", "label": "知识产权名称", "visible": True, "fixed": True, "builtin": True},
    {"key": "grant_no", "label": "授权号", "visible": True, "fixed": False},
    {"key": "ip_type", "label": "申请类型", "visible": True, "fixed": False},
    {"key": "first_inventor", "label": "第一发明人", "visible": True, "fixed": False},
    {"key": "inventors", "label": "发明人", "visible": True, "fixed": False},
    {"key": "company", "label": "公司", "visible": True, "fixed": False},
    {"key": "agency", "label": "代理公司", "visible": True, "fixed": False},
    {"key": "stage", "label": "案件阶段", "visible": True, "fixed": False},
    {"key": "owner", "label": "负责人", "visible": True, "fixed": False},
    {"key": "filed_on", "label": "受理日期", "visible": True, "fixed": False},
    {"key": "granted_on", "label": "授权日期", "visible": True, "fixed": False},
    {"key": "legal_status", "label": "法律状态", "visible": True, "fixed": False},
    {"key": "fee_due", "label": "缴费日期", "visible": True, "fixed": False},
    {"key": "fee_amount", "label": "缴费金额", "visible": True, "fixed": False},
    {"key": "fee_item", "label": "费用项目", "visible": True, "fixed": False},
    {"key": "note", "label": "备注", "visible": True, "fixed": False},
    # 以下为可选内置列，默认隐藏，可在系统设置中按需开启并调整顺序
    {"key": "case_no", "label": "案件编号", "visible": False, "fixed": False},
    {"key": "center", "label": "申请中心", "visible": False, "fixed": False},
    {"key": "application_no", "label": "申请号", "visible": False, "fixed": False},
    {"key": "applicant", "label": "申请人", "visible": False, "fixed": False},
    {"key": "rd_code", "label": "RD编号", "visible": False, "fixed": False},
    {"key": "pledge_status", "label": "是否质押", "visible": False, "fixed": False},
    {"key": "due_on", "label": "下一截止日期", "visible": False, "fixed": False},
    {"key": "fee_status", "label": "年费状态", "visible": False, "fixed": False},
    {"key": "document_count", "label": "文件数", "visible": False, "fixed": False},
    {"key": "rejected_on", "label": "驳回通知日期", "visible": False, "fixed": False},
    {"key": "terminated_on", "label": "终止 / 失效日期", "visible": False, "fixed": False},
]
for _builtin_col in BUILTIN_ASSET_COLUMNS:
    _builtin_col["builtin"] = True


def custom_field_key(label: str) -> str:
    """按列名生成稳定字段键：同名 Excel 列反复导入会落到同一自定义字段。"""
    normalized = " ".join(str(label).strip().split())
    return "cf_" + hashlib.sha1(normalized.encode("utf-8")).hexdigest()[:10]


def _normalize_asset_columns(stored: object) -> dict:
    defaults = deepcopy(BUILTIN_ASSET_COLUMNS)
    by_key = {item["key"]: item for item in defaults}
    result: list[dict] = []
    seen: set[str] = set()
    raw = stored.get("columns") if isinstance(stored, dict) else None
    if isinstance(raw, list):
        # 历史列就地迁移：
        # - 「专利号」(patent_no) → 「授权号」(grant_no)
        # - 「驳回通知时间」(rejected_time) → 「驳回通知日期」(rejected_on)
        # 均沿用原位置，并合并新版同名列的可见性，避免旧配置丢列或出现重复列；
        # 占位列 review（是否复审）在模型层无对应字段，读取时自动忽略。
        legacy_map = {"patent_no": "grant_no", "rejected_time": "rejected_on"}
        migrated_visible: dict[str, bool] = {}
        items: list[dict] = []
        for item in raw[:100]:
            if not isinstance(item, dict):
                continue
            key = str(item.get("key") or "").strip()
            if key in legacy_map or key in ("grant_no", "rejected_on"):
                target = legacy_map.get(key, key)
                migrated_visible[target] = migrated_visible.get(target, False) or bool(
                    item.get("visible", True)
                )
                items.append({**item, "key": target, "label": ""})
            else:
                items.append(item)
        for item in items:
            key = str(item.get("key") or "").strip()
            label = str(item.get("label") or "").strip()[:32]
            if key in by_key and key not in seen:
                col = dict(by_key[key])
                col["label"] = label or col["label"]
                col["builtin"] = True
                if not col["fixed"]:
                    col["visible"] = bool(item.get("visible", col["visible"]))
                    if key in migrated_visible:
                        col["visible"] = migrated_visible[key]
                result.append(col)
                seen.add(key)
            elif (
                key not in seen
                and label
                and re.fullmatch(CUSTOM_FIELD_KEY_PATTERN, key)
            ):
                result.append(
                    {
                        "key": key,
                        "label": label,
                        "visible": bool(item.get("visible", True)),
                        "fixed": False,
                        "builtin": False,
                        "field_type": _clean_field_type(item.get("field_type")),
                    }
                )
                seen.add(key)
    for base in defaults:
        if base["key"] not in seen:
            result.append(dict(base))
    for col in result:
        if col.get("fixed"):
            col["visible"] = True
    if not any(col["visible"] for col in result):
        result[0]["visible"] = True
    return {"columns": result}


def _save_asset_columns(session: Session, columns: list[dict]) -> None:
    config = session.get(SystemConfig, ASSET_COLUMNS_KEY)
    value = json.dumps({"columns": columns}, ensure_ascii=False)
    if config is None:
        session.add(SystemConfig(key=ASSET_COLUMNS_KEY, value=value))
    else:
        config.value = value


def get_asset_columns(session: Session) -> dict:
    """读取专利案件列表字段配置；缺失或损坏时回退内置默认。"""
    ensure_defaults(session)
    config = session.get(SystemConfig, ASSET_COLUMNS_KEY)
    if config is None:
        return _normalize_asset_columns(None)
    try:
        stored = json.loads(config.value)
    except json.JSONDecodeError:
        return _normalize_asset_columns(None)
    return _normalize_asset_columns(stored)


def update_asset_columns(session: Session, payload: object) -> dict:
    """整体保存列表字段（内置列开关/排序/改名 + 自定义列增删改）。"""
    if not isinstance(payload, dict) or not isinstance(payload.get("columns"), list):
        raise SettingsError("列表字段配置格式不正确")
    raw_columns = payload["columns"]
    if len(raw_columns) > 80:
        raise SettingsError("列表字段过多，最多支持 80 列")
    defaults = {item["key"]: item for item in BUILTIN_ASSET_COLUMNS}
    cleaned: list[dict] = []
    seen_keys: set[str] = set()
    seen_labels: set[str] = set()
    custom_count = 0
    for index, item in enumerate(raw_columns):
        if not isinstance(item, dict):
            raise SettingsError(f"第 {index + 1} 个字段格式不正确")
        label = str(item.get("label") or "").strip()
        if not label:
            raise SettingsError(f"第 {index + 1} 个字段缺少显示名称")
        if len(label) > 32:
            raise SettingsError(f"字段名称「{label[:16]}…」过长，最多 32 个字")
        if label in seen_labels:
            raise SettingsError(f"字段名称「{label}」重复")
        seen_labels.add(label)
        key = str(item.get("key") or "").strip()
        if key in defaults:
            col = dict(defaults[key])
            col["label"] = label
            col["builtin"] = True
            if not col["fixed"]:
                col["visible"] = bool(item.get("visible", col["visible"]))
            cleaned.append(col)
            seen_keys.add(key)
        elif key and re.fullmatch(CUSTOM_FIELD_KEY_PATTERN, key):
            custom_count += 1
            if custom_count > MAX_CUSTOM_COLUMNS:
                raise SettingsError(f"自定义字段最多 {MAX_CUSTOM_COLUMNS} 个")
            cleaned.append(
                {
                    "key": key,
                    "label": label,
                    "visible": bool(item.get("visible", True)),
                    "fixed": False,
                    "builtin": False,
                    "field_type": _clean_field_type(item.get("field_type")),
                }
            )
            seen_keys.add(key)
        elif key == "" and item.get("builtin") is not True:
            custom_count += 1
            if custom_count > MAX_CUSTOM_COLUMNS:
                raise SettingsError(f"自定义字段最多 {MAX_CUSTOM_COLUMNS} 个")
            generated = custom_field_key(label)
            if generated in seen_keys:
                continue
            cleaned.append(
                {
                    "key": generated,
                    "label": label,
                    "visible": bool(item.get("visible", True)),
                    "fixed": False,
                    "builtin": False,
                    "field_type": _clean_field_type(item.get("field_type")),
                }
            )
            seen_keys.add(generated)
        else:
            raise SettingsError(f"字段「{label}」的标识无效")
    for key, base in defaults.items():
        if base["fixed"] and key not in seen_keys:
            cleaned.insert(0, dict(base))
            seen_keys.add(key)
    if not any(col["visible"] for col in cleaned):
        raise SettingsError("至少需要保留一个显示的列表字段")
    _save_asset_columns(session, cleaned)
    session.commit()
    return get_asset_columns(session)


def register_custom_columns(session: Session, labels: object) -> list[dict]:
    """导入 Excel 时自动登记新增列名，已存在的列名保持不变。"""
    if not isinstance(labels, (list, tuple, set)):
        return []
    normalized = []
    seen: set[str] = set()
    for raw in labels:
        label = " ".join(str(raw or "").strip().split())[:32]
        if label and label not in seen:
            normalized.append(label)
            seen.add(label)
    if not normalized:
        return []
    config = get_asset_columns(session)
    columns = list(config["columns"])
    known_keys = {col["key"] for col in columns}
    known_labels = {col["label"] for col in columns}
    added: list[dict] = []
    for label in normalized:
        key = custom_field_key(label)
        if key in known_keys or label in known_labels:
            continue
        col = {"key": key, "label": label, "visible": True, "fixed": False, "builtin": False, "field_type": "text"}
        columns.append(col)
        known_keys.add(key)
        known_labels.add(label)
        added.append(col)
    if added:
        _save_asset_columns(session, columns)
        session.commit()
    return added


def ensure_defaults(session: Session) -> None:
    """按分组补齐默认字典与默认年费规则（幂等）。

    逐组判断而非整表判断：老库已有类别/状态/阶段字典时，新增的公司与代理组别仍会被初始化。
    """
    existing_groups = set(session.scalars(select(DictOption.group).distinct()).all())
    for group, rows in DEFAULT_DICTS.items():
        if group in existing_groups:
            continue
        for order, (name, color, hint, parent) in enumerate(rows):
            session.add(
                DictOption(
                    group=group,
                    name=name,
                    color=color,
                    hint=hint,
                    parent_name=parent,
                    sort_order=order,
                    enabled=True,
                )
            )
    config = session.get(SystemConfig, ANNUAL_FEE_KEY)
    if config is None:
        session.add(
            SystemConfig(key=ANNUAL_FEE_KEY, value=json.dumps(DEFAULT_ANNUAL_FEE, ensure_ascii=False))
        )
    cleanup_config = session.get(SystemConfig, OVERDUE_CLEANUP_KEY)
    if cleanup_config is None:
        session.add(
            SystemConfig(
                key=OVERDUE_CLEANUP_KEY,
                value=json.dumps(DEFAULT_OVERDUE_CLEANUP, ensure_ascii=False),
            )
        )
    links_config = session.get(SystemConfig, USEFUL_LINKS_KEY)
    if links_config is None:
        session.add(
            SystemConfig(
                key=USEFUL_LINKS_KEY,
                value=json.dumps(DEFAULT_USEFUL_LINKS, ensure_ascii=False),
            )
        )
    policy_config = session.get(SystemConfig, WORKFLOW_POLICY_KEY)
    if policy_config is None:
        session.add(
            SystemConfig(
                key=WORKFLOW_POLICY_KEY,
                value=json.dumps(DEFAULT_WORKFLOW_POLICY, ensure_ascii=False),
            )
        )
    todo_rules_config = session.get(SystemConfig, TODO_RULES_KEY)
    if todo_rules_config is None:
        session.add(
            SystemConfig(
                key=TODO_RULES_KEY,
                value=json.dumps(DEFAULT_TODO_RULES, ensure_ascii=False),
            )
        )
    lifecycle_config = session.get(SystemConfig, LIFECYCLE_CHART_KEY)
    if lifecycle_config is None:
        session.add(
            SystemConfig(
                key=LIFECYCLE_CHART_KEY,
                value=json.dumps(DEFAULT_LIFECYCLE_CHART, ensure_ascii=False),
            )
        )
    columns_config = session.get(SystemConfig, ASSET_COLUMNS_KEY)
    if columns_config is None:
        session.add(
            SystemConfig(
                key=ASSET_COLUMNS_KEY,
                value=json.dumps(
                    {"columns": deepcopy(BUILTIN_ASSET_COLUMNS)}, ensure_ascii=False
                ),
            )
        )
    template_count = session.scalar(select(func.count()).select_from(WorkflowTemplate)) or 0
    if not template_count:
        for name, description, stages in DEFAULT_TEMPLATES:
            session.add(
                WorkflowTemplate(
                    name=name,
                    description=description,
                    stages=json.dumps(stages, ensure_ascii=False),
                )
            )
    session.commit()


def _usage_counts(session: Session, group: str) -> dict[str, int]:
    column = GROUP_COLUMN[group]
    rows = session.execute(select(column, func.count()).group_by(column)).all()
    return {value or "": count for value, count in rows}


def _dict_payload(session: Session, group: str) -> list[dict]:
    usage = _usage_counts(session, group)
    rows = session.scalars(
        select(DictOption)
        .where(DictOption.group == group)
        .order_by(DictOption.sort_order.asc(), DictOption.id.asc())
    ).all()
    return [
        {
            "id": row.id,
            "name": row.name,
            "color": row.color,
            "hint": row.hint,
            "parent_name": row.parent_name,
            "sort_order": index,
            "enabled": row.enabled,
            "usage_count": usage.get(row.name, 0),
        }
        for index, row in enumerate(rows)
    ]


def get_annual_fee_rule(session: Session) -> dict:
    ensure_defaults(session)
    config = session.get(SystemConfig, ANNUAL_FEE_KEY)
    if config is None:
        return dict(DEFAULT_ANNUAL_FEE)
    try:
        rule = json.loads(config.value)
    except json.JSONDecodeError:
        return dict(DEFAULT_ANNUAL_FEE)
    merged = dict(DEFAULT_ANNUAL_FEE)
    merged.update({key: rule[key] for key in DEFAULT_ANNUAL_FEE if key in rule})
    return merged


def update_annual_fee_rule(session: Session, rule: dict) -> dict:
    if rule["urgent_days"] >= rule["warning_days"]:
        raise SettingsError("紧急提醒天数必须小于提前预警天数")
    config = session.get(SystemConfig, ANNUAL_FEE_KEY)
    value = json.dumps(rule, ensure_ascii=False)
    if config is None:
        session.add(SystemConfig(key=ANNUAL_FEE_KEY, value=value))
    else:
        config.value = value
    session.commit()
    return get_annual_fee_rule(session)


def get_overdue_cleanup(session: Session) -> dict:
    """读取逾期自动清理规则；缺失或损坏时回退默认并逐键合并。"""
    ensure_defaults(session)
    config = session.get(SystemConfig, OVERDUE_CLEANUP_KEY)
    if config is None:
        return dict(DEFAULT_OVERDUE_CLEANUP)
    try:
        stored = json.loads(config.value)
    except json.JSONDecodeError:
        return dict(DEFAULT_OVERDUE_CLEANUP)
    if not isinstance(stored, dict):
        return dict(DEFAULT_OVERDUE_CLEANUP)
    merged = dict(DEFAULT_OVERDUE_CLEANUP)
    merged.update({key: stored[key] for key in DEFAULT_OVERDUE_CLEANUP if key in stored})
    return merged


def update_overdue_cleanup(session: Session, payload: dict) -> dict:
    """保存逾期自动清理规则，校验天数范围与至少一项清理范围。"""
    if not isinstance(payload, dict):
        raise SettingsError("清理规则格式不正确")
    try:
        days = int(payload.get("overdue_days", DEFAULT_OVERDUE_CLEANUP["overdue_days"]))
    except (TypeError, ValueError) as exc:
        raise SettingsError("逾期天数必须是 1 到 365 之间的整数") from exc
    if not 1 <= days <= 365:
        raise SettingsError("逾期天数必须是 1 到 365 之间的整数")
    cleaned = {
        "enabled": bool(payload.get("enabled", False)),
        "overdue_days": days,
        "include_deadlines": bool(payload.get("include_deadlines", True)),
        "include_todos": bool(payload.get("include_todos", True)),
    }
    if not cleaned["include_deadlines"] and not cleaned["include_todos"]:
        raise SettingsError("请至少选择清理期限或待办中的一项")
    value = json.dumps(cleaned, ensure_ascii=False)
    config = session.get(SystemConfig, OVERDUE_CLEANUP_KEY)
    if config is None:
        session.add(SystemConfig(key=OVERDUE_CLEANUP_KEY, value=value))
    else:
        config.value = value
    session.commit()
    return get_overdue_cleanup(session)


def overdue_cutoff(rule: dict, today: date | None = None) -> date:
    """计算清理临界日期：截止日期 <= 该日期即视为逾期达到设定天数。"""
    today = today or date.today()
    days = rule.get("overdue_days", DEFAULT_OVERDUE_CLEANUP["overdue_days"])
    try:
        days = max(1, min(365, int(days)))
    except (TypeError, ValueError):
        days = DEFAULT_OVERDUE_CLEANUP["overdue_days"]
    return today - timedelta(days=days)


def get_workflow_policy(session: Session) -> dict:
    """读取工作流与权限规则（缺失或损坏时回退默认值并补齐）。"""
    ensure_defaults(session)
    config = session.get(SystemConfig, WORKFLOW_POLICY_KEY)
    if config is None:
        return dict(DEFAULT_WORKFLOW_POLICY)
    try:
        stored = json.loads(config.value)
    except json.JSONDecodeError:
        return dict(DEFAULT_WORKFLOW_POLICY)
    policy = dict(DEFAULT_WORKFLOW_POLICY)
    policy.update({key: stored[key] for key in DEFAULT_WORKFLOW_POLICY if key in stored})
    merged_map = dict(DEFAULT_STAGE_STATUS_MAP)
    # 旧版仅配置了归档阶段映射，合并进新的全量阶段映射
    legacy_map = stored.get(LEGACY_CLOSE_MAP_KEY)
    if isinstance(legacy_map, dict):
        merged_map.update(legacy_map)
    if isinstance(policy.get("stage_status_map"), dict):
        merged_map.update(policy["stage_status_map"])
    policy["stage_status_map"] = merged_map
    if not isinstance(policy.get("admins"), list):
        policy["admins"] = []
    return policy


def resolve_legal_status(
    session: Session, stage: str, fallback: str = ""
) -> str:
    """按「阶段 -> 建议法律状态」映射给出建议值；未配置时沿用 fallback。

    法律状态与流程阶段已解耦：这里只提供推进时的默认值，允许单独修改。
    """
    policy = get_workflow_policy(session)
    mapped = (policy["stage_status_map"].get(stage) or "").strip()
    known = set(enabled_options(session, "legal_status"))
    if mapped and mapped in known:
        return mapped
    return fallback


def update_workflow_policy(session: Session, payload: dict) -> dict:
    admins = list(dict.fromkeys(item.strip() for item in payload.get("admins", []) if item.strip()))
    # 当前操作员只是默认操作身份，可以是任何成员；是否有权限由 admins 单独决定
    operator = (payload.get("current_operator") or "").strip()
    known_status = set(enabled_options(session, "legal_status"))
    status_map = payload.get("stage_status_map") or {}
    clean_map = {
        stage: str(status).strip()
        for stage, status in status_map.items()
        if str(stage).strip() and str(status).strip()
    }
    unknown = [status for status in clean_map.values() if status not in known_status]
    if unknown:
        raise SettingsError(f"法律状态「{'、'.join(unknown)}」不在法律状态字典中")
    policy = {
        "admins": admins,
        "current_operator": operator,
        "allow_back": bool(payload.get("allow_back", True)),
        "require_note": bool(payload.get("require_note", False)),
        "stage_status_map": clean_map,
    }
    config = session.get(SystemConfig, WORKFLOW_POLICY_KEY)
    value = json.dumps(policy, ensure_ascii=False)
    if config is None:
        session.add(SystemConfig(key=WORKFLOW_POLICY_KEY, value=value))
    else:
        config.value = value
    session.commit()
    return get_workflow_policy(session)


def is_admin(policy: dict, operator: str) -> bool:
    """管理员名单为空表示不限制；否则必须是名单内成员。"""
    admins = policy.get("admins") or []
    return not admins or operator.strip() in admins


# ---------------------------------------------------------------------------
# 常用工具与网站（概览页快捷入口）
# ---------------------------------------------------------------------------


def get_useful_links(session: Session) -> list[dict]:
    """读取概览页站点分组；配置缺失或损坏时回退内置默认并补齐。"""
    ensure_defaults(session)
    config = session.get(SystemConfig, USEFUL_LINKS_KEY)
    if config is None:
        return deepcopy(DEFAULT_USEFUL_LINKS)
    try:
        stored = json.loads(config.value)
    except json.JSONDecodeError:
        return deepcopy(DEFAULT_USEFUL_LINKS)
    if not isinstance(stored, list):
        return deepcopy(DEFAULT_USEFUL_LINKS)
    return stored


def update_useful_links(session: Session, groups: list[dict]) -> list[dict]:
    """整体保存分组与站点；校验名称、网址协议与分组内重复。"""
    cleaned: list[dict] = []
    seen_titles: set[str] = set()
    for index, group in enumerate(groups):
        if not isinstance(group, dict):
            raise SettingsError(f"第 {index + 1} 个分组格式不正确")
        title = str(group.get("title") or "").strip()
        if not title:
            raise SettingsError(f"第 {index + 1} 个分组缺少名称")
        if title in seen_titles:
            raise SettingsError(f"分组名称「{title}」重复")
        seen_titles.add(title)
        tone = str(group.get("tone") or "green").strip()
        if tone in USEFUL_LINK_TONES:
            pass
        elif re.fullmatch(r"#[0-9a-fA-F]{6}", tone):
            # 允许色盘「更多颜色」选择的自定义十六进制色
            tone = tone.lower()
        else:
            raise SettingsError(f"分组「{title}」的配色无效")
        links = group.get("links") or []
        if not isinstance(links, list):
            raise SettingsError(f"分组「{title}」的站点列表格式不正确")

        clean_links: list[dict] = []
        seen_names: set[str] = set()
        for link_index, link in enumerate(links):
            if not isinstance(link, dict):
                raise SettingsError(f"分组「{title}」第 {link_index + 1} 个站点格式不正确")
            name = str(link.get("name") or "").strip()
            if not name:
                raise SettingsError(f"分组「{title}」第 {link_index + 1} 个站点缺少名称")
            if name in seen_names:
                raise SettingsError(f"分组「{title}」内站点名称「{name}」重复")
            seen_names.add(name)
            url = str(link.get("url") or "").strip()
            parsed = urlparse(url)
            if parsed.scheme not in ("http", "https") or not parsed.netloc:
                raise SettingsError(f"站点「{name}」的网址无效，需以 http:// 或 https:// 开头")
            clean_links.append(
                {
                    "name": name,
                    "desc": str(link.get("desc") or "").strip(),
                    "url": url,
                }
            )

        cleaned.append(
            {
                "key": str(group.get("key") or "").strip() or f"group-{index + 1}",
                "title": title,
                "subtitle": str(group.get("subtitle") or "").strip(),
                "icon": str(group.get("icon") or "doc").strip() or "doc",
                "tone": tone,
                "links": clean_links,
            }
        )

    config = session.get(SystemConfig, USEFUL_LINKS_KEY)
    value = json.dumps(cleaned, ensure_ascii=False)
    if config is None:
        session.add(SystemConfig(key=USEFUL_LINKS_KEY, value=value))
    else:
        config.value = value
    session.commit()
    return get_useful_links(session)


def get_todo_rules(session: Session) -> dict:
    """读取待办规则配置；缺失或损坏时回退默认并按顶层键合并。"""
    ensure_defaults(session)
    config = session.get(SystemConfig, TODO_RULES_KEY)
    if config is None:
        return deepcopy(DEFAULT_TODO_RULES)
    try:
        stored = json.loads(config.value)
    except json.JSONDecodeError:
        return deepcopy(DEFAULT_TODO_RULES)
    if not isinstance(stored, dict):
        return deepcopy(DEFAULT_TODO_RULES)
    merged = deepcopy(DEFAULT_TODO_RULES)
    merged.update({key: stored[key] for key in DEFAULT_TODO_RULES if key in stored})
    return merged


def update_todo_rules(session: Session, payload: dict) -> dict:
    """整体保存待办规则配置，按默认结构清洗，保证引擎读取的键都存在。"""
    if not isinstance(payload, dict):
        raise SettingsError("规则配置格式不正确")
    cleaned: dict = deepcopy(DEFAULT_TODO_RULES)
    cleaned["enabled"] = bool(payload.get("enabled", True))
    try:
        cleaned["default_due_days"] = max(1, int(payload.get("default_due_days", 3)))
    except (ValueError, TypeError):
        raise SettingsError("默认内部天数必须是正整数")
    cleaned["require_all_checklist"] = bool(payload.get("require_all_checklist", True))
    cleaned["auto_back_stage_on_return"] = bool(payload.get("auto_back_stage_on_return", False))

    checklists = payload.get("checklists")
    if not isinstance(checklists, dict):
        raise SettingsError("复核要点配置格式不正确")
    cleaned["checklists"] = {
        str(key): [str(item).strip() for item in value if str(item).strip()]
        for key, value in checklists.items()
        if isinstance(value, list)
    }

    rules = payload.get("rules")
    if not isinstance(rules, list):
        raise SettingsError("规则列表格式不正确")
    valid_events = {
        "asset_created", "asset_updated", "stage_changed", "review_decided",
        "deadline_changed", "stage_closed",
    }
    clean_rules: list[dict] = []
    seen_keys: set[str] = set()
    for rule in rules:
        if not isinstance(rule, dict):
            continue
        key = str(rule.get("key") or "").strip()
        if not key or key in seen_keys:
            continue
        seen_keys.add(key)
        event = str(rule.get("event") or "").strip()
        if event not in valid_events:
            continue
        action = rule.get("action")
        if not isinstance(action, dict) or not str(action.get("type") or "").strip():
            continue
        conditions = rule.get("conditions")
        clean_rules.append(
            {
                "key": key,
                "name": str(rule.get("name") or key).strip(),
                "enabled": bool(rule.get("enabled", True)),
                "event": event,
                "conditions": conditions if isinstance(conditions, dict) else {},
                "action": action,
                "dedupe": str(rule.get("dedupe") or "").strip(),
            }
        )
    cleaned["rules"] = clean_rules

    config = session.get(SystemConfig, TODO_RULES_KEY)
    value = json.dumps(cleaned, ensure_ascii=False)
    if config is None:
        session.add(SystemConfig(key=TODO_RULES_KEY, value=value))
    else:
        config.value = value
    session.commit()
    return cleaned


def get_settings(session: Session) -> dict:
    ensure_defaults(session)
    return {
        "dicts": {group: _dict_payload(session, group) for group in DICT_GROUPS},
        "annual_fee": get_annual_fee_rule(session),
        "overdue_cleanup": get_overdue_cleanup(session),
        "templates": list_templates(session),
        "workflow_policy": get_workflow_policy(session),
        "useful_links": get_useful_links(session),
        "todo_rules": get_todo_rules(session),
        "lifecycle_chart": get_lifecycle_chart(session),
        "asset_columns": get_asset_columns(session),
        "lifecycle_date_rules": LIFECYCLE_DATE_RULES,
        "lifecycle_event_types": LIFECYCLE_EVENT_TYPES,
    }


def update_dict(session: Session, group: str, items: list[dict]) -> dict:
    if group not in DICT_GROUPS:
        raise SettingsError(f"未知的字典分组：{group}")

    names = [item["name"].strip() for item in items]
    if any(not name for name in names):
        raise SettingsError("选项名称不能为空")
    if len(set(names)) != len(names):
        raise SettingsError("同一分组内存在重复名称")

    # 二级公司必须挂到已有的一级公司下（名称以已保存的公司字典为准）
    parents = (
        [(item.get("parent_name") or "").strip() for item in items]
        if group == "center"
        else []
    )
    if group == "center":
        if any(not parent for parent in parents):
            raise SettingsError("二级公司必须选择所属的一级公司")
        known_companies = set(
            session.scalars(select(DictOption.name).where(DictOption.group == "company")).all()
        )
        unknown = sorted({parent for parent in parents if parent not in known_companies})
        if unknown:
            raise SettingsError(f"所属一级公司「{'、'.join(unknown)}」不存在，请先添加公司")

    usage = _usage_counts(session, group)
    existing_rows = session.scalars(
        select(DictOption).where(DictOption.group == group)
    ).all()
    by_id = {row.id: row for row in existing_rows}
    keep_ids: set[int] = set()

    for order, item in enumerate(items):
        row = by_id.get(item["id"]) if item.get("id") else None
        name = item["name"].strip()
        parent = parents[order] if group == "center" else ""
        if row is None:
            session.add(
                DictOption(
                    group=group,
                    name=name,
                    color=item.get("color", "") or "",
                    hint=item.get("hint", "") or "",
                    parent_name=parent,
                    sort_order=order,
                    enabled=item.get("enabled", True),
                )
            )
            continue
        keep_ids.add(row.id)
        old_name = row.name
        if old_name != name:
            if group == "stage" and old_name in CLOSED_STAGES:
                raise SettingsError(f"「{old_name}」为系统保留的归档阶段，不能重命名")
            # 重命名级联：同步更新案件数据，避免台账出现脏值
            session.query(IpAsset).filter(GROUP_COLUMN[group] == old_name).update(
                {GROUP_COLUMN[group].key: name}, synchronize_session=False
            )
            if group == "company":
                # 一级公司改名：子公司挂着的老名称同步改掉，避免树形结构断链
                session.query(DictOption).filter(
                    DictOption.group == "center", DictOption.parent_name == old_name
                ).update({DictOption.parent_name: name}, synchronize_session=False)
            usage[name] = usage.pop(old_name, 0)
        row.name = name
        row.color = item.get("color", "") or ""
        row.hint = item.get("hint", "") or ""
        row.parent_name = parent
        row.sort_order = order
        row.enabled = item.get("enabled", True)
        if not row.enabled and usage.get(name, 0) > 0:
            raise SettingsError(f"「{name}」仍被 {usage[name]} 件案件引用，无法停用")

    # 删除：仅允许删除未被案件引用的选项
    for row in existing_rows:
        if row.id in keep_ids:
            continue
        if usage.get(row.name, 0) > 0:
            raise SettingsError(f"「{row.name}」仍被 {usage[row.name]} 件案件引用，无法删除")
        if group == "company":
            child_count = session.scalar(
                select(func.count())
                .select_from(DictOption)
                .where(DictOption.group == "center", DictOption.parent_name == row.name)
            ) or 0
            if child_count:
                raise SettingsError(
                    f"公司「{row.name}」下还有 {child_count} 个二级公司，请先删除或转移"
                )
        session.delete(row)

    session.commit()
    return _dict_payload(session, group)


def stage_names(session: Session, enabled_only: bool = True) -> list[str]:
    ensure_defaults(session)
    stmt = select(DictOption).where(DictOption.group == "stage")
    if enabled_only:
        stmt = stmt.where(DictOption.enabled.is_(True))
    rows = session.scalars(stmt.order_by(DictOption.sort_order.asc(), DictOption.id.asc())).all()
    return [row.name for row in rows]


def stage_hints(session: Session) -> dict[str, str]:
    ensure_defaults(session)
    rows = session.scalars(select(DictOption).where(DictOption.group == "stage")).all()
    return {row.name: row.hint for row in rows if row.hint}


def active_stages(session: Session) -> list[str]:
    """进行中阶段（排除归档阶段与草稿），驱动流程看板列。"""
    return [
        name
        for name in stage_names(session)
        if name not in CLOSED_STAGES and name != "草稿"
    ]


def closed_stages(session: Session) -> list[str]:
    """归档阶段（含停用阶段，不含草稿），用于流程汇总与生命周期统计。"""
    names = stage_names(session, enabled_only=False)
    active = set(active_stages(session))
    return [name for name in names if name not in active and name != "草稿"]


def flow_stages(session: Session) -> list[str]:
    """概览页案件流程漏斗：进行中阶段 + 已授权。"""
    names = stage_names(session)
    return [name for name in names if name not in ("草稿", "已驳回", "已失效")]


def upsert_dict_names(session: Session, group: str, names: list[str]) -> int:
    """把 names 里不在字典 group 中的值幂等补进去，enabled=True。返回本次新增条数。"""
    if group not in DICT_GROUPS:
        return 0
    clean = {n.strip() for n in names if n and str(n).strip()}
    if not clean:
        return 0
    if group == "center":
        # 导入表格常把一级公司名误填进「所属中心」，这类值不应变成二级公司字典项
        company_names = {
            name.strip()
            for name in session.scalars(
                select(DictOption.name).where(DictOption.group == "company")
            ).all()
            if name
        }
        company_names.update(
            name.strip()
            for (name,) in session.execute(
                select(IpAsset.company)
                .distinct()
                .where(IpAsset.company.isnot(None), IpAsset.company != "")
            ).all()
            if name
        )
        clean -= company_names
        if not clean:
            return 0
    existing = {
        row
        for row in session.scalars(
            select(DictOption.name).where(DictOption.group == group)
        ).all()
    }
    added = 0
    for name in clean - existing:
        session.add(
            DictOption(
                group=group,
                name=name,
                enabled=True,
                sort_order=len(existing) + added,
            )
        )
        added += 1
    if added:
        session.commit()
    return added


def sync_dicts_from_assets(session: Session, groups: tuple[str, ...]) -> dict[str, int]:
    """从 ip_assets 表 DISTINCT 读取各字段值，补进对应字典组。

    返回 {group: 本次新增条数} 字典。groups 中不是受控字典的会被跳过。
    """
    stats: dict[str, int] = {}
    for group in groups:
        column = GROUP_COLUMN.get(group)
        if column is None:
            continue
        names = [
            row.strip()
            for (row,) in session.execute(
                select(column).distinct().where(column.isnot(None), column != "")
            ).all()
            if row and str(row).strip()
        ]
        stats[group] = upsert_dict_names(session, group, names)
    return stats


def enabled_options(session: Session, group: str) -> list[str]:
    ensure_defaults(session)
    rows = session.scalars(
        select(DictOption)
        .where(DictOption.group == group, DictOption.enabled.is_(True))
        .order_by(DictOption.sort_order.asc(), DictOption.id.asc())
    ).all()
    return [row.name for row in rows]


def option_colors(session: Session, group: str) -> dict[str, str]:
    ensure_defaults(session)
    rows = session.scalars(select(DictOption).where(DictOption.group == group)).all()
    return {row.name: row.color for row in rows if row.color}


# ---------------------------------------------------------------------------
# 流程模板
# ---------------------------------------------------------------------------


def _template_usage(session: Session) -> dict[int, int]:
    rows = session.execute(
        select(IpAsset.template_id, func.count())
        .where(IpAsset.template_id.is_not(None))
        .group_by(IpAsset.template_id)
    ).all()
    return {template_id or 0: count for template_id, count in rows}


def _template_payload(session: Session, row: WorkflowTemplate, usage: dict[int, int]) -> dict:
    try:
        stages = json.loads(row.stages)
    except json.JSONDecodeError:
        stages = []
    return {
        "id": row.id,
        "name": row.name,
        "description": row.description,
        "stages": stages,
        "usage_count": usage.get(row.id, 0),
    }


def list_templates(session: Session) -> list[dict]:
    ensure_defaults(session)
    usage = _template_usage(session)
    rows = session.scalars(
        select(WorkflowTemplate).order_by(WorkflowTemplate.id.asc())
    ).all()
    return [_template_payload(session, row, usage) for row in rows]


def _validate_template(session: Session, stages: list[str]) -> None:
    known = set(stage_names(session, enabled_only=False))
    unknown = [stage for stage in stages if stage not in known]
    if unknown:
        raise SettingsError(f"阶段「{'、'.join(unknown)}」不在阶段字典中，请先在流程阶段中添加")
    if len(set(stages)) != len(stages):
        raise SettingsError("模板中的阶段不能重复")


def create_template(session: Session, name: str, description: str, stages: list[str]) -> dict:
    upsert_dict_names(session, "stage", stages)
    _validate_template(session, stages)
    row = WorkflowTemplate(
        name=name.strip(),
        description=description.strip(),
        stages=json.dumps(stages, ensure_ascii=False),
    )
    session.add(row)
    session.commit()
    return _template_payload(session, row, _template_usage(session))


def update_template(
    session: Session, template_id: int, name: str, description: str, stages: list[str]
) -> dict | None:
    row = session.get(WorkflowTemplate, template_id)
    if row is None:
        return None
    upsert_dict_names(session, "stage", stages)
    _validate_template(session, stages)
    row.name = name.strip()
    row.description = description.strip()
    row.stages = json.dumps(stages, ensure_ascii=False)
    session.commit()
    usage = _template_usage(session)
    return _template_payload(session, row, usage)


def delete_template(session: Session, template_id: int) -> bool:
    row = session.get(WorkflowTemplate, template_id)
    if row is None:
        return False
    usage = _template_usage(session)
    if usage.get(template_id, 0) > 0:
        raise SettingsError(f"模板「{row.name}」仍被 {usage[template_id]} 件案件使用，无法删除")
    session.delete(row)
    session.commit()
    return True


def template_stage_flow(session: Session, template_id: int | None, stage: str) -> list[dict] | None:
    """按模板生成详情页流程节点；无模板或模板为空时返回 None 走默认流程。"""
    if template_id is None:
        return None
    row = session.get(WorkflowTemplate, template_id)
    if row is None:
        return None
    try:
        stages = json.loads(row.stages)
    except json.JSONDecodeError:
        return None
    if not stages:
        return None
    hints = stage_hints(session)
    closed = all_done = stage in CLOSED_STAGES
    current = stages.index(stage) if stage in stages else None
    flow = []
    for index, name in enumerate(stages):
        if all_done:
            state = "已完成"
        elif current is None:
            state = "未开始"
        elif index < current:
            state = "已完成"
        elif index == current:
            state = "当前环节"
        else:
            state = "未开始"
        flow.append(
            {
                "index": f"{index + 1:02d}",
                "name": name,
                "hint": hints.get(name, ""),
                "state": state,
            }
        )
    if closed:
        for item in flow:
            item["state"] = "已完成"
    return flow
