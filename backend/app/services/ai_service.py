import json
import time
from datetime import date, datetime
from urllib.parse import quote
from zoneinfo import ZoneInfo

import httpx
from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.ai import ChatMessage, Conversation
from app.models.ip import Deadline, IpAsset
from app.services import ip_service

SYSTEM_PROMPT = (
    "你是 IP Copilot 知识产权管理助手，服务于企业知识产权负责人。"
    "请用简洁、专业的中文回答，优先依据“台账上下文”中的真实数据。"
    "台账没有的信息要明确说明“台账中未记录”，不要编造编号、日期、法律结论或官方状态。"
    "涉及法定期限、复审、侵权、新创性等判断时，提醒用户与代理机构或专业人员复核。"
    "上下文中已经提供当前日期时间，请直接使用，不要回答“我无法获取当前时间”。"
    "回答涉及“今天、本周、本月、还剩几天”时，一律以提供的当前时间为基准计算。"
    "如果用户询问天气且上下文提供了天气信息，可据此回答；没有提供时说明暂时无法获取实时天气，不要编造。"
    "请使用 Markdown 组织回答：短标题、列表、加粗关键信息，必要时用表格；不要输出整段无结构的文字。"
    "可以适度使用 1-3 个贴合语义的 emoji（如 📅 ⏰ ✅ ⚠️ 📄），不要每句都加，也不要堆砌。"
)

ACTIVE_STAGES = ("撰写中", "审核中", "待提交", "提交跟进")
WEATHER_KEYWORDS = ("天气", "气温", "温度", "下雨", "降雨", "weather")
_WEATHER_CACHE: dict[str, tuple[float, str]] = {}


def _now_text() -> str:
    try:
        zone = ZoneInfo(settings.ai_timezone)
    except Exception:
        zone = ZoneInfo("Asia/Shanghai")
    now = datetime.now(zone)
    weekday = "一二三四五六日"[now.weekday()]
    return f"当前时间：{now.strftime('%Y-%m-%d %H:%M')}（周{weekday}，{settings.ai_timezone}）。"


async def _weather_note(question: str) -> str:
    if not any(keyword in question for keyword in WEATHER_KEYWORDS):
        return ""
    city = (settings.ai_weather_city or "").strip()
    if not city:
        return ""
    cached = _WEATHER_CACHE.get(city)
    now = time.time()
    if cached and now - cached[0] < 600:
        return cached[1]
    url = f"https://wttr.in/{quote(city)}?format=j1&lang=zh"
    try:
        async with httpx.AsyncClient(timeout=8.0) as client:
            response = await client.get(url, headers={"Accept-Language": "zh"})
        if response.status_code != 200:
            return ""
        data = response.json()
        current = data["current_condition"][0]
        language = current.get("lang_zh") or []
        description = (
            language[0]["value"] if language else current["weatherDesc"][0]["value"]
        )
        note = (
            f"实时天气（{city}）：{description}，气温 {current['temp_C']}°C，"
            f"体感 {current['FeelsLikeC']}°C，湿度 {current['humidity']}%，"
            f"风速 {current['windspeedKmph']} km/h。"
        )
        _WEATHER_CACHE[city] = (now, note)
        return note
    except Exception:
        return ""



def _format_date(value: date | None) -> str:
    return value.isoformat() if value else "待补充"


