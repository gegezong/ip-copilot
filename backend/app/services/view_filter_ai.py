"""把自然语言描述转换为表格筛选条件（agnes 模型优先，本地规则兜底）。"""

from __future__ import annotations

import json
import re
from datetime import date

from app.services import ai_service, ip_service, settings_service

FILTER_MODEL = "agnes-3.0-flash"
ALLOWED_OPS = {
    "contains",
    "not_contains",
    "eq",
    "neq",
    "gt",
    "lt",
    "empty",
    "not_empty",
}
NO_VALUE_OPS = {"empty", "not_empty"}
ALLOWED_FIELDS = set(ip_service.VIEW_FILTER_FIELDS) | {"__wf_stage"} | {
    # 费用管理页的本地字段（该页筛选在前端计算，同样走自然语言解析）
    "date",
    "department",
    "status",
    "patent",
    "original",
    "saved",
    "payable",
    "fee_type",
    "year",
    "remark",
}

def _is_allowed_field(value: str) -> bool:
    """内置白名单 + 动态登记的自定义字段键。"""
    return value in ALLOWED_FIELDS or bool(
        re.fullmatch(settings_service.CUSTOM_FIELD_KEY_PATTERN, value)
    )


# 用户口语里常用的字段简称，映射到对应字段（仅当该字段在当前页面可用时生效）
FIELD_ALIASES: dict[str, tuple[str, ...]] = {
    "stage": ("阶段",),
    "__wf_stage": ("阶段",),
    "legal_status": ("状态",),
    "ip_type": ("类型", "专利类型"),
    "department": ("部门",),
    "patent": ("专利号", "项目名"),
    "saved": ("节约费用", "节省费用", "节约"),
    "payable": ("实付", "实付金额", "应付", "应缴"),
    "fee_type": ("费用类型", "费用项目类型"),
    "original": ("原价", "价格"),
    "year": ("年份", "年度"),
    "date": ("缴费日", "缴费日期"),
    "filed_on": ("申请日", "申请日期"),
    "granted_on": ("授权日", "授权日期"),
    "rejected_on": ("驳回通知日期", "驳回日期"),
    "terminated_on": ("终止日期", "失效日期", "终止失效日期"),
    "due_on": ("截止日", "下一截止日期", "期限"),
    "name": ("名称",),
}

DATE_PRESET_LABELS = [
    ("last_30_days", ["过去30天", "近30天", "最近30天", "30天内", "过去三十天", "最近三十天"]),
    ("next_30_days", ["未来30天", "接下来30天", "未来三十天"]),
    ("last_7_days", ["过去7天", "近7天", "最近7天", "7天内", "过去七天", "最近七天"]),
    ("next_7_days", ["未来7天", "接下来7天", "未来七天"]),
    ("this_week", ["本周", "这周"]),
    ("last_week", ["上周"]),
    ("this_month", ["本月", "这个月"]),
    ("last_month", ["上月", "上个月"]),
]
DATE_PRESET_KEYS = {key for key, _ in DATE_PRESET_LABELS}

OP_WORDS: list[tuple[str, str]] = [
    ("不包含", "not_contains"),
    ("包含", "contains"),
    ("不等于", "neq"),
    ("不为空", "not_empty"),
    ("为空", "empty"),
    ("大于", "gt"),
    ("小于", "lt"),
    ("等于", "eq"),
    ("不是", "neq"),
    ("是", "eq"),
    ("为", "eq"),
]

FIELD_DEFINITION_SCHEMA = {
    "type": "array",
    "items": {
        "type": "object",
        "properties": {
            "value": {"type": "string"},
            "label": {"type": "string"},
            "kind": {"type": "string", "enum": ["text", "date"]},
            "options": {"type": "array", "items": {"type": "string"}},
        },
        "required": ["value", "label"],
    },
}


def _clean_fields(fields: list[dict]) -> list[dict]:
    out: list[dict] = []
    for f in fields or []:
        if not isinstance(f, dict):
            continue
        value = str(f.get("value") or "").strip()
        label = str(f.get("label") or value).strip()
        if not _is_allowed_field(value) or not label:
            continue
        options = [str(o).strip() for o in (f.get("options") or []) if str(o).strip()]
        out.append(
            {
                "value": value,
                "label": label,
                "kind": "date" if f.get("kind") == "date" else "text",
                "options": options[:30],
            }
        )
    return out


def _match_option(value: str, options: list[str]) -> str:
    text = value.strip().strip("\"'「」《》")
    if not text or not options:
        return text
    if text in options:
        return text
    lower = text.lower()
    for opt in options:
        if opt.lower() == lower:
            return opt
    for opt in options:
        if lower in opt.lower() or opt.lower() in lower:
            return opt
    return text


