from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.ip import (
    ConversationCreate,
    ConversationUpdate,
    FilterParseRequest,
    MessageCreate,
)
from app.services import ai_service, view_filter_ai

router = APIRouter(prefix="/ai", tags=["ai"])


@router.get("/config")
def config() -> dict:
    return ai_service.public_ai_config()


@router.get("/conversations")
def list_conversations(db: Session = Depends(get_db)) -> dict:
    return ai_service.list_conversations(db)


@router.post("/conversations", status_code=201)
def create_conversation(
    payload: ConversationCreate, db: Session = Depends(get_db)
) -> dict:
    return ai_service.create_conversation(
        db, payload.title, payload.asset_id, group=payload.group
    )


@router.get("/conversations/{conversation_id}")
def get_conversation(conversation_id: int, db: Session = Depends(get_db)) -> dict:
    data = ai_service.get_conversation(db, conversation_id)
    if not data:
        raise HTTPException(status_code=404, detail="对话不存在")
    return data


@router.patch("/conversations/{conversation_id}")
def update_conversation(
    conversation_id: int, payload: ConversationUpdate, db: Session = Depends(get_db)
) -> dict:
    data = ai_service.update_conversation(db, conversation_id, payload)
    if not data:
        raise HTTPException(status_code=404, detail="对话不存在")
    return data


@router.delete("/conversations/{conversation_id}", status_code=204)
def delete_conversation(conversation_id: int, db: Session = Depends(get_db)) -> None:
    if not ai_service.delete_conversation(db, conversation_id):
        raise HTTPException(status_code=404, detail="对话不存在")


@router.post("/conversations/{conversation_id}/messages")
async def send_message(
    conversation_id: int, payload: MessageCreate, db: Session = Depends(get_db)
) -> dict:
    return await ai_service.send_message(
        db, conversation_id, payload.content, model=payload.model
    )


@router.post("/parse-filter")
async def parse_filter(payload: FilterParseRequest) -> dict:
    """把「告诉 AI 你想看到什么」解析为真实可用的筛选条件。"""
    return await view_filter_ai.parse_query(
        payload.text.strip(), payload.fields, payload.value_options
    )
