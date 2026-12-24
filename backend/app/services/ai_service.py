import json
import logging
import time
from dataclasses import dataclass, field
from datetime import date, datetime
from urllib.parse import quote
from zoneinfo import ZoneInfo

import httpx
from fastapi import HTTPException
from pydantic import SecretStr
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.ai import ChatMessage, Conversation
from app.models.ip import Deadline, IpAsset
from app.schemas.ip import ConversationUpdate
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

ACTIVE_STAGES = ("撰写中", "审核中", "待提交", "提交跟进", "已受理", "待答复")
WEATHER_KEYWORDS = ("天气", "气温", "温度", "下雨", "降雨", "weather")
_WEATHER_CACHE: dict[str, tuple[float, str]] = {}


@dataclass(frozen=True)
class ModelSpec:
    """一个可切换的模型配置；缺省字段回落到 .env 的全局 AI_* 配置。"""

    model: str
    label: str = ""
    base_url: str = ""
    api_key: SecretStr = field(default_factory=lambda: SecretStr(""))
    # None=沿用全局 AI_THINKING；显式写 ""=该模型不带 thinking 参数
    thinking: str | None = None

    @property
    def resolved_base_url(self) -> str:
        return (self.base_url or settings.ai_base_url).strip()

    @property
    def resolved_api_key(self) -> str:
        own = self.api_key.get_secret_value().strip()
        return own or settings.ai_key

    @property
    def resolved_thinking(self) -> str:
        if self.thinking is None:
            return settings.ai_thinking.strip().lower()
        return self.thinking.strip().lower()

    @property
    def resolved_label(self) -> str:
        return self.label.strip() or self.model


def _spec_from_item(item: object) -> ModelSpec | None:
    if isinstance(item, str):
        model = item.strip()
        return ModelSpec(model=model) if model else None
    if isinstance(item, dict):
        model = str(item.get("model") or item.get("id") or "").strip()
        if not model:
            return None
        return ModelSpec(
            model=model,
            label=str(item.get("label") or "").strip(),
            base_url=str(item.get("base_url") or "").strip(),
            api_key=SecretStr(str(item.get("api_key") or "")),
            thinking=(
                str(item["thinking"]).strip() if "thinking" in item else None
            ),
        )
    return None


def model_options() -> list[ModelSpec]:
    """解析 AI_MODELS：支持逗号分隔的模型名，或 JSON 数组做逐模型覆盖。

    AI_MODEL 始终作为默认可选模型保留在列表里（若未显式列出则排在最前）。
    """
    raw = settings.ai_models.get_secret_value().strip()
    specs: list[ModelSpec] = []
    if raw:
        if raw.startswith("["):
            try:
                items = json.loads(raw)
            except ValueError:
                items = []
            if isinstance(items, list):
                specs = [spec for spec in (_spec_from_item(it) for it in items) if spec]
        else:
            for part in raw.replace(";", ",").replace("\n", ",").split(","):
                spec = _spec_from_item(part)
                if spec:
                    specs.append(spec)
    default_model = settings.ai_model.strip()
    if not specs:
        specs = [ModelSpec(model=default_model)]
    elif not any(spec.model == default_model for spec in specs):
        specs.insert(0, ModelSpec(model=default_model))
    # 按模型名去重，保留先出现的配置
    seen: set[str] = set()
    unique: list[ModelSpec] = []
    for spec in specs:
        if spec.model in seen:
            continue
        seen.add(spec.model)
        unique.append(spec)
    return unique


def public_ai_config() -> dict:
    options = model_options()
    models = [
        {
            "id": spec.model,
            "label": spec.resolved_label,
            "configured": bool(spec.resolved_api_key),
        }
        for spec in options
    ]
    return {
        "model": settings.ai_model,
        "models": models,
        "base_url": settings.ai_base_url,
        "configured": any(item["configured"] for item in models),
    }


def resolve_model(model_id: str | None = None) -> ModelSpec:
    options = model_options()
    if model_id:
        wanted = model_id.strip()
        for spec in options:
            if spec.model == wanted:
                return spec
        raise HTTPException(
            status_code=400,
            detail=f"模型「{model_id}」未配置，请在项目根目录 .env 的 AI_MODELS 中添加",
        )
    for spec in options:
        if spec.model == settings.ai_model.strip():
            return spec
    return options[0]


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
        "group": conversation.group or "",
        "pinned": bool(conversation.pinned),
        "updated_at": conversation.updated_at,
        "message_count": count,
        "preview": (last.content[:60] if last else "尚未开始对话"),
    }


def list_conversations(session: Session) -> dict:
    rows = session.scalars(
        select(Conversation).order_by(
            Conversation.pinned.desc(),
            Conversation.updated_at.desc(),
            Conversation.id.desc(),
        )
    ).all()
    config = public_ai_config()
    groups = sorted(
        {
            (item.group or "").strip()
            for item in rows
            if (item.group or "").strip()
        }
    )
    return {
        "items": [_conversation_payload(item, session) for item in rows],
        "groups": groups,
        "model": config["model"],
        "configured": config["configured"],
    }