def _normalize_date_value(value: str) -> str:
    text = value.strip().strip("\"'「」")
    if text.startswith("preset:"):
        key = text[7:].strip()
        return f"preset:{key}" if key in DATE_PRESET_KEYS else ""
    if text.startswith("date:"):
        text = text[5:].strip()
    m = re.search(r"(\d{4})[-/年](\d{1,2})[-/月](\d{1,2})", text)
    if not m:
        return ""
    try:
        day = date(int(m.group(1)), int(m.group(2)), int(m.group(3))).isoformat()
    except ValueError:
        return ""
    return f"date:{day}"


def _sanitize(
    raw: dict, fields: list[dict], value_options: dict[str, list[str]]
) -> tuple[str, list[dict]]:
    field_map = {f["value"]: f for f in fields}
    logic = "or" if str(raw.get("logic") or "").strip().lower() in ("or", "任一", "any") else "and"
    conditions: list[dict] = []
    for item in raw.get("conditions") or []:
        if not isinstance(item, dict):
            continue
        field = str(item.get("field") or "").strip()
        if field not in field_map:
            by_label = next((f["value"] for f in fields if f["label"] == field), "")
            field = by_label
        if field not in field_map or not _is_allowed_field(field):
            continue
        definition = field_map[field]
        op = str(item.get("op") or "").strip().lower()
        if op not in ALLOWED_OPS:
            op = "eq" if definition["options"] or definition["kind"] == "date" else "contains"
        options = [str(o).strip() for o in (value_options.get(field) or definition["options"]) if str(o).strip()]
        if op in NO_VALUE_OPS:
            conditions.append({"field": field, "op": op, "value": ""})
            continue
        value = str(item.get("value") or "").strip()
        if definition["kind"] == "date":
            value = _normalize_date_value(value)
        elif options:
            value = _match_option(value, options)
        else:
            value = value.strip("\"'「」")
        if not value:
            continue
        conditions.append({"field": field, "op": op, "value": value[:120]})
        if len(conditions) >= 6:
            break
    return logic, conditions


def local_parse(
    text: str, fields: list[dict], value_options: dict[str, list[str]]
) -> dict:
    """本地规则解析：模型不可用或返回空结果时的可靠兜底。"""
    trimmed = text.strip().strip("\"'「」")
    field_map = {f["value"]: f for f in fields}
    ordered_fields = sorted(fields, key=lambda f: len(f["label"]), reverse=True)
    logic = "or" if re.search(r"或者|或|任一", trimmed) else "and"
    found: list[dict] = []
    seen: set[tuple[str, str, str]] = set()
    fields_seen: set[str] = set()

    def push(field: str, op: str, value: str) -> None:
        key = (field, op, value)
        if field in field_map and key not in seen:
            if op not in NO_VALUE_OPS and not value:
                return
            seen.add(key)
            fields_seen.add(field)
            found.append({"field": field, "op": op, "value": value})

    # 1. 日期预设 / 具体日期
    def pick_date_field(text: str) -> str:
        if "截止" in text and "due_on" in field_map:
            return "due_on"
        if "授权" in text and "granted_on" in field_map:
            return "granted_on"
        if "filed_on" in field_map:
            return "filed_on"
        if "date" in field_map:
            return "date"
        return ""

    for preset, phrases in DATE_PRESET_LABELS:
        hit = next((p for p in phrases if p in trimmed.replace(" ", "")), "")
        if not hit:
            continue
        date_field = pick_date_field(trimmed)
        if date_field:
            push(date_field, "eq", f"preset:{preset}")
        break

    day_match = re.search(r"(\d{4})[-/年](\d{1,2})[-/月](\d{1,2})", trimmed)
    if day_match and not any(c["value"].startswith("preset:") for c in found):
        try:
            day = date(
                int(day_match.group(1)), int(day_match.group(2)), int(day_match.group(3))
            ).isoformat()
            date_field = pick_date_field(trimmed)
            if date_field:
                push(date_field, "eq", f"date:{day}")
        except ValueError:
            pass

    def field_options(field: dict) -> list[str]:
        return [str(o) for o in (value_options.get(field["value"]) or field.get("options") or [])]

    def clean_tail(value: str) -> str:
        value = re.sub(r"^(并且|且|以及|或者|或)\s*", "", value.strip())
        return re.sub(r"\s*(并且|且|以及|或者|或|[，,;；。])+\s*$", "", value).strip("\"'「」")

    def label_hit(f: dict) -> tuple[int, str]:
        """返回 (位置, 命中词)；先匹配完整字段名，再尝试口语简称。"""
        idx = trimmed.find(f["label"])
        if idx >= 0:
            return idx, f["label"]
        for alias in FIELD_ALIASES.get(f["value"], ()):
            idx = trimmed.find(alias)
            if idx >= 0:
                return idx, alias
        return -1, ""

    # 2. 「字段 + 运算符 + 值」或「字段 = 值」，支持一句多条件
    for f in ordered_fields:
        idx, label = label_hit(f)
        if idx < 0 or f["value"] in fields_seen:
            continue
        body = trimmed[idx + len(label) :]
        # 截到下一个字段描述之前，避免多条件串在一起
        for other in ordered_fields:
            if other["label"] != label and other["label"] in body:
                body = body[: body.find(other["label"])]
        body = body.strip().lstrip("的").strip()
        eq = re.search(r"[=：:]", body)
        if eq:
            value = clean_tail(body[eq.end() :])
            if value:
                options = field_options(f)
                if options:
                    value = _match_option(value, options)
                push(f["value"], "eq", value)
            continue
        for word, op in OP_WORDS:
            if body.startswith(word):
                value = clean_tail(body[len(word) :].lstrip("的"))
                if op in NO_VALUE_OPS:
                    push(f["value"], op, "")
                elif value:
                    options = field_options(f)
                    if options:
                        value = _match_option(value, options)
                    push(f["value"], op, value)
                break
        else:
            value = clean_tail(body)
            if value:
                options = field_options(f)
                if options:
                    hit = _match_option(value, options)
                    if hit in options or hit != value:
                        push(f["value"], "eq", hit)
                        continue
                if f["kind"] != "date":
                    push(f["value"], "contains", value)

    # 3. 直接输入选项值，如「待缴费的专利年费」「实质审查的发明专利」
    #    同一句里跨字段命中多个选项值，各生成一条等于条件
    for f in ordered_fields:
        if f["value"] in fields_seen:
            continue
        options = field_options(f)
        hit = next((o for o in options if o and o in trimmed), "")
        if hit:
            push(f["value"], "eq", hit)

    # 4. 兜底：按案件名称包含
    if not found and "name" in field_map:
        push("name", "contains", trimmed[:120])

    return {"logic": logic, "conditions": found[:6]}


