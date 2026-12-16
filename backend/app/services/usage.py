"""Usage recording for AI and embedding calls (spec 003).

Calls are recorded only after the provider returns successfully, into the database session of the
current request or job (set with `usage_scope`). Outside a scope nothing is recorded.
"""
import json
import logging
import math
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy.orm import Session

from app.config import settings
from app.models import UsageEvent

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class _Scope:
    db: Session | None
    user_id: int | None
    user_email: str | None
    session_id: int | None


_scope: ContextVar[_Scope | None] = ContextVar("usage_scope", default=None)
_kind: ContextVar[str | None] = ContextVar("usage_kind", default=None)
_reported: ContextVar[int | None] = ContextVar("usage_reported", default=None)


@contextmanager
def usage_scope(db: Session | None, user_id: int | None = None,
                user_email: str | None = None, session_id: int | None = None):
    """Attach the caller (user, session) and its database session to every call made inside."""
    token = _scope.set(_Scope(db, user_id, user_email, session_id))
    try:
        yield
    finally:
        _scope.reset(token)


@contextmanager
def call_kind(kind: str):
    """Label the calls made inside (e.g. "rewrite", "small_talk", "chat")."""
    token = _kind.set(kind)
    try:
        yield
    finally:
        _kind.reset(token)


def report_tokens(n: int) -> None:
    """Adapters call this with the input tokens the provider reported. Accumulates within one call."""
    _reported.set((_reported.get() or 0) + int(n))


def begin_report() -> None:
    _reported.set(None)


def take_report() -> int | None:
    value = _reported.get()
    _reported.set(None)
    return value


_llm_usage: ContextVar[tuple[int, int] | None] = ContextVar("usage_llm", default=None)


def report_llm_usage(input_tokens: int | None, output_tokens: int | None) -> None:
    """Adapters call this with the token counts the SDK returned. Ignored when either is missing."""
    if input_tokens is None or output_tokens is None:
        return
    _llm_usage.set((int(input_tokens), int(output_tokens)))


def begin_llm_usage() -> None:
    _llm_usage.set(None)


def take_llm_usage() -> tuple[int, int] | None:
    value = _llm_usage.get()
    _llm_usage.set(None)
    return value


def estimate_tokens(text: str) -> int:
    """Rough token count used only when the provider does not report one (about 4 characters per token)."""
    return math.ceil(len(text or "") / 4)


_prices_cache: tuple[str, dict[str, tuple[Decimal, Decimal]]] | None = None


def parse_model_prices(raw: str) -> dict[str, tuple[Decimal, Decimal]]:
    """Parse MODEL_PRICES. Malformed input is logged and ignored entry by entry."""
    raw = (raw or "").strip()
    if not raw:
        return {}
    try:
        data = json.loads(raw)
    except ValueError:
        log.warning("MODEL_PRICES is not valid JSON; no prices applied")
        return {}
    if not isinstance(data, dict):
        log.warning("MODEL_PRICES must be a JSON object; no prices applied")
        return {}
    prices: dict[str, tuple[Decimal, Decimal]] = {}
    for key, value in data.items():
        try:
            prices[str(key)] = (Decimal(str(value["input"])), Decimal(str(value["output"])))
        except (KeyError, TypeError, ValueError, ArithmeticError):
            log.warning("MODEL_PRICES entry %r is malformed; ignored", key)
    return prices


def _prices() -> dict[str, tuple[Decimal, Decimal]]:
    global _prices_cache
    raw = settings.model_prices
    if _prices_cache is None or _prices_cache[0] != raw:
        _prices_cache = (raw, parse_model_prices(raw))
    return _prices_cache[1]


def compute_cost(provider: str, model: str, input_tokens: int, output_tokens: int) -> Decimal | None:
    price = _prices().get(f"{provider}:{model}")
    if price is None:
        return None
    total = Decimal(input_tokens) * price[0] + Decimal(output_tokens) * price[1]
    return (total / Decimal(1_000_000)).quantize(Decimal("0.000001"))


def record(provider: str, model: str, input_tokens: int, output_tokens: int,
           estimated: bool, default_kind: str) -> UsageEvent | None:
    """Store one usage event in the active scope. Returns None when no scope is active."""
    scope = _scope.get()
    if scope is None or scope.db is None:
        return None
    event = UsageEvent(
        created_at=datetime.now(timezone.utc),
        user_id=scope.user_id,
        user_email=scope.user_email,
        session_id=scope.session_id,
        kind=_kind.get() or default_kind,
        provider=provider,
        model=model,
        input_tokens=max(0, int(input_tokens)),
        output_tokens=max(0, int(output_tokens)),
        estimated=estimated,
        cost_usd=compute_cost(provider, model, int(input_tokens), int(output_tokens)),
    )
    scope.db.add(event)
    return event
