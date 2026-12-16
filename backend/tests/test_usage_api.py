"""Usage summary endpoint (spec 003). Calls the router function directly, as in test_auth.py."""
from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest
from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.deps import require_admin
from app.models import ChatSession, Role, UsageEvent, User
from app.routers.usage import usage_summary


@pytest.fixture()
def db():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    for table in (User.__table__, ChatSession.__table__, UsageEvent.__table__):
        table.create(engine)
    session = sessionmaker(bind=engine, expire_on_commit=False)()
    try:
        yield session
    finally:
        session.close()


NOW = datetime.now(timezone.utc)


def _event(db, *, when=None, user_id=None, email=None, provider="claude", model="m1",
           inp=100, out=10, cost=None, kind="chat"):
    db.add(UsageEvent(
        created_at=when or NOW, user_id=user_id, user_email=email, kind=kind,
        provider=provider, model=model, input_tokens=inp, output_tokens=out,
        estimated=False, cost_usd=None if cost is None else Decimal(str(cost)),
    ))


def _admin(db):
    user = User(email="admin@example.com", password_hash="x", role=Role.admin)
    db.add(user)
    db.commit()
    return user


def _member():
    return User(email="m@example.com", password_hash="x", role=Role.member)


def test_member_is_refused(db):
    with pytest.raises(HTTPException) as exc:
        require_admin(_member())
    assert exc.value.status_code == 403


def test_summary_by_model_with_totals(db):
    admin = _admin(db)
    _event(db, cost=0.5)
    _event(db, provider="openai", model="gpt", cost=None, inp=50, out=5)
    db.commit()
    out = usage_summary(from_=None, to=None, group_by="model", _=admin, db=db)
    assert out.totals.calls == 2
    assert out.totals.input_tokens == 150
    assert out.totals.cost_usd == 0.5
    assert out.totals.unpriced_calls == 1
    keys = {g.key: g for g in out.groups}
    assert keys["claude:m1"].cost_usd == 0.5
    assert keys["openai:gpt"].cost_usd is None  # every call in the group is unpriced


def test_summary_by_user_includes_background_work(db):
    admin = _admin(db)
    _event(db, user_id=admin.id, email="admin@example.com", cost=1)
    _event(db, user_id=None, email=None, cost=2)
    db.commit()
    out = usage_summary(from_=None, to=None, group_by="user", _=admin, db=db)
    labels = {g.label for g in out.groups}
    assert labels == {"admin@example.com", "(background)"}


def test_summary_by_day_groups_by_utc_date(db):
    admin = _admin(db)
    _event(db, when=NOW, cost=1)
    _event(db, when=NOW - timedelta(days=2), cost=2)
    db.commit()
    out = usage_summary(from_=None, to=None, group_by="day", _=admin, db=db)
    assert [g.key for g in out.groups] == sorted(g.key for g in out.groups)
    assert len(out.groups) == 2
    assert out.totals.cost_usd == 3.0


def test_default_range_is_last_30_days(db):
    admin = _admin(db)
    _event(db, when=NOW - timedelta(days=5), cost=1)
    _event(db, when=NOW - timedelta(days=60), cost=9)
    db.commit()
    out = usage_summary(from_=None, to=None, group_by="model", _=admin, db=db)
    assert out.totals.calls == 1
    assert out.from_ == (NOW.date() - timedelta(days=29))
    assert out.to == NOW.date()


def test_empty_range_returns_zero_totals(db):
    admin = _admin(db)
    out = usage_summary(from_=NOW.date() - timedelta(days=3), to=NOW.date(), group_by="model",
                        _=admin, db=db)
    assert out.totals.calls == 0
    assert out.totals.cost_usd is None
    assert out.groups == []


def test_from_after_to_is_rejected(db):
    admin = _admin(db)
    with pytest.raises(HTTPException) as exc:
        usage_summary(from_=NOW.date(), to=NOW.date() - timedelta(days=1), group_by="model",
                      _=admin, db=db)
    assert exc.value.status_code == 400


def test_range_over_366_days_is_rejected(db):
    admin = _admin(db)
    with pytest.raises(HTTPException) as exc:
        usage_summary(from_=NOW.date() - timedelta(days=400), to=NOW.date(), group_by="model",
                      _=admin, db=db)
    assert exc.value.status_code == 400