async def parse_query(
    text: str,
    fields: list[dict],
    value_options: dict[str, list[str]] | None = None,
) -> dict:
    """返回 {logic, conditions, mode, model}；agnes 模型优先，失败回退本地规则。"""
    clean_fields = _clean_fields(fields)
    options = {
        str(k): [str(o).strip() for o in (v or []) if str(o).strip()]
        for k, v in (value_options or {}).items()
        if _is_allowed_field(str(k))
    }
    if not clean_fields:
        clean_fields = [
            {"value": k, "label": str(ip_service.VIEW_FILTER_FIELDS[k]).split(".")[-1], "kind": "text", "options": []}
            for k in ("name", "case_no", "ip_type", "stage", "legal_status", "company", "owner", "filed_on", "granted_on", "due_on")
        ]

    catalog = [
        {
            "value": f["value"],
            "label": f["label"],
            "kind": f["kind"],
            "options": options.get(f["value"]) or f["options"],
        }
        for f in clean_fields
    ]
    system = (
        "你是多维表格的筛选条件解析器。把用户的中文自然语言转换为结构化筛选条件，只输出一个 JSON 对象，不要任何解释或 Markdown。\n"
        "可用字段（value 为字段名，label 为界面显示名，kind 为类型，options 为可选值）："
        + json.dumps(catalog, ensure_ascii=False)
        + "\n运算符仅可用：contains(包含)、not_contains(不包含)、eq(等于)、neq(不等于)、gt(大于)、lt(小于)、empty(为空)、not_empty(不为空)。\n"
        "日期字段(kind=date)的 value 必须是以下编码之一："
        "本周→preset:this_week、上周→preset:last_week、本月→preset:this_month、上月→preset:last_month、"
        "过去7天内→preset:last_7_days、未来7天内→preset:next_7_days、过去30天内→preset:last_30_days、未来30天内→preset:next_30_days，"
        "或具体日期 date:YYYY-MM-DD；运算符用 eq 或 neq。只要描述中出现「过去30天内 / 最近30天 / 30天内」就必须生成 preset:last_30_days 条件。\n"
        "有 options 的字段优先使用 options 中的原值；「所有/并且」用 and，「任一/或者」用 or。\n"
        '示例：「过去30天内申请的发明专利」→ {"logic":"and","conditions":[{"field":"filed_on","op":"eq","value":"preset:last_30_days"},{"field":"ip_type","op":"eq","value":"发明专利"}]}。\n'
        '输出格式：{"logic":"and","conditions":[{"field":"字段名","op":"运算符","value":"值"}]}；最多 5 条；无法识别则返回空 conditions。'
    )
    try:
        content = await ai_service.complete(
            [{"role": "system", "content": system}, {"role": "user", "content": text}],
            max_tokens=700,
            model=FILTER_MODEL,
        )
        cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", content.strip(), flags=re.I)
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start >= 0 and end > start:
            raw = json.loads(cleaned[start : end + 1])
            logic, conditions = _sanitize(raw, clean_fields, options)
            if conditions:
                return {
                    "logic": logic,
                    "conditions": conditions,
                    "mode": "大模型",
                    "model": FILTER_MODEL,
                }
    except Exception:
        pass

    result = local_parse(text, clean_fields, options)
    return {**result, "mode": "本地规则", "model": "本地规则"}
