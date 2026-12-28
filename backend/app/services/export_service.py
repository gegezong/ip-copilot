"""专利案件导出：按所选字段打包 ZIP（Excel 数据表 + 原生图表 + PNG 图片 + HTML 可视化报告）。"""

import html as _html_mod
import io
import json
import re
import zipfile
from collections import Counter
from datetime import date, datetime
from pathlib import Path
from urllib.parse import quote

from openpyxl import Workbook
from openpyxl.chart import BarChart, LineChart, PieChart, Reference
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from app.core.config import settings
from app.services import ip_service

THEME = {
    "primary": "2E5B45",
    "type": ["#2F5D9E", "#2B7F74", "#A7722F", "#7A4FA0", "#A9B3A4", "#5B8DB8", "#C78F5C"],
}

# 导出字段目录：key -> (表头, 取值函数)
FIELD_CATALOG: dict[str, tuple[str, object]] = {
    "case_no": ("案件编号", lambda r: r["case_no"]),
    "name": ("专利名称", lambda r: r["name"]),
    "ip_type": ("申请类型", lambda r: r["ip_type"]),
    "inventors": ("发明人", lambda r: r["inventors"] or r["first_inventor"] or ""),
    "stage": ("案件阶段", lambda r: r["stage"]),
    "legal_status": ("法律状态", lambda r: r["legal_status"]),
    "company": ("公司", lambda r: r["company"]),
    "center": ("申请中心", lambda r: r["center"]),
    "agency": ("代理公司", lambda r: r["agency"]),
    "owner": ("负责人", lambda r: r["owner"]),
    "filed_on": ("申请日", lambda r: _fmt_date(r["filed_on"])),
    "granted_on": ("授权日", lambda r: _fmt_date(r["granted_on"])),
    "rejected_on": ("驳回通知日期", lambda r: _fmt_date(r.get("rejected_on"))),
    "terminated_on": ("终止 / 失效日期", lambda r: _fmt_date(r.get("terminated_on"))),
    "application_no": ("申请号", lambda r: r["application_no"]),
    "grant_no": ("授权号", lambda r: r["grant_no"]),
    "fee_amount": ("年费金额（元）", lambda r: round(float(r["fee_amount"] or 0), 2)),
    "fee_status": ("年费状态", lambda r: r["fee_status"]),
    "due_on": ("下一截止日期", lambda r: _fmt_date(r["due_on"])),
    "pledge_status": ("是否质押", lambda r: r["pledge_status"]),
    "rd_code": ("RD编号", lambda r: r["rd_code"]),
    "note": ("备注", lambda r: r["note"]),
    "document_count": ("文件数", lambda r: r["document_count"]),
}


def _fmt_date(value) -> str:
    if value in (None, ""):
        return ""
    if isinstance(value, date):
        return value.isoformat()
    return str(value)[:10]


def _catalog(session) -> dict[str, tuple[str, object]]:
    """内置字段目录 + 系统设置中登记的自定义列表字段。"""
    from app.services import settings_service

    catalog = dict(FIELD_CATALOG)
    try:
        columns = settings_service.get_asset_columns(session)["columns"]
    except Exception:  # noqa: BLE001 - 配置损坏时仍可导出内置字段
        return catalog
    for col in columns:
        key = col.get("key") or ""
        label = col.get("label") or ""
        if key.startswith("cf_") and label:
            catalog[key] = (
                label,
                lambda r, k=key: (r.get("custom_fields") or {}).get(k, ""),
            )
    return catalog


def _resolve_fields(fields: list[str], catalog: dict[str, tuple[str, object]]) -> list[str]:
    """校验并保序返回字段；为空或全部非法时回退为目录全量。"""
    valid = [key for key in fields if key in catalog]
    return valid or list(catalog)


def _collect_rows(session, payload) -> list[dict]:
    result = ip_service.list_assets(
        session,
        search=payload.search or "",
        stage=payload.stage or "",
        ip_type=payload.ip_type or "",
        company=payload.company or "",
        center=payload.center or "",
        owner=payload.owner or "",
        agency=payload.agency or "",
        legal_status=payload.legal_status or "",
        date_field=payload.date_field or "",
        date_from=payload.date_from,
        date_to=payload.date_to,
        page=1,
        page_size=100000,
    )
    return result["items"]


def _build_stats(rows: list[dict]) -> dict:
    """可视化统计始终基于导出的完整数据集，与勾选的字段无关。"""
    def dist(key: str) -> list[tuple[str, int]]:
        counter = Counter(str(r.get(key) or "未填写") for r in rows)
        return counter.most_common(20)

    years = Counter()
    for row in rows:
        text_year = _fmt_date(row.get("filed_on"))[:4]
        if text_year.isdigit():
            years[text_year] += 1

    # 智能切换：如果筛选结果中达利公司占比过半（≥50%），自动追加中心分布
    companies = Counter(str(r.get("company") or "未填写") for r in rows)
    dali_count = companies.get("达利", 0)
    total = len(rows)
    center_dist: list[tuple[str, int]] | None = None
    if total > 0 and dali_count / total >= 0.5:
        center_dist = Counter(str(r.get("center") or "未分配") for r in rows).most_common(20)

    stats = {
        "type": dist("ip_type"),
        "stage": dist("stage"),
        "company": dist("company"),
        "year": sorted(years.items()),
    }
    if center_dist is not None:
        stats["center"] = center_dist
        stats["center_total"] = total
    return stats