def build_context(session: Session, conversation: Conversation) -> str:
    total = session.scalar(select(func.count()).select_from(IpAsset)) or 0
    stage_rows = session.execute(
        select(IpAsset.stage, func.count()).group_by(IpAsset.stage)
    ).all()
    distribution = "、".join(f"{stage} {count} 件" for stage, count in stage_rows)
    lines = [
        f"台账共 {total} 条知识产权记录；阶段分布：{distribution or '暂无数据'}。",
    ]

    active = session.scalars(
        select(IpAsset)
        .where(IpAsset.stage.in_(ACTIVE_STAGES))
        .order_by(IpAsset.due_on.asc().nullslast())
        .limit(20)
    ).all()
    if active:
        lines.append("进行中的案件：")
        for asset in active:
            lines.append(
                f"- {asset.name}（{asset.case_no}）：{asset.stage}，"
                f"负责人 {asset.owner or '待分配'}，下一截止 {_format_date(asset.due_on)}，"
                f"类型 {asset.ip_type}"
            )

    deadlines = session.scalars(
        select(Deadline)
        .where(Deadline.status != "已完成")
        .order_by(Deadline.due_on.asc())
        .limit(10)
    ).all()
    if deadlines:
        names = {
            asset_id: name
            for asset_id, name in session.execute(select(IpAsset.id, IpAsset.name)).all()
        }
        lines.append("临近期限：")
        for item in deadlines:
            lines.append(
                f"- {item.due_on.isoformat()} {item.title}"
                f"（{names.get(item.asset_id, '未知案件')}，{item.status}）"
            )

    if conversation.asset_id:
        asset = session.get(IpAsset, conversation.asset_id)
        if asset:
            lines.append("当前对话关联案件：")
            lines.append(
                f"- 名称：{asset.name}；编号：{asset.case_no}；类型：{asset.ip_type}；"
                f"阶段：{asset.stage}；法律状态：{asset.legal_status}；"
                f"公司：{asset.company}；代理：{asset.agency or '未委托'}；"
                f"发明人：{asset.inventors or asset.first_inventor or '未记录'}；"
                f"负责人：{asset.owner or '待分配'}；下一截止：{_format_date(asset.due_on)}；"
                f"申请/登记号：{asset.application_no or asset.grant_no or '未记录'}；"
                f"备注：{asset.note or '无'}"
            )
    return "\n".join(lines)


def _detect_sources(session: Session, conversation: Conversation, answer: str) -> list[dict]:
    sources: list[dict] = []
    if conversation.asset_id:
        asset = session.get(IpAsset, conversation.asset_id)
        if asset:
            sources.append({"label": f"{asset.name} · {asset.case_no}", "asset_id": asset.id})
    for asset in _candidate_assets(session):
        if asset.name and asset.name in answer and all(
            item["asset_id"] != asset.id for item in sources
        ):
            sources.append({"label": f"{asset.name} · {asset.case_no}", "asset_id": asset.id})
        if len(sources) >= 3:
            break
    return sources


def _candidate_assets(session: Session) -> list[IpAsset]:
    return list(session.scalars(select(IpAsset).where(IpAsset.stage.in_(ACTIVE_STAGES))).all())


def _message_payload(message: ChatMessage) -> dict:
    return {
        "id": message.id,
        "role": message.role,
        "content": message.content,
        "sources": json.loads(message.sources or "[]"),
        "created_at": message.created_at,
    }


def _conversation_payload(conversation: Conversation, session: Session) -> dict:
    count = (
        session.scalar(
            select(func.count())
            .select_from(ChatMessage)
            .where(ChatMessage.conversation_id == conversation.id)
        )
        or 0
    )
    last = session.scalar(
        select(ChatMessage)
        .where(ChatMessage.conversation_id == conversation.id, ChatMessage.role == "user")
        .order_by(ChatMessage.id.desc())
    )
    return {
        "id": conversation.id,
        "title": conversation.title,
        "asset_id": conversation.asset_id,
        "updated_at": conversation.updated_at,
        "message_count": count,
        "preview": (last.content[:60] if last else "尚未开始对话"),
    }


def list_conversations(session: Session) -> dict:
    rows = session.scalars(
        select(Conversation).order_by(Conversation.updated_at.desc(), Conversation.id.desc())
    ).all()
    return {
        "items": [_conversation_payload(item, session) for item in rows],
        "model": settings.ai_model,
        "configured": bool(settings.ai_api_key.strip()),
    }


def create_conversation(session: Session, title: str = "", asset_id: int | None = None) -> dict:
    conversation = Conversation(title=(title.strip() or "新对话"), asset_id=asset_id)
    session.add(conversation)
    session.commit()
    return _conversation_payload(conversation, session)


def get_conversation(session: Session, conversation_id: int) -> dict | None:
    conversation = session.get(Conversation, conversation_id)
    if not conversation:
        return None
    messages = session.scalars(
        select(ChatMessage)
        .where(ChatMessage.conversation_id == conversation_id)
        .order_by(ChatMessage.id.asc())
    ).all()
    return {
        "id": conversation.id,
        "title": conversation.title,
        "asset_id": conversation.asset_id,
        "messages": [_message_payload(item) for item in messages],
    }


