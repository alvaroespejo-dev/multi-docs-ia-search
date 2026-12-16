"""Chat welcome screen configuration stored in `app_settings` (spec 002).

The database is the only source of the text. A fresh install seeds an empty row;
the admin fills it in from the settings page.
"""

import logging
from datetime import datetime, timezone

from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.models import AppSetting
from app.schemas import ChatWelcomeIn, ChatWelcomeOut

log = logging.getLogger(__name__)

KEY = "chat_welcome"
EMPTY_VALUE = {"badge": "", "title": "", "description": "", "suggestions": []}


def seed_default(db: Session) -> None:
    """Insert an empty row when missing. Never overwrites an existing row."""
    if db.get(AppSetting, KEY) is None:
        db.add(AppSetting(key=KEY, value=dict(EMPTY_VALUE), updated_at=None))
        db.commit()


def read_valid(db: Session) -> ChatWelcomeOut:
    """Return the stored configuration. Invalid stored data is logged and shown as empty."""
    row = db.get(AppSetting, KEY)
    if row is None:
        return ChatWelcomeOut()
    try:
        return ChatWelcomeOut(**row.value, updated_at=row.updated_at)
    except (ValidationError, TypeError) as exc:
        log.warning("Stored chat welcome config is invalid, showing empty text: %s", exc)
        return ChatWelcomeOut()


def save(db: Session, data: ChatWelcomeIn) -> ChatWelcomeOut:
    """Replace the stored configuration (last write wins)."""
    now = datetime.now(timezone.utc)
    row = db.get(AppSetting, KEY)
    if row is None:
        row = AppSetting(key=KEY, value=data.model_dump(), updated_at=now)
        db.add(row)
    else:
        row.value = data.model_dump()
        row.updated_at = now
    db.commit()
    return ChatWelcomeOut(**data.model_dump(), updated_at=now)