def update_conversation(
    session: Session, conversation_id: int, patch: ConversationUpdate
) -> dict | None:
    conversation = session.get(Conversation, conversation_id)
    if not conversation:
        return None
    if patch.title is not None:
        title = patch.title.strip()
        if not title:
            raise HTTPException(status_code=422, detail="会话标题不能为空")
        conversation.title = title[:128]
    if patch.group is not None:
        conversation.group = patch.group.strip()[:64]
    if patch.pinned is not None:
        conversation.pinned = bool(patch.pinned)
    session.commit()
    session.refresh(conversation)
    return _conversation_payload(conversation, session)


def create_conversation(
    session: Session,
    title: str = "",
    asset_id: int | None = None,
    group: str = "",
) -> dict:
    conversation = Conversation(
        title=(title.strip() or "新对话"),
        asset_id=asset_id,
        group=(group or "").strip()[:64],
    )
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


async def _call_spec(
    messages: list[dict], max_tokens: int, spec: ModelSpec
) -> str:
    api_key = spec.resolved_api_key
    if not api_key:
        raise HTTPException(status_code=503, detail="未配置 AI_API_KEY")
    url = spec.resolved_base_url.rstrip("/") + "/chat/completions"
    payload = {
        "model": spec.model,
        "messages": messages,
        "temperature": 0.4,
        "max_tokens": max_tokens,
    }
    # 智谱 GLM 思考模型控制：max_tokens 含思考消耗，需留足余量避免 content 为空
    thinking = spec.resolved_thinking
    if thinking in ("low", "high", "max"):
        payload["thinking"] = {"type": "enabled", "effort": thinking}
    elif thinking == "disabled":
        payload["thinking"] = {"type": "disabled"}
    try:
        async with httpx.AsyncClient(timeout=settings.ai_timeout) as client:
            response = await client.post(
                url,
                headers={
                    "Authorization": f"Bearer {api_key}",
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


async def _call_model(
    messages: list[dict], max_tokens: int = 1500, model: str | None = None
) -> str:
    spec = resolve_model(model)
    if not spec.resolved_api_key:
        raise HTTPException(status_code=503, detail="未配置 AI_API_KEY，已回退本地规则")
    return await _call_spec(messages, max_tokens=max_tokens, spec=spec)


def _fallback_candidates(model: str | None = None) -> list[ModelSpec]:
    """按「首选模型 → AI_MODELS 中其余可用模型」排列候选。"""
    options = model_options()
    wanted = model.strip() if model else settings.ai_model.strip()
    ordered: list[ModelSpec] = []
    if wanted:
        ordered.extend(spec for spec in options if spec.model == wanted)
    ordered.extend(spec for spec in options if spec.model != wanted)
    return [spec for spec in ordered if spec.resolved_api_key]


async def complete_with_fallback(
    messages: list[dict], max_tokens: int = 8000, model: str | None = None
) -> tuple[str, ModelSpec]:
    """通用模型调用：首选模型失败时自动依次尝试 AI_MODELS 中的其他可用模型。

    返回 (模型输出, 实际成功的模型配置)；全部不可用时抛出最后一个错误。
    """
    candidates = _fallback_candidates(model)
    if not candidates:
        raise HTTPException(status_code=503, detail="未配置 AI_API_KEY，已回退本地规则")

    logger = logging.getLogger("uvicorn.error")
    last_error: Exception | None = None
    for spec in candidates:
        try:
            content = await _call_spec(messages, max_tokens=max_tokens, spec=spec)
            return content, spec
        except Exception as exc:
            last_error = exc
            reason = exc.detail if isinstance(exc, HTTPException) else str(exc)
            logger.warning("AI 模型 %s 调用失败，切换备选模型：%s", spec.model, reason)
    raise HTTPException(
        status_code=502,
        detail=f"全部 {len(candidates)} 个 AI 模型均不可用：{last_error}",
    )


async def complete(
    messages: list[dict], max_tokens: int = 8000, model: str | None = None
) -> str:
    """通用模型调用：供导出分析等非对话场景复用，自动切换可用备选模型。

    思考模型的 max_tokens 包含思考消耗，需留足余量避免 content 为空。
    """
    content, _ = await complete_with_fallback(
        messages, max_tokens=max_tokens, model=model
    )
    return content


async def send_message(
    session: Session, conversation_id: int, content: str, model: str | None = None
) -> dict:
    conversation = session.get(Conversation, conversation_id)
    if not conversation:
        raise HTTPException(status_code=404, detail="对话不存在")
    spec = resolve_model(model)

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
    used_spec = spec
    try:
        answer, used_spec = await complete_with_fallback(messages, model=spec.model)
        sources = _detect_sources(session, conversation, answer)
    except HTTPException:
        fallback = ip_service.chat_answer(session, content, conversation.asset_id)
        answer = fallback["answer"]
        sources = fallback["sources"]
        mode = "本地规则"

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
        "model": used_spec.model if mode == "大模型" else "本地规则",
        "user": _message_payload(user_message),
        "assistant": _message_payload(assistant_message),
    }
