from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.session import get_db
from app.schemas.ip import ConversationCreate, MessageCreate
from app.services import ai_service

router = APIRouter(prefix="/ai", tags=["ai"])


@router.get("/config")
def config() -> dict:
    return {
        "model": settings.ai_model,
        "base_url": settings.ai_base_url,
        "configured": bool(settings.ai_api_key.strip()),
    }


@router.get("/conversations")
def list_conversations(db: Session = Depends(get_db)) -> dict:
    return ai_service.list_conversations(db)


@router.post("/conversations", status_code=201)
def create_conversation(
    payload: ConversationCreate, db: Session = Depends(get_db)
) -> dict:
    return ai_service.create_conversation(db, payload.title, payload.asset_id)


@router.get("/conversations/{conversation_id}")
def get_conversation(conversation_id: int, db: Session = Depends(get_db)) -> dict:
    data = ai_service.get_conversation(db, conversation_id)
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
    return await ai_service.send_message(db, conversation_id, payload.content)