def delete_conversation(session: Session, conversation_id: int) -> bool:
    conversation = session.get(Conversation, conversation_id)
    if not conversation:
        return False
    session.query(ChatMessage).filter(ChatMessage.conversation_id == conversation_id).delete()
    session.delete(conversation)
    session.commit()
    return True


async def _call_model(messages: list[dict], max_tokens: int = 1500) -> str:
    if not settings.ai_api_key.strip():
        raise HTTPException(status_code=503, detail="未配置 AI_API_KEY，已回退本地规则")
    url = settings.ai_base_url.rstrip("/") + "/chat/completions"
    payload = {
        "model": settings.ai_model,
        "messages": messages,
        "temperature": 0.4,
        "max_tokens": max_tokens,
    }
    # 智谱 GLM 思考模型控制：max_tokens 含思考消耗，需留足余量避免 content 为空
    thinking = settings.ai_thinking.strip().lower()
    if thinking in ("low", "high", "max"):
        payload["thinking"] = {"type": "enabled", "effort": thinking}
    elif thinking == "disabled":
        payload["thinking"] = {"type": "disabled"}
    try:
        async with httpx.AsyncClient(timeout=settings.ai_timeout) as client:
            response = await client.post(
                url,
                headers={
                    "Authorization": f"Bearer {settings.ai_api_key}",
                    "Content-Type": "application/json",
                },
                json=payload,
            )
    except httpx.TimeoutException as exc:
        raise HTTPException(status_code=504, detail=f"模型服务超时：{exc}") from exc
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail=f"无法连接模型服务：{exc}") from exc

    if response.status_code >= 400:
        detail = response.text[:300]
        raise HTTPException(
            status_code=502, detail=f"模型服务返回 {response.status_code}：{detail}"
        )
    try:
        data = response.json()
        content = data["choices"][0]["message"]["content"]
    except (KeyError, IndexError, ValueError) as exc:
        raise HTTPException(status_code=502, detail="模型返回格式异常") from exc
    if not content or not str(content).strip():
        raise HTTPException(status_code=502, detail="模型返回空内容")
    return str(content).strip()


async def complete(messages: list[dict], max_tokens: int = 8000) -> str:
    """通用模型调用：供导出分析等非对话场景复用。

    思考模型的 max_tokens 包含思考消耗，需留足余量避免 content 为空。
    """
    return await _call_model(messages, max_tokens=max_tokens)


async def send_message(session: Session, conversation_id: int, content: str) -> dict:
    conversation = session.get(Conversation, conversation_id)
    if not conversation:
        raise HTTPException(status_code=404, detail="对话不存在")

    user_message = ChatMessage(
        conversation_id=conversation.id, role="user", content=content.strip()
    )
    session.add(user_message)
    if conversation.title == "新对话":
        conversation.title = content.strip()[:28]
    session.commit()

    history = session.scalars(
        select(ChatMessage)
        .where(
            ChatMessage.conversation_id == conversation.id,
            ChatMessage.role.in_(("user", "assistant")),
        )
        .order_by(ChatMessage.id.asc())
    ).all()
    recent = history[-12:]

    context = build_context(session, conversation)
    weather = await _weather_note(content)
    system_parts = [SYSTEM_PROMPT, _now_text()]
    if weather:
        system_parts.append(weather)
    system_parts.append(f"台账上下文：\n{context}")
    messages = [{"role": "system", "content": "\n\n".join(system_parts)}]
    for item in recent:
        messages.append({"role": item.role, "content": item.content})

    sources: list[dict] = []
    mode = "大模型"
    try:
        answer = await _call_model(messages)
        sources = _detect_sources(session, conversation, answer)
    except HTTPException as exc:
        if exc.status_code == 503:
            fallback = ip_service.chat_answer(session, content, conversation.asset_id)
            answer = fallback["answer"]
            sources = fallback["sources"]
            mode = "本地规则"
        else:
            raise

    assistant_message = ChatMessage(
        conversation_id=conversation.id,
        role="assistant",
        content=answer,
        sources=json.dumps(sources, ensure_ascii=False),
    )
    session.add(assistant_message)
    session.commit()
    session.refresh(user_message)
    session.refresh(assistant_message)

    return {
        "conversation_id": conversation.id,
        "title": conversation.title,
        "mode": mode,
        "user": _message_payload(user_message),
        "assistant": _message_payload(assistant_message),
    }