def _header_style(cell) -> None:
    cell.font = Font(name="微软雅黑", size=10, bold=True, color="FFFFFF")
    cell.fill = PatternFill("solid", fgColor=THEME["primary"])
    cell.alignment = Alignment(horizontal="center", vertical="center")


def _build_xlsx(
    rows: list[dict],
    fields: list[str],
    stats: dict,
    catalog: dict[str, tuple[str, object]] | None = None,
) -> bytes:
    catalog = catalog or FIELD_CATALOG
    wb = Workbook()
    ws = wb.active
    ws.title = "案件数据"

    for col, key in enumerate(fields, start=1):
        label = catalog[key][0]
        cell = ws.cell(row=1, column=col, value=label)
        _header_style(cell)
        width = max(12, min(30, len(label) * 2 + 6))
        if key in ("name", "inventors", "note", "application_no"):
            width = 32
        ws.column_dimensions[get_column_letter(col)].width = width
    ws.freeze_panes = "A2"
    ws.row_dimensions[1].height = 22

    for r_idx, row in enumerate(rows, start=2):
        for c_idx, key in enumerate(fields, start=1):
            value = catalog[key][1](row)
            cell = ws.cell(row=r_idx, column=c_idx, value=value if value != "" else None)
            cell.font = Font(name="微软雅黑", size=10)
            if key == "fee_amount":
                cell.number_format = "#,##0.00"

    # 局部导出（stats 为 None）仅输出数据表，不含可视化图表页
    if stats is None:
        buffer = io.BytesIO()
        wb.save(buffer)
        return buffer.getvalue()

    # 可视化图表页：左侧写统计表，右侧放原生 Excel 图表
    ws2 = wb.create_sheet("可视化图表")
    thin_title = Font(name="微软雅黑", size=11, bold=True, color=THEME["primary"])
    anchor_cols = ["A", "B"]

    def write_table(start_row: int, title: str, dist: list[tuple[str, int]]) -> int:
        ws2.cell(row=start_row, column=1, value=title).font = thin_title
        head = start_row + 1
        ws2.cell(row=head, column=1, value="分类").font = Font(bold=True, size=10)
        ws2.cell(row=head, column=2, value="数量").font = Font(bold=True, size=10)
        for i, (name, count) in enumerate(dist, start=1):
            ws2.cell(row=head + i, column=1, value=name).font = Font(size=10)
            ws2.cell(row=head + i, column=2, value=count).font = Font(size=10)
        return head, len(dist)

    charts = []
    # 与 HTML 报告保持同一口径：达利占比过半时用申请中心分布替换公司分布
    company_title = "达利 · 申请中心分布" if stats.get("center") else "公司分布"
    company_key = "center" if stats.get("center") else "company"
    spec = [
        ("申请类型分布", "type", "pie"),
        (company_title, company_key, "bar"),
        ("案件阶段分布", "stage", "bar"),
        ("申请年度趋势", "year", "line"),
    ]
    row_cursor = 1
    for title, stat_key, kind in spec:
        dist = stats[stat_key]
        if not dist:
            continue
        head, size = write_table(row_cursor, title, dist)
        data_ref = Reference(ws2, min_col=2, min_row=head, max_row=head + size)
        cat_ref = Reference(ws2, min_col=1, min_row=head + 1, max_row=head + size)
        if kind == "pie":
            chart = PieChart()
        elif kind == "line":
            chart = LineChart()
        else:
            chart = BarChart()
            chart.type = "col"
        chart.title = title
        chart.style = 10 if kind != "pie" else 26
        chart.height, chart.width = 7.5, 12
        chart.add_data(data_ref, titles_from_data=True)
        chart.set_categories(cat_ref)
        charts.append((chart, len(charts)))
        row_cursor = head + size + 2

    positions = ["D2", "D18", "P2", "P18"]
    for chart, index in charts:
        ws2.add_chart(chart, positions[index % len(positions)])

    buffer = io.BytesIO()
    wb.save(buffer)
    return buffer.getvalue()


