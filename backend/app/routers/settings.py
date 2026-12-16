from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db import get_db
from app.deps import get_current_user, require_admin
from app.models import User
from app.schemas import ChatWelcomeIn, ChatWelcomeOut
from app.services.chat_welcome import read_valid, save

router = APIRouter(prefix="/settings", tags=["settings"])


@router.get("/chat-welcome", response_model=ChatWelcomeOut)
def get_chat_welcome(_: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return read_valid(db)


@router.put("/chat-welcome", response_model=ChatWelcomeOut)
def put_chat_welcome(
    body: ChatWelcomeIn,
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    return save(db, body)
