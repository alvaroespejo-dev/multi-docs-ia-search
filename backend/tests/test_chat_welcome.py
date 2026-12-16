"""Tests for the editable chat welcome screen (spec 002). SQLite in memory, no network."""
import logging

import pytest
from fastapi import HTTPException
from pydantic import ValidationError
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.models import AppSetting, Role, User
from app.routers.settings import get_chat_welcome, put_chat_welcome
from app.deps import require_admin
from app.schemas import ChatWelcomeIn
from app.services.chat_welcome import EMPTY_VALUE, KEY, read_valid, seed_default

@pytest.fixture()
def db():
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    User.__table__.create(engine)
    AppSetting.__table__.create(engine)
    session = sessionmaker(bind=engine, expire_on_commit=False)()
    try:
        yield session
    finally:
        session.close()


def _user(db, email, role):
    user = User(email=email, password_hash="x", role=role)
    db.add(user)
    db.commit()
    return user


def _valid_body(**overrides):
    data = {
        "badge": "Badge",
        "title": "Title",
        "description": "Description",
        "suggestions": ["One?"],
    }
    data.update(overrides)
    return ChatWelcomeIn(**data)


# --- seeding (US1, FR-004) ---

def test_seed_inserts_default_when_missing(db):
    seed_default(db)
    row = db.get(AppSetting, KEY)
    assert row is not None
    assert row.value == EMPTY_VALUE
    assert row.updated_at is None


def test_seed_does_not_overwrite_existing_row(db):
    seed_default(db)
    row = db.get(AppSetting, KEY)
    row.value = _valid_body(title="Edited by admin").model_dump()
    db.commit()
    seed_default(db)
    assert db.get(AppSetting, KEY).value["title"] == "Edited by admin"


# --- reading (US1, US3) ---

def test_member_gets_stored_values(db):
    member = _user(db, "m@example.com", Role.member)
    put_body = _valid_body(title="Stored title")
    _user(db, "a@example.com", Role.admin)
    put_chat_welcome(put_body, _=_user_by_email(db, "a@example.com"), db=db)
    out = get_chat_welcome(_=member, db=db)
    assert out.title == "Stored title"
    assert out.updated_at is not None


def test_get_returns_empty_text_with_null_updated_at_when_never_saved(db):
    member = _user(db, "m@example.com", Role.member)
    out = get_chat_welcome(_=member, db=db)
    assert out.title == ""
    assert out.suggestions == []
    assert out.updated_at is None


def test_invalid_stored_value_returns_empty_and_warns(db, caplog):
    seed_default(db)
    db.get(AppSetting, KEY).value = {"badge": "x", "suggestions": "not-a-list"}  # malformed
    db.commit()
    with caplog.at_level(logging.WARNING):
        out = read_valid(db)
    assert out.title == ""
    assert out.suggestions == []
    assert any("invalid" in r.message for r in caplog.records)


# --- editing (US2, FR-003) ---

def test_member_cannot_put(db):
    member = _user(db, "m@example.com", Role.member)
    with pytest.raises(HTTPException) as exc:
        require_admin(member)
    assert exc.value.status_code == 403


def test_admin_put_then_get_returns_new_values(db):
    admin = _user(db, "a@example.com", Role.admin)
    put_chat_welcome(_valid_body(title="New title"), _=admin, db=db)
    out = get_chat_welcome(_=admin, db=db)
    assert out.title == "New title"
    assert out.updated_at is not None


@pytest.mark.parametrize(
    "overrides",
    [
        {"title": "   "},
        {"description": ""},
        {"suggestions": []},
        {"suggestions": ["q"] * 7},
        {"suggestions": ["  "]},
        {"badge": "b" * 41},
        {"title": "t" * 121},
        {"description": "d" * 501},
        {"suggestions": ["q" * 201]},
    ],
)
def test_invalid_input_rejected(overrides):
    data = {"badge": "B", "title": "T", "description": "D", "suggestions": ["Q"]}
    data.update(overrides)
    with pytest.raises(ValidationError):
        ChatWelcomeIn(**data)


def test_rejected_input_stores_nothing(db):
    seed_default(db)
    before = dict(db.get(AppSetting, KEY).value)
    with pytest.raises(ValidationError):
        ChatWelcomeIn(badge="B", title="", description="D", suggestions=["Q"])
    assert db.get(AppSetting, KEY).value == before


def test_values_are_trimmed():
    cfg = ChatWelcomeIn(badge=" B ", title=" T ", description=" D ", suggestions=[" Q "])
    assert cfg.badge == "B" and cfg.suggestions == ["Q"]


# --- plain text (US4, FR-010) ---

def test_html_text_is_stored_and_returned_unchanged(db):
    admin = _user(db, "a@example.com", Role.admin)
    markup = '<b>x</b><img src=x onerror=alert(1)>'
    put_chat_welcome(_valid_body(description=markup), _=admin, db=db)
    assert get_chat_welcome(_=admin, db=db).description == markup


def _user_by_email(db, email):
    return db.query(User).filter(User.email == email).one()