def _build_pngs(rows: list[dict], stats: dict) -> list[tuple[str, bytes]]:
    """matplotlib 未安装时跳过图片，不影响 Excel 与 HTML 报告。"""
    try:
        import matplotlib

        matplotlib.use("Agg")
        import matplotlib.pyplot as plt

        plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "sans-serif"]
        plt.rcParams["axes.unicode_minus"] = False
    except Exception:
        return []

    ink, muted, grid = "#1D211E", "#8B9388", "#E3E8DE"
    palette = (THEME["type"] * 4)[:7]
    images: list[tuple[str, bytes]] = []

    def new_fig(width=7.4, height=4.6):
        fig, ax = plt.subplots(figsize=(width, height), dpi=160)
        fig.patch.set_facecolor("white")
        ax.set_facecolor("white")
        for side in ("top", "right"):
            ax.spines[side].set_visible(False)
        for side in ("left", "bottom"):
            ax.spines[side].set_color(grid)
        ax.grid(axis="y", color=grid, linewidth=0.9, linestyle=(0, (4, 4)))
        ax.set_axisbelow(True)
        ax.tick_params(colors=muted, labelsize=10, length=0)
        ax.set_title("", loc="left")
        return fig, ax

    def finish(fig, title, filename):
        ax = fig.axes[0]
        ax.set_title(title, loc="left", fontsize=13, fontweight="bold", color=ink, pad=14)
        fig.tight_layout(pad=0.9)
        buffer = io.BytesIO()
        fig.savefig(buffer, format="png", pad_inches=0.15, facecolor="white")
        plt.close(fig)
        images.append((f"{title}.png", buffer.getvalue()))
        _ = filename

    def render_pie(title, labels, values):
        fig, ax = plt.subplots(figsize=(7.4, 4.6))
        colors = palette[: len(labels)]
        wedges, _ = ax.pie(
            values, colors=colors, startangle=90, counterclock=False,
            wedgeprops=dict(width=0.42, edgecolor="white", linewidth=2.5),
        )
        total = sum(values)
        ax.text(0, 0.10, str(total), ha="center", va="center",
                fontsize=22, fontweight="bold", color=ink)
        ax.text(0, -0.14, "案件总数", ha="center", va="center", fontsize=10, color=muted)
        legend_labels = [f"{name}  {value} 件 · {value / total:.0%}" for name, value in zip(labels, values)]
        ax.legend(wedges, legend_labels, loc="center left", bbox_to_anchor=(1.02, 0.5),
                  frameon=False, fontsize=10, labelcolor="#4C554D", handlelength=1.0, handleheight=1.0)
        finish(fig, title, "pie")

    def render_bar(title, labels, values, per_bar_color=False):
        fig, ax = new_fig()
        colors = palette[: len(labels)] if per_bar_color else ["#2E5B45"] * len(labels)
        bars = ax.bar(labels, values, color=colors, width=0.52, zorder=3)
        for bar, value in zip(bars, values):
            ax.text(bar.get_x() + bar.get_width() / 2, value, str(value),
                    ha="center", va="bottom", fontsize=10, fontweight="bold", color="#2E5B45")
        ax.set_ylim(0, max(values) * 1.2)
        if max(len(label) for label in labels) > 4:
            plt.setp(ax.get_xticklabels(), rotation=15, ha="right")
        finish(fig, title, "bar")

    def render_line(title, labels, values):
        fig, ax = new_fig()
        xs = list(range(len(labels)))
        ax.plot(xs, values, color="#2F5D9E", linewidth=2.6, zorder=3,
                marker="o", markersize=7, markerfacecolor="white",
                markeredgecolor="#2F5D9E", markeredgewidth=2.2)
        ax.fill_between(xs, values, color="#2F5D9E", alpha=0.08, zorder=2)
        for x, value in zip(xs, values):
            ax.annotate(str(value), (x, value), textcoords="offset points", xytext=(0, 9),
                        ha="center", fontsize=10, fontweight="bold", color="#2F5D9E")
        ax.set_xticks(xs)
        ax.set_xticklabels(labels)
        ax.set_ylim(0, max(values) * 1.25)
        finish(fig, title, "line")

    if stats["type"]:
        labels = [name for name, _ in stats["type"]]
        values = [count for _, count in stats["type"]]
        render_pie("申请类型分布", labels, values)
    if stats["stage"]:
        labels = [name for name, _ in stats["stage"]]
        values = [count for _, count in stats["stage"]]
        render_bar("案件阶段分布", labels, values, per_bar_color=True)
    if stats.get("center"):
        labels = [name for name, _ in stats["center"]]
        values = [count for _, count in stats["center"]]
        render_bar("达利 · 申请中心分布", labels, values)
    elif stats["company"]:
        labels = [name for name, _ in stats["company"]]
        values = [count for _, count in stats["company"]]
        render_bar("公司分布", labels, values)
    if stats["year"]:
        labels = [name for name, _ in stats["year"]]
        values = [count for _, count in stats["year"]]
        render_line("申请年度趋势", labels, values)
    return images


_ECHARTS_PATH = Path(__file__).resolve().parents[3] / "frontend" / "node_modules" / "echarts" / "dist" / "echarts.min.js"


_ANALYSIS_SYSTEM = (
    "你是知识产权管理分析助手。基于给定的专利案件统计数据与明细，"
    "输出严格的 JSON（不要输出任何 JSON 以外的文字或代码块围栏），结构："
    '{"summary": "200字以内的核心总结", "insights": ["关键洞察3-6条"], '
    '"plan": ["来年推进建议与计划3-6条，每条含可执行动作"], '
    '"charts": [{"title": "图表标题", "type": "bar|pie|line", "data": [["分类", 数量]]}]}。'
    "默认规则：summary 概括案件总量、类型与公司分布、推进重心；insights 指出集中度、"
    "风险（逾期、质押、年费状态）、结构失衡；plan 给出来年申请布局、续费管理、流程与资源方面的可执行建议。"
    "charts 仅在用户自定义要求明确需要新图表时添加（至多 3 个，每个 data 至多 12 项，数量为整数）。"
)


