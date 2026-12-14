"""审计日志：记录敏感操作，供内审与问题追溯。

约定：
- record() 只往会话里追加，不自行提交，避免打断调用方的事务边界；
- 中间件里使用独立会话提交，避免与业务事务互相影响。
"""

import json

from fastapi import Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.audit import AuditLog


def client_ip(request: Request) -> str:
    """取客户端 IP；仅在 TRUST_PROXY=true（部署在可信反代后）时才采信 X-Forwarded-For。

    默认不采信，避免客户端伪造请求头污染审计记录、绕过基于 IP 的排查。
    """
    if settings.trust_proxy:
        forwarded = request.headers.get("x-forwarded-for", "")
        if forwarded:
            return forwarded.split(",")[0].strip()[:64]
    return (request.client.host if request.client else "")[:64]


def record(
    session: Session,
    *,
    action: str,
    actor_name: str = "",
    actor_id: int | None = None,
    entity_type: str = "",
    entity_id: str = "",
    summary: str = "",
    detail: dict | str | None = None,
    client_ip: str = "",
    request_id: str = "",
) -> AuditLog:
    if isinstance(detail, dict):
        detail_text = json.dumps(detail, ensure_ascii=False)
    else:
        detail_text = detail or ""
    row = AuditLog(
        actor_id=actor_id,
        actor_name=actor_name,
        action=action,
        entity_type=entity_type,
        entity_id=str(entity_id or ""),
        summary=summary[:256],
        detail=detail_text,
        client_ip=client_ip,
        request_id=request_id,
    )
    session.add(row)
    return row


def list_logs(session: Session, limit: int = 100, action: str = "") -> list[dict]:
    stmt = select(AuditLog).order_by(AuditLog.id.desc()).limit(limit)
    if action.strip():
        stmt = stmt.where(AuditLog.action.like(f"%{action.strip()}%"))
    rows = session.scalars(stmt).all()
    return [
        {
            "id": row.id,
            "actor_name": row.actor_name,
            "action": row.action,
            "entity_type": row.entity_type,
            "entity_id": row.entity_id,
            "summary": row.summary,
            "detail": row.detail,
            "client_ip": row.client_ip,
            "request_id": row.request_id,
            "created_at": row.created_at,
        }
        for row in rows
    ]
