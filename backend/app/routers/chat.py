from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import delete
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import CV, ChatMessage, ParseStatus, Role, User
from ..security import require
from ..services import chat
from ..services.llm import LLMUnavailable

router = APIRouter(prefix="/api/chat", tags=["chat"])


class ChatIn(BaseModel):
    message: str = Field(min_length=1, max_length=2000)


class ChatOut(BaseModel):
    id: int
    role: str
    content: str
    source: str | None = None
    created_at: datetime
    model_config = {"from_attributes": True}


def _own_cv(db: Session, cv_id: int, user: User) -> CV:
    cv = db.get(CV, cv_id)
    if not cv or cv.owner_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Không tìm thấy CV")
    return cv


@router.get("/{cv_id}", response_model=list[ChatOut])
def get_history(cv_id: int, user: User = Depends(require(Role.candidate)), db: Session = Depends(get_db)):
    _own_cv(db, cv_id, user)
    return chat.history(db, cv_id, user.id)


@router.post("/{cv_id}", response_model=ChatOut)
def send(cv_id: int, body: ChatIn, user: User = Depends(require(Role.candidate)), db: Session = Depends(get_db)):
    """Hỏi chatbot về CV và việc làm được gợi ý. Đồng bộ (def) -> FastAPI chạy trong threadpool."""
    cv = _own_cv(db, cv_id, user)
    if cv.parse_status != ParseStatus.done:
        raise HTTPException(status.HTTP_409_CONFLICT, "CV chưa phân tích xong")
    try:
        return chat.ask(db, user, cv, body.message)
    except LLMUnavailable as e:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, f"Chatbot tạm thời không khả dụng: {e}")


@router.delete("/{cv_id}", status_code=status.HTTP_204_NO_CONTENT)
def clear(cv_id: int, user: User = Depends(require(Role.candidate)), db: Session = Depends(get_db)):
    _own_cv(db, cv_id, user)
    db.execute(delete(ChatMessage).where(ChatMessage.cv_id == cv_id, ChatMessage.user_id == user.id))
    db.commit()