def _normalize_analysis(raw: dict) -> dict | None:
    """把大模型返回结果收敛为稳定结构，避免脏数据导致导出或报告渲染失败。"""

    def as_text(value) -> str:
        return str(value).strip() if value is not None else ""

    def as_list(value, limit: int) -> list[str]:
        if not isinstance(value, list):
            return []
        items: list[str] = []
        for item in value:
            if item is None:
                continue
            text = str(item).strip()
            if text:
                items.append(text)
            if len(items) >= limit:
                break
        return items

    def as_charts(value) -> list[dict]:
        if not isinstance(value, list):
            return []
        charts: list[dict] = []
        for item in value:
            if not isinstance(item, dict):
                continue
            points: list[list] = []
            data = item.get("data")
            if isinstance(data, list):
                for pair in data:
                    if not isinstance(pair, (list, tuple)) or len(pair) != 2:
                        continue
                    try:
                        number = int(float(pair[1]))
                    except (TypeError, ValueError):
                        continue
                    points.append([str(pair[0]), number])
            if not points:
                continue
            kind = item.get("type")
            charts.append(
                {
                    "title": as_text(item.get("title")) or "自定义图表",
                    "type": kind if kind in ("bar", "pie", "line") else "bar",
                    "data": points[:12],
                }
            )
            if len(charts) >= 3:
                break
        return charts

    result = {
        "summary": as_text(raw.get("summary")),
        "insights": as_list(raw.get("insights"), 8),
        "plan": as_list(raw.get("plan"), 8),
        "charts": as_charts(raw.get("charts")),
    }
    # 模型未产出任何有效内容时视为失败，交由调用方降级处理
    if not (result["summary"] or result["insights"] or result["plan"] or result["charts"]):
        return None
    return result


def _local_analysis(stats: dict, reason: str = "") -> dict:
    """所有大模型均不可用时的本地规则兜底：基于全量统计生成同样结构的分析报告。"""
    def top(key: str, limit: int = 3) -> list[tuple[str, int]]:
        items = stats.get(key) or []
        if not isinstance(items, list):
            return []
        return [(str(name), int(count)) for name, count in items[:limit]]

    total = sum(count for _, count in top("stage", 20))

    insights: list[str] = []
    if top("stage"):
        insights.append(
            "案件阶段分布：" + "、".join(f"{name} {count} 件" for name, count in top("stage"))
        )
    if top("type"):
        insights.append(
            "申请类型分布：" + "、".join(f"{name} {count} 件" for name, count in top("type"))
        )
    if top("company"):
        insights.append(
            "主要申请主体：" + "、".join(f"{name} {count} 件" for name, count in top("company"))
        )
    if not insights:
        insights.append("当前筛选范围内暂无案件数据可供分析。")

    plan: list[str] = []
    in_progress = dict(stats.get("stage") or []).get("撰写中", 0) + dict(
        stats.get("stage") or []
    ).get("审核中", 0)
    if in_progress:
        plan.append(f"优先跟进撰写中与审核中的 {in_progress} 件案件，确保按期提交与答复。")
    if top("company", 1):
        plan.append(f"重点关注占比最高的「{top('company', 1)[0][0]}」主体案件进展与费用节点。")
    plan.append("定期核对法律状态与官方期限，避免临期遗漏。")

    summary = (
        f"本次导出共 {total} 件案件。"
        + ("；".join(insights[:2]) if insights else "")
    )
    charts = []
    for key, title in (("stage", "案件阶段分布"), ("type", "申请类型分布")):
        items = top(key, 8)
        if items:
            charts.append({"title": title, "type": "bar", "data": [[k, v] for k, v in items]})
    return {
        "summary": summary,
        "insights": insights,
        "plan": plan,
        "charts": charts,
        "model": "本地规则",
        "reason": reason,
    }


async def generate_analysis(session, payload) -> dict | None:
    """调用大模型生成导出分析；主模型失败自动切换备选，全部失败时用本地规则兜底。"""
    custom = (payload.ai_prompt or "").strip()
    rows = _collect_rows(session, payload)
    stats = _build_stats(rows)
    digest = [
        {
            "name": row.get("name"),
            "ip_type": row.get("ip_type"),
            "company": row.get("company"),
            "center": row.get("center"),
            "stage": row.get("stage"),
            "legal_status": row.get("legal_status"),
            "owner": row.get("owner"),
            "agency": row.get("agency"),
            "filed_on": _fmt_date(row.get("filed_on")),
            "fee_status": row.get("fee_status"),
        }
        for row in rows
    ]
    # 明细瘦身：思考模型面对大输入会长时间思考，统计已是全量口径，
    # 明细仅保留代表性案件（进行中 > 已授权 > 其他，至多 50 条）以控制输入规模
    _stage_priority = {
        "撰写中": 0, "审核中": 0, "待提交": 0, "提交跟进": 0, "已受理": 0, "待答复": 0, "已授权": 1,
    }
    digest.sort(key=lambda item: _stage_priority.get(item.get("stage"), 2))
    digest = digest[:50]
    user_text = (
        "案件统计：\n"
        + json.dumps(stats, ensure_ascii=False)
        + "\n\n案件明细（精简字段，仅为代表性案件，统计数字为全量口径）：\n"
        + json.dumps(digest, ensure_ascii=False)
    )
    if custom:
        user_text += f"\n\n用户自定义分析要求（追加到默认规则之上）：\n{custom}"

    from app.services import ai_service

    reason = ""
    try:
        content, spec = await ai_service.complete_with_fallback(
            [
                {"role": "system", "content": _ANALYSIS_SYSTEM},
                {"role": "user", "content": user_text},
            ]
        )
        cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", content.strip(), flags=re.I)
        analysis = json.loads(cleaned)
        normalized = _normalize_analysis(analysis) if isinstance(analysis, dict) else None
        if normalized:
            normalized["model"] = spec.model
            return normalized
        reason = "模型返回内容无法解析为分析报告"
    except Exception as exc:
        reason = exc.detail if hasattr(exc, "detail") else str(exc)

    import logging

    logging.getLogger("uvicorn.error").warning(
        "AI 导出分析全部大模型不可用，改用本地规则兜底：%s", reason
    )
    return _local_analysis(stats, reason)


