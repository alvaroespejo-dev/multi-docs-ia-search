"""Usage recording (spec 003). SQLite in memory; fake providers only, no network."""
import logging
from decimal import Decimal

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.config import settings
from app.models import ChatSession, UsageEvent, User, Role
from app.providers import llm as llm_registry
from app.providers.llm.base import LLMProvider
from app.services.usage import report_llm_usage
from app.services import embeddings as embeddings_service
from app.services import usage
from app.services.usage import call_kind, usage_scope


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


class ReportingProvider(LLMProvider):
    """Fake provider that reports token counts."""
    name = "fake"
    label = "Fake"

    def __init__(self, fail=False):
        self.fail = fail

    def is_configured(self):
        return True

    def models(self):
        return ["m1"]

    def generate(self, model, system_prompt, user_prompt, temperature, max_output_tokens):
        if self.fail:
            raise RuntimeError("provider down")
        report_llm_usage(10, 5)  # what an SDK would report in its usage object
        return "answer"


class EstimatingProvider(LLMProvider):
    """Fake provider that does not report usage (uses the base-class estimate)."""
    name = "fake"
    label = "Fake"

    def is_configured(self):
        return True

    def models(self):
        return ["m1"]

    def generate(self, model, system_prompt, user_prompt, temperature, max_output_tokens):
        return "x" * 40


@pytest.fixture()
def fake_provider(monkeypatch):
    def install(provider):
        monkeypatch.setitem(llm_registry._PROVIDERS, "fake", provider)
        return provider
    return install


def _set_prices(monkeypatch, raw):
    monkeypatch.setattr(settings, "model_prices", raw)


def _user(db, email="a@example.com"):
    user = User(email=email, password_hash="x", role=Role.admin)
    db.add(user)
    db.commit()
    return user


def test_reported_tokens_are_recorded_with_user_and_session(db, fake_provider, monkeypatch):
    _set_prices(monkeypatch, "")
    fake_provider(ReportingProvider())
    user = _user(db)
    session = ChatSession(user_id=user.id, title="t")
    db.add(session)
    db.flush()
    with usage_scope(db, user.id, user.email, session.id):
        llm_registry.generate("sys", "usr", provider="fake", model="m1")
    db.commit()
    event = db.query(UsageEvent).one()
    assert (event.input_tokens, event.output_tokens, event.estimated) == (10, 5, False)
    assert (event.user_id, event.user_email, event.session_id) == (user.id, user.email, session.id)
    assert event.kind == "chat"


def test_missing_usage_is_estimated(db, fake_provider, monkeypatch):
    _set_prices(monkeypatch, "")
    fake_provider(EstimatingProvider())
    with usage_scope(db, None):
        llm_registry.generate("abcd" * 5, "efgh" * 5, provider="fake", model="m1")
    db.commit()
    event = db.query(UsageEvent).one()
    assert event.estimated is True
    assert event.input_tokens == 10  # 40 chars of prompt / 4
    assert event.output_tokens == 10  # 40 chars of answer / 4


def test_failed_call_writes_nothing(db, fake_provider, monkeypatch):
    _set_prices(monkeypatch, "")
    fake_provider(ReportingProvider(fail=True))
    with usage_scope(db, None):
        with pytest.raises(RuntimeError):
            llm_registry.generate("s", "u", provider="fake", model="m1")
    db.commit()
    assert db.query(UsageEvent).count() == 0


def test_no_scope_records_nothing(db, fake_provider, monkeypatch):
    _set_prices(monkeypatch, "")
    fake_provider(ReportingProvider())
    assert llm_registry.generate("s", "u", provider="fake", model="m1") == "answer"
    assert db.query(UsageEvent).count() == 0


def test_call_kind_labels_the_event(db, fake_provider, monkeypatch):
    _set_prices(monkeypatch, "")
    fake_provider(ReportingProvider())
    with usage_scope(db, None):
        with call_kind("rewrite"):
            llm_registry.generate("s", "u", provider="fake", model="m1")
    db.commit()
    assert db.query(UsageEvent).one().kind == "rewrite"


def test_cost_uses_configured_price(db, fake_provider, monkeypatch):
    _set_prices(monkeypatch, '{"fake:m1": {"input": 2, "output": 10}}')
    fake_provider(ReportingProvider())
    with usage_scope(db, None):
        llm_registry.generate("s", "u", provider="fake", model="m1")
    db.commit()
    # 10 * 2 / 1e6 + 5 * 10 / 1e6 = 0.00007
    assert db.query(UsageEvent).one().cost_usd == Decimal("0.000070")


def test_no_price_leaves_cost_empty(db, fake_provider, monkeypatch):
    _set_prices(monkeypatch, "")
    fake_provider(ReportingProvider())
    with usage_scope(db, None):
        llm_registry.generate("s", "u", provider="fake", model="m1")
    db.commit()
    assert db.query(UsageEvent).one().cost_usd is None


def test_malformed_prices_warn_and_skip_bad_entries(db, fake_provider, monkeypatch, caplog):
    _set_prices(monkeypatch, '{"fake:m1": {"input": "x"}, "other:y": {"input": 1, "output": 1}}')
    fake_provider(ReportingProvider())
    with caplog.at_level(logging.WARNING):
        with usage_scope(db, None):
            llm_registry.generate("s", "u", provider="fake", model="m1")
    db.commit()
    assert db.query(UsageEvent).one().cost_usd is None
    assert any("malformed" in r.message for r in caplog.records)


def test_invalid_json_prices_are_ignored(monkeypatch, caplog):
    with caplog.at_level(logging.WARNING):
        assert usage.parse_model_prices("{not json") == {}
    assert any("not valid JSON" in r.message for r in caplog.records)


def test_changing_price_does_not_change_stored_cost(db, fake_provider, monkeypatch):
    _set_prices(monkeypatch, '{"fake:m1": {"input": 2, "output": 10}}')
    fake_provider(ReportingProvider())
    with usage_scope(db, None):
        llm_registry.generate("s", "u", provider="fake", model="m1")
    db.commit()
    _set_prices(monkeypatch, '{"fake:m1": {"input": 1000, "output": 1000}}')
    assert db.query(UsageEvent).one().cost_usd == Decimal("0.000070")


def test_document_embeddings_are_recorded_without_user(db, monkeypatch):
    _set_prices(monkeypatch, "")

    def fake_embed_texts(texts, input_type):
        usage.report_tokens(7)
        return [[0.0] for _ in texts]

    monkeypatch.setattr(embeddings_service, "embed_texts", fake_embed_texts)
    with usage_scope(db, None):
        embeddings_service.embed_and_record(["one", "two"], "document", "document_embedding")
    db.commit()
    event = db.query(UsageEvent).one()
    assert event.kind == "document_embedding"
    assert event.user_id is None
    assert (event.input_tokens, event.estimated) == (7, False)


def test_query_embedding_without_reported_tokens_is_estimated(db, monkeypatch):
    _set_prices(monkeypatch, "")
    monkeypatch.setattr(embeddings_service, "embed_texts", lambda texts, input_type: [[0.0] for _ in texts])
    with usage_scope(db, None):
        embeddings_service.embed_and_record(["abcdefgh"], "query", "query_embedding")
    db.commit()
    event = db.query(UsageEvent).one()
    assert event.kind == "query_embedding"
    assert (event.input_tokens, event.estimated) == (2, True)