def _ai_section_html(analysis: dict) -> str:
    esc = _html_mod.escape
    insights = "".join(f"<li>{esc(str(item))}</li>" for item in (analysis.get("insights") or []))
    plan = "".join(f"<li>{esc(str(item))}</li>" for item in (analysis.get("plan") or []))
    model = str(analysis.get("model") or "")
    local = model == "本地规则"
    title = "数据分析报告（本地规则）" if local else "AI 分析报告"
    source = (
        f'本地统计生成（大模型暂不可用：{esc(str(analysis.get("reason") or ""))}）'
        if local
        else f"由 {esc(model)} 生成"
    )
    return (
        f'<div class="ai-card"><h2>{title}</h2>'
        f'<p class="ai-meta">{source}</p>'
        f'<p class="ai-summary">{esc(analysis.get("summary") or "")}</p>'
        '<div class="ai-cols">'
        f'<div class="ai-col"><h3>关键洞察</h3><ul>{insights}</ul></div>'
        f'<div class="ai-col"><h3>来年推进建议</h3><ul>{plan}</ul></div>'
        "</div>"
        '<div class="grid" id="ai-charts"></div>'
        "</div>"
    )


def _build_analysis_md(analysis: dict, custom_prompt: str) -> str:
    model = str(analysis.get("model") or "")
    title = "专利案件数据分析报告（本地规则）" if model == "本地规则" else "专利案件 AI 分析报告"
    lines = ["# " + title, "", f"生成时间：{date.today().isoformat()}", ""]
    if model:
        lines += [f"生成模型：{model}", ""]
    if custom_prompt:
        lines += [f"自定义分析要求：{custom_prompt}", ""]
    lines += ["## 核心总结", "", analysis.get("summary") or "", ""]
    if analysis.get("insights"):
        lines += ["## 关键洞察", ""] + [f"- {item}" for item in analysis["insights"]] + [""]
    if analysis.get("plan"):
        lines += ["## 来年推进建议与计划", ""] + [f"- {item}" for item in analysis["plan"]] + [""]
    if analysis.get("charts"):
        lines += ["## 自定义可视化", ""]
        for chart in analysis["charts"]:
            lines += [f"### {chart.get('title')}"]
            lines += [f"- {name}：{value}" for name, value in chart.get("data", [])]
            lines.append("")
    return "\n".join(lines)


def _echarts_script() -> str:
    try:
        source = _ECHARTS_PATH.read_text(encoding="utf-8")
        return f"<script>{source}</script>"
    except OSError:
        return '<script src="https://cdn.jsdelivr.net/npm/echarts@5.5.0/dist/echarts.min.js"></script>'


_HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>专利案件可视化报告</title>
__ECHARTS__
<style>
  * { margin: 0; padding: 0; box-sizing: border-box; }
  body { background: #f4f6f1; color: #1d211e; font-family: "Microsoft YaHei", "PingFang SC", sans-serif; padding: 36px 32px; }
  .shell { max-width: 1280px; margin: 0 auto; background: #fff; border-radius: 18px;
           box-shadow: 0 10px 40px rgba(29, 33, 30, 0.08); overflow: hidden; }
  .head { background: linear-gradient(120deg, #2e5b45 0%, #3e7a5e 100%); color: #fff; padding: 30px 36px; }
  .head h1 { font-size: 22px; letter-spacing: 1px; }
  .head p { margin-top: 10px; font-size: 13px; opacity: 0.86; }
  .stats { display: flex; gap: 12px; flex-wrap: wrap; padding: 20px 36px; border-bottom: 1px solid #edf0e9; }
  .stat { min-width: 128px; background: #f6f8f3; border: 1px solid #edf0e9; border-radius: 12px; padding: 12px 16px; }
  .stat span { display: block; font-size: 12px; color: #8b9388; margin-bottom: 4px; }
  .stat b { font-size: 22px; color: #2e5b45; font-weight: 700; }
  .grid { display: grid; grid-template-columns: 1fr 1fr; gap: 18px; padding: 26px 36px 8px; }
  .ai-card { margin: 20px 36px 0; border: 1px solid #edf0e9; border-radius: 14px; padding: 18px 20px;
             background: linear-gradient(180deg, #f8faf5 0%, #ffffff 120px); }
  .ai-card h2 { font-size: 16px; color: #2e5b45; margin-bottom: 10px; }
  .ai-meta { font-size: 12px; color: #7c857d; margin-bottom: 10px; }
  .ai-summary { font-size: 13.5px; line-height: 1.8; color: #333a34; margin-bottom: 14px;
                padding: 12px 14px; background: #eef4ea; border-radius: 10px; }
  .ai-cols { display: grid; grid-template-columns: 1fr 1fr; gap: 16px; }
  .ai-col h3 { font-size: 14px; color: #4c554d; margin-bottom: 8px; }
  .ai-col ul { padding-left: 18px; font-size: 13px; line-height: 1.75; color: #333a34; }
  .ai-col li { margin-bottom: 6px; }
  .ai-card .grid { padding: 0; margin-top: 16px; }
  .chart-card { border: 1px solid #edf0e9; border-radius: 14px; padding: 14px 16px 6px; background: #fff; }
  .chart-card h3 { font-size: 14px; color: #2e5b45; margin-bottom: 6px; }
  .center-total { font-size: 12px; color: #8B5E2B; margin-bottom: 4px; }
  .center-total strong { font-weight: 700; color: #C8863A; }
  .chart { height: 300px; }
  .data-card { margin: 20px 36px 30px; border: 1px solid #edf0e9; border-radius: 14px; padding: 18px 20px; }
  .data-card h2 { font-size: 16px; color: #2e5b45; margin-bottom: 14px; }
  .toolbar { display: flex; align-items: center; gap: 12px; flex-wrap: wrap; margin-bottom: 12px; }
  .toolbar input { flex: 0 0 280px; padding: 9px 14px; border-radius: 10px; border: 1px solid #d7ddd2;
                   font-size: 13px; outline: none; transition: border-color .15s; }
  .toolbar input:focus { border-color: #2e5b45; }
  .toolbar .meta { font-size: 12px; color: #8b9388; }
  .pager { margin-left: auto; display: flex; gap: 8px; align-items: center; font-size: 13px; color: #4c554d; }
  .pager button { border: 1px solid #d7ddd2; background: #fff; color: #2e5b45; border-radius: 8px;
                  padding: 6px 14px; cursor: pointer; font-size: 13px; }
  .pager button:disabled { opacity: 0.35; cursor: default; }
  .pager button:not(:disabled):hover { background: #eef2ea; }
  .table-wrap { overflow: auto; max-height: 620px; border: 1px solid #edf0e9; border-radius: 12px; }
  table { border-collapse: separate; border-spacing: 0; width: 100%; font-size: 12.5px; }
  thead th { position: sticky; top: 0; z-index: 2; background: #eef2ea; color: #2e5b45;
             padding: 9px 12px; text-align: left; white-space: nowrap; font-weight: 600; }
  tbody td { border-bottom: 1px solid #f1f3ec; padding: 8px 12px; white-space: nowrap;
             overflow: hidden; text-overflow: ellipsis; max-width: 200px; }
  tbody tr:hover td { background: #f8faf5; }
  .empty { text-align: center; color: #8b9388; padding: 36px 0 !important; }
</style>
</head>
<body>
  <div class="shell">
    <div class="head">
      <h1>专利案件可视化报告</h1>
      <p>共 __TOTAL__ 件案件 · 导出字段 __FIELDS_COUNT__ 项 · 生成时间 __STAMP__</p>
    </div>
    <div class="stats">
      <div class="stat"><span>案件总数</span><b>__TOTAL__</b></div>
      <div class="stat"><span>申请类型</span><b>__TYPE_COUNT__</b></div>
      <div class="stat"><span>公司</span><b>__COMPANY_COUNT__</b></div>
      <div class="stat"><span>案件阶段</span><b>__STAGE_COUNT__</b></div>
    </div>
    <div class="grid">
      <div class="chart-card"><h3>申请类型分布</h3><div id="chart-type" class="chart"></div></div>
      <div class="chart-card"><h3>申请年度趋势</h3><div id="chart-year" class="chart"></div></div>
      <div class="chart-card"><h3>案件阶段分布</h3><div id="chart-stage" class="chart"></div></div>
      <div class="chart-card company-card"><h3>公司分布</h3><div id="chart-company" class="chart"></div></div>
    </div>
    __AI_SECTION__
    <div class="data-card">
      <h2>导出数据明细</h2>
      <div class="toolbar">
        <input id="search" type="search" placeholder="搜索：编号 / 名称 / 发明人 / 负责人…" />
        <span class="meta" id="meta"></span>
        <div class="pager">
          <button id="prev">上一页</button>
          <span id="page-info"></span>
          <button id="next">下一页</button>
        </div>
      </div>
      <div class="table-wrap">
        <table>
          <thead><tr id="thead-row"></tr></thead>
          <tbody id="tbody"></tbody>
        </table>
      </div>
    </div>
  </div>
<script>
const DATA = __DATA__;
const PALETTE = __PALETTE__;
const PAGE_SIZE = 30;
const state = { page: 1, keyword: "" };

const AXIS = {
  axisLine: { lineStyle: { color: "#d7ddd2" } },
  axisTick: { show: false },
  axisLabel: { color: "#5a6258" },
  splitLine: { lineStyle: { color: "#f1f3ec", type: "dashed" } },
};

function mount(id, option) {
  const chart = echarts.init(document.getElementById(id));
  chart.setOption(option);
  window.addEventListener("resize", () => chart.resize());
}

function pairs(key) {
  return DATA[key].map(function (item) { return { name: item[0], value: item[1] }; });
}

if (DATA.type.length) {
  mount("chart-type", {
    color: PALETTE,
    tooltip: { trigger: "item", formatter: "{b}：{c} 件（{d}%）" },
    legend: { bottom: 0, icon: "circle", itemWidth: 9, textStyle: { color: "#4c554d", fontSize: 12 } },
    series: [{
      type: "pie", radius: ["46%", "70%"], center: ["50%", "42%"],
      itemStyle: { borderColor: "#fff", borderWidth: 2, borderRadius: 6 },
      label: { show: false },
      data: pairs("type"),
    }],
  });
}

if (DATA.year.length) {
  mount("chart-year", {
    tooltip: { trigger: "axis" },
    grid: { left: 44, right: 40, top: 34, bottom: 34 },
    xAxis: { type: "category", boundaryGap: false, data: DATA.year.map(function (d) { return d[0]; }), ...AXIS },
    yAxis: { type: "value", ...AXIS },
    series: [{
      type: "line", smooth: true, symbol: "circle", symbolSize: 8,
      data: DATA.year.map(function (d) { return d[1]; }),
      lineStyle: { width: 3, color: "#2F5D9E" },
      itemStyle: { color: "#2F5D9E", borderColor: "#fff", borderWidth: 2 },
      label: { show: true, position: "top", color: "#2F5D9E", fontWeight: 600 },
      areaStyle: {
        color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
          { offset: 0, color: "rgba(47, 93, 158, 0.20)" },
          { offset: 1, color: "rgba(47, 93, 158, 0.02)" },
        ]),
      },
    }],
  });
}

function barOption(key, colorTop, colorBottom) {
  return {
    tooltip: { trigger: "axis" },
    grid: { left: 44, right: 24, top: 34, bottom: 30 },
    xAxis: { type: "category", data: DATA[key].map(function (d) { return d[0]; }), ...AXIS },
    yAxis: { type: "value", ...AXIS },
    series: [{
      type: "bar", barWidth: 22,
      data: DATA[key].map(function (d) { return d[1]; }),
      itemStyle: {
        borderRadius: [6, 6, 0, 0],
        color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
          { offset: 0, color: colorTop }, { offset: 1, color: colorBottom },
        ]),
      },
      label: { show: true, position: "top", color: "#2e5b45", fontWeight: 600 },
    }],
  };
}

if (DATA.stage.length) mount("chart-stage", barOption("stage", "#4C8A6B", "#2E5B45"));
if (DATA.center && DATA.center.length) {
  // 达利导出场景：按代理中心分组 + 顶部总数 banner
  var companyCard = document.querySelector(".chart-card.company-card");
  if (companyCard) {
    var h3 = companyCard.querySelector("h3");
    if (h3) h3.textContent = "达利 · 申请中心分布";
    if (DATA.center_total) {
      var totalBanner = document.createElement("div");
      totalBanner.className = "center-total";
      totalBanner.innerHTML = "共 <strong>" + DATA.center_total + "</strong> 件（达利）";
      companyCard.appendChild(totalBanner);
    }
  }
  mount("chart-company", barOption("center", "#C8863A", "#8B5E2B"));
} else if (DATA.company.length) {
  mount("chart-company", barOption("company", "#5B8DB8", "#2F5D9E"));
}

// ---------- AI 自定义图表 ----------
if (DATA.ai_charts && DATA.ai_charts.length) {
  const aiWrap = document.getElementById("ai-charts");
  if (aiWrap) {
    DATA.ai_charts.forEach(function (spec, index) {
      const card = document.createElement("div");
      card.className = "chart-card";
      const title = document.createElement("h3");
      title.textContent = spec.title || "自定义图表 " + (index + 1);
      const box = document.createElement("div");
      box.className = "chart";
      card.appendChild(title);
      card.appendChild(box);
      aiWrap.appendChild(card);
      const points = (spec.data || []).map(function (d) { return d; });
      let option;
      if (spec.type === "pie") {
        option = {
          color: PALETTE,
          tooltip: { trigger: "item", formatter: "{b}：{c}" },
          legend: { bottom: 0, icon: "circle", itemWidth: 9, textStyle: { color: "#4c554d", fontSize: 12 } },
          series: [{ type: "pie", radius: ["44%", "68%"], center: ["50%", "42%"],
            itemStyle: { borderColor: "#fff", borderWidth: 2, borderRadius: 6 },
            label: { show: false },
            data: points.map(function (d) { return { name: d[0], value: d[1] }; }) }],
        };
      } else if (spec.type === "line") {
        option = {
          tooltip: { trigger: "axis" },
          grid: { left: 44, right: 24, top: 30, bottom: 34 },
          xAxis: { type: "category", data: points.map(function (d) { return d[0]; }), ...AXIS },
          yAxis: { type: "value", ...AXIS },
          series: [{ type: "line", smooth: true, symbol: "circle", symbolSize: 7,
            data: points.map(function (d) { return d[1]; }),
            itemStyle: { color: "#2F5D9E", borderColor: "#fff", borderWidth: 2 },
            lineStyle: { width: 3, color: "#2F5D9E" } }],
        };
      } else {
        option = {
          tooltip: { trigger: "axis" },
          grid: { left: 44, right: 24, top: 30, bottom: 34 },
          xAxis: { type: "category", data: points.map(function (d) { return d[0]; }), ...AXIS },
          yAxis: { type: "value", ...AXIS },
          series: [{ type: "bar", barWidth: 22, data: points.map(function (d) { return d[1]; }),
            itemStyle: { borderRadius: [6, 6, 0, 0], color: "#2E5B45" },
            label: { show: true, position: "top", color: "#2e5b45", fontWeight: 600 } }],
        };
      }
      const chart = echarts.init(box);
      chart.setOption(option);
      window.addEventListener("resize", function () { chart.resize(); });
    });
  }
}

// ---------- 明细表：搜索 + 分页（每页 30 条） ----------
const theadRow = document.getElementById("thead-row");
const tbody = document.getElementById("tbody");
const meta = document.getElementById("meta");
const pageInfo = document.getElementById("page-info");
const prevBtn = document.getElementById("prev");
const nextBtn = document.getElementById("next");
const searchInput = document.getElementById("search");

DATA.fields.forEach(function (label) {
  const th = document.createElement("th");
  th.textContent = label;
  theadRow.appendChild(th);
});

function filtered() {
  const keyword = state.keyword.trim().toLowerCase();
  if (!keyword) return DATA.rows;
  return DATA.rows.filter(function (row) {
    return row.some(function (cell) {
      return String(cell).toLowerCase().indexOf(keyword) !== -1;
    });
  });
}

function totalPages(list) {
  return Math.max(1, Math.ceil(list.length / PAGE_SIZE));
}

function renderTable() {
  const list = filtered();
  const pages = totalPages(list);
  if (state.page > pages) state.page = pages;
  const start = (state.page - 1) * PAGE_SIZE;
  const slice = list.slice(start, start + PAGE_SIZE);
  tbody.textContent = "";
  if (!slice.length) {
    const tr = document.createElement("tr");
    const td = document.createElement("td");
    td.colSpan = DATA.fields.length;
    td.className = "empty";
    td.textContent = "没有匹配的数据";
    tr.appendChild(td);
    tbody.appendChild(tr);
  } else {
    slice.forEach(function (row) {
      const tr = document.createElement("tr");
      row.forEach(function (cell) {
        const td = document.createElement("td");
        const text = String(cell);
        td.textContent = text;
        td.title = text;
        tr.appendChild(td);
      });
      tbody.appendChild(tr);
    });
  }
  meta.textContent = "共 " + list.length + " 条 · 每页 " + PAGE_SIZE + " 条";
  pageInfo.textContent = "第 " + state.page + " / " + pages + " 页";
  prevBtn.disabled = state.page <= 1;
  nextBtn.disabled = state.page >= pages;
}

searchInput.addEventListener("input", function () {
  state.keyword = searchInput.value;
  state.page = 1;
  renderTable();
});
prevBtn.addEventListener("click", function () { state.page -= 1; renderTable(); });
nextBtn.addEventListener("click", function () { state.page += 1; renderTable(); });
renderTable();
</script>
</body>
</html>
"""


def _build_html(
    rows: list[dict],
    fields: list[str],
    stats: dict,
    analysis: dict | None = None,
    catalog: dict[str, tuple[str, object]] | None = None,
) -> bytes:
    catalog = catalog or FIELD_CATALOG
    echarts_tag = _echarts_script()
    data = {
        "total": len(rows),
        "type": stats["type"],
        "stage": stats["stage"],
        "company": stats["company"],
        "year": stats["year"],
        "center": stats.get("center"),
        "center_total": stats.get("center_total"),
        "fields": [catalog[key][0] for key in fields],
        "rows": [[catalog[key][1](row) for key in fields] for row in rows],
        "ai_charts": (analysis.get("charts") or [])[:3] if analysis else [],
    }
    ai_section = _ai_section_html(analysis) if analysis else ""
    html = (
        _HTML_TEMPLATE
        .replace("__ECHARTS__", echarts_tag)
        .replace("__PALETTE__", json.dumps(THEME["type"], ensure_ascii=False))
        .replace("__DATA__", json.dumps(data, ensure_ascii=False))
        .replace("__STAMP__", date.today().isoformat())
        .replace("__TOTAL__", str(len(rows)))
        .replace("__FIELDS_COUNT__", str(len(fields)))
        .replace("__TYPE_COUNT__", str(len(stats["type"])))
        .replace("__COMPANY_COUNT__", str(len(stats["company"])))
        .replace("__STAGE_COUNT__", str(len(stats["stage"])))
        .replace("__AI_SECTION__", ai_section)
    )
    return html.encode("utf-8")


def export_assets(session, payload, analysis: dict | None = None) -> tuple[bytes, str]:
    catalog = _catalog(session)
    fields = _resolve_fields(payload.fields or [], catalog)
    rows = _collect_rows(session, payload)
    stats = _build_stats(rows)

    stamp = date.today().strftime("%Y%m%d")
    xlsx_name = f"专利案件数据_{stamp}.xlsx"
    html_name = "可视化报告.html"
    zip_name = f"专利案件导出_{stamp}.zip"

    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr(xlsx_name, _build_xlsx(rows, fields, stats, catalog))
        zf.writestr(html_name, _build_html(rows, fields, stats, analysis, catalog))
        if analysis:
            zf.writestr(
                "AI分析报告.md",
                _build_analysis_md(analysis, (payload.ai_prompt or "").strip()),
            )
        for name, content in _build_pngs(rows, stats):
            zf.writestr(f"图表图片/{name}", content)

    _ = quote  # 保留导入供路由层使用提示
    return buffer.getvalue(), zip_name


def export_selection(session, ids: list[int], fields: list[str]) -> tuple[bytes, str]:
    """局部导出：仅导出勾选案件的纯 Excel 数据表，不含图表页与 AI 分析。

    所选案件不存在或已全部被删除时抛出 LookupError，由路由层转为 404。
    """
    catalog = _catalog(session)
    resolved = _resolve_fields(fields, catalog)
    result = ip_service.list_assets(session, asset_ids=ids, page=1, page_size=len(ids) + 1)
    rows = result["items"]
    if not rows:
        raise LookupError("所选案件不存在或已被删除")

    stamp = datetime.now().strftime("%Y%m%d_%H%M")
    content = _build_xlsx(rows, resolved, None, catalog)
    return content, f"局部导出_{stamp}.xlsx"
